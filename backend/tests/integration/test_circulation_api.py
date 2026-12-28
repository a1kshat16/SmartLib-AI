from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import insert, select, update

from backend.tests.integration import (
    test_inventory_api as inventory_api,
)

context = inventory_api.context
inventory = inventory_api.inventory
request = inventory_api.request
assert_status = inventory_api.assert_status
create_copy = inventory_api.create_copy
TABLES = inventory_api.TABLES


@pytest.fixture
def circulation(inventory):
    db = inventory["db"]

    roles = TABLES["roles"]
    policies = TABLES["borrowing_policies"]

    role_id = db.scalar(select(roles.c.id).where(roles.c.code == "student"))

    policy_id = db.execute(
        insert(policies)
        .values(
            university_id=inventory["university_a"],
            role_id=role_id,
            max_books=5,
            loan_days=14,
            max_renewals=2,
            renewal_days=7,
            fine_per_day=Decimal("2.00"),
            max_fine=Decimal("500.00"),
            reservation_hold_hours=48,
            block_on_unpaid_fine=True,
            is_active=True,
        )
        .returning(policies.c.id)
    ).scalar_one()

    db.commit()

    return {
        **inventory,
        "policy_id": policy_id,
        "student_role_id": role_id,
    }


def issue_book(circulation, copy=None, **changes):
    if copy is None:
        copy = create_copy(circulation)

    payload = {
        "user_id": str(circulation["student"]),
        "book_copy_id": copy["id"],
    }

    payload.update(changes)

    response = request(
        circulation,
        "POST",
        "/loans/issue",
        role="librarian",
        json=payload,
    )

    assert_status(response, 201)

    return response.json()


def test_policy_get(circulation):
    response = request(
        circulation,
        "GET",
        f"/borrowing-policies/{circulation['policy_id']}",
    )

    assert_status(response, 200)
    assert response.json()["max_books"] == 5


def test_policy_list(circulation):
    response = request(
        circulation,
        "GET",
        "/borrowing-policies",
    )

    assert_status(response, 200)
    assert response.json()["total"] == 1


def test_policy_update(circulation):
    response = request(
        circulation,
        "PATCH",
        f"/borrowing-policies/{circulation['policy_id']}",
        json={"max_books": 8},
    )

    assert_status(response, 200)
    assert response.json()["max_books"] == 8


def test_duplicate_policy(circulation):
    response = request(
        circulation,
        "POST",
        "/borrowing-policies",
        json={
            "university_id": str(circulation["university_a"]),
            "role_id": str(circulation["student_role_id"]),
        },
    )

    assert_status(response, 409)


def test_student_cannot_update_policy(circulation):
    response = request(
        circulation,
        "PATCH",
        f"/borrowing-policies/{circulation['policy_id']}",
        role="student",
        json={"max_books": 100},
    )

    assert_status(response, 403)


def test_eligibility(circulation):
    response = request(
        circulation,
        "GET",
        f"/circulation/eligibility/{circulation['student']}",
        role="student",
    )

    assert_status(response, 200)
    assert response.json()["eligible"] is True
    assert response.json()["remaining_capacity"] == 5


def test_issue_book(circulation):
    loan = issue_book(circulation)

    assert loan["status"] == "active"
    assert loan["renewal_count"] == 0

    issued = datetime.fromisoformat(loan["issued_at"])
    due = datetime.fromisoformat(loan["due_at"])

    assert due - issued == timedelta(days=14)


def test_issue_updates_inventory(circulation):
    loan = issue_book(circulation)

    response = request(
        circulation,
        "GET",
        f"/book-copies/{loan['book_copy_id']}",
    )

    assert_status(response, 200)
    assert response.json()["status"] == "issued"


@pytest.mark.parametrize(
    "identifier",
    ["barcode", "accession_number"],
)
def test_issue_by_identifier(circulation, identifier):
    copy = create_copy(circulation)

    response = request(
        circulation,
        "POST",
        "/loans/issue",
        role="librarian",
        json={
            "user_id": str(circulation["student"]),
            identifier: copy[identifier],
        },
    )

    assert_status(response, 201)


def test_duplicate_issue(circulation):
    copy = create_copy(circulation)
    issue_book(circulation, copy)

    response = request(
        circulation,
        "POST",
        "/loans/issue",
        role="librarian",
        json={
            "user_id": str(circulation["student"]),
            "book_copy_id": copy["id"],
        },
    )

    assert_status(response, 409)


def test_student_cannot_issue(circulation):
    copy = create_copy(circulation)

    response = request(
        circulation,
        "POST",
        "/loans/issue",
        role="student",
        json={
            "user_id": str(circulation["student"]),
            "book_copy_id": copy["id"],
        },
    )

    assert_status(response, 403)


def test_missing_copy(circulation):
    response = request(
        circulation,
        "POST",
        "/loans/issue",
        role="librarian",
        json={
            "user_id": str(circulation["student"]),
            "book_copy_id": str(uuid4()),
        },
    )

    assert_status(response, 404)


