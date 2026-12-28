from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.models.enums import LoanStatus
from backend.app.schemas.circulation import (
    LoanIssueRequest,
    LoanRenewRequest,
    LoanResponse,
    LoanReturnRequest,
    LoanReturnResponse,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.circulation.loan_service import (
    LoanService,
)

router = APIRouter(
    prefix="/loans",
    tags=["Book Circulation"],
)


@router.post(
    "/issue",
    response_model=LoanResponse,
    status_code=201,
)
def issue_book(
    payload: LoanIssueRequest,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return LoanService(db).issue(actor, payload)


@router.get(
    "",
    response_model=PaginatedResponse[LoanResponse],
)
def list_loans(
    actor: CurrentUser,
    db: DatabaseSession,
    user_id: UUID | None = None,
    library_id: UUID | None = None,
    status: LoanStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return LoanService(db).list(
        actor,
        page=page,
        page_size=page_size,
        user_id=user_id,
        library_id=library_id,
        status=status,
    )


@router.get(
    "/my",
    response_model=PaginatedResponse[LoanResponse],
)
def my_loans(
    actor: CurrentUser,
    db: DatabaseSession,
    status: LoanStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return LoanService(db).list(
        actor,
        page=page,
        page_size=page_size,
        status=status,
        own_only=True,
    )


@router.get(
    "/overdue",
    response_model=PaginatedResponse[LoanResponse],
)
def overdue_loans(
    actor: CurrentUser,
    db: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return LoanService(db).list(
        actor,
        page=page,
        page_size=page_size,
        overdue_only=True,
    )


@router.get(
    "/{loan_id}",
    response_model=LoanResponse,
)
def get_loan(
    loan_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return LoanService(db).get(actor, loan_id)


@router.post(
    "/{loan_id}/return",
    response_model=LoanReturnResponse,
)
def return_book(
    loan_id: UUID,
    payload: LoanReturnRequest,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return LoanService(db).return_book(actor, loan_id, payload)


@router.post(
    "/{loan_id}/renew",
    response_model=LoanResponse,
)
def renew_book(
    loan_id: UUID,
    payload: LoanRenewRequest,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return LoanService(db).renew(actor, loan_id, payload)


@router.get("/{loan_id}/renewals")
def renewal_history(
    loan_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return LoanService(db).renewal_history(actor, loan_id)
