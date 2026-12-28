from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import backend.app.models  # noqa: F401
from backend.app.core.authorization import AuthorizationService
from backend.app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.app.core.security import hash_password
from backend.app.database.base import Base
from backend.app.models.enums import UserStatus
from backend.app.models.user import User
from backend.app.repositories.circulation_repository import CirculationRepository
from backend.app.repositories.role_repository import RoleRepository
from backend.app.repositories.token_repository import TokenRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.user import UserCreate, UserResponse, UserUpdate
from backend.app.services.audit_service import AuditService

TABLES = Base.metadata.tables


class UserService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.roles = RoleRepository(db)
        self.auth = AuthorizationService(db)
        self.audit = AuditService(db)

    def response(self, user: User):
        result = UserResponse.model_validate(user)
        result.roles = self.roles.get_user_roles(user.id)
        return result

    def get_target(self, user_id: UUID):
        user = self.users.get_by_id(user_id)

        if user is None:
            raise ResourceNotFoundError("User not found")

        return user

    def validate_affiliation(self, payload: UserCreate):
        universities = TABLES["universities"]
        colleges = TABLES["colleges"]
        departments = TABLES["departments"]

        university = self.db.scalar(
            select(universities.c.id).where(
                universities.c.id == payload.university_id,
                universities.c.is_active.is_(True),
            )
        )

        if university is None:
            raise ValidationError("Invalid university")

        if payload.college_id is not None:
            college = self.db.scalar(
                select(colleges.c.id).where(
                    colleges.c.id == payload.college_id,
                    colleges.c.university_id == payload.university_id,
                    colleges.c.is_active.is_(True),
                )
            )

            if college is None:
                raise ValidationError("Invalid college")

        if payload.department_id is not None:
            if payload.college_id is None:
                raise ValidationError("College is required")

            department = self.db.scalar(
                select(departments.c.id).where(
                    departments.c.id == payload.department_id,
                    departments.c.college_id == payload.college_id,
                    departments.c.is_active.is_(True),
                )
            )

            if department is None:
                raise ValidationError("Invalid department")

    def assign_role(self, user_id, role_code, actor_id):
        roles = TABLES["roles"]
        assignments = TABLES["user_roles"]

        role_id = self.db.scalar(
            select(roles.c.id).where(
                roles.c.code == role_code,
                roles.c.is_active.is_(True),
            )
        )

        if role_id is None:
            raise ValidationError("Role unavailable")

        self.db.execute(
            assignments.insert().values(
                user_id=user_id,
                role_id=role_id,
                assigned_by=actor_id,
            )
        )

    def create_user(self, actor: User, payload: UserCreate):
        self.auth.require_permission(actor, "user.manage")
        self.auth.require_university(actor, payload.university_id)
        self.auth.require_role_assignment(actor, payload.role)

        self.validate_affiliation(payload)

        if self.users.get_by_email(payload.email):
            raise ConflictError("Email already registered")

        if self.users.get_by_username(payload.username):
            raise ConflictError("Username already registered")

        try:
            user = self.users.create(
                full_name=payload.full_name,
                email=payload.email,
                username=payload.username,
                password_hash=hash_password(payload.password.get_secret_value()),
                university_id=payload.university_id,
                college_id=payload.college_id,
                department_id=payload.department_id,
                registration_number=payload.registration_number,
                semester=payload.semester,
                status="active",
                is_verified=False,
            )

            self.assign_role(user.id, payload.role, actor.id)

            self.audit.record(
                action="user.create",
                entity_type="user",
                entity_id=user.id,
                actor_id=actor.id,
                university_id=user.university_id,
                new_values={
                    "username": user.username,
                    "role": payload.role,
                },
            )

            result = self.response(user)
            self.db.commit()

            return result

        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("User data conflict") from exc

    def get_user(self, actor: User, user_id: UUID):
        self.auth.require_permission(actor, "user.read")

        user = self.get_target(user_id)
        self.auth.require_university(actor, user.university_id)

        return self.response(user)

    def list_users(
        self,
        actor: User,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        role: str | None = None,
    ):
        self.auth.require_permission(actor, "user.read")

        filters = [User.deleted_at.is_(None)]

        if not self.auth.is_super_admin(actor):
            self.auth.require_university(actor, actor.university_id)
            filters.append(User.university_id == actor.university_id)

        if role:
            roles = TABLES["roles"]
            assignments = TABLES["user_roles"]
            filters.append(
                User.id.in_(
                    select(assignments.c.user_id)
                    .join(roles, assignments.c.role_id == roles.c.id)
                    .where(roles.c.code == role, roles.c.is_active.is_(True))
                )
            )

        if search:
            pattern = f"%{search.strip()}%"

            filters.append(
                or_(
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                    User.username.ilike(pattern),
                )
            )

        total = (
            self.db.scalar(select(func.count()).select_from(User).where(*filters)) or 0
        )

        users = self.db.scalars(
            select(User)
            .where(*filters)
            .order_by(User.full_name, User.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()

        return PaginatedResponse[UserResponse](
            items=[self.response(user) for user in users],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=ceil(total / page_size),
        )

    def update_user(self, actor, user_id, payload: UserUpdate):
        self.auth.require_permission(actor, "user.manage")

        user = self.get_target(user_id)
        self.auth.require_user_management(actor, user)

        changes = payload.model_dump(exclude_unset=True)

        if "full_name" in changes and changes["full_name"] is None:
            raise ValidationError("Full name cannot be null")

        previous = {key: getattr(user, key) for key in changes}

        for key, value in changes.items():
            setattr(user, key, value)

        self.db.flush()

        self.audit.record(
            action="user.update",
            entity_type="user",
            entity_id=user.id,
            actor_id=actor.id,
            university_id=user.university_id,
            previous_values=previous,
            new_values=changes,
        )

        result = self.response(user)
        self.db.commit()

        return result

    def change_status(self, actor, user_id, status):
        self.auth.require_permission(actor, "user.manage")

        user = self.get_target(user_id)
        self.auth.require_user_management(actor, user)

        previous_status = user.status
        user.status = status

        if status != "active":
            TokenRepository(self.db).revoke_all(user.id)

        self.db.flush()

        self.audit.record(
            action="user.status_change",
            entity_type="user",
            entity_id=user.id,
            actor_id=actor.id,
            university_id=user.university_id,
            previous_values={"status": previous_status},
            new_values={"status": status},
        )

        result = self.response(user)
        self.db.commit()

        return result

    def remove_user(self, actor: User, user_id: UUID) -> None:
        """Remove access without destroying linked circulation and audit records."""
        self.auth.require_permission(actor, "user.manage")
        if not self.auth.is_super_admin(actor):
            raise AuthorizationError(
                "Only the SmartLib administrator can remove members"
            )

        # Serialize removal with issue/reservation operations, which lock the
        # same borrower row before checking availability.
        user = self.db.scalar(
            select(User)
            .where(User.id == user_id, User.deleted_at.is_(None))
            .with_for_update(key_share=True)
            .execution_options(populate_existing=True)
        )
        if user is None:
            raise ResourceNotFoundError("User not found")
        self.auth.require_user_management(actor, user)
        if user.username.lower() == "smartlib_admin" or {
            "super_admin",
            "university_admin",
        }.intersection(self.roles.get_user_roles(user.id)):
            raise AuthorizationError("The administrator account cannot be removed")

        circulation = CirculationRepository(self.db)
        if circulation.count_active_loans(user.id):
            raise ConflictError(
                "Return or settle all active loans before removing this member."
            )
        reservations = TABLES["reservations"]
        if self.db.scalar(
            select(reservations.c.id)
            .where(
                reservations.c.user_id == user.id,
                reservations.c.status.in_(("pending", "ready")),
            )
            .limit(1)
        ):
            raise ConflictError(
                "Cancel active reservations before removing this member."
            )
        if circulation.get_outstanding_fine(user.id) > 0:
            raise ConflictError("Settle outstanding fines before removing this member.")

        previous_status = user.status
        user.status = UserStatus.INACTIVE
        user.deleted_at = datetime.now(UTC)
        TokenRepository(self.db).revoke_all(user.id)
        self.db.flush()
        self.audit.record(
            action="user.remove",
            entity_type="user",
            entity_id=user.id,
            actor_id=actor.id,
            university_id=user.university_id,
            previous_values={"status": previous_status},
            new_values={"status": user.status, "deleted_at": user.deleted_at},
        )
        self.db.commit()

    def change_role(self, actor, user_id, role):
        self.auth.require_permission(actor, "user.manage")

        user = self.get_target(user_id)

        self.auth.require_user_management(actor, user)
        self.auth.require_role_assignment(actor, role)
        if role == "librarian":
            if user.university_id is None:
                raise ValidationError("Librarians must belong to a university.")
            universities = TABLES["universities"]
            if not self.db.scalar(
                select(universities.c.id).where(
                    universities.c.id == user.university_id,
                    universities.c.is_active.is_(True),
                )
            ):
                raise ValidationError("Librarians must belong to an active university.")

        previous_roles = self.roles.get_user_roles(user.id)

        assignments = TABLES["user_roles"]

        self.db.execute(assignments.delete().where(assignments.c.user_id == user.id))

        self.assign_role(user.id, role, actor.id)

        TokenRepository(self.db).revoke_all(user.id)

        self.audit.record(
            action="user.role_change",
            entity_type="user",
            entity_id=user.id,
            actor_id=actor.id,
            university_id=user.university_id,
            previous_values={"roles": previous_roles},
            new_values={"roles": [role]},
        )

        result = self.response(user)
        self.db.commit()

        return result
