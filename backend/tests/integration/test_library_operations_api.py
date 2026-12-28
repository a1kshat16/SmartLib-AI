from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, update

from backend.tests.integration import test_circulation_api as circ
from backend.tests.integration import test_inventory_api as inv

context = circ.context
inventory = circ.inventory
circulation = circ.circulation
request = circ.request
assert_status = circ.assert_status
create_copy = circ.create_copy
issue_book = circ.issue_book
TABLES = circ.TABLES


@pytest.fixture
def operations(circulation):
    db = circulation["db"]
    users = TABLES["users"]
    for name in ("second", "third"):
        username = f"it_{name}_{uuid4().hex[:10]}"
        user_id = db.scalar(
            users.insert()
            .values(
                university_id=circulation["university_a"],
                full_name=f"Test {name}",
                username=username,
                email=f"{username}@example.com",
                password_hash="not-a-real-password",
                status="active",
                is_verified=True,
            )
            .returning(users.c.id)
        )
        db.execute(
            TABLES["user_roles"]
            .insert()
            .values(user_id=user_id, role_id=circulation["student_role_id"])
        )
        circulation[name] = user_id
    circulation["destination"] = inv.create_library(circulation)
    db.commit()
    return circulation


def reserve(ctx, role="student", expected=201, **changes):
    payload = {
        "book_id": str(ctx["book_id"]),
        "library_id": str(ctx["library_id"]),
        **changes,
    }
    response = request(ctx, "POST", "/reservations", role=role, json=payload)
    assert_status(response, expected)
    return response.json()


def get_reservation(ctx, identifier, role="student"):
    response = request(ctx, "GET", f"/reservations/{identifier}", role=role)
    assert_status(response, 200)
    return response.json()


def checkout(ctx, copy, borrower, expected=201):
    response = request(
        ctx,
        "POST",
        "/loans/issue",
        role="librarian",
        json={"book_copy_id": copy["id"], "user_id": str(ctx[borrower])},
    )
    assert_status(response, expected)
    return response.json()


def return_loan(ctx, loan, condition="good"):
    response = request(
        ctx,
        "POST",
        f"/loans/{loan['id']}/return",
        role="librarian",
        json={"return_condition": condition},
    )
    assert_status(response, 200)
    return response.json()


def test_ready_reservation_and_collection(operations):
    copy = create_copy(operations)
    item = reserve(operations)
    assert item["status"] == "ready"
    assert item["allocated_copy_id"] == copy["id"]
    assert datetime.fromisoformat(item["expires_at"]) - datetime.fromisoformat(
        item["ready_at"]
    ) == timedelta(hours=48)
    assert operations["db"].scalar(
        select(TABLES["notifications"].c.id).where(
            TABLES["notifications"].c.deduplication_key
            == f"reservation-ready:{item['id']}"
        )
    )
    checkout(operations, copy, "second", 409)
    checkout(operations, copy, "student")
    assert get_reservation(operations, item["id"])["status"] == "fulfilled"


def test_fifo_on_return_and_cancel(operations):
    copy = create_copy(operations)
    loan = checkout(operations, copy, "third")
    a = reserve(operations)
    b = reserve(operations, "second")
    assert a["status"] == b["status"] == "pending"
    return_loan(operations, loan)
    assert get_reservation(operations, a["id"])["status"] == "ready"
    assert get_reservation(operations, b["id"], "second")["status"] == "pending"
    response = request(
        operations, "POST", f"/reservations/{a['id']}/cancel", role="student"
    )
    assert_status(response, 200)
    assert response.json()["status"] == "cancelled"
    assert (
        get_reservation(operations, b["id"], "second")["allocated_copy_id"]
        == copy["id"]
    )


def test_expiry_and_reallocation(operations):
    create_copy(operations)
    a = reserve(operations)
    b = reserve(operations, "second")
    table = TABLES["reservations"]
    operations["db"].execute(
        update(table)
        .where(table.c.id == UUID(a["id"]))
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=10))
    )
    operations["db"].commit()
    response = request(
        operations,
        "POST",
        "/reservations/refresh",
        role="librarian",
        params={
            "book_id": str(operations["book_id"]),
            "library_id": str(operations["library_id"]),
        },
    )
    assert_status(response, 200)
    assert response.json()["expired"] == response.json()["allocated"] == 1
    assert get_reservation(operations, a["id"])["status"] == "expired"
    assert get_reservation(operations, b["id"], "second")["status"] == "ready"


def test_new_copy_allocates_waiting_reservation(operations):
    item = reserve(operations)
    assert item["status"] == "pending"
    copy = create_copy(operations)
    assert copy["status"] == "reserved"
    assert get_reservation(operations, item["id"])["allocated_copy_id"] == copy["id"]


def test_duplicate_reservation(operations):
    reserve(operations)
    reserve(operations, expected=409)


def test_cross_university_reservation_denied(operations):
    reserve(
        operations,
        expected=403,
        book_id=str(operations["foreign_book_id"]),
        library_id=str(operations["foreign_library_id"]),
    )


