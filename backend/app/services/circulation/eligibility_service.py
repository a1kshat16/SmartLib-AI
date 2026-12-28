from sqlalchemy.orm import Session

from backend.app.core.authorization import AuthorizationService
from backend.app.core.exceptions import ResourceNotFoundError
from backend.app.repositories.circulation_repository import (
    CirculationRepository,
)
from backend.app.schemas.circulation import (
    BorrowingEligibilityResponse,
)
from backend.app.utils.circulation import (
    remaining_borrowing_capacity,
)


class BorrowingEligibilityService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = CirculationRepository(db)
        self.authorization = AuthorizationService(db)

    def get_borrower(self, user_id, lock=False):
        user = self.repository.get_by_id(
            "users",
            user_id,
            lock=lock,
        )

        if user is None or user["deleted_at"] is not None:
            raise ResourceNotFoundError("Borrower not found")

        return user

    def evaluate(self, user):
        reasons = []

        if user["status"] != "active":
            reasons.append("Borrower account is not active")

        if user["university_id"] is None:
            reasons.append("University affiliation required")

        policies = self.repository.get_user_policies(
            user["id"],
            user["university_id"],
        )

        policy = policies[0] if policies else None

        active_loans = self.repository.count_active_loans(user["id"])

        outstanding = self.repository.get_outstanding_fine(user["id"])

        max_books = 0

        if policy is None:
            reasons.append("No active borrowing policy assigned")
        else:
            max_books = policy["max_books"]

            if active_loans >= max_books:
                reasons.append("Borrowing limit reached")

            if policy["block_on_unpaid_fine"] and outstanding > 0:
                reasons.append("Outstanding library fines must be cleared")

        result = BorrowingEligibilityResponse(
            user_id=user["id"],
            eligible=not reasons,
            active_loans=active_loans,
            max_books=max_books,
            remaining_capacity=remaining_borrowing_capacity(
                active_loans,
                max_books,
            ),
            outstanding_fine=outstanding,
            policy_id=policy["id"] if policy else None,
            reasons=reasons,
        )

        return result, policy

    def check(self, actor, user_id):
        if actor.id == user_id:
            self.authorization.require_permission(actor, "loan.read")
        else:
            self.authorization.require_permission(actor, "loan.manage")

        user = self.get_borrower(user_id)

        self.authorization.require_university(actor, user["university_id"])

        result, _ = self.evaluate(user)

        return result
