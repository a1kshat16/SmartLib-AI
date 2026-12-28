from uuid import UUID

from fastapi import APIRouter

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.schemas.circulation import (
    BorrowingEligibilityResponse,
)
from backend.app.services.circulation.eligibility_service import (
    BorrowingEligibilityService,
)

router = APIRouter(
    prefix="/circulation",
    tags=["Borrowing Eligibility"],
)


@router.get(
    "/eligibility/{user_id}",
    response_model=BorrowingEligibilityResponse,
)
def check_eligibility(
    user_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BorrowingEligibilityService(db).check(actor, user_id)