def test_student_cannot_reserve_for_other_user(operations):
    reserve(operations, expected=403, user_id=str(operations["second"]))


def test_other_student_cannot_read_or_cancel(operations):
    item = reserve(operations)
    assert_status(
        request(operations, "GET", f"/reservations/{item['id']}", role="second"), 403
    )
    assert_status(
        request(
            operations, "POST", f"/reservations/{item['id']}/cancel", role="second"
        ),
        403,
    )


def test_own_reservation_list(operations):
    reserve(operations)
    reserve(operations, "second")
    r = request(operations, "GET", "/reservations/my", role="student")
    assert_status(r, 200)
    assert r.json()["total"] == 1
    assert_status(request(operations, "GET", "/reservations", role="student"), 403)


def test_reservation_blocks_renewal(operations):
    loan = issue_book(operations)
    reserve(operations, "second")
    r = request(
        operations, "POST", f"/loans/{loan['id']}/renew", role="librarian", json={}
    )
    assert_status(r, 409)


def test_other_library_queue_does_not_block_issue(operations):
    copy = create_copy(operations)
    reserve(operations, "second", library_id=str(operations["destination"]))
    checkout(operations, copy, "student")


def test_another_available_copy_can_be_issued(operations):
    create_copy(operations)
    copy = create_copy(operations)
    item = reserve(operations)
    if item["allocated_copy_id"] == copy["id"]:
        response = request(
            operations,
            "GET",
            "/book-copies",
            params={"status": "available", "book_id": str(operations["book_id"])},
        )
        assert_status(response, 200)
        copy = response.json()["items"][0]
    checkout(operations, copy, "second")


def create_fine(ctx):
    loan = issue_book(ctx)
    circ.make_overdue(ctx, loan)
    returned = return_loan(ctx, loan)
    return returned["fine_id"]


def payment(ctx, identifier, amount="2.00", expected=200, **changes):
    payload = {
        "request_id": str(uuid4()),
        "amount": amount,
        "payment_method": "cash",
        **changes,
    }
    r = request(
        ctx, "POST", f"/fines/{identifier}/payments", role="librarian", json=payload
    )
    assert_status(r, expected)
    return r.json()


def test_partial_payment_and_waiver(operations):
    identifier = create_fine(operations)
    paid = payment(operations, identifier)
    assert paid["fine"]["status"] == "partially_paid"
    assert Decimal(paid["fine"]["outstanding_amount"]) == Decimal("4.00")
    r = request(
        operations,
        "POST",
        f"/fines/{identifier}/waive",
        role="librarian",
        json={"amount": "4.00", "reason": "Approved adjustment"},
    )
    assert_status(r, 200)
    assert r.json()["status"] == "paid"
    assert Decimal(r.json()["outstanding_amount"]) == 0


def test_payment_idempotency(operations):
    identifier = create_fine(operations)
    key = str(uuid4())
    a = payment(operations, identifier, request_id=key)
    b = payment(operations, identifier, request_id=key)
    assert a["payment"]["id"] == b["payment"]["id"]
    assert Decimal(b["fine"]["paid_amount"]) == Decimal("2.00")
    payment(operations, identifier, amount="3.00", request_id=key, expected=409)


def test_payment_overbalance(operations):
    identifier = create_fine(operations)
    payment(operations, identifier, amount="7.00", expected=409)
    r = request(operations, "GET", f"/fines/{identifier}", role="student")
    assert_status(r, 200)
    assert Decimal(r.json()["paid_amount"]) == 0


def test_full_waiver(operations):
    identifier = create_fine(operations)
    r = request(
        operations,
        "POST",
        f"/fines/{identifier}/waive",
        role="librarian",
        json={"amount": "6.00", "reason": "Approved waiver"},
    )
    assert_status(r, 200)
    assert r.json()["status"] == "waived"


def test_payment_history_and_ownership(operations):
    identifier = create_fine(operations)
    payment(operations, identifier)
    r = request(operations, "GET", f"/fines/{identifier}/payments", role="student")
    assert_status(r, 200)
    assert r.json()["total"] == 1
    assert_status(
        request(operations, "GET", f"/fines/{identifier}", role="second"), 403
    )
    assert_status(
        request(operations, "GET", f"/fines/{identifier}", role="foreign_student"), 403
    )


def test_student_cannot_settle_fine(operations):
    identifier = create_fine(operations)
    r = request(
        operations,
        "POST",
        f"/fines/{identifier}/payments",
        role="student",
        json={"request_id": str(uuid4()), "amount": "1.00", "payment_method": "cash"},
    )
    assert_status(r, 403)


def test_lost_book_assessment(operations):
    loan = issue_book(operations)
    path = f"/loans/{loan['id']}/lost"
    payload = {"amount": "599.50", "reason": "Replacement assessment"}
    r = request(operations, "POST", path, role="librarian", json=payload)
    assert_status(r, 200)
    assert r.json()["loan"]["status"] == "lost"
    assert r.json()["fine"]["fine_type"] == "lost_book"
    copy = request(operations, "GET", f"/book-copies/{loan['book_copy_id']}")
    assert copy.json()["status"] == "lost"
    assert_status(
        request(operations, "POST", path, role="librarian", json=payload), 409
    )


