from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from backend.app.models.enums import (
    AcquisitionType,
    BookCopyStatus,
)


class InventorySchema(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


# =========================================================
# SHELF SCHEMAS
# =========================================================


class ShelfCreate(InventorySchema):
    library_id: UUID

    code: str = Field(
        min_length=2,
        max_length=50,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    name: str = Field(
        min_length=2,
        max_length=150,
    )

    floor: str | None = Field(
        default=None,
        max_length=30,
    )

    section: str | None = Field(
        default=None,
        max_length=100,
    )

    rack: str | None = Field(
        default=None,
        max_length=50,
    )

    description: str | None = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.upper()


class ShelfUpdate(InventorySchema):
    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
    )

    floor: str | None = Field(
        default=None,
        max_length=30,
    )

    section: str | None = Field(
        default=None,
        max_length=100,
    )

    rack: str | None = Field(
        default=None,
        max_length=50,
    )

    description: str | None = None


class ShelfStatusUpdate(InventorySchema):
    is_active: bool


class ShelfResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    library_id: UUID
    code: str
    name: str
    floor: str | None
    section: str | None
    rack: str | None
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# =========================================================
# BOOK COPY SCHEMAS
# =========================================================


class BookCopyCreate(InventorySchema):
    book_id: UUID
    library_id: UUID
    shelf_id: UUID | None = None

    accession_number: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Za-z0-9_.-]+$",
    )

    barcode: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
        pattern=r"^[A-Za-z0-9_.-]+$",
    )

    acquisition_type: AcquisitionType = AcquisitionType.PURCHASE

    acquisition_date: date | None = None

    purchase_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
    )

    currency: str = Field(
        default="INR",
        min_length=3,
        max_length=3,
        pattern=r"^[A-Za-z]{3}$",
    )

    supplier: str | None = Field(
        default=None,
        max_length=250,
    )

    invoice_number: str | None = Field(
        default=None,
        max_length=100,
    )

    condition: str = Field(
        default="good",
        min_length=1,
        max_length=50,
    )

    notes: str | None = None

    @field_validator(
        "accession_number",
        "barcode",
        "currency",
    )
    @classmethod
    def normalize_identifier(
        cls,
        value: str | None,
    ) -> str | None:
        return value.upper() if value else value

    @field_validator("acquisition_date")
    @classmethod
    def validate_acquisition_date(
        cls,
        value: date | None,
    ) -> date | None:
        if value and value > date.today():
            raise ValueError("Acquisition date cannot be in the future")

        return value


class BookCopyUpdate(InventorySchema):
    acquisition_type: AcquisitionType | None = None

    acquisition_date: date | None = None

    purchase_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
    )

    currency: str | None = Field(
        default=None,
        min_length=3,
        max_length=3,
        pattern=r"^[A-Za-z]{3}$",
    )

    supplier: str | None = Field(
        default=None,
        max_length=250,
    )

    invoice_number: str | None = Field(
        default=None,
        max_length=100,
    )

    condition: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )

    notes: str | None = None

    @field_validator("currency")
    @classmethod
    def normalize_currency(
        cls,
        value: str | None,
    ) -> str | None:
        return value.upper() if value else value

    @field_validator("acquisition_date")
    @classmethod
    def validate_acquisition_date(
        cls,
        value: date | None,
    ) -> date | None:
        if value and value > date.today():
            raise ValueError("Acquisition date cannot be in the future")

        return value


class BookCopyStatusUpdate(InventorySchema):
    status: Literal[
        "available",
        "damaged",
        "lost",
        "maintenance",
    ]

    reason: str = Field(
        min_length=3,
        max_length=1000,
    )


class BookCopyLocationUpdate(InventorySchema):
    shelf_id: UUID | None


class InventoryInspection(InventorySchema):
    condition: str = Field(
        min_length=1,
        max_length=50,
    )

    notes: str | None = None


class BookCopyResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    book_id: UUID
    library_id: UUID
    shelf_id: UUID | None

    accession_number: str
    barcode: str
    qr_code: str | None

    status: BookCopyStatus
    acquisition_type: AcquisitionType
    acquisition_date: date | None

    purchase_price: Decimal | None
    currency: str

    supplier: str | None
    invoice_number: str | None
    condition: str
    notes: str | None

    last_inventory_check: datetime | None
    created_at: datetime
    updated_at: datetime
