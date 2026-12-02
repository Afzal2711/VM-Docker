"""Fills the user and responsible-owner tables at startup.

- Sign-in accounts: the compliance officer, administrator, and each responsible owner as an action owner.
- Responsible owners: every Owner node of the company graph, so the action planner can assign each action to one.

Existing rows are never changed, so roles, suspensions and passwords set later survive a restart. Only missing
rows are added.
"""

import asyncio
import json
import logging

from config import settings
from database.models import UserRole
from repositories import owner_repository, user_repository
from services.auth.security import hash_password

logger = logging.getLogger(__name__)

# (email, name, role, job title, department, employee id)
STAFF_ACCOUNTS = (
    ("ananya.rao@arthveda.in", "Ananya Rao", UserRole.COMPLIANCE_OFFICER, "Chief Compliance Officer", "Compliance", "AS10427"),
    ("priya.nair@arthveda.in", "Priya Nair", UserRole.ACTION_OWNER, "Head of KYC Operations", "Operations", "AS10691"),
    ("admin@aegis.ai", "Admin User", UserRole.ADMINISTRATOR, "System Administrator", None, None),)


def graph_owners(graph: dict) -> list[dict]:
    owners = [node["properties"] for node in graph.get("nodes", []) if node.get("label") == "Owner"]
    return [owner for owner in owners if owner.get("id") and owner.get("name")]


async def sync_owners(graph: dict) -> int:
    """Adds graph owners and ensures each one has an action-owner sign-in when its email is available."""
    added = await owner_repository.add_missing(graph_owners(graph))
    accounts_added = await _add_action_owner_accounts()
    if accounts_added:
        logger.info("Created %s responsible-owner sign-in account(s)", accounts_added)
    return added


async def _add_staff_accounts() -> int:
    created, password_hash = 0, None
    for email, name, role, title, department, employee_id in STAFF_ACCOUNTS:
        if await user_repository.get_by_email(email) is not None:
            continue
        password_hash = password_hash or await asyncio.to_thread(hash_password, settings.seed_user_password)
        await user_repository.create(
            email, name, role, password_hash, employee_id=employee_id, job_title=title, department=department,
        )
        created += 1
    return created


async def _add_action_owner_accounts() -> int:
    created = 0
    for owner in await owner_repository.list_owners():
        email = user_repository.normalise_email(owner.get("email") or "")
        if not email:
            logger.warning("Responsible owner %s has no email; no sign-in account was created", owner["id"])
            continue
        if await user_repository.get_by_email(email) is not None:
            continue
        password_hash = await asyncio.to_thread(hash_password, settings.seed_user_password)
        await user_repository.create(
            email,
            owner["name"],
            UserRole.ACTION_OWNER,
            password_hash,
            employee_id=owner.get("employee_id"),
            job_title=owner.get("role"),
            department=owner.get("department"),
        )
        created += 1
    return created


async def seed_users() -> None:
    removed = await user_repository.delete_retired_roles()
    if removed:
        logger.info("Removed %s sign-in account(s) with a retired role", removed)
    created = await _add_staff_accounts()
    if created:
        logger.info("Created %s user account(s)", created)
    owner_accounts = await _add_action_owner_accounts()
    if owner_accounts:
        logger.info("Created %s responsible-owner sign-in account(s)", owner_accounts)

    path = settings.extracted_graph_path
    if not path.is_file():
        logger.warning("%s not found; no responsible owners were added", path.name)
        return
    try:
        added = await sync_owners(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError) as error:
        logger.warning("Responsible owners could not be read from %s: %s", path.name, error)
        return
    if added:
        logger.info("Added %s responsible owner(s)", added)
