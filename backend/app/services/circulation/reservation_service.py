from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from backend.app.core.exceptions import ConflictError, ValidationError
from backend.app.repositories.circulation_repository import ACTIVE_LOAN_STATUSES
from backend.app.schemas.library_operations import ReservationResponse
from backend.app.services.circulation.operations import Operations

ACTIVE_RESERVATIONS = ("pending", "ready")


class ReservationService(Operations):
    """Queue mutations use a common book row lock, before acquiring copy locks."""

    def access(self, actor, user_id):
        permission = (
            "reservation.create" if actor.id == user_id else "reservation.manage"
        )
        self.auth.require_permission(actor, permission)

    def book_library(self, actor, book_id, library_id, lock=True):
        library = self.library(actor, library_id)
        book = self.row("books", book_id)
        self.auth.require_university(actor, book["university_id"])
        if book["university_id"] != library["university_id"]:
            raise ValidationError("Book and library belong to different universities")
        if lock:
            book = self.row("books", book_id, lock=True)
        return book, library

    def queue(self, book_id, library_id, *conditions):
        res = self.repository.table("reservations")
        return (
            self.db.execute(
                select(res)
                .where(
                    res.c.book_id == book_id,
                    res.c.library_id == library_id,
                    *conditions,
                )
                .order_by(res.c.created_at, res.c.id)
                .with_for_update(key_share=True)
            )
            .mappings()
            .all()
        )

    def release(self, reservation):
        if reservation["allocated_copy_id"] is None:
            return
        copy = self.row("book_copies", reservation["allocated_copy_id"], lock=True)
        if (
            copy["status"] == "reserved"
            and copy["library_id"] == reservation["library_id"]
        ):
            if self.repository.get_active_copy_loan(
                copy["id"]
            ) or self.repository.has_active_transfer(copy["id"]):
                raise ConflictError("Reserved copy has a conflicting allocation")
            self.repository.update("book_copies", copy["id"], {"status": "available"})

    def reconcile(self, actor, book_id, library_id):
        """Expire holds and allocate FIFO. Caller commits; book lock is shared with loans."""
        book, library = self.book_library(actor, book_id, library_id)
        res = self.repository.table("reservations")
        counts = {"expired": 0, "allocated": 0, "cancelled": 0}
        now = datetime.now(UTC)
        for item in self.queue(
            book_id, library_id, res.c.status == "ready", res.c.expires_at <= now
        ):
            changed = self.repository.update(
                "reservations", item["id"], {"status": "expired"}
            )
            self.release(item)
            self.log(
                actor,
                "reservation.expire",
                "reservations",
                library["university_id"],
                changed,
                item,
            )
            counts["expired"] += 1
        if (
            not library["is_active"]
            or not book["is_active"]
            or book["deleted_at"]
            or book["is_reference_only"]
        ):
            return counts
        copies = self.repository.table("book_copies")
        available = (
            self.db.execute(
                select(copies)
                .where(
                    copies.c.book_id == book_id,
                    copies.c.library_id == library_id,
                    copies.c.status == "available",
                )
                .order_by(copies.c.created_at, copies.c.id)
                .with_for_update(key_share=True)
            )
            .mappings()
            .all()
        )
        available = iter(
            [
                copy
                for copy in available
                if not self.repository.get_active_copy_loan(copy["id"])
                and not self.repository.has_active_transfer(copy["id"])
            ]
        )
        for item in self.queue(book_id, library_id, res.c.status == "pending"):
            user = self.row("users", item["user_id"])
            policies = self.repository.get_user_policies(
                user["id"], library["university_id"]
            )
            if (
                user["status"] != "active"
                or user["deleted_at"]
                or user["university_id"] != library["university_id"]
                or not policies
            ):
                changed = self.repository.update(
                    "reservations",
                    item["id"],
                    {"status": "cancelled", "cancelled_at": now},
                )
                self.log(
                    actor,
                    "reservation.cancel_invalid",
                    "reservations",
                    library["university_id"],
                    changed,
                    item,
                )
                counts["cancelled"] += 1
                continue
            copy = next(available, None)
            if copy is None:
                break
            changed = self.repository.update(
                "reservations",
                item["id"],
                {
                    "status": "ready",
                    "allocated_copy_id": copy["id"],
                    "ready_at": now,
                    "expires_at": now
                    + timedelta(hours=policies[0]["reservation_hold_hours"]),
                },
            )
            self.repository.update("book_copies", copy["id"], {"status": "reserved"})
            self.repository.create(
                "notifications",
                {
                    "user_id": item["user_id"],
                    "notification_type": "reservation",
                    "title": "Your reserved book is ready",
                    "message": f"Collect {book['title']} before {changed['expires_at'].isoformat()}.",
                    "deduplication_key": f"reservation-ready:{item['id']}",
                    "notification_metadata": {
                        "reservation_id": str(item["id"]),
                        "book_id": str(book_id),
                    },
                },
            )
            self.log(
                actor,
                "reservation.ready",
                "reservations",
                library["university_id"],
                changed,
                item,
            )
            counts["allocated"] += 1
        return counts

    def create(self, actor, payload):
        user_id = payload.user_id or actor.id
        self.access(actor, user_id)
        with self.transaction():
            user = self.row("users", user_id, lock=True)
            self.auth.require_university(actor, user["university_id"])
            book, library = self.book_library(
                actor, payload.book_id, payload.library_id
            )
            if user["university_id"] != library["university_id"]:
                raise ValidationError(
                    "Borrower and library belong to different universities"
                )
            if user["deleted_at"] or user["status"] != "active":
                raise ConflictError("Borrower is unavailable")
            if (
                not library["is_active"]
                or book["deleted_at"]
                or not book["is_active"]
                or book["is_reference_only"]
            ):
                raise ConflictError("Book cannot be reserved")
            if not self.repository.get_user_policies(user_id, library["university_id"]):
                raise ConflictError("No active borrowing policy")
            self.reconcile(actor, book["id"], library["id"])
            res = self.repository.table("reservations")
            if self.db.scalar(
                select(res.c.id)
                .where(
                    res.c.user_id == user_id,
                    res.c.book_id == book["id"],
                    res.c.status.in_(ACTIVE_RESERVATIONS),
                )
                .limit(1)
            ):
                raise ConflictError("Borrower already has an active reservation")
            loans = self.repository.table("loans")
            copies = self.repository.table("book_copies")
            if self.db.scalar(
                select(loans.c.id)
                .join(copies, copies.c.id == loans.c.book_copy_id)
                .where(
                    loans.c.user_id == user_id,
                    copies.c.book_id == book["id"],
                    loans.c.status.in_(ACTIVE_LOAN_STATUSES),
                )
                .limit(1)
            ):
                raise ConflictError("Borrower already has an active loan for this book")
            item = self.repository.create(
                "reservations",
                {
                    "user_id": user_id,
                    "book_id": book["id"],
                    "library_id": library["id"],
                    "status": "pending",
                    "notes": payload.notes,
                    "created_at": datetime.now(UTC),
                },
            )
            self.log(
                actor,
                "reservation.create",
                "reservations",
                library["university_id"],
                item,
            )
            self.reconcile(actor, book["id"], library["id"])
            return ReservationResponse.model_validate(
                dict(self.row("reservations", item["id"]))
            )

    def get(self, actor, identifier):
        item = self.row("reservations", identifier)
        self.access(actor, item["user_id"])
        self.library(actor, item["library_id"])
        return ReservationResponse.model_validate(dict(item))

    def list(self, actor, own_only, page, page_size, status=None):
        self.auth.require_permission(
            actor, "reservation.create" if own_only else "reservation.manage"
        )
        table = self.repository.table("reservations")
        filters = self.scope(actor, table.c.library_id, "libraries")
        if own_only:
            filters.append(table.c.user_id == actor.id)
        if status is not None:
            filters.append(table.c.status == status)
        return self.page(
            "reservations",
            filters,
            page,
            page_size,
            lambda row: ReservationResponse.model_validate(dict(row)),
        )

    def cancel(self, actor, identifier):
        with self.transaction():
            initial = self.row("reservations", identifier)
            self.access(actor, initial["user_id"])
            _, library = self.book_library(
                actor, initial["book_id"], initial["library_id"]
            )
            item = self.row("reservations", identifier, lock=True)
            if item["status"] not in ACTIVE_RESERVATIONS:
                raise ConflictError("Reservation is no longer active")
            now = datetime.now(UTC)
            status = (
                "expired"
                if item["status"] == "ready" and item["expires_at"] <= now
                else "cancelled"
            )
            values = {"status": status}
            if status == "cancelled":
                values["cancelled_at"] = now
            changed = self.repository.update("reservations", identifier, values)
            self.release(item)
            self.log(
                actor,
                f"reservation.{status}",
                "reservations",
                library["university_id"],
                changed,
                item,
            )
            self.reconcile(actor, item["book_id"], item["library_id"])
            return ReservationResponse.model_validate(dict(changed))

    def refresh(self, actor, book_id, library_id):
        self.auth.require_permission(actor, "reservation.manage")
        with self.transaction():
            return self.reconcile(actor, book_id, library_id)

    def checkout(self, actor, user_id, copy, library):
        """Called inside loan issuance. Reconcile before checking the selected copy."""
        self.reconcile(actor, copy["book_id"], copy["library_id"])
        copy = self.row("book_copies", copy["id"], lock=True)
        res = self.repository.table("reservations")
        if copy["status"] == "reserved":
            item = (
                self.db.execute(
                    select(res)
                    .where(
                        res.c.allocated_copy_id == copy["id"],
                        res.c.status == "ready",
                    )
                    .with_for_update(key_share=True)
                )
                .mappings()
                .one_or_none()
            )
            if (
                not item
                or item["user_id"] != user_id
                or item["library_id"] != library["id"]
            ):
                raise ConflictError("Book copy is reserved for another borrower")
            if item["expires_at"] <= datetime.now(UTC):
                raise ConflictError("Reservation hold expired; refresh the queue")
            return copy, item
        if copy["status"] != "available":
            raise ConflictError("Book copy is not available")
        active = self.queue(
            copy["book_id"],
            copy["library_id"],
            res.c.user_id == user_id,
            res.c.status.in_(ACTIVE_RESERVATIONS),
        )
        if active:
            raise ConflictError("Collect the copy assigned to your reservation")
        return copy, None

    def fulfill(self, actor, reservation, university_id):
        if reservation is not None:
            changed = self.repository.update(
                "reservations",
                reservation["id"],
                {"status": "fulfilled", "fulfilled_at": datetime.now(UTC)},
            )
            self.log(
                actor,
                "reservation.fulfill",
                "reservations",
                university_id,
                changed,
                reservation,
            )

    def blocks_renewal(self, actor, loan, copy):
        self.reconcile(actor, copy["book_id"], copy["library_id"])
        res = self.repository.table("reservations")
        return bool(
            self.queue(
                copy["book_id"],
                copy["library_id"],
                res.c.user_id != loan["user_id"],
                res.c.status.in_(ACTIVE_RESERVATIONS),
            )
        )
