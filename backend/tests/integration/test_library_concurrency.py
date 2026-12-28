"""Separate committed fixture: real independent DB sessions race, then remove only test-owned rows."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from backend.app.core.exceptions import ConflictError
from backend.app.database.base import Base
from backend.app.database.session import SessionLocal, engine
from backend.app.models.user import User
from backend.app.schemas.library_operations import (
    FinePaymentCreate,
    ReservationCreate,
    TransferCreate,
)
from backend.app.services.circulation.fine_service import FineService
from backend.app.services.circulation.reservation_service import ReservationService
from backend.app.services.circulation.transfer_service import TransferService

TABLES = Base.metadata.tables


@pytest.fixture
def race_data():
    suffix = uuid4().hex[:12]

    def add(connection, table_name, **values):
        table = TABLES[table_name]
        return connection.scalar(table.insert().values(**values).returning(table.c.id))

    with engine.begin() as c:
        university = add(
            c, "universities", name="Concurrency Test", code=f"IT-RACE-{suffix}"
        )
        libraries = [
            add(
                c,
                "libraries",
                university_id=university,
                name=f"Race Library {i}",
                code=f"RACE-{i}-{suffix}",
                is_active=True,
                is_central=False,
            )
            for i in range(2)
        ]
        roles = TABLES["roles"]
        student_role = c.scalar(select(roles.c.id).where(roles.c.code == "student"))
        librarian_role = c.scalar(select(roles.c.id).where(roles.c.code == "librarian"))
        assert student_role and librarian_role
        users = []
        for i, role_id in enumerate((student_role, student_role, librarian_role)):
            username = f"it_race_{i}_{suffix}"
            user = add(
                c,
                "users",
                university_id=university,
                username=username,
                email=f"{username}@example.com",
                full_name="Test User",
                password_hash="test-only",
                status="active",
                is_verified=True,
            )
            users.append(user)
            c.execute(
                TABLES["user_roles"].insert().values(user_id=user, role_id=role_id)
            )
        add(c, "borrowing_policies", university_id=university, role_id=student_role)
        book = add(
            c,
            "books",
            university_id=university,
            title="Concurrency Test Book",
            is_active=True,
            is_reference_only=False,
        )
        copy = add(
            c,
            "book_copies",
            book_id=book,
            library_id=libraries[0],
            accession_number=f"RACE-{suffix}",
            barcode=f"RACE-{suffix}",
            status="available",
        )
        fine = add(
            c,
            "fines",
            user_id=users[0],
            amount=Decimal("10.00"),
            fine_type="other",
            status="unpaid",
        )
    try:
        yield {
            "university": university,
            "libraries": libraries,
            "users": users,
            "book": book,
            "copy": copy,
            "fine": fine,
        }
    finally:
        with engine.begin() as c:
            # Delete only records matching this fixture's generated identifiers.
            for name, column, values in [
                ("notifications", "user_id", users),
                ("audit_logs", "university_id", [university]),
                ("fine_payments", "fine_id", [fine]),
                ("fines", "id", [fine]),
                ("reservations", "book_id", [book]),
                ("book_transfers", "book_copy_id", [copy]),
                ("book_copies", "id", [copy]),
                ("books", "id", [book]),
                ("borrowing_policies", "university_id", [university]),
                ("user_roles", "user_id", users),
                ("users", "id", users),
                ("libraries", "id", libraries),
                ("universities", "id", [university]),
            ]:
                table = TABLES[name]
                c.execute(table.delete().where(table.c[column].in_(values)))


def race(user_ids, callback):
    barrier = Barrier(len(user_ids))

    def run(user_id):
        with SessionLocal() as db:
            db.execute(text("SET LOCAL lock_timeout = '10s'"))
            actor = db.get(User, user_id)
            barrier.wait(timeout=10)
            try:
                return callback(db, actor)
            except ConflictError:
                return "conflict"

    with ThreadPoolExecutor(max_workers=len(user_ids)) as pool:
        return list(pool.map(run, user_ids))


def test_two_reservations_compete_for_one_copy(race_data):
    data = race_data

    def operation(db, actor):
        return (
            ReservationService(db)
            .create(
                actor,
                ReservationCreate(
                    book_id=data["book"], library_id=data["libraries"][0]
                ),
            )
            .status
        )

    outcomes = race(data["users"][:2], operation)
    assert sorted(outcomes) == ["pending", "ready"]
    with SessionLocal() as db:
        res = TABLES["reservations"]
        rows = (
            db.execute(select(res).where(res.c.book_id == data["book"]))
            .mappings()
            .all()
        )
        assert sum(r["allocated_copy_id"] == data["copy"] for r in rows) == 1


def test_two_transfers_compete_for_one_copy(race_data):
    data = race_data

    def operation(db, actor):
        return (
            TransferService(db)
            .create(
                actor,
                TransferCreate(
                    book_copy_id=data["copy"],
                    destination_library_id=data["libraries"][1],
                    reason="Test transfer",
                ),
            )
            .status
        )

    assert sorted(race([data["users"][2]] * 2, operation)) == ["conflict", "requested"]


def test_two_payments_cannot_overpay_fine(race_data):
    data = race_data

    def operation(db, actor):
        FineService(db).pay(
            actor,
            data["fine"],
            FinePaymentCreate(
                request_id=uuid4(), amount=Decimal("7.00"), payment_method="cash"
            ),
        )
        return "paid"

    assert sorted(race([data["users"][2]] * 2, operation)) == ["conflict", "paid"]
    with SessionLocal() as db:
        fine = TABLES["fines"]
        assert db.scalar(
            select(fine.c.paid_amount).where(fine.c.id == data["fine"])
        ) == Decimal("7.00")
