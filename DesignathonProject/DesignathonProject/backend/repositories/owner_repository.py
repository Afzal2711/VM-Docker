"""The responsible owners that actions can be assigned to.

Owners are filled from the Owner nodes of the company graph (see services.auth.user_seed). Inactive owners
cannot be assigned new work.
"""

from database.models import ResponsibleOwner


def owner_snapshot(owner: ResponsibleOwner) -> dict:
    """The owner details stored on an action item, in the shape the company graph uses for Owner nodes."""
    return {
        "id": owner.id,
        "employee_id": owner.employee_id,
        "name": owner.name,
        "role": owner.role,
        "department": owner.department,
        "email": owner.email,
    }


async def list_owners() -> list[dict]:
    return [owner_snapshot(owner) for owner in await ResponsibleOwner.filter(is_active=True)]


async def get_owner(owner_id: str) -> dict | None:
    owner = await ResponsibleOwner.get_or_none(id=owner_id, is_active=True)
    return owner_snapshot(owner) if owner is not None else None


async def owner_id_for_email(email: str) -> str | None:
    owner = await ResponsibleOwner.get_or_none(email__iexact=email, is_active=True)
    return owner.id if owner is not None else None


async def add_missing(owners: list[dict]) -> int:
    """Adds Owner nodes that are not in the table yet; existing rows are left as they are. Returns how many were added."""
    known = set(await ResponsibleOwner.all().values_list("id", flat=True))
    missing = [owner for owner in owners if owner["id"] not in known]
    for owner in missing:
        await ResponsibleOwner.create(
            id=owner["id"], employee_id=owner.get("employee_id"), name=owner["name"], role=owner.get("role"),
            department=owner.get("department"), email=owner.get("email"),
        )
    return len(missing)
