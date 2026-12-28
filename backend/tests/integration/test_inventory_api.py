from uuid import UUID, uuid4

import pytest
from sqlalchemy import insert, select, update

from backend.tests.integration import test_management_api as management

context = management.context
request = management.request
assert_status = management.assert_status
TABLES = management.TABLES


def create_library(context, university_id=None):
    university_id = university_id or context["university_a"]
    suffix = uuid4().hex[:10]

    return context["db"].scalar(
        insert(TABLES["libraries"])
        .values(
            university_id=university_id,
            name=f"Inventory Library {suffix}",
            code=f"INV-{suffix}",
            is_active=True,
            is_central=False,
        )
        .returning(TABLES["libraries"].c.id)
    )


def create_book(context, university_id=None):
    university_id = university_id or context["university_a"]

    return context["db"].scalar(
        insert(TABLES["books"])
        .values(
            university_id=university_id,
            title=f"Inventory Book {uuid4().hex[:10]}",
            language="English",
            is_active=True,
            is_reference_only=False,
        )
        .returning(TABLES["books"].c.id)
    )


@pytest.fixture
def inventory(context):
    library_id = create_library(context)
    book_id = create_book(context)

    foreign_library_id = create_library(
        context,
        context["university_b"],
    )

    foreign_book_id = create_book(
        context,
        context["university_b"],
    )

    context["db"].commit()

    return {
        **context,
        "library_id": library_id,
        "book_id": book_id,
        "foreign_library_id": foreign_library_id,
        "foreign_book_id": foreign_book_id,
    }


def shelf_payload(inventory, **changes):
    payload = {
        "library_id": str(inventory["library_id"]),
        "code": f"SH-{uuid4().hex[:10]}",
        "name": "Inventory Test Shelf",
        "floor": "1",
        "section": "Computer Science",
        "rack": "A1",
    }

    payload.update(changes)
    return payload


def copy_payload(inventory, **changes):
    payload = {
        "book_id": str(inventory["book_id"]),
        "library_id": str(inventory["library_id"]),
        "accession_number": f"ACC-{uuid4().hex[:12]}",
        "acquisition_type": "purchase",
        "purchase_price": "599.50",
        "currency": "INR",
        "condition": "good",
    }

    payload.update(changes)
    return payload


def create_shelf(inventory, role="librarian", **changes):
    response = request(
        inventory,
        "POST",
        "/shelves",
        role=role,
        json=shelf_payload(inventory, **changes),
    )

    assert_status(response, 201)
    return response.json()


def create_copy(inventory, role="librarian", **changes):
    response = request(
        inventory,
        "POST",
        "/book-copies",
        role=role,
        json=copy_payload(inventory, **changes),
    )

    assert_status(response, 201)
    return response.json()


def test_inventory_requires_authentication(inventory):
    response = inventory["client"].get("/api/v1/book-copies")
    assert_status(response, 401)


def test_librarian_creates_shelf(inventory):
    shelf = create_shelf(inventory)
    assert shelf["is_active"] is True
    assert shelf["library_id"] == str(inventory["library_id"])


def test_student_cannot_create_shelf(inventory):
    response = request(
        inventory,
        "POST",
        "/shelves",
        role="student",
        json=shelf_payload(inventory),
    )
    assert_status(response, 403)


def test_duplicate_shelf_code(inventory):
    shelf = create_shelf(inventory)

    response = request(
        inventory,
        "POST",
        "/shelves",
        role="librarian",
        json=shelf_payload(inventory, code=shelf["code"]),
    )
    assert_status(response, 409)


def test_cross_university_shelf_creation(inventory):
    response = request(
        inventory,
        "POST",
        "/shelves",
        role="librarian",
        json=shelf_payload(
            inventory,
            library_id=str(inventory["foreign_library_id"]),
        ),
    )
    assert_status(response, 403)


def test_student_reads_shelf(inventory):
    shelf = create_shelf(inventory)

    response = request(
        inventory,
        "GET",
        f"/shelves/{shelf['id']}",
        role="student",
    )
    assert_status(response, 200)


def test_shelf_not_found(inventory):
    response = request(
        inventory,
        "GET",
        f"/shelves/{uuid4()}",
    )
    assert_status(response, 404)


def test_shelf_update(inventory):
    shelf = create_shelf(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/shelves/{shelf['id']}",
        role="librarian",
        json={"name": "Updated Shelf"},
    )
    assert_status(response, 200)
    assert response.json()["name"] == "Updated Shelf"


def test_shelf_null_name_rejected(inventory):
    shelf = create_shelf(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/shelves/{shelf['id']}",
        role="librarian",
        json={"name": None},
    )
    assert_status(response, 400)


