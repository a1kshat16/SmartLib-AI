from datetime import UTC, datetime
from math import ceil

from fastapi.encoders import jsonable_encoder
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.authorization import (
    AuthorizationService,
)
from backend.app.core.exceptions import (
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.app.models.catalogue import Book
from backend.app.models.inventory import (
    BookCopy,
    Shelf,
)
from backend.app.models.university import Library
from backend.app.repositories.inventory_repository import (
    InventoryRepository,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.inventory import (
    BookCopyResponse,
    ShelfResponse,
)
from backend.app.services.audit_service import AuditService
from backend.app.services.circulation.reservation_service import ReservationService


class InventoryService:
    MANUAL_STATUSES = {
        "available",
        "damaged",
        "lost",
        "maintenance",
    }

    def __init__(self, db: Session):
        self.db = db
        self.repo = InventoryRepository(db)
        self.auth = AuthorizationService(db)
        self.audit = AuditService(db)

    def require_read(self, actor):
        self.auth.require_permission(
            actor,
            "book.read",
        )

    def require_write(self, actor):
        self.auth.require_permission(
            actor,
            "inventory.manage",
        )

    def get_resource(
        self,
        model,
        resource_id,
        lock=False,
    ):
        resource = self.repo.get_by_id(
            model,
            resource_id,
            lock=lock,
        )

        if resource is None:
            raise ResourceNotFoundError("Inventory resource not found")

        return resource

    def get_library(
        self,
        actor,
        library_id,
        active_required=False,
    ):
        library = self.get_resource(
            Library,
            library_id,
        )

        self.auth.require_university(
            actor,
            library.university_id,
        )

        if active_required and not library.is_active:
            raise ValidationError("Library is inactive")

        return library

    def validate_shelf(
        self,
        shelf_id,
        library_id,
    ):
        if shelf_id is None:
            return None

        shelf = self.get_resource(
            Shelf,
            shelf_id,
            lock=True,
        )

        if shelf.library_id != library_id:
            raise ValidationError("Shelf does not belong to this library")

        if not shelf.is_active:
            raise ValidationError("Shelf is inactive")

        return shelf

    def tenant_filters(self, actor, model):
        if self.auth.is_super_admin(actor):
            return []

        self.auth.require_university(
            actor,
            actor.university_id,
        )

        return [
            model.library_id.in_(self.repo.university_library_ids(actor.university_id))
        ]

    def paginate(
        self,
        model,
        response_model,
        filters,
        order_by,
        page,
        page_size,
    ):
        items, total = self.repo.list_resources(
            model,
            filters,
            order_by,
            page,
            page_size,
        )

        return PaginatedResponse[response_model](
            items=[response_model.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=ceil(total / page_size),
        )

    def save(
        self,
        actor,
        library,
        model,
        response_model,
        action,
        values,
        resource=None,
    ):
        try:
            previous = None

            if resource is None:
                resource = self.repo.create(
                    model,
                    values,
                )
            else:
                previous = {field: getattr(resource, field) for field in values}

                resource = self.repo.update(
                    resource,
                    values,
                )

            self.audit.record(
                action=action,
                entity_type=model.__tablename__,
                entity_id=resource.id,
                actor_id=actor.id,
                university_id=library.university_id,
                description=action,
                previous_values=jsonable_encoder(previous),
                new_values=jsonable_encoder(values),
            )

            if (
                model is BookCopy
                and action in {"book_copy.create", "book_copy.status"}
                and resource.status == "available"
            ):
                ReservationService(self.db).reconcile(
                    actor, resource.book_id, resource.library_id
                )
                self.db.refresh(resource)
            response = response_model.model_validate(resource)

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError(
                "Inventory identifier already exists "
                "or a database constraint was violated"
            ) from exc

    # =====================================================
    # SHELF MANAGEMENT
    # =====================================================

    def create_shelf(self, actor, payload):
        self.require_write(actor)

        library = self.get_library(
            actor,
            payload.library_id,
            active_required=True,
        )

        return self.save(
            actor,
            library,
            Shelf,
            ShelfResponse,
            "shelf.create",
            payload.model_dump(),
        )

    def get_shelf(self, actor, shelf_id):
        self.require_read(actor)

        shelf = self.get_resource(
            Shelf,
            shelf_id,
        )

        self.get_library(
            actor,
            shelf.library_id,
        )

        return ShelfResponse.model_validate(shelf)

    def list_shelves(
        self,
        actor,
        page=1,
        page_size=20,
        library_id=None,
        search=None,
        is_active=None,
    ):
        self.require_read(actor)

        filters = self.tenant_filters(
            actor,
            Shelf,
        )

        if library_id is not None:
            self.get_library(actor, library_id)

            filters.append(Shelf.library_id == library_id)

        if is_active is not None:
            filters.append(Shelf.is_active == is_active)

        if search:
            pattern = f"%{search}%"

            filters.append(
                or_(
                    Shelf.name.ilike(pattern),
                    Shelf.code.ilike(pattern),
                    Shelf.section.ilike(pattern),
                )
            )

        return self.paginate(
            Shelf,
            ShelfResponse,
            filters,
            Shelf.name,
            page,
            page_size,
        )

    def update_shelf(
        self,
        actor,
        shelf_id,
        payload,
    ):
        self.require_write(actor)

        shelf = self.get_resource(
            Shelf,
            shelf_id,
            lock=True,
        )

        library = self.get_library(
            actor,
            shelf.library_id,
        )

        changes = payload.model_dump(exclude_unset=True)

        if "name" in changes and changes["name"] is None:
            raise ValidationError("Shelf name cannot be null")

        return self.save(
            actor,
            library,
            Shelf,
            ShelfResponse,
            "shelf.update",
            changes,
            resource=shelf,
        )

    def change_shelf_status(
        self,
        actor,
        shelf_id,
        payload,
    ):
        self.require_write(actor)

        shelf = self.get_resource(
            Shelf,
            shelf_id,
            lock=True,
        )

        library = self.get_library(
            actor,
            shelf.library_id,
            active_required=payload.is_active,
        )

        if not payload.is_active:
            count = self.repo.count_shelf_copies(shelf.id)

            if count:
                raise ConflictError(
                    "Relocate existing copies before deactivating this shelf"
                )

        return self.save(
            actor,
            library,
            Shelf,
            ShelfResponse,
            "shelf.status",
            {"is_active": payload.is_active},
            resource=shelf,
        )

    # =====================================================
    # BOOK COPY MANAGEMENT
    # =====================================================

    def create_copy(self, actor, payload):
        self.require_write(actor)

        library = self.get_library(
            actor,
            payload.library_id,
            active_required=True,
        )

        book = self.get_resource(
            Book,
            payload.book_id,
            lock=True,
        )

        if book.university_id != library.university_id:
            raise ValidationError("Book and library belong to different universities")

        if not book.is_active or book.deleted_at:
            raise ValidationError("Book is unavailable")

        self.validate_shelf(
            payload.shelf_id,
            library.id,
        )

        values = payload.model_dump()

        values["barcode"] = values["barcode"] or values["accession_number"]

        values["status"] = "available"

        return self.save(
            actor,
            library,
            BookCopy,
            BookCopyResponse,
            "book_copy.create",
            values,
        )

    def get_copy(
        self,
        actor,
        copy_id,
    ):
        self.require_read(actor)

        copy = self.get_resource(
            BookCopy,
            copy_id,
        )

        self.get_library(
            actor,
            copy.library_id,
        )

        return BookCopyResponse.model_validate(copy)

    def lookup_copy(
        self,
        actor,
        field,
        value,
    ):
        self.require_read(actor)

        if field not in {
            "barcode",
            "accession_number",
        }:
            raise ValidationError("Invalid lookup field")

        copy = self.repo.get_by_field(
            BookCopy,
            field,
            value.strip().upper(),
        )

        if copy is None:
            raise ResourceNotFoundError("Book copy not found")

        self.get_library(
            actor,
            copy.library_id,
        )

        return BookCopyResponse.model_validate(copy)

    def list_copies(
        self,
        actor,
        page=1,
        page_size=20,
        library_id=None,
        book_id=None,
        shelf_id=None,
        status=None,
        search=None,
    ):
        self.require_read(actor)

        filters = self.tenant_filters(
            actor,
            BookCopy,
        )

        if library_id is not None:
            self.get_library(actor, library_id)

            filters.append(BookCopy.library_id == library_id)

        if book_id is not None:
            filters.append(BookCopy.book_id == book_id)

        if shelf_id is not None:
            filters.append(BookCopy.shelf_id == shelf_id)

        if status is not None:
            filters.append(BookCopy.status == status)

        if search:
            pattern = f"%{search}%"

            filters.append(
                or_(
                    BookCopy.barcode.ilike(pattern),
                    BookCopy.accession_number.ilike(pattern),
                )
            )

        return self.paginate(
            BookCopy,
            BookCopyResponse,
            filters,
            BookCopy.accession_number,
            page,
            page_size,
        )

    def writable_copy(self, actor, copy_id):
        self.require_write(actor)
        initial = self.get_resource(BookCopy, copy_id)
        self.get_library(actor, initial.library_id)
        self.get_resource(Book, initial.book_id, lock=True)

        copy = self.get_resource(
            BookCopy,
            copy_id,
            lock=True,
        )
        self.db.refresh(copy)

        library = self.get_library(
            actor,
            copy.library_id,
        )

        return copy, library

    def update_copy(
        self,
        actor,
        copy_id,
        payload,
    ):
        copy, library = self.writable_copy(
            actor,
            copy_id,
        )

        changes = payload.model_dump(exclude_unset=True)

        for field in [
            "currency",
            "condition",
            "acquisition_type",
        ]:
            if field in changes and changes[field] is None:
                raise ValidationError(f"{field} cannot be null")

        return self.save(
            actor,
            library,
            BookCopy,
            BookCopyResponse,
            "book_copy.update",
            changes,
            resource=copy,
        )

    def ensure_copy_unallocated(self, copy):
        if copy.status not in self.MANUAL_STATUSES:
            raise ConflictError(
                "Copy is controlled by a circulation or transfer workflow"
            )

        if self.repo.has_active_loan(copy.id):
            raise ConflictError("Copy has an active loan")

        if self.repo.has_active_reservation(copy.id):
            raise ConflictError("Copy has an active reservation")

        if self.repo.has_active_transfer(copy.id):
            raise ConflictError("Copy has an active transfer")

    def change_copy_status(
        self,
        actor,
        copy_id,
        payload,
    ):
        copy, library = self.writable_copy(
            actor,
            copy_id,
        )

        self.ensure_copy_unallocated(copy)

        if payload.status == "available":
            book = self.get_resource(
                Book,
                copy.book_id,
            )

            if not book.is_active or book.deleted_at:
                raise ConflictError("Inactive book cannot become available")

            if not library.is_active:
                raise ConflictError("Library is inactive")

            self.validate_shelf(
                copy.shelf_id,
                library.id,
            )

        return self.save(
            actor,
            library,
            BookCopy,
            BookCopyResponse,
            "book_copy.status",
            {
                "status": payload.status,
                "notes": (
                    f"{copy.notes or ''}\nStatus reason: {payload.reason}"
                ).strip(),
            },
            resource=copy,
        )

    def relocate_copy(
        self,
        actor,
        copy_id,
        payload,
    ):
        copy, library = self.writable_copy(
            actor,
            copy_id,
        )

        self.ensure_copy_unallocated(copy)

        self.validate_shelf(
            payload.shelf_id,
            library.id,
        )

        return self.save(
            actor,
            library,
            BookCopy,
            BookCopyResponse,
            "book_copy.relocate",
            {"shelf_id": payload.shelf_id},
            resource=copy,
        )

    def inspect_copy(
        self,
        actor,
        copy_id,
        payload,
    ):
        copy, library = self.writable_copy(
            actor,
            copy_id,
        )

        self.ensure_copy_unallocated(copy)

        values = payload.model_dump(exclude_unset=True)

        values["last_inventory_check"] = datetime.now(UTC)

        return self.save(
            actor,
            library,
            BookCopy,
            BookCopyResponse,
            "book_copy.inspect",
            values,
            resource=copy,
        )
