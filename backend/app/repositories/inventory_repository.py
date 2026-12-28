from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import backend.app.models  # noqa: F401
from backend.app.database.base import Base

TABLES = Base.metadata.tables


class InventoryRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(
        self,
        model,
        resource_id: UUID,
        lock: bool = False,
    ):
        statement = select(model).where(model.id == resource_id)

        if lock:
            statement = statement.with_for_update()

        return self.db.scalar(statement)

    def get_by_field(
        self,
        model,
        field: str,
        value,
    ):
        statement = select(model).where(getattr(model, field) == value)

        return self.db.scalar(statement)

    def create(
        self,
        model,
        values: dict,
    ):
        resource = model(**values)

        self.db.add(resource)
        self.db.flush()
        self.db.refresh(resource)

        return resource

    def update(
        self,
        resource,
        changes: dict,
    ):
        for field, value in changes.items():
            setattr(resource, field, value)

        self.db.flush()
        self.db.refresh(resource)

        return resource

    def list_resources(
        self,
        model,
        filters: list,
        order_by,
        page: int = 1,
        page_size: int = 20,
    ):
        count_statement = select(func.count()).select_from(model).where(*filters)

        total = self.db.scalar(count_statement) or 0

        statement = (
            select(model)
            .where(*filters)
            .order_by(order_by, model.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        items = self.db.scalars(statement).all()

        return items, total

    def count_shelf_copies(
        self,
        shelf_id: UUID,
    ) -> int:
        copies = TABLES["book_copies"]

        statement = (
            select(func.count())
            .select_from(copies)
            .where(copies.c.shelf_id == shelf_id)
        )

        return self.db.scalar(statement) or 0

    def university_library_ids(
        self,
        university_id: UUID,
    ):
        libraries = TABLES["libraries"]

        return select(libraries.c.id).where(libraries.c.university_id == university_id)

    def has_active_loan(
        self,
        copy_id: UUID,
    ) -> bool:
        loans = TABLES["loans"]

        statement = (
            select(loans.c.id)
            .where(
                loans.c.book_copy_id == copy_id,
                loans.c.status.in_(["active", "overdue"]),
            )
            .limit(1)
        )

        return self.db.scalar(statement) is not None

    def has_active_reservation(
        self,
        copy_id: UUID,
    ) -> bool:
        reservations = TABLES["reservations"]

        statement = (
            select(reservations.c.id)
            .where(
                reservations.c.allocated_copy_id == copy_id,
                reservations.c.status == "ready",
            )
            .limit(1)
        )

        return self.db.scalar(statement) is not None

    def has_active_transfer(
        self,
        copy_id: UUID,
    ) -> bool:
        transfers = TABLES["book_transfers"]

        statement = (
            select(transfers.c.id)
            .where(
                transfers.c.book_copy_id == copy_id,
                transfers.c.status.in_(
                    [
                        "requested",
                        "approved",
                        "in_transit",
                    ]
                ),
            )
            .limit(1)
        )

        return self.db.scalar(statement) is not None
