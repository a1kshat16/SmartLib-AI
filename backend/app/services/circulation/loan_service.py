from datetime import UTC, datetime
from math import ceil

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.authorization import AuthorizationService
from backend.app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.app.repositories.circulation_repository import (
    ACTIVE_LOAN_STATUSES,
    CirculationRepository,
)
from backend.app.schemas.circulation import (
    LoanResponse,
    LoanReturnResponse,
)
from backend.app.services.audit_service import AuditService
from backend.app.services.circulation.eligibility_service import (
    BorrowingEligibilityService,
)
from backend.app.services.circulation.reservation_service import ReservationService
from backend.app.utils.circulation import (
    calculate_due_date,
    calculate_overdue_days,
    calculate_overdue_fine,
    calculate_renewal_date,
)


class LoanService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = CirculationRepository(db)
        self.authorization = AuthorizationService(db)
        self.eligibility = BorrowingEligibilityService(db)
        self.audit = AuditService(db)
        self.reservations = ReservationService(db)

    def require_manage(self, actor):
        self.authorization.require_permission(actor, "loan.manage")

    def get_library(self, actor, library_id):
        library = self.repository.get_by_id("libraries", library_id)

        if library is None:
            raise ResourceNotFoundError("Library not found")

        self.authorization.require_university(actor, library["university_id"])

        return library

    def get_target(self, actor, loan_id, lock=False):
        loan = self.repository.get_by_id(
            "loans",
            loan_id,
            lock=lock,
        )

        if loan is None:
            raise ResourceNotFoundError("Loan not found")

        library = self.get_library(actor, loan["library_id"])

        return loan, library

    def record_audit(
        self,
        actor,
        action,
        loan,
        university_id,
        previous=None,
    ):
        self.audit.record(
            action=action,
            entity_type="loans",
            entity_id=loan["id"],
            actor_id=actor.id,
            university_id=university_id,
            previous_values=(
                jsonable_encoder(dict(previous)) if previous is not None else None
            ),
            new_values=jsonable_encoder(dict(loan)),
        )

    def issue(self, actor, payload):
        self.require_manage(actor)

        try:
            user = self.eligibility.get_borrower(
                payload.user_id,
                lock=True,
            )

            self.authorization.require_university(actor, user["university_id"])

            result, policy = self.eligibility.evaluate(user)

            if not result.eligible:
                raise ConflictError("; ".join(result.reasons))

            copy = self.repository.find_copy(
                copy_id=payload.book_copy_id,
                barcode=payload.barcode,
                accession_number=payload.accession_number,
                lock=False,
            )

            if copy is None:
                raise ResourceNotFoundError("Book copy not found")

            library = self.get_library(actor, copy["library_id"])

            if user["university_id"] != library["university_id"]:
                raise ValidationError(
                    "Borrower and library belong to different universities"
                )

            if not library["is_active"]:
                raise ConflictError("Library is inactive")

            book = self.repository.get_by_id("books", copy["book_id"], lock=True)
            copy = self.repository.get_by_id("book_copies", copy["id"], lock=True)
            if copy["library_id"] != library["id"]:
                raise ConflictError("Copy location changed; retry checkout")

            if book is None or book["deleted_at"] is not None or not book["is_active"]:
                raise ConflictError("Book is unavailable")

            if book["university_id"] != library["university_id"]:
                raise ConflictError("Book and library affiliation mismatch")

            if book["is_reference_only"]:
                raise ConflictError("Reference-only books cannot be issued")

            copy, reservation = self.reservations.checkout(
                actor, user["id"], copy, library
            )

            if self.repository.get_active_copy_loan(copy["id"]):
                raise ConflictError("Book copy already has an active loan")

            if self.repository.has_active_transfer(copy["id"]):
                raise ConflictError("Book copy has an active transfer")

            now = datetime.now(UTC)

            loan = self.repository.create(
                "loans",
                {
                    "user_id": user["id"],
                    "book_copy_id": copy["id"],
                    "library_id": library["id"],
                    "issued_by": actor.id,
                    "issued_at": now,
                    "due_at": calculate_due_date(now, policy["loan_days"]),
                    "status": "active",
                    "renewal_count": 0,
                    "fine_per_day": policy["fine_per_day"],
                    "max_fine": policy["max_fine"],
                    "issue_condition": copy["condition"],
                    "notes": payload.notes,
                },
            )

            self.repository.update(
                "book_copies",
                copy["id"],
                {"status": "issued"},
            )

            self.reservations.fulfill(actor, reservation, library["university_id"])
            self.record_audit(
                actor,
                "loan.issue",
                loan,
                library["university_id"],
            )

            response = LoanResponse.model_validate(dict(loan))

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError(
                "Loan issuance conflicts with existing records"
            ) from exc

        except Exception:
            self.db.rollback()
            raise

    def lock_existing_loan(self, actor, loan_id):
        initial, _ = self.get_target(actor, loan_id)

        self.repository.get_by_id(
            "users",
            initial["user_id"],
            lock=True,
        )

        initial_copy = self.repository.get_by_id("book_copies", initial["book_copy_id"])
        self.repository.get_by_id("books", initial_copy["book_id"], lock=True)
        copy = self.repository.get_by_id(
            "book_copies",
            initial["book_copy_id"],
            lock=True,
        )

        loan, library = self.get_target(
            actor,
            loan_id,
            lock=True,
        )

        if loan["status"] not in ACTIVE_LOAN_STATUSES:
            raise ConflictError("Loan is not active")

        if copy is None or copy["status"] != "issued":
            raise ConflictError("Loan and inventory status mismatch")

        if copy["library_id"] != loan["library_id"]:
            raise ConflictError("Loan and inventory library mismatch")

        return loan, library, copy

    def return_book(self, actor, loan_id, payload):
        self.require_manage(actor)

        try:
            loan, library, copy = self.lock_existing_loan(actor, loan_id)

            now = datetime.now(UTC)

            overdue_days = calculate_overdue_days(loan["due_at"], now)

            fine_amount = calculate_overdue_fine(
                loan["due_at"],
                now,
                loan["fine_per_day"],
                loan["max_fine"],
            )

            condition = payload.return_condition.lower()

            copy_status = (
                "damaged"
                if condition in ("damaged", "poor")
                else "maintenance"
                if condition == "maintenance"
                else "available"
            )

            if condition == "lost":
                raise ValidationError("Lost books require lost-book processing")

            updated = self.repository.update(
                "loans",
                loan_id,
                {
                    "status": "returned",
                    "returned_by": actor.id,
                    "returned_at": now,
                    "return_condition": condition,
                    "notes": (
                        payload.notes if payload.notes is not None else loan["notes"]
                    ),
                },
            )

            self.repository.update(
                "book_copies",
                copy["id"],
                {
                    "status": copy_status,
                    "condition": condition,
                },
            )

            if copy_status == "available":
                self.reservations.reconcile(actor, copy["book_id"], library["id"])

            fine_id = None

            if fine_amount > 0:
                fine = self.repository.create(
                    "fines",
                    {
                        "user_id": loan["user_id"],
                        "loan_id": loan_id,
                        "fine_type": "overdue",
                        "amount": fine_amount,
                        "paid_amount": 0,
                        "waived_amount": 0,
                        "currency": "INR",
                        "status": "unpaid",
                        "description": (f"Overdue fine for {overdue_days} day(s)"),
                    },
                )

                fine_id = fine["id"]

            self.record_audit(
                actor,
                "loan.return",
                updated,
                library["university_id"],
                previous=loan,
            )

            response = LoanReturnResponse(
                loan=LoanResponse.model_validate(dict(updated)),
                overdue_days=overdue_days,
                fine_amount=fine_amount,
                fine_id=fine_id,
            )

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError("Unable to complete book return") from exc

        except Exception:
            self.db.rollback()
            raise

    def renew(self, actor, loan_id, payload):
        self.require_manage(actor)

        try:
            loan, library, copy = self.lock_existing_loan(actor, loan_id)

            now = datetime.now(UTC)

            if loan["status"] == "overdue" or now > loan["due_at"]:
                raise ConflictError("Overdue loans cannot be renewed")

            user = self.eligibility.get_borrower(loan["user_id"])

            if user["status"] != "active":
                raise ConflictError("Borrower account is not active")

            if user["university_id"] != library["university_id"]:
                raise ConflictError("Borrower affiliation has changed")

            if not library["is_active"]:
                raise ConflictError("Library is inactive")

            policies = self.repository.get_user_policies(
                user["id"],
                user["university_id"],
            )

            if not policies:
                raise ConflictError("No active borrowing policy")

            policy = policies[0]

            if loan["renewal_count"] >= policy["max_renewals"]:
                raise ConflictError("Maximum renewal limit reached")

            if (
                policy["block_on_unpaid_fine"]
                and self.repository.get_outstanding_fine(user["id"]) > 0
            ):
                raise ConflictError("Outstanding library fines must be cleared")

            if self.reservations.blocks_renewal(actor, loan, copy):
                raise ConflictError("Book has an active reservation")

            if self.repository.has_active_transfer(copy["id"]):
                raise ConflictError("Book copy has an active transfer")

            new_due_at = calculate_renewal_date(
                loan["due_at"],
                policy["renewal_days"],
            )

            self.repository.create(
                "loan_renewals",
                {
                    "loan_id": loan_id,
                    "renewed_by": actor.id,
                    "previous_due_at": loan["due_at"],
                    "new_due_at": new_due_at,
                    "reason": payload.reason,
                },
            )

            updated = self.repository.update(
                "loans",
                loan_id,
                {
                    "due_at": new_due_at,
                    "renewal_count": loan["renewal_count"] + 1,
                },
            )

            self.record_audit(
                actor,
                "loan.renew",
                updated,
                library["university_id"],
                previous=loan,
            )

            response = LoanResponse.model_validate(dict(updated))

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError("Unable to renew loan") from exc

        except Exception:
            self.db.rollback()
            raise

    def require_loan_read(self, actor, loan):
        self.authorization.require_permission(actor, "loan.read")

        if loan["user_id"] != actor.id:
            self.require_manage(actor)

    def get(self, actor, loan_id):
        loan, _ = self.get_target(actor, loan_id)

        self.require_loan_read(actor, loan)

        return LoanResponse.model_validate(dict(loan))

    def list(
        self,
        actor,
        page=1,
        page_size=20,
        user_id=None,
        library_id=None,
        status=None,
        own_only=False,
        overdue_only=False,
    ):
        self.authorization.require_permission(actor, "loan.read")

        loans = self.repository.table("loans")
        libraries = self.repository.table("libraries")

        filters = []

        if own_only:
            filters.append(loans.c.user_id == actor.id)
        else:
            self.require_manage(actor)

        if not self.authorization.is_super_admin(actor):
            if actor.university_id is None:
                raise AuthorizationError("University affiliation required")

            filters.append(
                loans.c.library_id.in_(
                    select(libraries.c.id).where(
                        libraries.c.university_id == actor.university_id
                    )
                )
            )

        if user_id is not None:
            filters.append(loans.c.user_id == user_id)

        if library_id is not None:
            self.get_library(actor, library_id)
            filters.append(loans.c.library_id == library_id)

        if status is not None:
            filters.append(loans.c.status == status)

        if overdue_only:
            filters.extend(
                [
                    loans.c.status.in_(ACTIVE_LOAN_STATUSES),
                    loans.c.due_at < datetime.now(UTC),
                ]
            )

        items, total = self.repository.list_resources(
            "loans",
            filters,
            page,
            page_size,
            loans.c.issued_at.desc(),
        )

        return {
            "items": [LoanResponse.model_validate(dict(item)) for item in items],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": ceil(total / page_size),
        }

    def renewal_history(self, actor, loan_id):
        loan, _ = self.get_target(actor, loan_id)

        self.require_loan_read(actor, loan)

        return [dict(item) for item in self.repository.get_renewal_history(loan_id)]
