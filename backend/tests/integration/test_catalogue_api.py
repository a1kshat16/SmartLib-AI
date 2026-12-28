from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from backend.tests.integration import (
    test_management_api as management,
)

context = management.context
request = management.request
assert_status = management.assert_status
TABLES = management.TABLES


def create_author(context, role="librarian"):
    response = request(
        context,
        "POST",
        "/authors",
        role=role,
        json={
            "name": f"Test Author {uuid4().hex[:8]}",
            "nationality": "Indian",
            "birth_date": "1970-01-01",
        },
    )

    assert_status(response, 201)

    return response.json()


def create_publisher(context, role="librarian"):
    response = request(
        context,
        "POST",
        "/publishers",
        role=role,
        json={
            "name": f"Test Publisher {uuid4().hex[:8]}",
            "country": "India",
            "city": "Udaipur",
        },
    )

    assert_status(response, 201)

    return response.json()


def category_payload(context, university_id=None):
    return {
        "name": "Integration Category",
        "code": f"CAT-{uuid4().hex[:8]}",
        "university_id": str(university_id or context["university_a"]),
    }


def create_category(
    context,
    university_id=None,
    role="admin",
    parent_id=None,
):
    payload = category_payload(context, university_id)

    if parent_id:
        payload["parent_id"] = parent_id

    response = request(
        context,
        "POST",
        "/categories",
        role=role,
        json=payload,
    )

    assert_status(response, 201)

    return response.json()


@pytest.mark.parametrize(
    "endpoint",
    ["/authors", "/publishers", "/categories"],
)
def test_unauthenticated_catalogue_denied(context, endpoint):
    response = context["client"].get("/api/v1" + endpoint)

    assert_status(response, 401)


@pytest.mark.parametrize(
    "endpoint",
    ["/authors", "/publishers", "/categories"],
)
def test_student_can_read_catalogue(context, endpoint):
    response = request(
        context,
        "GET",
        endpoint,
        role="student",
    )

    assert_status(response, 200)

    assert "items" in response.json()


def test_librarian_can_create_author(context):
    author = create_author(context)

    assert author["nationality"] == "Indian"
    assert author["birth_date"] == "1970-01-01"


def test_student_cannot_create_author(context):
    response = request(
        context,
        "POST",
        "/authors",
        role="student",
        json={"name": "Unauthorized Author"},
    )

    assert_status(response, 403)


def test_author_details(context):
    author = create_author(context)

    response = request(
        context,
        "GET",
        f"/authors/{author['id']}",
        role="student",
    )

    assert_status(response, 200)

    assert response.json()["id"] == author["id"]


def test_author_not_found(context):
    response = request(
        context,
        "GET",
        f"/authors/{uuid4()}",
    )

    assert_status(response, 404)


def test_author_search(context):
    author = create_author(context)

    response = request(
        context,
        "GET",
        "/authors",
        params={"search": author["name"]},
    )

    assert_status(response, 200)

    assert any(item["id"] == author["id"] for item in response.json()["items"])


def test_author_pagination(context):
    response = request(
        context,
        "GET",
        "/authors?page=1&page_size=2",
    )

    assert_status(response, 200)

    data = response.json()

    assert len(data["items"]) <= 2
    assert data["page"] == 1
    assert data["page_size"] == 2


def test_librarian_cannot_update_shared_author(context):
    author = create_author(context)

    response = request(
        context,
        "PATCH",
        f"/authors/{author['id']}",
        role="librarian",
        json={"name": "Unauthorized Update"},
    )

    assert_status(response, 403)


def test_super_admin_can_update_author(context):
    author = create_author(context)

    response = request(
        context,
        "PATCH",
        f"/authors/{author['id']}",
        role="super_admin",
        json={"name": "Updated Author"},
    )

    assert_status(response, 200)

    assert response.json()["name"] == "Updated Author"


def test_null_author_name_rejected(context):
    author = create_author(context)

    response = request(
        context,
        "PATCH",
        f"/authors/{author['id']}",
        role="super_admin",
        json={"name": None},
    )

    assert_status(response, 400)


def test_librarian_can_create_publisher(context):
    publisher = create_publisher(context)

    assert publisher["country"] == "India"


def test_student_cannot_create_publisher(context):
    response = request(
        context,
        "POST",
        "/publishers",
        role="student",
        json={"name": "Unauthorized Publisher"},
    )

    assert_status(response, 403)


def test_publisher_details(context):
    publisher = create_publisher(context)

    response = request(
        context,
        "GET",
        f"/publishers/{publisher['id']}",
    )

    assert_status(response, 200)

    assert response.json()["id"] == publisher["id"]


def test_admin_cannot_update_shared_publisher(context):
    publisher = create_publisher(context)

    response = request(
        context,
        "PATCH",
        f"/publishers/{publisher['id']}",
        json={"city": "Jodhpur"},
    )

    assert_status(response, 403)


