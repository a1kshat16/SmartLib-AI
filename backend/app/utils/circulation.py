from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from math import ceil

MONEY_PRECISION = Decimal("0.01")


def validate_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone-aware datetime required")

    return value


def calculate_due_date(
    issued_at: datetime,
    loan_days: int,
) -> datetime:
    validate_datetime(issued_at)

    if loan_days <= 0:
        raise ValueError("Loan duration must be positive")

    return issued_at + timedelta(days=loan_days)


def calculate_renewal_date(
    current_due_at: datetime,
    renewal_days: int,
) -> datetime:
    validate_datetime(current_due_at)

    if renewal_days <= 0:
        raise ValueError("Renewal duration must be positive")

    return current_due_at + timedelta(days=renewal_days)


def is_overdue(
    due_at: datetime,
    reference_at: datetime,
) -> bool:
    validate_datetime(due_at)
    validate_datetime(reference_at)

    return reference_at > due_at


def calculate_overdue_days(
    due_at: datetime,
    reference_at: datetime,
) -> int:
    validate_datetime(due_at)
    validate_datetime(reference_at)

    seconds = (reference_at - due_at).total_seconds()

    return max(0, ceil(seconds / 86400))


def calculate_overdue_fine(
    due_at: datetime,
    reference_at: datetime,
    fine_per_day: Decimal,
    max_fine: Decimal,
) -> Decimal:
    if not fine_per_day.is_finite() or not max_fine.is_finite():
        raise ValueError("Fine values must be finite")

    if fine_per_day < 0:
        raise ValueError("Daily fine cannot be negative")

    if max_fine < 0:
        raise ValueError("Maximum fine cannot be negative")

    overdue_days = calculate_overdue_days(
        due_at,
        reference_at,
    )

    amount = min(
        Decimal(overdue_days) * fine_per_day,
        max_fine,
    )

    return amount.quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )


def remaining_renewals(
    renewal_count: int,
    max_renewals: int,
) -> int:
    if renewal_count < 0 or max_renewals < 0:
        raise ValueError("Renewal counts cannot be negative")

    return max(0, max_renewals - renewal_count)


def remaining_borrowing_capacity(
    active_loans: int,
    max_books: int,
) -> int:
    if active_loans < 0 or max_books < 0:
        raise ValueError("Borrowing counts cannot be negative")

    return max(0, max_books - active_loans)
