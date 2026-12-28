from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.core.exceptions import AuthorizationError
from backend.app.models.user import User
from backend.app.repositories.role_repository import RoleRepository

ROLE_HIERARCHY = {
    "super_admin": 100,
    "university_admin": 80,
    "librarian": 60,
    "faculty": 20,
    "student": 10,
}


def get_role_level(roles: list[str]) -> int:
    return max(
        (ROLE_HIERARCHY.get(role, 0) for role in roles),
        default=0,
    )


class AuthorizationService:
    def __init__(self, db: Session):
        self.db = db
        self.roles = RoleRepository(db)

    def is_super_admin(self, user: User) -> bool:
        return "super_admin" in self.roles.get_user_roles(user.id)

    def require_permission(self, user: User, permission: str):
        if not user.is_active:
            raise AuthorizationError("Account unavailable")

        if not self.roles.has_permission(user.id, permission):
            raise AuthorizationError("Permission denied")

    def require_university(
        self,
        user: User,
        university_id: UUID | None,
    ):
        if not user.is_active:
            raise AuthorizationError("Account unavailable")

        if self.is_super_admin(user):
            return

        if university_id is None or user.university_id != university_id:
            raise AuthorizationError("Cross-university access denied")

    def require_role_assignment(self, actor: User, requested_role: str):
        self.require_permission(actor, "user.manage")

        if requested_role not in ROLE_HIERARCHY:
            raise AuthorizationError("Unknown role")

        if requested_role in {"super_admin", "university_admin"}:
            raise AuthorizationError(
                "Only the existing SmartLib administrator may hold an administrator role."
            )

        if requested_role == "librarian" and not self.is_super_admin(actor):
            raise AuthorizationError(
                "Only the SmartLib administrator can appoint librarians."
            )

        actor_level = get_role_level(self.roles.get_user_roles(actor.id))

        if ROLE_HIERARCHY[requested_role] >= actor_level:
            raise AuthorizationError("Cannot assign equal or higher role")

    def require_user_management(self, actor: User, target: User):
        self.require_permission(actor, "user.manage")
        self.require_university(actor, target.university_id)

        if actor.id == target.id:
            raise AuthorizationError("Self-modification restricted")

        actor_level = get_role_level(self.roles.get_user_roles(actor.id))

        target_level = get_role_level(self.roles.get_user_roles(target.id))

        if target_level >= actor_level:
            raise AuthorizationError("Cannot manage equal or higher role")
