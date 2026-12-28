from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import or_, select

from backend.app.core.exceptions import ConflictError
from backend.app.schemas.circulation import LoanResponse
from backend.app.schemas.library_operations import (
    FinePaymentResponse,
    FinePaymentResult,
    FineResponse,
    LossResponse,
)
from backend.app.services.circulation.loan_service import LoanService
from backend.app.services.circulation.operations import Operations
from backend.app.utils.circulation import calculate_overdue_days, calculate_overdue_fine


def outstanding(row):
    return row["amount"] - row["paid_amount"] - row["waived_amount"]


def settlement_status(amount, paid, waived):
    if paid + waived == amount:
        return "paid" if paid > 0 else "waived"
    return "partially_paid" if paid + waived > 0 else "unpaid"


def fine_response(row):
    return FineResponse.model_validate(
        {**dict(row), "outstanding_amount": outstanding(row)}
    )


class FineService(Operations):
    def target(self, actor, identifier, write=False):
        self.auth.require_permission(actor, "fine.manage" if write else "fine.read")
        fine = self.row("fines", identifier)
        if not write and fine["user_id"] != actor.id:
            self.auth.require_permission(actor, "fine.manage")
        user = self.row("users", fine["user_id"], lock=write)
        self.auth.require_university(actor, user["university_id"])
        if fine["loan_id"]:
            loan = self.row("loans", fine["loan_id"])
            self.library(actor, loan["library_id"])
        return self.row("fines", identifier, lock=True) if write else fine, user

    def get(self, actor, identifier):
        fine, _ = self.target(actor, identifier)
        return fine_response(fine)

    def list(self, actor, own_only, page, page_size, status=None):
        self.auth.require_permission(actor, "fine.read" if own_only else "fine.manage")
        fines = self.repository.table("fines")
        filters = self.scope(actor, fines.c.user_id, "users")
        if not self.auth.is_super_admin(actor):
            loans = self.repository.table("loans")
            libraries = self.repository.table("libraries")
            own_loans = (
                select(loans.c.id)
                .join(libraries, libraries.c.id == loans.c.library_id)
                .where(libraries.c.university_id == actor.university_id)
            )
            filters.append(
                or_(fines.c.loan_id.is_(None), fines.c.loan_id.in_(own_loans))
            )
        if own_only:
            filters.append(fines.c.user_id == actor.id)
        if status is not None:
            filters.append(fines.c.status == status)
        return self.page("fines", filters, page, page_size, fine_response)

    def pay(self, actor, identifier, payload):
        with self.transaction():
            fine, user = self.target(actor, identifier, write=True)
            payments = self.repository.table("fine_payments")
            receipt = f"SL-{payload.request_id.hex.upper()}"
            existing = (
                self.db.execute(
                    select(payments).where(payments.c.receipt_number == receipt)
                )
                .mappings()
                .one_or_none()
            )
            if existing:
                if (
                    existing["fine_id"] != identifier
                    or existing["amount"] != payload.amount
                    or existing["payment_method"] != payload.payment_method
                    or existing["transaction_reference"]
                    != payload.transaction_reference
                    or existing["notes"] != payload.notes
                ):
                    raise ConflictError("Payment request identifier already used")
                return FinePaymentResult(
                    fine=fine_response(fine),
                    payment=FinePaymentResponse.model_validate(dict(existing)),
                )
            if payload.amount > outstanding(fine):
                raise ConflictError("Payment exceeds outstanding fine")
            new_paid = fine["paid_amount"] + payload.amount
            payment = self.repository.create(
                "fine_payments",
                {
                    "fine_id": identifier,
                    "received_by": actor.id,
                    "amount": payload.amount,
                    "payment_method": payload.payment_method,
                    "receipt_number": receipt,
                    "transaction_reference": payload.transaction_reference,
                    "notes": payload.notes,
                },
            )
            changed = self.repository.update(
                "fines",
                identifier,
                {
                    "paid_amount": new_paid,
                    "status": settlement_status(
                        fine["amount"], new_paid, fine["waived_amount"]
                    ),
                },
            )
            self.log(actor, "fine.pay", "fines", user["university_id"], changed, fine)
            self.log(
                actor,
                "fine.payment_receipt",
                "fine_payments",
                user["university_id"],
                payment,
            )
            return FinePaymentResult(
                fine=fine_response(changed),
                payment=FinePaymentResponse.model_validate(dict(payment)),
            )

    def waive(self, actor, identifier, payload):
        with self.transaction():
            fine, user = self.target(actor, identifier, write=True)
            if payload.amount > outstanding(fine):
                raise ConflictError("Waiver exceeds outstanding fine")
            waived = fine["waived_amount"] + payload.amount
            changed = self.repository.update(
                "fines",
                identifier,
                {
                    "waived_amount": waived,
                    "waived_by": actor.id,
                    "waiver_reason": payload.reason,
                    "status": settlement_status(
                        fine["amount"], fine["paid_amount"], waived
                    ),
                },
            )
            self.log(actor, "fine.waive", "fines", user["university_id"], changed, fine)
            return fine_response(changed)

    def payments(self, actor, identifier, page, page_size):
        self.target(actor, identifier)
        table = self.repository.table("fine_payments")
        return self.page(
            "fine_payments",
            [table.c.fine_id == identifier],
            page,
            page_size,
            lambda row: FinePaymentResponse.model_validate(dict(row)),
        )

    def assessment(self, actor, loan_id, payload, lost):
        self.auth.require_permission(actor, "fine.manage")
        self.auth.require_permission(actor, "loan.manage")
        service = LoanService(self.db)
        with self.transaction():
            initial, _ = service.get_target(actor, loan_id)
            user = self.row("users", initial["user_id"], lock=True)
            self.auth.require_university(actor, user["university_id"])
            if lost:
                loan, library, copy = service.lock_existing_loan(actor, loan_id)
                now = datetime.now(UTC)
                updated = self.repository.update(
                    "loans", loan_id, {"status": "lost", "return_condition": "lost"}
                )
                self.repository.update(
                    "book_copies", copy["id"], {"status": "lost", "condition": "lost"}
                )
                service.record_audit(
                    actor, "loan.lost", updated, library["university_id"], previous=loan
                )
                overdue = calculate_overdue_fine(
                    loan["due_at"], now, loan["fine_per_day"], loan["max_fine"]
                )
                if overdue > 0:
                    overdue_fine = self.repository.create(
                        "fines",
                        {
                            "loan_id": loan_id,
                            "user_id": user["id"],
                            "fine_type": "overdue",
                            "amount": overdue,
                            "currency": "INR",
                            "status": "unpaid",
                            "description": f"Overdue fine for {calculate_overdue_days(loan['due_at'], now)} day(s)",
                        },
                    )
                    self.log(
                        actor,
                        "fine.assess_overdue",
                        "fines",
                        library["university_id"],
                        overdue_fine,
                    )
                fine_type = "lost_book"
            else:
                loan, library = service.get_target(actor, loan_id, lock=True)
                if loan["status"] != "returned" or loan["return_condition"] not in {
                    "damaged",
                    "poor",
                }:
                    raise ConflictError(
                        "Damage assessment requires a damaged returned loan"
                    )
                updated = loan
                fine_type = "damaged_book"
            fines = self.repository.table("fines")
            if self.db.scalar(
                select(fines.c.id)
                .where(fines.c.loan_id == loan_id, fines.c.fine_type == fine_type)
                .limit(1)
            ):
                raise ConflictError("Assessment already exists for this loan")
            fine = self.repository.create(
                "fines",
                {
                    "loan_id": loan_id,
                    "user_id": loan["user_id"],
                    "fine_type": fine_type,
                    "amount": payload.amount,
                    "paid_amount": Decimal("0.00"),
                    "waived_amount": Decimal("0.00"),
                    "currency": "INR",
                    "status": "unpaid",
                    "description": payload.reason,
                },
            )
            self.log(actor, "fine.assess", "fines", library["university_id"], fine)
            return LossResponse(
                loan=LoanResponse.model_validate(dict(updated)),
                fine=fine_response(fine),
            )
