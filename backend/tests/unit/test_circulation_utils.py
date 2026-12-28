from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from backend.app.utils.circulation import (
    calculate_due_date,
    calculate_overdue_days,
    calculate_overdue_fine,
    calculate_renewal_date,
    is_overdue,
    remaining_borrowing_capacity,
    remaining_renewals,
)

NOW = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)


@pytest.mark.parametrize("days", [1, 7, 14, 30, 365])
def test_due_date(days):
    assert calculate_due_date(NOW, days) == (NOW + timedelta(days=days))


@pytest.mark.parametrize("days", [0, -1, -10])
def test_invalid_loan_duration(days):
    with pytest.raises(ValueError):
        calculate_due_date(NOW, days)


@pytest.mark.parametrize("days", [1, 7, 15, 30])
def test_renewal_date(days):
    assert calculate_renewal_date(NOW, days) == (NOW + timedelta(days=days))


@pytest.mark.parametrize("days", [0, -1])
def test_invalid_renewal_duration(days):
    with pytest.raises(ValueError):
        calculate_renewal_date(NOW, days)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (-86400, 0),
        (0, 0),
        (1, 1),
        (3600, 1),
        (86400, 1),
        (86401, 2),
        (172800, 2),
        (864000, 10),
    ],
)
def test_overdue_days(seconds, expected):
    assert (
        calculate_overdue_days(
            NOW,
            NOW + timedelta(seconds=seconds),
        )
        == expected
    )


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(-1, False), (0, False), (1, True)],
)
def test_overdue_status(seconds, expected):
    assert (
        is_overdue(
            NOW,
            NOW + timedelta(seconds=seconds),
        )
        is expected
    )


@pytest.mark.parametrize(
    ("days", "rate", "cap", "expected"),
    [
        (0, "2", "500", "0.00"),
        (1, "2", "500", "2.00"),
        (10, "2", "500", "20.00"),
        (300, "2", "500", "500.00"),
        (10, "0", "500", "0.00"),
        (10, "2", "0", "0.00"),
        (3, "2.50", "500", "7.50"),
    ],
)
def test_fine_calculation(days, rate, cap, expected):
    assert calculate_overdue_fine(
        NOW,
        NOW + timedelta(days=days),
        Decimal(rate),
        Decimal(cap),
    ) == Decimal(expected)


@pytest.mark.parametrize(
    ("rate", "cap"),
    [
        ("-1", "500"),
        ("2", "-1"),
        ("NaN", "500"),
        ("2", "Infinity"),
    ],
)
def test_invalid_fine_values(rate, cap):
    with pytest.raises(ValueError):
        calculate_overdue_fine(
            NOW,
            NOW,
            Decimal(rate),
            Decimal(cap),
        )


@pytest.mark.parametrize(
    ("used", "maximum", "expected"),
    [
        (0, 2, 2),
        (1, 2, 1),
        (2, 2, 0),
        (3, 2, 0),
    ],
)
def test_remaining_renewals(used, maximum, expected):
    assert remaining_renewals(used, maximum) == expected


@pytest.mark.parametrize(
    ("active", "maximum", "expected"),
    [
        (0, 5, 5),
        (3, 5, 2),
        (5, 5, 0),
        (6, 5, 0),
    ],
)
def test_remaining_capacity(active, maximum, expected):
    assert (
        remaining_borrowing_capacity(
            active,
            maximum,
        )
        == expected
    )


def test_invalid_renewal_count():
    with pytest.raises(ValueError):
        remaining_renewals(-1, 2)


def test_invalid_borrowing_count():
    with pytest.raises(ValueError):
        remaining_borrowing_capacity(-1, 5)


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        calculate_due_date(
            datetime(2026, 12, 26),
            14,
        )
