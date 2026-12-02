"""FastAPI dependencies that identify the signed-in person from the Authorization header."""

import logging

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from database.models import UserAccount, UserRole
from services.auth import auth_service
from utils.logging_config import SECURITY_LOGGER, bind_user

_bearer = HTTPBearer(auto_error=False)
security_logger = logging.getLogger(SECURITY_LOGGER)


async def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> UserAccount:
    user = await auth_service.user_for_token(credentials.credentials) if credentials else None
    if user is None:
        if credentials:
            security_logger.warning("Rejected an invalid, expired or suspended-account token")
        raise HTTPException(
            status_code=401, detail="Sign in to continue.", headers={"WWW-Authenticate": "Bearer"}
        )
    bind_user(user.id)
    return user


def require_roles(*roles: UserRole):
    """A dependency that only lets people with one of the given roles through."""

    async def check(user: UserAccount = Depends(current_user)) -> UserAccount:
        if user.role not in roles:
            security_logger.warning(
                "User %s (%s) was denied an action reserved for %s",
                user.id,
                user.role.value,
                ", ".join(role.value for role in roles),
            )
            raise HTTPException(status_code=403, detail="Your role does not allow this action.")
        return user

    return check
