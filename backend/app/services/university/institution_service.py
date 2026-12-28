from math import ceil

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.authorization import AuthorizationService
from backend.app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.app.models.university import (
    College,
    Department,
    Library,
    University,
)
from backend.app.repositories.university_repository import (
    UniversityRepository,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.university import (
    CollegeResponse,
    DepartmentResponse,
    LibraryResponse,
    UniversityResponse,
)
from backend.app.services.audit_service import AuditService

RESOURCE_CONFIG = {
    "university": (
        University,
        UniversityResponse,
        "university.manage",
    ),
    "college": (
        College,
        CollegeResponse,
        "college.manage",
    ),
    "department": (
        Department,
        DepartmentResponse,
        "department.manage",
    ),
    "library": (
        Library,
        LibraryResponse,
        "library.manage",
    ),
}


class InstitutionService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = UniversityRepository(db)
        self.auth = AuthorizationService(db)
        self.audit = AuditService(db)

    def get_resource(self, model, resource_id):
        resource = self.repository.get_by_id(
            model,
            resource_id,
        )

        if resource is None:
            raise ResourceNotFoundError("Institutional resource not found")

        return resource

    def university_id(self, kind, resource):
        if kind == "university":
            return resource.id

        if kind == "department":
            college = self.get_resource(
                College,
                resource.college_id,
            )

            return college.university_id

        return resource.university_id

    def require_read_access(self, actor):
        self.auth.require_permission(actor, "book.read")

    def require_write_access(self, actor, kind):
        _, _, permission = RESOURCE_CONFIG[kind]

        self.auth.require_permission(actor, permission)

    def validate_parent(self, actor, kind, values):
        if kind == "university":
            if not self.auth.is_super_admin(actor):
                raise AuthorizationError(
                    "Only super administrators can create universities"
                )

            return None

        if kind == "department":
            college = self.get_resource(
                College,
                values["college_id"],
            )

            university_id = college.university_id

            self.auth.require_university(
                actor,
                university_id,
            )

            if not college.is_active:
                raise ValidationError("College is inactive")

        else:
            university_id = values["university_id"]

            self.auth.require_university(
                actor,
                university_id,
            )

        university = self.get_resource(
            University,
            university_id,
        )

        if not university.is_active:
            raise ValidationError("University is inactive")

        if kind == "library":
            college_id = values.get("college_id")
            is_central = values.get("is_central", False)

            if is_central and college_id is not None:
                raise ValidationError("Central library cannot belong to a college")

            if not is_central and college_id is None:
                raise ValidationError("Non-central library requires a college")

            if college_id is not None:
                college = self.get_resource(
                    College,
                    college_id,
                )

                if college.university_id != university_id:
                    raise ValidationError("College belongs to another university")

                if not college.is_active:
                    raise ValidationError("College is inactive")

        return university_id

    def create(self, actor, kind, payload):
        self.require_write_access(actor, kind)

        model, response_model, _ = RESOURCE_CONFIG[kind]

        values = payload.model_dump()
        values["code"] = values["code"].upper()

        university_id = self.validate_parent(
            actor,
            kind,
            values,
        )

        try:
            resource = self.repository.create(
                model,
                values,
            )

            if kind == "university":
                university_id = resource.id

            self.audit.record(
                action=f"{kind}.create",
                entity_type=kind,
                entity_id=resource.id,
                actor_id=actor.id,
                university_id=university_id,
                new_values=values,
            )

            response = response_model.model_validate(resource)

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError(
                "Institutional record conflicts with existing data"
            ) from exc

    def get(self, actor, kind, resource_id):
        self.require_read_access(actor)

        model, response_model, _ = RESOURCE_CONFIG[kind]

        resource = self.get_resource(
            model,
            resource_id,
        )

        self.auth.require_university(
            actor,
            self.university_id(kind, resource),
        )

        return response_model.model_validate(resource)

    def list(
        self,
        actor,
        kind,
        page=1,
        page_size=20,
        search=None,
    ):
        self.require_read_access(actor)

        model, response_model, _ = RESOURCE_CONFIG[kind]

        filters = []

        if not self.auth.is_super_admin(actor):
            university_id = actor.university_id

            self.auth.require_university(
                actor,
                university_id,
            )

            if kind == "university":
                filters.append(University.id == university_id)

            elif kind == "department":
                filters.append(
                    Department.college_id.in_(
                        select(College.id).where(College.university_id == university_id)
                    )
                )

            else:
                filters.append(model.university_id == university_id)

        if search:
            pattern = f"%{search.strip()}%"

            filters.append(
                or_(
                    model.name.ilike(pattern),
                    model.code.ilike(pattern),
                )
            )

        resources, total = self.repository.list_resources(
            model,
            filters,
            page,
            page_size,
        )

        return PaginatedResponse[response_model](
            items=[response_model.model_validate(resource) for resource in resources],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=ceil(total / page_size),
        )

    def update(
        self,
        actor,
        kind,
        resource_id,
        payload,
    ):
        self.require_write_access(actor, kind)

        model, response_model, _ = RESOURCE_CONFIG[kind]

        resource = self.get_resource(
            model,
            resource_id,
        )

        university_id = self.university_id(
            kind,
            resource,
        )

        self.auth.require_university(
            actor,
            university_id,
        )

        changes = payload.model_dump(exclude_unset=True)

        if "name" in changes and changes["name"] is None:
            raise ValidationError("Name cannot be null")

        previous = {key: getattr(resource, key) for key in changes}

        try:
            resource = self.repository.update(
                resource,
                changes,
            )

            self.audit.record(
                action=f"{kind}.update",
                entity_type=kind,
                entity_id=resource.id,
                actor_id=actor.id,
                university_id=university_id,
                previous_values=previous,
                new_values=changes,
            )

            response = response_model.model_validate(resource)

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError(
                "Institutional update conflicts with existing data"
            ) from exc