def test_super_admin_can_update_publisher(context):
    publisher = create_publisher(context)

    response = request(
        context,
        "PATCH",
        f"/publishers/{publisher['id']}",
        role="super_admin",
        json={"city": "Jodhpur"},
    )

    assert_status(response, 200)

    assert response.json()["city"] == "Jodhpur"


def test_admin_can_create_category(context):
    category = create_category(context)

    assert category["university_id"] == str(context["university_a"])

    assert category["is_active"] is True


def test_category_code_normalization(context):
    payload = category_payload(context)
    payload["code"] = "machine-learning"

    response = request(
        context,
        "POST",
        "/categories",
        json=payload,
    )

    assert_status(response, 201)

    assert response.json()["code"] == "MACHINE-LEARNING"


def test_student_cannot_create_category(context):
    response = request(
        context,
        "POST",
        "/categories",
        role="student",
        json=category_payload(context),
    )

    assert_status(response, 403)


def test_duplicate_category_code_denied(context):
    payload = category_payload(context)

    first = request(
        context,
        "POST",
        "/categories",
        json=payload,
    )

    assert_status(first, 201)

    second = request(
        context,
        "POST",
        "/categories",
        json=payload,
    )

    assert_status(second, 409)


def test_category_cross_university_create_denied(context):
    response = request(
        context,
        "POST",
        "/categories",
        json=category_payload(
            context,
            context["university_b"],
        ),
    )

    assert_status(response, 403)


def test_category_cross_university_read_denied(context):
    category = create_category(
        context,
        university_id=context["university_b"],
        role="super_admin",
    )

    response = request(
        context,
        "GET",
        f"/categories/{category['id']}",
    )

    assert_status(response, 403)


def test_category_cross_university_update_denied(context):
    category = create_category(
        context,
        university_id=context["university_b"],
        role="super_admin",
    )

    response = request(
        context,
        "PATCH",
        f"/categories/{category['id']}",
        json={"name": "Unauthorized Update"},
    )

    assert_status(response, 403)


def test_category_list_tenant_isolation(context):
    local = create_category(context)

    foreign = create_category(
        context,
        university_id=context["university_b"],
        role="super_admin",
    )

    response = request(
        context,
        "GET",
        "/categories?page_size=100",
        role="student",
    )

    assert_status(response, 200)

    items = response.json()["items"]
    identifiers = {item["id"] for item in items}

    assert local["id"] in identifiers
    assert foreign["id"] not in identifiers

    assert all(item["university_id"] == str(context["university_a"]) for item in items)


def test_category_hierarchy(context):
    parent = create_category(context)

    child = create_category(
        context,
        parent_id=parent["id"],
    )

    assert child["parent_id"] == parent["id"]


def test_foreign_parent_category_rejected(context):
    parent = create_category(
        context,
        university_id=context["university_b"],
        role="super_admin",
    )

    payload = category_payload(context)
    payload["parent_id"] = parent["id"]

    response = request(
        context,
        "POST",
        "/categories",
        json=payload,
    )

    assert_status(response, 400)


def test_admin_can_update_category(context):
    category = create_category(context)

    response = request(
        context,
        "PATCH",
        f"/categories/{category['id']}",
        json={"name": "Updated Category"},
    )

    assert_status(response, 200)

    assert response.json()["name"] == "Updated Category"


def test_category_reparenting_rejected(context):
    category = create_category(context)

    response = request(
        context,
        "PATCH",
        f"/categories/{category['id']}",
        json={"parent_id": str(uuid4())},
    )

    assert_status(response, 422)


def test_category_ownership_change_rejected(context):
    category = create_category(context)

    response = request(
        context,
        "PATCH",
        f"/categories/{category['id']}",
        json={"university_id": str(context["university_b"])},
    )

    assert_status(response, 422)


@pytest.mark.parametrize(
    "endpoint",
    ["/authors", "/publishers", "/categories"],
)
def test_invalid_pagination_rejected(context, endpoint):
    response = request(
        context,
        "GET",
        endpoint + "?page_size=101",
    )

    assert_status(response, 422)


def test_category_creation_audit(context):
    category = create_category(context)

    audit = TABLES["audit_logs"]

    entity_id = (
        UUID(category["id"])
        if audit.c.entity_id.type.python_type is UUID
        else category["id"]
    )

    record = (
        context["db"]
        .execute(
            select(audit).where(
                audit.c.action == "category.create",
                audit.c.entity_id == entity_id,
            )
        )
        .mappings()
        .first()
    )

    assert record is not None
    assert record["actor_id"] == context["admin"]
    assert record["university_id"] == context["university_a"]
    assert record["is_successful"] is True
