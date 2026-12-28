from contextlib import contextmanager
from math import ceil

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.core.authorization import AuthorizationService
from backend.app.core.exceptions import ConflictError, ResourceNotFoundError
from backend.app.repositories.circulation_repository import CirculationRepository
from backend.app.services.audit_service import AuditService


class Operations:
    def __init__(self, db):
        self.db = db
        self.repository = CirculationRepository(db)
        self.auth = AuthorizationService(db)
        self.audit = AuditService(db)

    @contextmanager
    def transaction(self):
        """Commit once; preserve the request's existing DB session and savepoint."""
        try:
            yield
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Operation conflicts with existing records") from exc
        except Exception:
            self.db.rollback()
            raise

    def row(self, name, identifier, lock=False):
        result = self.repository.get_by_id(name, identifier, lock=lock)
        if result is None:
            raise ResourceNotFoundError(
                f"{name.replace('_', ' ').capitalize()} not found"
            )
        return result

    def library(self, actor, identifier):
        library = self.row("libraries", identifier)
        self.auth.require_university(actor, library["university_id"])
        return library

    def scope(self, actor, column, table_name):
        if self.auth.is_super_admin(actor):
            return []
        self.auth.require_university(actor, actor.university_id)
        table = self.repository.table(table_name)
        return [
            column.in_(
                select(table.c.id).where(table.c.university_id == actor.university_id)
            )
        ]

    def page(self, name, filters, page, page_size, convert):
        table = self.repository.table(name)
        items, total = self.repository.list_resources(
            name, filters, page, page_size, table.c.created_at.desc()
        )
        return {
            "items": [convert(row) for row in items],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": ceil(total / page_size),
        }

    def log(self, actor, action, entity, university_id, row, previous=None):
        self.audit.record(
            action=action,
            entity_type=entity,
            entity_id=row["id"],
            actor_id=actor.id,
            university_id=university_id,
            previous_values=dict(previous) if previous is not None else None,
            new_values=dict(row),
        )
