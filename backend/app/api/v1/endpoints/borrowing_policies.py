from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.schemas.circulation import (
    BorrowingPolicyCreate,
    BorrowingPolicyResponse,
    BorrowingPolicyUpdate,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.circulation.policy_service import (
    BorrowingPolicyService,
)

router = APIRouter(
    prefix="/borrowing-policies",
    tags=["Borrowing Policies"],
)


@router.post(
    "",
    response_model=BorrowingPolicyResponse,
    status_code=201,
)
def create_policy(
    payload: BorrowingPolicyCreate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BorrowingPolicyService(db).create(actor, payload)


@router.get(
    "",
    response_model=PaginatedResponse[BorrowingPolicyResponse],
)
def list_policies(
    actor: CurrentUser,
    db: DatabaseSession,
    university_id: UUID | None = None,
    is_active: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return BorrowingPolicyService(db).list(
        actor,
        university_id=university_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{policy_id}",
    response_model=BorrowingPolicyResponse,
)
def get_policy(
    policy_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BorrowingPolicyService(db).get(actor, policy_id)


@router.patch(
    "/{policy_id}",
    response_model=BorrowingPolicyResponse,
)
def update_policy(
    policy_id: UUID,
    payload: BorrowingPolicyUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BorrowingPolicyService(db).update(actor, policy_id, payload)
