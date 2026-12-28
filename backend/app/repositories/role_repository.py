from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.app.models  # noqa: F401
from backend.app.database.base import Base

TABLES = Base.metadata.tables


class RoleRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_user_roles(self, user_id: UUID) -> list[str]:
        roles = TABLES["roles"]
        assignments = TABLES["user_roles"]

        statement = (
            select(roles.c.code)
            .join(
                assignments,
                assignments.c.role_id == roles.c.id,
            )
            .where(
                assignments.c.user_id == user_id,
                roles.c.is_active.is_(True),
            )
            .order_by(roles.c.code)
        )

        return list(self.db.scalars(statement).all())

    def get_user_permissions(self, user_id: UUID) -> list[str]:
        permissions = TABLES["permissions"]
        role_permissions = TABLES["role_permissions"]
        roles = TABLES["roles"]
        assignments = TABLES["user_roles"]

        statement = (
            select(permissions.c.code)
            .join(
                role_permissions,
                role_permissions.c.permission_id == permissions.c.id,
            )
            .join(
                roles,
                roles.c.id == role_permissions.c.role_id,
            )
            .join(
                assignments,
                assignments.c.role_id == roles.c.id,
            )
            .where(
                assignments.c.user_id == user_id,
                roles.c.is_active.is_(True),
            )
            .distinct()
            .order_by(permissions.c.code)
        )

        return list(self.db.scalars(statement).all())

    def has_permission(
        self,
        user_id: UUID,
        permission: str,
    ) -> bool:
        return permission in self.get_user_permissions(user_id)

    def get_all_roles(self) -> list[dict]:
        roles = TABLES["roles"]

        result = self.db.execute(select(roles).order_by(roles.c.code)).mappings().all()

        return [dict(row) for row in result]

    def get_all_permissions(self) -> list[dict]:
        permissions = TABLES["permissions"]

        result = (
            self.db.execute(select(permissions).order_by(permissions.c.code))
            .mappings()
            .all()
        )

        return [dict(row) for row in result]
