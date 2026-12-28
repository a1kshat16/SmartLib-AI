from math import ceil

from fastapi.encoders import jsonable_encoder
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.authorization import AuthorizationService
from backend.app.core.exceptions import (
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.app.repositories.circulation_repository import (
    CirculationRepository,
)
from backend.app.schemas.circulation import (
    BorrowingPolicyResponse,
)
from backend.app.services.audit_service import AuditService


class BorrowingPolicyService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = CirculationRepository(db)
        self.authorization = AuthorizationService(db)
        self.audit = AuditService(db)

    def require_read(self, actor):
        self.authorization.require_permission(actor, "loan.manage")

    def require_write(self, actor):
        self.authorization.require_permission(actor, "library.manage")

    def get_target(self, actor, policy_id, lock=False):
        policy = self.repository.get_by_id(
            "borrowing_policies",
            policy_id,
            lock=lock,
        )

        if policy is None:
            raise ResourceNotFoundError("Borrowing policy not found")

        self.authorization.require_university(actor, policy["university_id"])

        return policy

    def validate_relations(self, university_id, role_id):
        university = self.repository.get_by_id("universities", university_id)

        if university is None or not university["is_active"]:
            raise ValidationError("University does not exist or is inactive")

        role = self.repository.get_by_id("roles", role_id)

        if role is None or not role["is_active"]:
            raise ValidationError("Role does not exist or is inactive")

    def create(self, actor, payload):
        self.require_write(actor)

        self.authorization.require_university(actor, payload.university_id)

        self.validate_relations(
            payload.university_id,
            payload.role_id,
        )

        existing = self.repository.get_policy(
            payload.university_id,
            payload.role_id,
        )

        if existing is not None:
            raise ConflictError("Borrowing policy already exists for this role")

        try:
            policy = self.repository.create(
                "borrowing_policies",
                payload.model_dump(),
            )

            self.audit.record(
                action="borrowing_policy.create",
                entity_type="borrowing_policies",
                entity_id=policy["id"],
                actor_id=actor.id,
                university_id=policy["university_id"],
                new_values=jsonable_encoder(dict(policy)),
            )

            response = BorrowingPolicyResponse.model_validate(dict(policy))

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError("Unable to create borrowing policy") from exc

    def get(self, actor, policy_id):
        self.require_read(actor)

        policy = self.get_target(actor, policy_id)

        return BorrowingPolicyResponse.model_validate(dict(policy))

    def list(
        self,
        actor,
        university_id=None,
        is_active=None,
        page=1,
        page_size=20,
    ):
        self.require_read(actor)

        policies = self.repository.table("borrowing_policies")

        filters = []

        if university_id is not None:
            self.authorization.require_university(actor, university_id)

            filters.append(policies.c.university_id == university_id)

        elif not self.authorization.is_super_admin(actor):
            if actor.university_id is None:
                raise ValidationError("University affiliation required")

            filters.append(policies.c.university_id == actor.university_id)

        if is_active is not None:
            filters.append(policies.c.is_active == is_active)

        items, total = self.repository.list_resources(
            "borrowing_policies",
            filters,
            page,
            page_size,
        )

        return {
            "items": [
                BorrowingPolicyResponse.model_validate(dict(item)) for item in items
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": ceil(total / page_size),
        }

    def update(self, actor, policy_id, payload):
        self.require_write(actor)

        previous = self.get_target(actor, policy_id, lock=True)

        changes = payload.model_dump(exclude_unset=True)

        if not changes:
            return BorrowingPolicyResponse.model_validate(dict(previous))

        try:
            policy = self.repository.update(
                "borrowing_policies",
                policy_id,
                changes,
            )

            self.audit.record(
                action="borrowing_policy.update",
                entity_type="borrowing_policies",
                entity_id=policy_id,
                actor_id=actor.id,
                university_id=policy["university_id"],
                previous_values=jsonable_encoder(dict(previous)),
                new_values=jsonable_encoder(dict(policy)),
            )

            response = BorrowingPolicyResponse.model_validate(dict(policy))

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError("Unable to update borrowing policy") from exc