def test_borrowing_limit(circulation):
    policies = TABLES["borrowing_policies"]

    circulation["db"].execute(
        update(policies)
        .where(policies.c.id == circulation["policy_id"])
        .values(max_books=1)
    )

    circulation["db"].commit()

    issue_book(circulation)

    copy = create_copy(circulation)

    response = request(
        circulation,
        "POST",
        "/loans/issue",
        role="librarian",
        json={
            "user_id": str(circulation["student"]),
            "book_copy_id": copy["id"],
        },
    )

    assert_status(response, 409)


def test_return_book(circulation):
    loan = issue_book(circulation)

    response = request(
        circulation,
        "POST",
        f"/loans/{loan['id']}/return",
        role="librarian",
        json={"return_condition": "good"},
    )

    assert_status(response, 200)

    result = response.json()

    assert result["loan"]["status"] == "returned"
    assert Decimal(result["fine_amount"]) == 0
    assert result["fine_id"] is None


def test_return_updates_inventory(circulation):
    loan = issue_book(circulation)

    response = request(
        circulation,
        "POST",
        f"/loans/{loan['id']}/return",
        role="librarian",
        json={},
    )

    assert_status(response, 200)

    copy = request(
        circulation,
        "GET",
        f"/book-copies/{loan['book_copy_id']}",
    )

    assert_status(copy, 200)
    assert copy.json()["status"] == "available"


def test_damaged_return(circulation):
    loan = issue_book(circulation)

    response = request(
        circulation,
        "POST",
        f"/loans/{loan['id']}/return",
        role="librarian",
        json={"return_condition": "damaged"},
    )

    assert_status(response, 200)

    copy = request(
        circulation,
        "GET",
        f"/book-copies/{loan['book_copy_id']}",
    )

    assert_status(copy, 200)
    assert copy.json()["status"] == "damaged"


def test_duplicate_return(circulation):
    loan = issue_book(circulation)

    for expected in (200, 409):
        response = request(
            circulation,
            "POST",
            f"/loans/{loan['id']}/return",
            role="librarian",
            json={},
        )

        assert_status(response, expected)


def test_renew_book(circulation):
    loan = issue_book(circulation)

    response = request(
        circulation,
        "POST",
        f"/loans/{loan['id']}/renew",
        role="librarian",
        json={"reason": "Additional study time"},
    )

    assert_status(response, 200)

    result = response.json()

    assert result["renewal_count"] == 1

    old_due = datetime.fromisoformat(loan["due_at"])
    new_due = datetime.fromisoformat(result["due_at"])

    assert new_due - old_due == timedelta(days=7)


def test_renewal_limit(circulation):
    loan = issue_book(circulation)

    for expected in (200, 200, 409):
        response = request(
            circulation,
            "POST",
            f"/loans/{loan['id']}/renew",
            role="librarian",
            json={},
        )

        assert_status(response, expected)


def test_renewal_history(circulation):
    loan = issue_book(circulation)

    response = request(
        circulation,
        "POST",
        f"/loans/{loan['id']}/renew",
        role="librarian",
        json={},
    )

    assert_status(response, 200)

    history = request(
        circulation,
        "GET",
        f"/loans/{loan['id']}/renewals",
        role="student",
    )

    assert_status(history, 200)
    assert len(history.json()) == 1


def make_overdue(circulation, loan):
    loans = TABLES["loans"]

    now = datetime.now(UTC)

    circulation["db"].execute(
        update(loans)
        .where(loans.c.id == loan["id"])
        .values(
            issued_at=now - timedelta(days=20),
            due_at=now - timedelta(days=2, hours=1),
        )
    )

    circulation["db"].commit()


def test_overdue_fine(circulation):
    loan = issue_book(circulation)
    make_overdue(circulation, loan)

    response = request(
        circulation,
        "POST",
        f"/loans/{loan['id']}/return",
        role="librarian",
        json={},
    )

    assert_status(response, 200)

    result = response.json()

    assert result["overdue_days"] == 3
    assert Decimal(result["fine_amount"]) == Decimal("6.00")
    assert result["fine_id"] is not None


def test_overdue_renewal_rejected(circulation):
    loan = issue_book(circulation)
    make_overdue(circulation, loan)

    response = request(
        circulation,
        "POST",
        f"/loans/{loan['id']}/renew",
        role="librarian",
        json={},
    )

    assert_status(response, 409)


def test_overdue_list(circulation):
    loan = issue_book(circulation)
    make_overdue(circulation, loan)

    response = request(
        circulation,
        "GET",
        "/loans/overdue",
    )

    assert_status(response, 200)
    assert response.json()["total"] == 1


def test_my_loans(circulation):
    loan = issue_book(circulation)

    response = request(
        circulation,
        "GET",
        "/loans/my",
        role="student",
    )

    assert_status(response, 200)
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == loan["id"]


def test_cross_university_loan_access(circulation):
    loan = issue_book(circulation)

    response = request(
        circulation,
        "GET",
        f"/loans/{loan['id']}",
        role="foreign_student",
    )

    assert_status(response, 403)


def test_student_cannot_list_all_loans(circulation):
    response = request(
        circulation,
        "GET",
        "/loans",
        role="student",
    )

    assert_status(response, 403)


def test_unauthenticated_loan_access(circulation):
    response = circulation["client"].get("/api/v1/loans/my")

    assert_status(response, 401)