def test_damage_assessment(operations):
    loan = issue_book(operations)
    return_loan(operations, loan, "damaged")
    path = f"/loans/{loan['id']}/damage-fine"
    payload = {"amount": "50.00", "reason": "Damage assessment"}
    r = request(operations, "POST", path, role="librarian", json=payload)
    assert_status(r, 200)
    assert r.json()["fine"]["fine_type"] == "damaged_book"
    assert_status(
        request(operations, "POST", path, role="librarian", json=payload), 409
    )


def transfer(ctx, copy, expected=201, **changes):
    r = request(
        ctx,
        "POST",
        "/book-transfers",
        role="librarian",
        json={
            "book_copy_id": copy["id"],
            "destination_library_id": str(ctx["destination"]),
            "reason": "Rebalance stock",
            **changes,
        },
    )
    assert_status(r, expected)
    return r.json()


def action(ctx, identifier, event, expected=200, **payload):
    r = request(
        ctx,
        "POST",
        f"/book-transfers/{identifier}/{event}",
        role="librarian",
        json=payload,
    )
    assert_status(r, expected)
    return r.json()


def test_transfer_lifecycle(operations):
    copy = create_copy(operations)
    item = transfer(operations, copy)
    assert item["status"] == "requested"
    transfer(operations, copy, expected=409)
    checkout(operations, copy, "student", 409)
    action(operations, item["id"], "dispatch", 409)
    assert action(operations, item["id"], "approve")["status"] == "approved"
    assert action(operations, item["id"], "dispatch")["status"] == "in_transit"
    assert action(operations, item["id"], "receive")["status"] == "received"
    r = request(operations, "GET", f"/book-copies/{copy['id']}")
    assert_status(r, 200)
    assert r.json()["library_id"] == str(operations["destination"])
    assert r.json()["status"] == "available"


def test_transfer_destination_waitlist(operations):
    copy = create_copy(operations)
    item = transfer(operations, copy)
    reservation = reserve(operations, library_id=str(operations["destination"]))
    assert reservation["status"] == "pending"
    action(operations, item["id"], "approve")
    action(operations, item["id"], "dispatch")
    action(operations, item["id"], "receive")
    assert (
        get_reservation(operations, reservation["id"])["allocated_copy_id"]
        == copy["id"]
    )


def test_cancel_transfer_allocates_waitlist(operations):
    copy = create_copy(operations)
    item = transfer(operations, copy)
    reservation = reserve(operations)
    assert reservation["status"] == "pending"
    assert action(operations, item["id"], "cancel")["status"] == "cancelled"
    assert get_reservation(operations, reservation["id"])["status"] == "ready"


def test_cross_university_transfer_denied(operations):
    copy = create_copy(operations)
    transfer(
        operations,
        copy,
        403,
        destination_library_id=str(operations["foreign_library_id"]),
    )


def test_reserved_copy_transfer_denied(operations):
    copy = create_copy(operations)
    reserve(operations)
    transfer(operations, copy, 409)


def test_fuzzy_search_and_tenant_scope(operations):
    copy = create_copy(operations)
    books = TABLES["books"]
    operations["db"].execute(
        update(books)
        .where(books.c.id.in_([operations["book_id"], operations["foreign_book_id"]]))
        .values(title="Machine Learning Essentials")
    )
    operations["db"].commit()
    r = request(
        operations,
        "GET",
        "/search/books",
        role="student",
        params={"q": "Machin Learning", "available_only": True},
    )
    assert_status(r, 200)
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["id"] == str(operations["book_id"])
    assert r.json()["items"][0]["available_copies"] == 1
    transfer(operations, copy)
    r = request(
        operations,
        "GET",
        "/search/books",
        role="student",
        params={"available_only": True},
    )
    assert_status(r, 200)
    assert r.json()["total"] == 0


def test_foreign_library_search_denied(operations):
    r = request(
        operations,
        "GET",
        "/search/books",
        role="student",
        params={"library_id": str(operations["foreign_library_id"])},
    )
    assert_status(r, 403)


def test_search_available_and_transfer_pending_count(operations):
    copy = create_copy(operations)
    params = {"library_id": str(operations["library_id"]), "available_only": True}
    r = request(operations, "GET", "/search/books", role="student", params=params)
    assert_status(r, 200)
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["available_copies"] == 1
    transfer(operations, copy)
    r = request(operations, "GET", "/search/books", role="student", params=params)
    assert_status(r, 200)
    assert r.json()["total"] == 0
    r = request(operations, "GET", f"/books/{operations['book_id']}/availability")
    assert_status(r, 200)
    assert r.json()["available"] == 0
    assert r.json()["transfer_pending"] == 1
