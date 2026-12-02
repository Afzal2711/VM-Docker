"""Persistence for user accounts."""

from datetime import datetime, timezone

from tortoise import Tortoise

from database.models import UserAccount, UserRole


def normalise_email(email: str) -> str:
    return email.strip().lower()


async def get(user_id: int) -> UserAccount | None:
    return await UserAccount.get_or_none(id=user_id)


async def get_by_email(email: str) -> UserAccount | None:
    return await UserAccount.get_or_none(email=normalise_email(email))


async def list_all() -> list[UserAccount]:
    return await UserAccount.all()


async def create(
    email: str,
    name: str,
    role: UserRole,
    password_hash: str,
    *,
    employee_id: str | None = None,
    job_title: str | None = None,
    department: str | None = None,
) -> UserAccount:
    return await UserAccount.create(
        email=normalise_email(email),
        name=name,
        role=role,
        password_hash=password_hash,
        employee_id=employee_id,
        job_title=job_title,
        department=department,
    )


async def delete_retired_roles() -> int:
    """Removes accounts whose role no longer exists (they could not be loaded through the model)."""
    roles = [role.value for role in UserRole]
    placeholders = ", ".join("?" for _ in roles)
    connection = Tortoise.get_connection("default")
    # Only "?" placeholders are interpolated; the role values are bound parameters.
    count, _ = await connection.execute_query(f"DELETE FROM user_account WHERE role NOT IN ({placeholders})", roles)  # nosec B608
    return count


async def record_login(user: UserAccount) -> None:
    user.last_login_at = datetime.now(timezone.utc)
    await user.save(update_fields=["last_login_at"])
