"""Frontend-friendly, permission-checked dashboard and notification views."""

from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import func, select

from backend.app.analytics.export import export_pdf, export_xlsx
from backend.app.analytics.reports import library_analytics
from backend.app.core.authorization import AuthorizationService
from backend.app.core.config import settings
from backend.app.core.dependencies import CurrentUser, DatabaseSession
from backend.app.models import (
    Book,
    BookCopy,
    ChatMessage,
    ChatSession,
    Fine,
    Library,
    Loan,
    Notification,
    Reservation,
    User,
)

router = APIRouter(prefix="/portal", tags=["Portal Dashboards and Notifications"])


def count(db, model, *filters):
    return db.scalar(select(func.count()).select_from(model).where(*filters)) or 0


@router.get("/libraries")
def libraries(actor: CurrentUser, db: DatabaseSession):
    AuthorizationService(db).require_permission(actor, "book.read")
    query = select(Library).where(Library.is_active.is_(True))
    if not AuthorizationService(db).is_super_admin(actor):
        query = query.where(Library.university_id == actor.university_id)
    return [
        {"id": r.id, "name": r.name, "university_id": r.university_id}
        for r in db.scalars(query.order_by(Library.name)).all()
    ]


@router.get("/admin-overview")
def admin_overview(actor: CurrentUser, db: DatabaseSession):
    auth = AuthorizationService(db)
    auth.require_permission(actor, "analytics.read")
    global_admin = auth.is_super_admin(actor)

    def scoped(model):
        return [] if global_admin else [model.university_id == actor.university_id]

    lib_ids = select(Library.id).where(*scoped(Library))
    user_ids = select(User.id).where(*scoped(User))
    loan_filter = [Loan.library_id.in_(lib_ids)]
    active = Loan.status.in_(["active", "overdue"])
    return {
        "books": count(db, Book, Book.deleted_at.is_(None), *scoped(Book)),
        "copies": count(db, BookCopy, BookCopy.library_id.in_(lib_ids)),
        "members": count(db, User, User.deleted_at.is_(None), *scoped(User)),
        "active_loans": count(db, Loan, active, *loan_filter),
        "overdue": count(
            db, Loan, active, Loan.due_at < datetime.now(UTC), *loan_filter
        ),
        "reservations": count(
            db,
            Reservation,
            Reservation.library_id.in_(lib_ids),
            Reservation.status.in_(["pending", "ready"]),
        ),
        "unpaid_fines": count(
            db,
            Fine,
            Fine.user_id.in_(user_ids),
            Fine.status.in_(["unpaid", "partially_paid"]),
        ),
        "ai_answers": count(
            db,
            ChatMessage,
            ChatMessage.role == "assistant",
            ChatMessage.session_id.in_(
                select(ChatSession.id).where(*scoped(ChatSession))
            ),
        ),
        "smtp_enabled": settings.SMTP_ENABLED,
    }


@router.get("/admin-analytics")
def admin_analytics(
    actor: CurrentUser,
    db: DatabaseSession,
    start: date | None = None,
    end: date | None = None,
):
    return library_analytics(db, actor, start, end)


@router.get("/admin-analytics/export/{file_format}")
def admin_analytics_export(
    file_format: Literal["xlsx", "pdf"],
    actor: CurrentUser,
    db: DatabaseSession,
    start: date | None = None,
    end: date | None = None,
):
    AuthorizationService(db).require_permission(actor, "report.export")
    report = library_analytics(db, actor, start, end)
    content, media = (
        (
            export_xlsx(report),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        if file_format == "xlsx"
        else (export_pdf(report), "application/pdf")
    )
    filename = f"smartlib-report-{report['start']}-to-{report['end']}.{file_format}"
    return Response(
        content,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/my-loans")
def my_loans(actor: CurrentUser, db: DatabaseSession):
    AuthorizationService(db).require_permission(actor, "loan.read")
    rows = db.execute(
        select(Loan, Book.title, BookCopy.accession_number)
        .join(BookCopy, Loan.book_copy_id == BookCopy.id)
        .join(Book, BookCopy.book_id == Book.id)
        .where(Loan.user_id == actor.id)
        .order_by(Loan.issued_at.desc())
        .limit(200)
    ).all()
    return [
        {
            "id": loan.id,
            "title": title,
            "accession": accession,
            "due_at": loan.due_at,
            "issued_at": loan.issued_at,
            "status": loan.status,
            "renewal_count": loan.renewal_count,
        }
        for loan, title, accession in rows
    ]


def notif_dict(row):
    meta = row.notification_metadata or {}
    return {
        "id": row.id,
        "title": row.title,
        "message": row.message,
        "type": row.notification_type,
        "created_at": row.created_at,
        "is_read": row.is_read,
        "delivered_at": row.delivered_at,
        "attempts": meta.get("attempts", 0),
        "error": meta.get("error"),
    }


@router.get("/notifications")
def notifications(actor: CurrentUser, db: DatabaseSession):
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == actor.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
    ).all()
    return [notif_dict(row) for row in rows]


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: UUID, actor: CurrentUser, db: DatabaseSession):
    row = db.scalar(
        select(Notification).where(
            Notification.id == notification_id, Notification.user_id == actor.id
        )
    )
    if row is None:
        raise HTTPException(404, "Notification not found.")
    row.is_read = True
    row.read_at = datetime.now(UTC)
    db.commit()
    return {"message": "Marked as read."}


@router.get("/email-log")
def email_log(actor: CurrentUser, db: DatabaseSession):
    auth = AuthorizationService(db)
    auth.require_permission(actor, "system.manage")
    query = select(Notification, User.email).join(User, User.id == Notification.user_id)
    if not auth.is_super_admin(actor):
        query = query.where(User.university_id == actor.university_id)
    rows = db.execute(query.order_by(Notification.created_at.desc()).limit(200)).all()
    return {
        "enabled": settings.SMTP_ENABLED,
        "host": settings.SMTP_HOST,
        "port": settings.SMTP_PORT,
        "security": settings.SMTP_SECURITY,
        "items": [{**notif_dict(row), "recipient": email} for row, email in rows],
    }


@router.post("/email-log/{notification_id}/retry")
def retry(notification_id: UUID, actor: CurrentUser, db: DatabaseSession):
    auth = AuthorizationService(db)
    auth.require_permission(actor, "system.manage")
    row = db.scalar(
        select(Notification).where(Notification.id == notification_id).with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Notification not found.")
    user = db.get(User, row.user_id)
    auth.require_university(actor, user.university_id if user else None)
    if row.delivered_at is not None:
        raise HTTPException(409, "Already delivered.")
    row.notification_metadata = {
        **(row.notification_metadata or {}),
        "attempts": 0,
        "error": None,
    }
    row.scheduled_at = datetime.now(UTC)
    db.commit()
    return {"message": "Queued for retry."}
