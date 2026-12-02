"""Administrator-side user management: invite people, change their role, suspend or restore access.

Every change is written to the audit trail. An administrator cannot change their own role or suspend themselves,
so the workspace can never be left without an administrator.
"""

import asyncio

from config import settings
from database.models import UserAccount, UserRole
from repositories import audit_repository, owner_repository, user_repository
from schemas.user_api import UserInviteIn, UserUpdateIn
from services.auth.security import hash_password


class UserNotFoundError(LookupError):
    pass


class UserConflictError(RuntimeError):
    pass


class InvalidUserError(ValueError):
    pass


def name_from_email(email: str) -> str:
    """"priya.nair@arthveda.in" -> "Priya Nair"."""
    words = email.split("@")[0].replace(".", " ").replace("_", " ").split()
    return " ".join(word.capitalize() for word in words)


def _valid_email(email: str) -> bool:
    local, _, domain = email.partition("@")
    return bool(local) and "@" not in domain and 0 < domain.rfind(".") < len(domain) - 1 and " " not in email


async def list_users() -> list[UserAccount]:
    return await user_repository.list_all()


async def invite(invite: UserInviteIn, admin: UserAccount) -> UserAccount:
    email = user_repository.normalise_email(invite.email)
    if not _valid_email(email):
        raise InvalidUserError("Enter a valid work email address.")
    if invite.role == UserRole.ACTION_OWNER and await owner_repository.owner_id_for_email(email) is None:
        raise InvalidUserError("The email must match an active responsible owner.")
    if await user_repository.get_by_email(email) is not None:
        raise UserConflictError("This person already has access.")
    name = (invite.name or "").strip() or name_from_email(email)
    password_hash = await asyncio.to_thread(hash_password, settings.seed_user_password)
    user = await user_repository.create(email, name, invite.role, password_hash)
    await audit_repository.add(admin.name, "Invited user", name, f"{email} · {invite.role.value}")
    return user


async def update(user_id: int, change: UserUpdateIn, admin: UserAccount) -> UserAccount:
    user = await user_repository.get(user_id)
    if user is None:
        raise UserNotFoundError(f"User {user_id} not found")
    if user.id == admin.id:
        raise InvalidUserError("You cannot change your own role or suspend your own access.")

    if change.role is not None and change.role != user.role:
        if change.role == UserRole.ACTION_OWNER and await owner_repository.owner_id_for_email(user.email) is None:
            raise InvalidUserError("The email must match an active responsible owner.")
        previous = user.role
        user.role = change.role
        await user.save(update_fields=["role"])
        await audit_repository.add(admin.name, "Changed user role", user.name, f"{previous.value} → {change.role.value}")
    if change.is_active is not None and change.is_active != user.is_active:
        user.is_active = change.is_active
        await user.save(update_fields=["is_active"])
        await audit_repository.add(
            admin.name, "Restored user access" if change.is_active else "Suspended user access", user.name, user.email
        )
    return user
