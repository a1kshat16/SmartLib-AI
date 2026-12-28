from decimal import Decimal

from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

import backend.app.models  # noqa: F401
from backend.app.database.base import Base

TABLES = Base.metadata.tables

ACTIVE_LOAN_STATUSES = ("active", "overdue")


class CirculationRepository:
    def __init__(self, db: Session):
        self.db = db

    def table(self, name):
        return TABLES[name]

    def get_by_id(self, name, resource_id, lock=False):
        table = self.table(name)

        statement = select(table).where(table.c.id == resource_id)

        if lock:
            statement = statement.with_for_update(key_share=True)

        return self.db.execute(statement).mappings().one_or_none()

    def create(self, name, values):
        table = self.table(name)

        statement = insert(table).values(**values).returning(*table.columns)

        return self.db.execute(statement).mappings().one()

    def update(self, name, resource_id, values):
        table = self.table(name)

        statement = (
            update(table)
            .where(table.c.id == resource_id)
            .values(**values)
            .returning(*table.columns)
        )

        return self.db.execute(statement).mappings().one()

    def list_resources(
        self,
        name,
        filters,
        page=1,
        page_size=20,
        order_by=None,
    ):
        table = self.table(name)

        count_statement = select(func.count()).select_from(table).where(*filters)

        total = self.db.scalar(count_statement) or 0

        statement = select(table).where(*filters)

        if order_by is not None:
            statement = statement.order_by(order_by, table.c.id)
        else:
            statement = statement.order_by(table.c.id)

        statement = statement.offset((page - 1) * page_size).limit(page_size)

        items = self.db.execute(statement).mappings().all()

        return items, total

    def get_policy(self, university_id, role_id):
        policies = self.table("borrowing_policies")

        statement = select(policies).where(
            policies.c.university_id == university_id,
            policies.c.role_id == role_id,
        )

        return self.db.execute(statement).mappings().one_or_none()

    def get_user_policies(self, user_id, university_id):
        policies = self.table("borrowing_policies")
        assignments = self.table("user_roles")
        roles = self.table("roles")

        statement = (
            select(policies)
            .join(
                assignments,
                policies.c.role_id == assignments.c.role_id,
            )
            .join(
                roles,
                policies.c.role_id == roles.c.id,
            )
            .where(
                assignments.c.user_id == user_id,
                policies.c.university_id == university_id,
                policies.c.is_active.is_(True),
                roles.c.is_active.is_(True),
            )
            .order_by(
                policies.c.max_books.asc(),
                policies.c.loan_days.asc(),
                policies.c.id.asc(),
            )
        )

        return self.db.execute(statement).mappings().all()

    def count_active_loans(self, user_id):
        loans = self.table("loans")

        statement = select(func.count()).where(
            loans.c.user_id == user_id,
            loans.c.status.in_(ACTIVE_LOAN_STATUSES),
        )

        return self.db.scalar(statement) or 0

    def get_outstanding_fine(self, user_id):
        fines = self.table("fines")

        outstanding = fines.c.amount - fines.c.paid_amount - fines.c.waived_amount

        statement = select(func.coalesce(func.sum(outstanding), 0)).where(
            fines.c.user_id == user_id,
            fines.c.status.in_(("unpaid", "partially_paid")),
        )

        return Decimal(self.db.scalar(statement) or 0)

    def find_copy(
        self,
        copy_id=None,
        barcode=None,
        accession_number=None,
        lock=False,
    ):
        copies = self.table("book_copies")

        if copy_id is not None:
            condition = copies.c.id == copy_id
        elif barcode is not None:
            condition = copies.c.barcode == barcode.strip().upper()
        elif accession_number is not None:
            condition = copies.c.accession_number == accession_number.strip().upper()
        else:
            raise ValueError("Book copy identifier required")

        statement = select(copies).where(condition)

        if lock:
            statement = statement.with_for_update(key_share=True)

        return self.db.execute(statement).mappings().one_or_none()

    def get_active_copy_loan(self, copy_id):
        loans = self.table("loans")

        statement = select(loans).where(
            loans.c.book_copy_id == copy_id,
            loans.c.status.in_(ACTIVE_LOAN_STATUSES),
        )

        return self.db.execute(statement).mappings().one_or_none()

    def has_active_reservation(self, book_id):
        reservations = self.table("reservations")

        statement = select(func.count()).where(
            reservations.c.book_id == book_id,
            reservations.c.status.in_(("pending", "ready")),
        )

        return bool(self.db.scalar(statement))

    def has_active_transfer(self, copy_id):
        transfers = self.table("book_transfers")

        statement = select(func.count()).where(
            transfers.c.book_copy_id == copy_id,
            transfers.c.status.in_(("requested", "approved", "in_transit")),
        )

        return bool(self.db.scalar(statement))

    def get_renewal_history(self, loan_id):
        renewals = self.table("loan_renewals")

        statement = (
            select(renewals)
            .where(renewals.c.loan_id == loan_id)
            .order_by(
                renewals.c.created_at.asc(),
                renewals.c.id.asc(),
            )
        )

        return self.db.execute(statement).mappings().all()
