"""Read-only library reporting, scoped to the authenticated administrator."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select

from backend.app.core.authorization import AuthorizationService
from backend.app.models import (
    Book,
    BookCopy,
    Fine,
    FinePayment,
    Library,
    Loan,
    Reservation,
    User,
)
from backend.app.models.role import Role, UserRoleAssignment

CENT = Decimal("0.01")


def report_window(start: date | None, end: date | None, today: date):
    end = end or today
    start = start or date.fromordinal(max(1, end.toordinal() - 29))
    if start > end or end > today or (end - start).days > 365:
        raise HTTPException(
            422, "Select a past or current date range of at most 366 days."
        )
    return start, end


def money(value):
    return str(Decimal(value or 0).quantize(CENT))


def library_analytics(db, actor, start=None, end=None):
    auth = AuthorizationService(db)
    auth.require_permission(actor, "analytics.read")
    global_access = auth.is_super_admin(actor)
    if not global_access:
        auth.require_university(actor, actor.university_id)

    now = datetime.now(UTC)
    start, end = report_window(start, end, now.date())
    lower = datetime.combine(start, time.min, UTC)
    upper = min(datetime.combine(end + timedelta(days=1), time.min, UTC), now)

    def scoped(model):
        return [] if global_access else [model.university_id == actor.university_id]

    libs = select(Library.id).where(*scoped(Library))
    users = select(User.id).where(*scoped(User))
    student_ids = (
        select(User.id)
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .where(Role.code == "student", *scoped(User))
    )
    lf = Loan.library_id.in_(libs)
    rf = Reservation.library_id.in_(libs)
    ff = Fine.user_id.in_(users)
    active = Loan.status.in_(["active", "overdue"])

    def period(col):
        return col >= lower, col < upper

    def count(model, *filters):
        return db.scalar(select(func.count()).select_from(model).where(*filters)) or 0

    def distinct_count(col, *filters):
        return db.scalar(select(func.count(func.distinct(col))).where(*filters)) or 0

    def daily(col, *filters):
        day = func.date(func.timezone("UTC", col))
        return {
            str(day_value): total
            for day_value, total in db.execute(
                select(day, func.count()).where(*filters, *period(col)).group_by(day)
            ).all()
        }

    issued = daily(Loan.issued_at, lf)
    returned = daily(Loan.returned_at, lf, Loan.status == "returned")
    reserved = daily(Reservation.created_at, rf)
    series = []
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        series.append(
            {
                "date": day.isoformat(),
                "issued": issued.get(day.isoformat(), 0),
                "returned": returned.get(day.isoformat(), 0),
                "reservations": reserved.get(day.isoformat(), 0),
            }
        )

    loan_count = func.count(Loan.id)
    popular = db.execute(
        select(Book.id, Book.title, Book.isbn13, loan_count)
        .select_from(Loan)
        .join(BookCopy, Loan.book_copy_id == BookCopy.id)
        .join(Book, BookCopy.book_id == Book.id)
        .where(lf, *period(Loan.issued_at))
        .group_by(Book.id, Book.title, Book.isbn13)
        .order_by(loan_count.desc(), Book.title.asc(), Book.id.asc())
        .limit(10)
    ).all()
    reservation_count = func.count(Reservation.id)
    requested = db.execute(
        select(Book.id, Book.title, Book.isbn13, reservation_count)
        .select_from(Reservation)
        .join(Book, Reservation.book_id == Book.id)
        .where(rf, *period(Reservation.created_at))
        .group_by(Book.id, Book.title, Book.isbn13)
        .order_by(reservation_count.desc(), Book.title.asc(), Book.id.asc())
        .limit(10)
    ).all()

    payment_totals = db.execute(
        select(Fine.currency, func.sum(FinePayment.amount), func.count(FinePayment.id))
        .select_from(FinePayment)
        .join(Fine, Fine.id == FinePayment.fine_id)
        .where(ff, *period(FinePayment.paid_at))
        .group_by(Fine.currency)
        .order_by(Fine.currency)
    ).all()
    balances = db.execute(
        select(
            Fine.currency, func.sum(Fine.amount - Fine.paid_amount - Fine.waived_amount)
        )
        .where(ff, Fine.status.in_(["unpaid", "partially_paid"]))
        .group_by(Fine.currency)
        .order_by(Fine.currency)
    ).all()
    copy_status = db.execute(
        select(BookCopy.status, func.count())
        .where(BookCopy.library_id.in_(libs))
        .group_by(BookCopy.status)
        .order_by(BookCopy.status)
    ).all()

    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "timezone": "UTC",
        "generated_at": now.isoformat(),
        "scope": "All libraries" if global_access else "Your university",
        "activity": {
            "issued": sum(issued.values()),
            "returned": sum(returned.values()),
            "reservations": sum(reserved.values()),
            "unique_borrowers": distinct_count(
                Loan.user_id, lf, *period(Loan.issued_at)
            ),
            "student_borrowers": distinct_count(
                Loan.user_id, lf, Loan.user_id.in_(student_ids), *period(Loan.issued_at)
            ),
            "new_students": count(
                User, User.id.in_(student_ids), *period(User.created_at)
            ),
        },
        "snapshot": {
            "active_loans": count(Loan, lf, active),
            "overdue_loans": count(Loan, lf, active, Loan.due_at < now),
            "waiting_reservations": count(
                Reservation, rf, Reservation.status.in_(["pending", "ready"])
            ),
            "active_students": count(
                User,
                User.id.in_(student_ids),
                User.deleted_at.is_(None),
                User.status == "active",
            ),
        },
        "daily": series,
        "top_borrowed": [
            {"id": str(i), "title": title, "isbn": isbn, "count": total}
            for i, title, isbn, total in popular
        ],
        "top_reserved": [
            {"id": str(i), "title": title, "isbn": isbn, "count": total}
            for i, title, isbn, total in requested
        ],
        "collected": [
            {"currency": curr, "amount": money(amount), "payments": total}
            for curr, amount, total in payment_totals
        ],
        "outstanding": [
            {"currency": curr, "amount": money(amount)} for curr, amount in balances
        ],
        "inventory": [
            {"status": str(status), "count": total} for status, total in copy_status
        ],
    }
