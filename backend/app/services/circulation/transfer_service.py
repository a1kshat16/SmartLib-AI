from datetime import UTC, datetime

from backend.app.core.exceptions import ConflictError, ValidationError
from backend.app.schemas.library_operations import TransferResponse
from backend.app.services.circulation.operations import Operations
from backend.app.services.circulation.reservation_service import ReservationService


class TransferService(Operations):
    def require_manage(self, actor):
        self.auth.require_permission(actor, "inventory.manage")

    def libraries(self, actor, source_id, destination_id, active=True):
        source = self.library(actor, source_id)
        destination = self.library(actor, destination_id)
        if (
            source_id == destination_id
            or source["university_id"] != destination["university_id"]
        ):
            raise ValidationError(
                "Transfers require different libraries within one university"
            )
        if active and (not source["is_active"] or not destination["is_active"]):
            raise ConflictError("Both transfer libraries must be active")
        return source, destination

    def create(self, actor, payload):
        self.require_manage(actor)
        with self.transaction():
            initial = self.row("book_copies", payload.book_copy_id)
            source, _ = self.libraries(
                actor, initial["library_id"], payload.destination_library_id
            )
            book = self.row("books", initial["book_id"], lock=True)
            if (
                not book["is_active"]
                or book["deleted_at"]
                or book["university_id"] != source["university_id"]
            ):
                raise ConflictError("Book is unavailable")
            ReservationService(self.db).reconcile(actor, book["id"], source["id"])
            copy = self.row("book_copies", payload.book_copy_id, lock=True)
            if copy["library_id"] != source["id"] or copy["status"] != "available":
                raise ConflictError("Copy is not available for transfer")
            if self.repository.get_active_copy_loan(
                copy["id"]
            ) or self.repository.has_active_transfer(copy["id"]):
                raise ConflictError("Copy already has an active allocation")
            item = self.repository.create(
                "book_transfers",
                {
                    "book_copy_id": copy["id"],
                    "source_library_id": source["id"],
                    "destination_library_id": payload.destination_library_id,
                    "requested_by": actor.id,
                    "status": "requested",
                    "reason": payload.reason,
                },
            )
            self.log(
                actor,
                "transfer.request",
                "book_transfers",
                source["university_id"],
                item,
            )
            return TransferResponse.model_validate(dict(item))

    def get(self, actor, identifier):
        self.require_manage(actor)
        item = self.row("book_transfers", identifier)
        self.libraries(
            actor,
            item["source_library_id"],
            item["destination_library_id"],
            active=False,
        )
        return TransferResponse.model_validate(dict(item))

    def list(self, actor, page, page_size, status=None):
        self.require_manage(actor)
        table = self.repository.table("book_transfers")
        filters = self.scope(actor, table.c.source_library_id, "libraries")
        filters.extend(self.scope(actor, table.c.destination_library_id, "libraries"))
        if status is not None:
            filters.append(table.c.status == status)
        return self.page(
            "book_transfers",
            filters,
            page,
            page_size,
            lambda row: TransferResponse.model_validate(dict(row)),
        )

    def transition(self, actor, identifier, action, payload):
        self.require_manage(actor)
        with self.transaction():
            initial = self.row("book_transfers", identifier)
            source, destination = self.libraries(
                actor,
                initial["source_library_id"],
                initial["destination_library_id"],
                active=action not in {"cancel", "reject"},
            )
            initial_copy = self.row("book_copies", initial["book_copy_id"])
            self.row("books", initial_copy["book_id"], lock=True)
            copy = self.row("book_copies", initial_copy["id"], lock=True)
            item = self.row("book_transfers", identifier, lock=True)
            allowed = {
                "approve": ("requested",),
                "dispatch": ("approved",),
                "receive": ("in_transit",),
                "reject": ("requested",),
                "cancel": ("requested", "approved"),
            }
            if item["status"] not in allowed[action]:
                raise ConflictError("Invalid transfer transition")
            expected = "in_transit" if action == "receive" else "available"
            if copy["library_id"] != source["id"] or copy["status"] != expected:
                raise ConflictError("Transfer and copy state mismatch")
            if self.repository.get_active_copy_loan(copy["id"]):
                raise ConflictError("Copy has an active loan")
            now = datetime.now(UTC)
            values = {}
            if payload.notes is not None:
                values["notes"] = payload.notes
            if action == "approve":
                values.update(status="approved", approved_by=actor.id, approved_at=now)
            elif action == "dispatch":
                values.update(status="in_transit", dispatched_at=now)
                self.repository.update(
                    "book_copies",
                    copy["id"],
                    {"status": "in_transit", "shelf_id": None},
                )
            elif action == "receive":
                if payload.shelf_id is not None:
                    shelf = self.row("shelves", payload.shelf_id, lock=True)
                    if (
                        shelf["library_id"] != destination["id"]
                        or not shelf["is_active"]
                    ):
                        raise ValidationError("Destination shelf is invalid")
                values.update(status="received", received_by=actor.id, received_at=now)
                self.repository.update(
                    "book_copies",
                    copy["id"],
                    {
                        "library_id": destination["id"],
                        "shelf_id": payload.shelf_id,
                        "status": "available",
                    },
                )
            else:
                values["status"] = "cancelled" if action == "cancel" else "rejected"
            changed = self.repository.update("book_transfers", identifier, values)
            self.log(
                actor,
                f"transfer.{action}",
                "book_transfers",
                source["university_id"],
                changed,
                item,
            )
            if action in {"receive", "cancel", "reject"}:
                library_id = destination["id"] if action == "receive" else source["id"]
                ReservationService(self.db).reconcile(
                    actor, copy["book_id"], library_id
                )
            return TransferResponse.model_validate(dict(changed))
