"""Durable notification outbox backed by PostgreSQL. SMTP is at-least-once."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.database.session import SessionLocal
from backend.app.models import Book, BookCopy, Fine, Loan, Notification, User
from backend.app.services.notifications.mailer import send_email


def enqueue(db, user_id, kind, title, body, key):
    db.execute(
        insert(Notification.__table__)
        .values(
            user_id=user_id,
            notification_type=kind,
            title=title,
            message=body,
            deduplication_key=key,
            scheduled_at=datetime.now(UTC),
            notification_metadata={"attempts": 0},
        )
        .on_conflict_do_nothing(index_elements=["deduplication_key"])
    )


def schedule_messages():
    now = datetime.now(UTC)
    window = now - timedelta(days=7)
    with SessionLocal.begin() as db:
        rows = db.execute(
            select(Loan, Book.title)
            .join(BookCopy, Loan.book_copy_id == BookCopy.id)
            .join(Book, BookCopy.book_id == Book.id)
            .where(
                or_(
                    Loan.issued_at >= window,
                    Loan.returned_at >= window,
                    Loan.status.in_(["active", "overdue"]),
                )
            )
        ).all()
        for loan, title in rows:
            due = loan.due_at.strftime("%d %b %Y %H:%M UTC")
            if loan.issued_at >= window:
                enqueue(
                    db,
                    loan.user_id,
                    "system",
                    "Book issued",
                    f"{title}\nReturn by {due}.",
                    f"loan-issued:{loan.id}",
                )
            if loan.returned_at and loan.returned_at >= window:
                enqueue(
                    db,
                    loan.user_id,
                    "system",
                    "Book returned",
                    f"Your return of {title} was recorded.",
                    f"loan-return:{loan.id}",
                )
            if loan.status in {"active", "overdue"}:
                if loan.due_at < now:
                    enqueue(
                        db,
                        loan.user_id,
                        "overdue",
                        "Book overdue",
                        f"{title} was due {due}. Please return it.",
                        f"overdue:{loan.id}:{loan.due_at.isoformat()}",
                    )
                elif loan.due_at <= now + timedelta(days=settings.EMAIL_REMINDER_DAYS):
                    enqueue(
                        db,
                        loan.user_id,
                        "due_reminder",
                        "Return reminder",
                        f"{title} is due {due}.",
                        f"due:{loan.id}:{loan.due_at.isoformat()}",
                    )
        for fine in db.scalars(
            select(Fine).where(
                Fine.created_at >= window, Fine.status.in_(["unpaid", "partially_paid"])
            )
        ):
            enqueue(
                db,
                fine.user_id,
                "fine",
                "Library fine",
                f"An outstanding fine of INR {fine.amount - fine.paid_amount - fine.waived_amount} has been recorded.",
                f"fine:{fine.id}",
            )


def deliver_one():
    if not settings.SMTP_ENABLED:
        return False
    now = datetime.now(UTC)
    with SessionLocal.begin() as db:
        attempts = func.coalesce(
            Notification.notification_metadata["attempts"].as_integer(), 0
        )
        notification = db.scalar(
            select(Notification)
            .where(
                Notification.delivered_at.is_(None),
                or_(
                    Notification.scheduled_at.is_(None),
                    Notification.scheduled_at <= now,
                ),
                attempts < settings.SMTP_MAX_ATTEMPTS,
            )
            .order_by(Notification.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if notification is None:
            return False
        meta = dict(notification.notification_metadata or {})
        user = db.get(User, notification.user_id)
        if not user or not user.is_active or not user.is_verified:
            meta.update(
                {
                    "attempts": settings.SMTP_MAX_ATTEMPTS,
                    "error": "Inactive or unverified recipient",
                }
            )
        else:
            try:
                send_email(user.email, notification.title, notification.message)
                notification.delivered_at = now
                meta["error"] = None
            except Exception as exc:
                count = int(meta.get("attempts", 0)) + 1
                meta.update({"attempts": count, "error": type(exc).__name__})
                notification.scheduled_at = now + timedelta(minutes=min(60, 2**count))
                logger.warning(
                    "SMTP delivery failed for notification %s", notification.id
                )
        notification.notification_metadata = meta
    return True
