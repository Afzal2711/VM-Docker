from fastapi import APIRouter, Depends

from database.models import UserAccount, UserRole
from repositories import owner_repository
from routers.auth_dependencies import current_user, require_roles
from schemas.owner_api import OwnerOut

router = APIRouter(prefix="/api/owners", tags=["owners"], dependencies=[Depends(current_user)])


@router.get("", response_model=list[OwnerOut])
async def list_owners(
    _: UserAccount = Depends(require_roles(UserRole.COMPLIANCE_OFFICER, UserRole.ADMINISTRATOR)),
):
    return await owner_repository.list_owners()
