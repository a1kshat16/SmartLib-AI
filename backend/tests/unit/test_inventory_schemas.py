from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.schemas.inventory import (
    BookCopyCreate,
    BookCopyLocationUpdate,
    BookCopyStatusUpdate,
    BookCopyUpdate,
    InventoryInspection,
    ShelfCreate,
    ShelfStatusUpdate,
    ShelfUpdate,
)


def shelf_payload():
    return {
        "library_id": uuid4(),
        "code": "shelf-ai",
        "name": "Artificial Intelligence Shelf",
    }


def copy_payload():
    return {
        "book_id": uuid4(),
        "library_id": uuid4(),
        "accession_number": "acc-001",
    }


def test_valid_shelf():
    shelf = ShelfCreate(**shelf_payload())
    assert shelf.name == "Artificial Intelligence Shelf"


def test_shelf_code_normalization():
    assert ShelfCreate(**shelf_payload()).code == "SHELF-AI"


@pytest.mark.parametrize("code", ["", "A", "SHELF AI", "SHELF@AI"])
def test_invalid_shelf_code(code):
    payload = shelf_payload()
    payload["code"] = code

    with pytest.raises(ValidationError):
        ShelfCreate(**payload)


def test_shelf_requires_library():
    payload = shelf_payload()
    payload.pop("library_id")

    with pytest.raises(ValidationError):
        ShelfCreate(**payload)


def test_shelf_update():
    assert ShelfUpdate(name="New Shelf").name == "New Shelf"


def test_shelf_cannot_change_library():
    with pytest.raises(ValidationError):
        ShelfUpdate(library_id=uuid4())


def test_shelf_status():
    assert ShelfStatusUpdate(is_active=False).is_active is False


def test_valid_book_copy():
    assert BookCopyCreate(**copy_payload()).accession_number == "ACC-001"


def test_default_currency():
    assert BookCopyCreate(**copy_payload()).currency == "INR"


def test_default_acquisition_type():
    assert BookCopyCreate(**copy_payload()).acquisition_type == "purchase"


def test_barcode_normalization():
    payload = BookCopyCreate(
        **copy_payload(),
        barcode="barcode-001",
    )
    assert payload.barcode == "BARCODE-001"


def test_currency_normalization():
    payload = BookCopyCreate(
        **copy_payload(),
        currency="usd",
    )
    assert payload.currency == "USD"


@pytest.mark.parametrize(
    "price",
    ["-1", "12.345", "10000000000.00"],
)
def test_invalid_price(price):
    with pytest.raises(ValidationError):
        BookCopyCreate(**copy_payload(), purchase_price=price)


def test_valid_purchase_price():
    payload = BookCopyCreate(
        **copy_payload(),
        purchase_price="599.50",
    )
    assert payload.purchase_price == Decimal("599.50")


def test_future_acquisition_date():
    with pytest.raises(ValidationError):
        BookCopyCreate(
            **copy_payload(),
            acquisition_date=date.today() + timedelta(days=1),
        )


@pytest.mark.parametrize(
    "acquisition_type",
    ["purchase", "donation", "exchange", "other"],
)
def test_acquisition_types(acquisition_type):
    payload = BookCopyCreate(
        **copy_payload(),
        acquisition_type=acquisition_type,
    )
    assert payload.acquisition_type == acquisition_type


def test_invalid_acquisition_type():
    with pytest.raises(ValidationError):
        BookCopyCreate(
            **copy_payload(),
            acquisition_type="unknown",
        )


def test_copy_create_cannot_set_status():
    with pytest.raises(ValidationError):
        BookCopyCreate(**copy_payload(), status="issued")


@pytest.mark.parametrize(
    "field",
    [
        "book_id",
        "library_id",
        "shelf_id",
        "barcode",
        "accession_number",
        "status",
    ],
)
def test_immutable_copy_fields(field):
    with pytest.raises(ValidationError):
        BookCopyUpdate(**{field: "new-value"})


@pytest.mark.parametrize(
    "status",
    ["available", "damaged", "lost", "maintenance"],
)
def test_manual_statuses(status):
    payload = BookCopyStatusUpdate(
        status=status,
        reason="Inventory inspection",
    )
    assert payload.status == status


@pytest.mark.parametrize(
    "status",
    ["issued", "reserved", "in_transit"],
)
def test_protected_statuses(status):
    with pytest.raises(ValidationError):
        BookCopyStatusUpdate(
            status=status,
            reason="Invalid manual transition",
        )


def test_status_reason_required():
    with pytest.raises(ValidationError):
        BookCopyStatusUpdate(status="damaged")


def test_relocate_to_shelf():
    shelf_id = uuid4()
    assert BookCopyLocationUpdate(shelf_id=shelf_id).shelf_id == shelf_id


def test_remove_shelf_assignment():
    assert BookCopyLocationUpdate(shelf_id=None).shelf_id is None


def test_inspection():
    payload = InventoryInspection(
        condition="Good",
        notes="Physical verification completed",
    )
    assert payload.condition == "Good"


def test_invalid_inspection():
    with pytest.raises(ValidationError):
        InventoryInspection(condition="")