def test_shelf_search(inventory):
    shelf = create_shelf(inventory)

    response = request(
        inventory,
        "GET",
        "/shelves",
        params={"search": shelf["code"]},
    )
    assert_status(response, 200)
    assert response.json()["total"] == 1


def test_deactivate_empty_shelf(inventory):
    shelf = create_shelf(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/shelves/{shelf['id']}/status",
        role="librarian",
        json={"is_active": False},
    )
    assert_status(response, 200)
    assert response.json()["is_active"] is False


def test_reactivate_shelf(inventory):
    shelf = create_shelf(inventory)

    for status in [False, True]:
        response = request(
            inventory,
            "PATCH",
            f"/shelves/{shelf['id']}/status",
            role="librarian",
            json={"is_active": status},
        )
        assert_status(response, 200)
        assert response.json()["is_active"] is status


def test_register_book_copy(inventory):
    copy = create_copy(inventory)
    assert copy["status"] == "available"
    assert copy["currency"] == "INR"
    assert copy["book_id"] == str(inventory["book_id"])


def test_automatic_barcode(inventory):
    copy = create_copy(inventory)
    assert copy["barcode"] == copy["accession_number"]


def test_register_copy_on_shelf(inventory):
    shelf = create_shelf(inventory)
    copy = create_copy(inventory, shelf_id=shelf["id"])
    assert copy["shelf_id"] == shelf["id"]


def test_student_cannot_register_copy(inventory):
    response = request(
        inventory,
        "POST",
        "/book-copies",
        role="student",
        json=copy_payload(inventory),
    )
    assert_status(response, 403)


@pytest.mark.parametrize("field", ["barcode", "accession_number"])
def test_duplicate_copy_identifier(inventory, field):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "POST",
        "/book-copies",
        role="librarian",
        json=copy_payload(
            inventory,
            **{field: copy[field]},
        ),
    )
    assert_status(response, 409)


def test_foreign_book_rejected(inventory):
    response = request(
        inventory,
        "POST",
        "/book-copies",
        role="librarian",
        json=copy_payload(
            inventory,
            book_id=str(inventory["foreign_book_id"]),
        ),
    )
    assert_status(response, 400)


def test_foreign_library_rejected(inventory):
    response = request(
        inventory,
        "POST",
        "/book-copies",
        role="librarian",
        json=copy_payload(
            inventory,
            library_id=str(inventory["foreign_library_id"]),
        ),
    )
    assert_status(response, 403)


def test_inactive_shelf_rejected(inventory):
    shelf = create_shelf(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/shelves/{shelf['id']}/status",
        role="librarian",
        json={"is_active": False},
    )
    assert_status(response, 200)

    response = request(
        inventory,
        "POST",
        "/book-copies",
        role="librarian",
        json=copy_payload(inventory, shelf_id=shelf["id"]),
    )
    assert_status(response, 400)


def test_cannot_deactivate_occupied_shelf(inventory):
    shelf = create_shelf(inventory)
    create_copy(inventory, shelf_id=shelf["id"])

    response = request(
        inventory,
        "PATCH",
        f"/shelves/{shelf['id']}/status",
        role="librarian",
        json={"is_active": False},
    )
    assert_status(response, 409)


def test_copy_details(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        f"/book-copies/{copy['id']}",
        role="student",
    )
    assert_status(response, 200)
    assert response.json()["id"] == copy["id"]


def test_copy_not_found(inventory):
    response = request(
        inventory,
        "GET",
        f"/book-copies/{uuid4()}",
    )
    assert_status(response, 404)


@pytest.mark.parametrize(
    ("endpoint", "field"),
    [
        ("barcode", "barcode"),
        ("accession", "accession_number"),
    ],
)
def test_copy_identifier_lookup(inventory, endpoint, field):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        f"/book-copies/{endpoint}/{copy[field].lower()}",
        role="student",
    )
    assert_status(response, 200)
    assert response.json()["id"] == copy["id"]


def test_copy_metadata_update(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/book-copies/{copy['id']}",
        role="librarian",
        json={
            "supplier": "Academic Book Supplier",
            "purchase_price": "750.00",
            "acquisition_date": "2025-01-01",
        },
    )
    assert_status(response, 200)
    assert response.json()["supplier"] == "Academic Book Supplier"


def test_student_cannot_update_copy(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/book-copies/{copy['id']}",
        role="student",
        json={"condition": "damaged"},
    )
    assert_status(response, 403)


