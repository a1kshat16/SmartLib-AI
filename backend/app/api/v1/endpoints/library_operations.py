from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import CurrentUser, DatabaseSession
from backend.app.core.exceptions import ValidationError
from backend.app.models.enums import FineStatus, ReservationStatus, TransferStatus
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.library_operations import (
    FinePaymentCreate,
    FinePaymentResponse,
    FinePaymentResult,
    FineResponse,
    FineWaiver,
    LossAssessment,
    LossResponse,
    ReservationCreate,
    ReservationRefreshResponse,
    ReservationResponse,
    SearchResult,
    TransferAction,
    TransferCreate,
    TransferReceive,
    TransferResponse,
)
from backend.app.services.circulation.fine_service import FineService
from backend.app.services.circulation.reservation_service import ReservationService
from backend.app.services.circulation.transfer_service import TransferService
from backend.app.services.library.search_service import SearchService

router = APIRouter()


@router.post(
    "/reservations",
    tags=["Reservations"],
    response_model=ReservationResponse,
    status_code=201,
)
def reserve(payload: ReservationCreate, actor: CurrentUser, db: DatabaseSession):
    return ReservationService(db).create(actor, payload)


@router.get(
    "/reservations",
    tags=["Reservations"],
    response_model=PaginatedResponse[ReservationResponse],
)
def list_reservations(
    actor: CurrentUser,
    db: DatabaseSession,
    status: ReservationStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return ReservationService(db).list(actor, False, page, page_size, status)


@router.get(
    "/reservations/my",
    tags=["Reservations"],
    response_model=PaginatedResponse[ReservationResponse],
)
def my_reservations(
    actor: CurrentUser,
    db: DatabaseSession,
    status: ReservationStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return ReservationService(db).list(actor, True, page, page_size, status)


@router.post(
    "/reservations/refresh",
    tags=["Reservations"],
    response_model=ReservationRefreshResponse,
)
def refresh_reservations(
    book_id: UUID, library_id: UUID, actor: CurrentUser, db: DatabaseSession
):
    return ReservationService(db).refresh(actor, book_id, library_id)


@router.get(
    "/reservations/{reservation_id}",
    tags=["Reservations"],
    response_model=ReservationResponse,
)
def get_reservation(reservation_id: UUID, actor: CurrentUser, db: DatabaseSession):
    return ReservationService(db).get(actor, reservation_id)


@router.post(
    "/reservations/{reservation_id}/cancel",
    tags=["Reservations"],
    response_model=ReservationResponse,
)
def cancel_reservation(reservation_id: UUID, actor: CurrentUser, db: DatabaseSession):
    return ReservationService(db).cancel(actor, reservation_id)


@router.get(
    "/fines",
    tags=["Fines and Payments"],
    response_model=PaginatedResponse[FineResponse],
)
def list_fines(
    actor: CurrentUser,
    db: DatabaseSession,
    status: FineStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return FineService(db).list(actor, False, page, page_size, status)


@router.get(
    "/fines/my",
    tags=["Fines and Payments"],
    response_model=PaginatedResponse[FineResponse],
)
def my_fines(
    actor: CurrentUser,
    db: DatabaseSession,
    status: FineStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return FineService(db).list(actor, True, page, page_size, status)


@router.get(
    "/fines/{fine_id}", tags=["Fines and Payments"], response_model=FineResponse
)
def get_fine(fine_id: UUID, actor: CurrentUser, db: DatabaseSession):
    return FineService(db).get(actor, fine_id)


@router.post(
    "/fines/{fine_id}/payments",
    tags=["Fines and Payments"],
    response_model=FinePaymentResult,
)
def record_payment(
    fine_id: UUID, payload: FinePaymentCreate, actor: CurrentUser, db: DatabaseSession
):
    return FineService(db).pay(actor, fine_id, payload)


@router.get(
    "/fines/{fine_id}/payments",
    tags=["Fines and Payments"],
    response_model=PaginatedResponse[FinePaymentResponse],
)
def payment_history(
    fine_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return FineService(db).payments(actor, fine_id, page, page_size)


@router.post(
    "/fines/{fine_id}/waive", tags=["Fines and Payments"], response_model=FineResponse
)
def waive_fine(
    fine_id: UUID, payload: FineWaiver, actor: CurrentUser, db: DatabaseSession
):
    return FineService(db).waive(actor, fine_id, payload)


@router.post(
    "/loans/{loan_id}/lost", tags=["Book Circulation"], response_model=LossResponse
)
def lost_book(
    loan_id: UUID, payload: LossAssessment, actor: CurrentUser, db: DatabaseSession
):
    return FineService(db).assessment(actor, loan_id, payload, lost=True)


@router.post(
    "/loans/{loan_id}/damage-fine",
    tags=["Book Circulation"],
    response_model=LossResponse,
)
def damage_fine(
    loan_id: UUID, payload: LossAssessment, actor: CurrentUser, db: DatabaseSession
):
    return FineService(db).assessment(actor, loan_id, payload, lost=False)


@router.post(
    "/book-transfers",
    tags=["Inter-library Transfers"],
    response_model=TransferResponse,
    status_code=201,
)
def request_transfer(payload: TransferCreate, actor: CurrentUser, db: DatabaseSession):
    return TransferService(db).create(actor, payload)


@router.get(
    "/book-transfers",
    tags=["Inter-library Transfers"],
    response_model=PaginatedResponse[TransferResponse],
)
def list_transfers(
    actor: CurrentUser,
    db: DatabaseSession,
    status: TransferStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return TransferService(db).list(actor, page, page_size, status)


@router.get(
    "/book-transfers/{transfer_id}",
    tags=["Inter-library Transfers"],
    response_model=TransferResponse,
)
def get_transfer(transfer_id: UUID, actor: CurrentUser, db: DatabaseSession):
    return TransferService(db).get(actor, transfer_id)


@router.post(
    "/book-transfers/{transfer_id}/approve",
    tags=["Inter-library Transfers"],
    response_model=TransferResponse,
)
def approve_transfer(
    transfer_id: UUID, payload: TransferAction, actor: CurrentUser, db: DatabaseSession
):
    return TransferService(db).transition(actor, transfer_id, "approve", payload)


@router.post(
    "/book-transfers/{transfer_id}/dispatch",
    tags=["Inter-library Transfers"],
    response_model=TransferResponse,
)
def dispatch_transfer(
    transfer_id: UUID, payload: TransferAction, actor: CurrentUser, db: DatabaseSession
):
    return TransferService(db).transition(actor, transfer_id, "dispatch", payload)


@router.post(
    "/book-transfers/{transfer_id}/receive",
    tags=["Inter-library Transfers"],
    response_model=TransferResponse,
)
def receive_transfer(
    transfer_id: UUID, payload: TransferReceive, actor: CurrentUser, db: DatabaseSession
):
    return TransferService(db).transition(actor, transfer_id, "receive", payload)


@router.post(
    "/book-transfers/{transfer_id}/cancel",
    tags=["Inter-library Transfers"],
    response_model=TransferResponse,
)
def cancel_transfer(
    transfer_id: UUID, payload: TransferAction, actor: CurrentUser, db: DatabaseSession
):
    return TransferService(db).transition(actor, transfer_id, "cancel", payload)


@router.post(
    "/book-transfers/{transfer_id}/reject",
    tags=["Inter-library Transfers"],
    response_model=TransferResponse,
)
def reject_transfer(
    transfer_id: UUID, payload: TransferAction, actor: CurrentUser, db: DatabaseSession
):
    return TransferService(db).transition(actor, transfer_id, "reject", payload)


@router.get(
    "/search/books",
    tags=["Advanced Library Search"],
    response_model=PaginatedResponse[SearchResult],
)
def search_books(
    actor: CurrentUser,
    db: DatabaseSession,
    q: str | None = Query(None, max_length=300),
    library_id: UUID | None = None,
    category_id: UUID | None = None,
    language: str | None = Query(None, max_length=30),
    year_from: int | None = Query(None, ge=1, le=9999),
    year_to: int | None = Query(None, ge=1, le=9999),
    available_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    if year_from is not None and year_to is not None and year_from > year_to:
        raise ValidationError("Invalid publication year range")
    return SearchService(db).search(
        actor,
        q,
        library_id,
        category_id,
        language,
        year_from,
        year_to,
        available_only,
        page,
        page_size,
    )
