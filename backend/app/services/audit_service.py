from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.audit import AuditLog

SENSITIVE_FIELDS = {
    "password",
    "password_hash",
    "current_password",
    "new_password",
    "access_token",
    "refresh_token",
    "token_hash",
    "secret_key",
    "api_key",
    "authorization",
    "cookie",
    "secret",
}


def sanitize_audit_data(value):
    if isinstance(value, dict):
        return {
            key: (
                "[REDACTED]"
                if key.lower() in SENSITIVE_FIELDS
                else sanitize_audit_data(item)
            )
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [sanitize_audit_data(item) for item in value]

    if isinstance(value, UUID):
        return str(value)

    if value is None or isinstance(value, (str, int, float, bool)):
        return value

    return str(value)


class AuditService:
    def __init__(self, db: Session):
        self.db = db

    def record(
        self,
        action: str,
        entity_type: str,
        entity_id: UUID | None = None,
        actor_id: UUID | None = None,
        university_id: UUID | None = None,
        description: str | None = None,
        previous_values: dict | None = None,
        new_values: dict | None = None,
        is_successful: bool = True,
    ):
        log = AuditLog(
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            actor_id=actor_id,
            university_id=university_id,
            description=description,
            previous_values=sanitize_audit_data(previous_values),
            new_values=sanitize_audit_data(new_values),
            is_successful=is_successful,
        )

        self.db.add(log)
        self.db.flush()

        return log
