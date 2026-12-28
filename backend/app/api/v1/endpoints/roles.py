from fastapi import APIRouter

from backend.app.core.authorization import AuthorizationService
from backend.app.core.dependencies import CurrentUser, DatabaseSession
from backend.app.repositories.role_repository import RoleRepository

router = APIRouter(tags=["Roles and Permissions"])


@router.get("/roles")
def list_roles(actor: CurrentUser, db: DatabaseSession):
    AuthorizationService(db).require_permission(actor, "user.manage")
    return RoleRepository(db).get_all_roles()


@router.get("/permissions")
def list_permissions(actor: CurrentUser, db: DatabaseSession):
    AuthorizationService(db).require_permission(actor, "user.manage")
    return RoleRepository(db).get_all_permissions()
