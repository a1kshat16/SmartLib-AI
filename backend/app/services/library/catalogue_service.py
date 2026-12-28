from math import ceil

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.authorization import AuthorizationService
from backend.app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.app.models.catalogue import (
    Author,
    Category,
    Publisher,
)
from backend.app.models.university import University
from backend.app.repositories.catalogue_repository import (
    CatalogueRepository,
)
from backend.app.schemas.catalogue import (
    AuthorResponse,
    CategoryResponse,
    PublisherResponse,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.audit_service import AuditService

RESOURCE_CONFIG = {
    "author": (Author, AuthorResponse),
    "publisher": (Publisher, PublisherResponse),
    "category": (Category, CategoryResponse),
}


class CatalogueService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = CatalogueRepository(db)
        self.auth = AuthorizationService(db)
        self.audit = AuditService(db)

    def get_resource(self, model, resource_id):
        resource = self.repository.get_by_id(
            model,
            resource_id,
        )

        if resource is None:
            raise ResourceNotFoundError("Catalogue resource not found")

        return resource

    def validate_lengths(self, model, values):
        for key, value in values.items():
            column = model.__table__.columns.get(key)

            if column is None:
                continue

            maximum = getattr(column.type, "length", None)

            if isinstance(value, str) and maximum is not None and len(value) > maximum:
                raise ValidationError(f"{key} exceeds maximum length of {maximum}")

    def validate_category(self, actor, values):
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

        parent_id = values.get("parent_id")

        if parent_id is not None:
            parent = self.get_resource(
                Category,
                parent_id,
            )

            if parent.university_id != university_id:
                raise ValidationError("Parent category belongs to another university")

            if not parent.is_active:
                raise ValidationError("Parent category is inactive")

    def create(self, actor, kind, payload):
        self.auth.require_permission(
            actor,
            "book.create",
        )

        model, response_model = RESOURCE_CONFIG[kind]

        values = payload.model_dump()

        if kind == "category":
            self.validate_category(actor, values)
            values["code"] = values["code"].upper()

        self.validate_lengths(model, values)

        university_id = values.get(
            "university_id",
            actor.university_id,
        )

        try:
            resource = self.repository.create(
                model,
                values,
            )

            self.audit.record(
                action=f"{kind}.create",
                entity_type=kind,
                entity_id=resource.id,
                actor_id=actor.id,
                university_id=university_id,
                new_values=payload.model_dump(mode="json"),
            )

            response = response_model.model_validate(resource)

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError(
                "Catalogue record conflicts with existing data"
            ) from exc

    def get(self, actor, kind, resource_id):
        self.auth.require_permission(
            actor,
            "book.read",
        )

        model, response_model = RESOURCE_CONFIG[kind]

        resource = self.get_resource(
            model,
            resource_id,
        )

        if kind == "category":
            self.auth.require_university(
                actor,
                resource.university_id,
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
        self.auth.require_permission(
            actor,
            "book.read",
        )

        model, response_model = RESOURCE_CONFIG[kind]

        filters = []

        if kind == "category" and not self.auth.is_super_admin(actor):
            self.auth.require_university(
                actor,
                actor.university_id,
            )

            filters.append(model.university_id == actor.university_id)

        if search:
            pattern = f"%{search.strip()}%"

            if kind == "category":
                filters.append(
                    or_(
                        model.name.ilike(pattern),
                        model.code.ilike(pattern),
                    )
                )
            else:
                filters.append(model.name.ilike(pattern))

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
        self.auth.require_permission(
            actor,
            "book.update",
        )

        model, response_model = RESOURCE_CONFIG[kind]

        if kind in {"author", "publisher"} and not self.auth.is_super_admin(actor):
            raise AuthorizationError(
                "Shared metadata requires super administrator access"
            )

        resource = self.get_resource(
            model,
            resource_id,
        )

        university_id = actor.university_id

        if kind == "category":
            university_id = resource.university_id

            self.auth.require_university(
                actor,
                university_id,
            )

        changes = payload.model_dump(exclude_unset=True)

        if "name" in changes and changes["name"] is None:
            raise ValidationError("Name cannot be null")

        self.validate_lengths(model, changes)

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
                new_values=payload.model_dump(
                    exclude_unset=True,
                    mode="json",
                ),
            )

            response = response_model.model_validate(resource)

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError(
                "Catalogue update conflicts with existing data"
            ) from exc