@pytest.mark.parametrize(
    "status",
    ["damaged", "lost", "maintenance", "available"],
)
def test_manual_copy_status(inventory, status):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/book-copies/{copy['id']}/status",
        role="librarian",
        json={
            "status": status,
            "reason": "Inventory verification",
        },
    )
    assert_status(response, 200)
    assert response.json()["status"] == status


@pytest.mark.parametrize(
    "status",
    ["issued", "reserved", "in_transit"],
)
def test_protected_status_rejected(inventory, status):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/book-copies/{copy['id']}/status",
        role="librarian",
        json={
            "status": status,
            "reason": "Invalid transition",
        },
    )
    assert_status(response, 422)


def test_allocated_copy_status_protected(inventory):
    copy = create_copy(inventory)

    inventory["db"].execute(
        update(TABLES["book_copies"])
        .where(TABLES["book_copies"].c.id == UUID(copy["id"]))
        .values(status="issued")
    )
    inventory["db"].commit()

    response = request(
        inventory,
        "PATCH",
        f"/book-copies/{copy['id']}/status",
        role="librarian",
        json={
            "status": "available",
            "reason": "Unauthorized release",
        },
    )
    assert_status(response, 409)


def test_copy_relocation(inventory):
    shelf = create_shelf(inventory)
    copy = create_copy(inventory)

    response = request(
        inventory,
        "PATCH",
        f"/book-copies/{copy['id']}/location",
        role="librarian",
        json={"shelf_id": shelf["id"]},
    )
    assert_status(response, 200)
    assert response.json()["shelf_id"] == shelf["id"]


def test_remove_shelf_assignment(inventory):
    shelf = create_shelf(inventory)
    copy = create_copy(inventory, shelf_id=shelf["id"])

    response = request(
        inventory,
        "PATCH",
        f"/book-copies/{copy['id']}/location",
        role="librarian",
        json={"shelf_id": None},
    )
    assert_status(response, 200)
    assert response.json()["shelf_id"] is None


def test_inventory_inspection(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "POST",
        f"/book-copies/{copy['id']}/inspect",
        role="librarian",
        json={
            "condition": "excellent",
            "notes": "Physical verification completed",
        },
    )
    assert_status(response, 200)
    assert response.json()["condition"] == "excellent"
    assert response.json()["last_inventory_check"] is not None


def test_copy_search(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        "/book-copies",
        params={"search": copy["accession_number"]},
    )
    assert_status(response, 200)
    assert response.json()["total"] == 1


def test_copy_pagination(inventory):
    for _ in range(3):
        create_copy(inventory)

    response = request(
        inventory,
        "GET",
        "/book-copies",
        params={
            "library_id": str(inventory["library_id"]),
            "page": 1,
            "page_size": 2,
        },
    )
    assert_status(response, 200)
    assert response.json()["total"] == 3
    assert len(response.json()["items"]) == 2
    assert response.json()["total_pages"] == 2


def test_cross_university_copy_access(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        f"/book-copies/{copy['id']}",
        role="foreign_student",
    )
    assert_status(response, 403)


def test_cross_university_shelf_access(inventory):
    shelf = create_shelf(inventory)

    response = request(
        inventory,
        "GET",
        f"/shelves/{shelf['id']}",
        role="foreign_student",
    )
    assert_status(response, 403)


def test_inventory_tenant_isolation(inventory):
    create_copy(inventory)

    response = request(
        inventory,
        "GET",
        "/book-copies",
        role="foreign_student",
    )
    assert_status(response, 200)
    assert response.json()["total"] == 0


def test_book_availability_after_registration(inventory):
    create_copy(inventory)
    create_copy(inventory)

    response = request(
        inventory,
        "GET",
        f"/books/{inventory['book_id']}/availability",
    )
    assert_status(response, 200)
    assert response.json()["total_copies"] == 2
    assert response.json()["available"] == 2


def test_book_archive_with_existing_copy(inventory):
    create_copy(inventory)

    response = request(
        inventory,
        "DELETE",
        f"/books/{inventory['book_id']}",
        role="librarian",
    )
    assert_status(response, 409)


def test_inventory_audit_record(inventory):
    copy = create_copy(inventory)
    audit = TABLES["audit_logs"]

    entity_id = (
        UUID(copy["id"]) if audit.c.entity_id.type.python_type is UUID else copy["id"]
    )

    row = (
        inventory["db"]
        .execute(
            select(audit).where(
                audit.c.action == "book_copy.create",
                audit.c.entity_id == entity_id,
            )
        )
        .mappings()
        .one()
    )

    assert row["actor_id"] == inventory["librarian"]
    assert row["university_id"] == inventory["university_a"]
    assert row["is_successful"] is True
