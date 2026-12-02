"""Signs people in with their work email and password, and turns a sign-in token back into the account."""

import asyncio
import secrets

from database.models import UserAccount
from repositories import user_repository
from services.auth.security import create_token, hash_password, read_token, verify_password

# Checked when the email is unknown, so a wrong email and a wrong password take the same time to reject.
_UNUSED_HASH = hash_password(secrets.token_hex(8))


class AuthenticationError(Exception):
    pass


async def login(email: str, password: str) -> tuple[str, UserAccount]:
    user = await user_repository.get_by_email(email)
    stored = user.password_hash if user is not None else _UNUSED_HASH
    valid = await asyncio.to_thread(verify_password, password, stored)
    if user is None or not valid:
        raise AuthenticationError("Incorrect email or password.")
    if not user.is_active:
        raise AuthenticationError("This account is suspended. Ask an administrator to restore access.")
    await user_repository.record_login(user)
    return create_token(user.id), user


async def user_for_token(token: str) -> UserAccount | None:
    user_id = read_token(token)
    if user_id is None:
        return None
    user = await user_repository.get(user_id)
    return user if user is not None and user.is_active else None
