import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from config import settings
from database.models import UserAccount, UserRole
from routers.auth_dependencies import current_user, require_roles
from schemas.user_api import LoginIn, LoginOut, UserInviteIn, UserOut, UserUpdateIn
from services.auth import auth_service, user_service
from services.auth.auth_service import AuthenticationError
from services.auth.user_service import InvalidUserError, UserConflictError, UserNotFoundError
from utils.logging_config import SECURITY_LOGGER, bind_user, mask_email
from utils.rate_limit import SlidingWindowLimiter

router = APIRouter(tags=["auth"])
security_logger = logging.getLogger(SECURITY_LOGGER)

# Failed sign-ins per account and client address (password guessing), and per client address across all accounts
# (credential stuffing).
account_failures = SlidingWindowLimiter(settings.login_max_failures, settings.login_window_seconds)
address_failures = SlidingWindowLimiter(settings.login_max_failures * 6, settings.login_window_seconds)


def _too_many(retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=429,
        detail="Too many failed sign-in attempts. Try again later.",
        headers={"Retry-After": str(retry_after)},
    )


@router.post("/api/auth/login", response_model=LoginOut)
async def login(credentials: LoginIn, request: Request):
    address = request.client.host if request.client else "unknown"
    account = f"{credentials.email.strip().lower()}|{address}"
    masked = mask_email(credentials.email)
    for limiter, key in ((account_failures, account), (address_failures, address)):
        if limiter.blocked(key):
            security_logger.warning("Sign-in for %s from %s refused: too many recent failures", masked, address)
            raise _too_many(limiter.retry_after(key))
    try:
        token, user = await auth_service.login(credentials.email, credentials.password)
    except AuthenticationError as error:
        account_failures.hit(account)
        address_failures.hit(address)
        security_logger.warning("Failed sign-in for %s from %s: %s", masked, address, error)
        if account_failures.blocked(account):
            security_logger.error("Sign-in for %s from %s locked after repeated failures", masked, address)
        raise HTTPException(status_code=401, detail=str(error)) from error
    account_failures.reset(account)
    bind_user(user.id)
    security_logger.info("User %s (%s) signed in from %s", user.id, user.role.value, address)
    return LoginOut(token=token, user=UserOut.model_validate(user))


@router.get("/api/auth/me", response_model=UserOut)
async def me(user: UserAccount = Depends(current_user)):
    return user


@router.get("/api/users", response_model=list[UserOut])
async def list_users(_: UserAccount = Depends(require_roles(UserRole.ADMINISTRATOR))):
    return await user_service.list_users()


@router.post("/api/users", response_model=UserOut, status_code=201)
async def invite_user(invite: UserInviteIn, admin: UserAccount = Depends(require_roles(UserRole.ADMINISTRATOR))):
    try:
        created = await user_service.invite(invite, admin)
    except InvalidUserError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except UserConflictError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    security_logger.info("Administrator %s invited user %s as %s", admin.id, created.id, created.role.value)
    return created


@router.patch("/api/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: int, change: UserUpdateIn, admin: UserAccount = Depends(require_roles(UserRole.ADMINISTRATOR))
):
    try:
        updated = await user_service.update(user_id, change, admin)
    except UserNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except InvalidUserError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    security_logger.info(
        "Administrator %s updated user %s: %s", admin.id, user_id, ", ".join(sorted(change.model_dump(exclude_unset=True)))
    )
    return updated
