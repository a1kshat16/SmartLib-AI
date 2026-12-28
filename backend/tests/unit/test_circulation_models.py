from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex

from backend.app.database.base import Base
from backend.app.models.circulation import (
    Fine,
    FinePayment,
    Loan,
    Reservation,
)
from backend.app.models.enums import (
    FineType,
    LoanStatus,
    PaymentMethod,
)


def test_circulation_tables():
    expected = {
        "loans",
        "loan_renewals",
        "reservations",
        "fines",
        "fine_payments",
        "borrowing_policies",
    }

    assert expected <= set(Base.metadata.tables)


def test_overdue_loan():
    loan = Loan(
        status=LoanStatus.ACTIVE,
        due_at=datetime.now(UTC) - timedelta(days=3),
    )

    assert loan.is_overdue


def test_non_overdue_loan():
    loan = Loan(
        status=LoanStatus.ACTIVE,
        due_at=datetime.now(UTC) + timedelta(days=3),
    )

    assert not loan.is_overdue


def test_returned_loan_not_overdue():
    loan = Loan(
        status=LoanStatus.RETURNED,
        due_at=datetime.now(UTC) - timedelta(days=5),
    )

    assert not loan.is_overdue


@pytest.mark.parametrize(
    "amount,paid,waived,expected",
    [
        ("100", "0", "0", "100"),
        ("100", "40", "0", "60"),
        ("100", "100", "0", "0"),
        ("100", "20", "30", "50"),
        ("100", "0", "100", "0"),
    ],
)
def test_fine_balance(amount, paid, waived, expected):
    fine = Fine(
        amount=Decimal(amount),
        paid_amount=Decimal(paid),
        waived_amount=Decimal(waived),
    )

    assert fine.outstanding_amount == Decimal(expected)


def test_active_loan_unique_index():
    index = next(
        item
        for item in Loan.__table__.indexes
        if item.name == "uq_loans_active_book_copy"
    )

    assert index.unique

    ddl = str(CreateIndex(index).compile(dialect=postgresql.dialect()))

    assert "WHERE" in ddl
    assert "active" in ddl
    assert "overdue" in ddl


def test_reservation_queue_index():
    names = {item.name for item in Reservation.__table__.indexes}

    assert "ix_reservations_waiting_queue" in names
    assert "uq_reservations_active_user_book" in names
    assert "uq_reservations_ready_copy" in names


def test_fine_types():
    assert FineType.OVERDUE.value == "overdue"
    assert FineType.LOST_BOOK.value == "lost_book"
    assert FineType.DAMAGED_BOOK.value == "damaged_book"


def test_payment_methods():
    assert PaymentMethod.CASH.value == "cash"
    assert PaymentMethod.UPI.value == "upi"
    assert PaymentMethod.CARD.value == "card"


def test_receipt_number_unique():
    assert FinePayment.__table__.c.receipt_number.unique


def test_transaction_reference_unique():
    assert FinePayment.__table__.c.transaction_reference.unique
