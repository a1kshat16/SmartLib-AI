from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from backend.app.models.enums import LoanStatus


class CirculationSchema(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class BorrowingPolicyCreate(CirculationSchema):
    university_id: UUID
    role_id: UUID

    max_books: int = Field(default=5, ge=1, le=100)
    loan_days: int = Field(default=14, ge=1, le=365)
    max_renewals: int = Field(default=2, ge=0, le=20)
    renewal_days: int = Field(default=7, ge=1, le=365)

    fine_per_day: Decimal = Field(
        default=Decimal("2.00"),
        ge=0,
        max_digits=10,
        decimal_places=2,
    )

    max_fine: Decimal = Field(
        default=Decimal("500.00"),
        ge=0,
        max_digits=10,
        decimal_places=2,
    )

    reservation_hold_hours: int = Field(
        default=48,
        ge=1,
        le=720,
    )

    block_on_unpaid_fine: bool = True
    is_active: bool = True


class BorrowingPolicyUpdate(CirculationSchema):
    max_books: int | None = Field(default=None, ge=1, le=100)
    loan_days: int | None = Field(default=None, ge=1, le=365)
    max_renewals: int | None = Field(default=None, ge=0, le=20)
    renewal_days: int | None = Field(default=None, ge=1, le=365)

    fine_per_day: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )

    max_fine: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )

    reservation_hold_hours: int | None = Field(
        default=None,
        ge=1,
        le=720,
    )

    block_on_unpaid_fine: bool | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def reject_null_updates(self):
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")

        return self


class BorrowingPolicyResponse(BorrowingPolicyCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class LoanIssueRequest(CirculationSchema):
    user_id: UUID

    book_copy_id: UUID | None = None

    barcode: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    accession_number: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    notes: str | None = Field(
        default=None,
        max_length=5000,
    )

    @model_validator(mode="after")
    def validate_copy_identifier(self):
        identifiers = [
            self.book_copy_id,
            self.barcode,
            self.accession_number,
        ]

        if sum(value is not None for value in identifiers) != 1:
            raise ValueError("Provide exactly one book copy identifier")

        return self


class LoanReturnRequest(CirculationSchema):
    return_condition: str = Field(
        default="good",
        min_length=1,
        max_length=50,
    )

    notes: str | None = Field(
        default=None,
        max_length=5000,
    )


class LoanRenewRequest(CirculationSchema):
    reason: str | None = Field(
        default=None,
        max_length=1000,
    )


class LoanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    book_copy_id: UUID
    library_id: UUID

    issued_by: UUID
    returned_by: UUID | None

    issued_at: datetime
    due_at: datetime
    returned_at: datetime | None

    status: LoanStatus
    renewal_count: int

    fine_per_day: Decimal
    max_fine: Decimal

    issue_condition: str | None
    return_condition: str | None
    notes: str | None


class LoanReturnResponse(BaseModel):
    loan: LoanResponse
    overdue_days: int
    fine_amount: Decimal
    fine_id: UUID | None = None


class BorrowingEligibilityResponse(BaseModel):
    user_id: UUID
    eligible: bool
    active_loans: int
    max_books: int
    remaining_capacity: int
    outstanding_fine: Decimal
    policy_id: UUID | None = None
    reasons: list[str] = Field(default_factory=list)
