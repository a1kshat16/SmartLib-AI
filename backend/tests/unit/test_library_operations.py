from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.schemas.circulation import BorrowingPolicyUpdate
from backend.app.schemas.library_operations import (
    FinePaymentCreate,
    FineWaiver,
    ReservationCreate,
)
from backend.app.services.circulation.fine_service import settlement_status


@pytest.mark.parametrize(
    ("paid", "waived", "expected"),
    [
        ("0", "0", "unpaid"),
        ("2", "0", "partially_paid"),
        ("0", "2", "partially_paid"),
        ("4", "6", "paid"),
        ("10", "0", "paid"),
        ("0", "10", "waived"),
    ],
)
def test_settlement_state(paid, waived, expected):
    assert settlement_status(Decimal("10"), Decimal(paid), Decimal(waived)) == expected


@pytest.mark.parametrize(
    "amount", ["0", "-1", "NaN", "Infinity", "1.001", "99999999999.00"]
)
def test_invalid_payment(amount):
    with pytest.raises(ValidationError):
        FinePaymentCreate(request_id=uuid4(), amount=amount, payment_method="cash")


def test_valid_exact_decimal():
    payment = FinePaymentCreate(request_id=uuid4(), amount="1.05", payment_method="upi")
    assert payment.amount == Decimal("1.05")


def test_required_request_id():
    with pytest.raises(ValidationError):
        FinePaymentCreate.model_validate({"amount": "1", "payment_method": "cash"})


def test_waiver_reason_required():
    with pytest.raises(ValidationError):
        FineWaiver(amount="1", reason="   ")


def test_forbid_client_reservation_status():
    with pytest.raises(ValidationError):
        ReservationCreate.model_validate(
            {"book_id": uuid4(), "library_id": uuid4(), "status": "fulfilled"}
        )


def test_policy_cannot_have_zero_books():
    with pytest.raises(ValidationError):
        BorrowingPolicyUpdate(max_books=0)
