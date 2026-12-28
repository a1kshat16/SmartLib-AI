from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.models.enums import (
    FineStatus,
    FineType,
    PaymentMethod,
    ReservationStatus,
    TransferStatus,
)
from backend.app.schemas.circulation import LoanResponse

Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Notes = Annotated[str, Field(max_length=5000)]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ReservationCreate(RequestModel):
    book_id: UUID
    library_id: UUID
    user_id: UUID | None = None
    notes: Notes | None = None


class ReservationResponse(BaseModel):
    id: UUID
    user_id: UUID
    book_id: UUID
    library_id: UUID
    allocated_copy_id: UUID | None
    status: ReservationStatus
    ready_at: datetime | None
    expires_at: datetime | None
    fulfilled_at: datetime | None
    cancelled_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class ReservationRefreshResponse(BaseModel):
    expired: int
    allocated: int
    cancelled: int


class FineResponse(BaseModel):
    id: UUID
    user_id: UUID
    loan_id: UUID | None
    fine_type: FineType
    amount: Decimal
    paid_amount: Decimal
    waived_amount: Decimal
    outstanding_amount: Decimal
    currency: str
    status: FineStatus
    waived_by: UUID | None
    waiver_reason: str | None
    description: str | None
    created_at: datetime
    updated_at: datetime


class FinePaymentCreate(RequestModel):
    request_id: UUID
    amount: Money
    payment_method: PaymentMethod
    transaction_reference: str | None = Field(
        default=None, min_length=1, max_length=200
    )
    notes: Notes | None = None


class FinePaymentResponse(BaseModel):
    id: UUID
    fine_id: UUID
    received_by: UUID
    amount: Decimal
    payment_method: PaymentMethod
    receipt_number: str
    transaction_reference: str | None
    paid_at: datetime
    notes: str | None


class FinePaymentResult(BaseModel):
    fine: FineResponse
    payment: FinePaymentResponse


class FineWaiver(RequestModel):
    amount: Money
    reason: str = Field(min_length=1, max_length=5000)


class LossAssessment(RequestModel):
    amount: Money
    reason: str = Field(min_length=1, max_length=5000)


class LossResponse(BaseModel):
    loan: LoanResponse
    fine: FineResponse


class TransferCreate(RequestModel):
    book_copy_id: UUID
    destination_library_id: UUID
    reason: str = Field(min_length=1, max_length=5000)


class TransferAction(RequestModel):
    notes: Notes | None = None


class TransferReceive(TransferAction):
    shelf_id: UUID | None = None


class TransferResponse(BaseModel):
    id: UUID
    book_copy_id: UUID
    source_library_id: UUID
    destination_library_id: UUID
    requested_by: UUID
    approved_by: UUID | None
    received_by: UUID | None
    status: TransferStatus
    approved_at: datetime | None
    dispatched_at: datetime | None
    received_at: datetime | None
    reason: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class SearchResult(BaseModel):
    id: UUID
    university_id: UUID
    title: str
    subtitle: str | None
    isbn10: str | None
    isbn13: str | None
    language: str
    publication_year: int | None
    category_id: UUID | None
    publisher_id: UUID | None
    is_reference_only: bool
    authors: list[str]
    available_copies: int
    total_copies: int
    relevance: float
