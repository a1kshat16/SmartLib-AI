from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

import backend.app.models  # noqa: F401
from backend.app.core.security import create_access_token
from backend.app.database.base import Base
from backend.app.database.session import engine, get_db
from backend.app.main import app

TABLES = Base.metadata.tables
PREFIX = "/api/v1"


@pytest.fixture
def context():
    connection = engine.connect()
    transaction = connection.begin()

    db = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )

    try:
        db.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))

        suffix = uuid4().hex[:10]

        universities = TABLES["universities"]
        users = TABLES["users"]
        roles = TABLES["roles"]
        assignments = TABLES["user_roles"]

        def create_university(label):
            return db.execute(
                universities.insert()
                .values(
                    name=f"Integration University {label}",
                    code=f"IT-{label}-{suffix}",
                    country="India",
                    is_active=True,
                )
                .returning(universities.c.id)
            ).scalar_one()

        university_a = create_university("A")
        university_b = create_university("B")

        def create_user(label, role, university_id):
            username = f"it_{label}_{suffix}"

            user_id = db.execute(
                users.insert()
                .values(
                    full_name=f"Integration User {label}",
                    username=username,
                    email=f"{username}@example.com",
                    password_hash="test-only-not-a-valid-password-hash",
                    university_id=university_id,
                    status="active",
                    is_verified=True,
                )
                .returning(users.c.id)
            ).scalar_one()

            role_id = db.scalar(select(roles.c.id).where(roles.c.code == role))

            assert role_id is not None

            db.execute(
                assignments.insert().values(
                    user_id=user_id,
                    role_id=role_id,
                )
            )

            return user_id

        super_admin = create_user(
            "super",
            "super_admin",
            university_a,
        )

        admin = create_user(
            "admin",
            "university_admin",
            university_a,
        )

        librarian = create_user(
            "librarian",
            "librarian",
            university_a,
        )

        student = create_user(
            "student",
            "student",
            university_a,
        )

        foreign_student = create_user(
            "foreign",
            "student",
            university_b,
        )

        db.commit()

        def override_db():
            try:
                yield db
            except Exception:  # noqa: BLE001
                db.rollback()
                raise

        app.dependency_overrides[get_db] = override_db

        with TestClient(app) as client:
            yield {
                "client": client,
                "db": db,
                "suffix": suffix,
                "university_a": university_a,
                "university_b": university_b,
                "super_admin": super_admin,
                "admin": admin,
                "librarian": librarian,
                "student": student,
                "foreign_student": foreign_student,
            }

    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()

        if transaction.is_active:
            transaction.rollback()

        connection.close()


def headers(context, role="admin"):
    token = create_access_token(str(context[role]))

    return {"Authorization": f"Bearer {token}"}


def request(context, method, path, role="admin", **kwargs):
    return context["client"].request(
        method,
        PREFIX + path,
        headers=headers(context, role),
        **kwargs,
    )


def assert_status(response, expected):
    assert response.status_code == expected, response.text


def user_payload(context):
    suffix = uuid4().hex[:10]

    return {
        "full_name": "New Integration Student",
        "username": f"student_{suffix}",
        "email": f"student_{suffix}@example.com",
        "password": "Integration-Test-Password123!",
        "university_id": str(context["university_a"]),
        "role": "student",
    }


def create_college(context, university_id=None):
    payload = {
        "name": "Integration Engineering College",
        "code": f"COL-{uuid4().hex[:8]}",
        "university_id": str(university_id or context["university_a"]),
    }

    response = request(
        context,
        "POST",
        "/colleges",
        role="super_admin",
        json=payload,
    )

    assert_status(response, 201)

    return response.json()


def test_unauthenticated_management_denied(context):
    response = context["client"].get(PREFIX + "/users")

    assert_status(response, 401)


def test_admin_can_list_users(context):
    response = request(context, "GET", "/users")

    assert_status(response, 200)

    assert response.json()["total"] >= 3


def test_student_cannot_list_users(context):
    response = request(context, "GET", "/users", role="student")

    assert_status(response, 403)


def test_admin_can_read_student(context):
    response = request(
        context,
        "GET",
        f"/users/{context['student']}",
    )

    assert_status(response, 200)

    assert response.json()["id"] == str(context["student"])


def test_cross_university_user_read_denied(context):
    response = request(
        context,
        "GET",
        f"/users/{context['foreign_student']}",
    )

    assert_status(response, 403)


def test_super_admin_cross_university_read(context):
    response = request(
        context,
        "GET",
        f"/users/{context['foreign_student']}",
        role="super_admin",
    )

    assert_status(response, 200)


def test_user_list_tenant_isolation(context):
    response = request(
        context,
        "GET",
        "/users?page_size=100",
    )

    assert_status(response, 200)

    for user in response.json()["items"]:
        assert user["university_id"] == str(context["university_a"])


def test_admin_can_create_student(context):
    response = request(
        context,
        "POST",
        "/users",
        json=user_payload(context),
    )

    assert_status(response, 201)

    result = response.json()

    assert result["roles"] == ["student"]
    assert "password_hash" not in result
    assert "password" not in result


def test_duplicate_user_denied(context):
    payload = user_payload(context)

    response = request(context, "POST", "/users", json=payload)

    assert_status(response, 201)

    response = request(context, "POST", "/users", json=payload)

    assert_status(response, 409)


def test_student_cannot_create_user(context):
    response = request(
        context,
        "POST",
        "/users",
        role="student",
        json=user_payload(context),
    )

    assert_status(response, 403)


def test_librarian_cannot_create_user(context):
    response = request(
        context,
        "POST",
        "/users",
        role="librarian",
        json=user_payload(context),
    )

    assert_status(response, 403)


def test_cross_university_user_creation_denied(context):
    payload = user_payload(context)
    payload["university_id"] = str(context["university_b"])

    response = request(context, "POST", "/users", json=payload)

    assert_status(response, 403)


def test_equal_role_creation_denied(context):
    payload = user_payload(context)
    payload["role"] = "university_admin"

    response = request(context, "POST", "/users", json=payload)

    assert_status(response, 403)


def test_super_admin_creation_restricted(context):
    payload = user_payload(context)
    payload["role"] = "super_admin"

    response = request(context, "POST", "/users", json=payload)

    assert_status(response, 422)


def test_admin_can_update_student(context):
    response = request(
        context,
        "PATCH",
        f"/users/{context['student']}",
        json={"full_name": "Updated Student"},
    )

    assert_status(response, 200)

    assert response.json()["full_name"] == "Updated Student"


def test_cross_university_update_denied(context):
    response = request(
        context,
        "PATCH",
        f"/users/{context['foreign_student']}",
        json={"full_name": "Unauthorized Update"},
    )

    assert_status(response, 403)


def test_admin_self_role_change_denied(context):
    response = request(
        context,
        "PUT",
        f"/users/{context['admin']}/role",
        json={"role": "student"},
    )

    assert_status(response, 403)


def test_admin_can_change_student_role(context):
    response = request(
        context,
        "PUT",
        f"/users/{context['student']}/role",
        json={"role": "faculty"},
    )

    assert_status(response, 200)

    assert response.json()["roles"] == ["faculty"]


def test_admin_can_suspend_student(context):
    response = request(
        context,
        "PATCH",
        f"/users/{context['student']}/status",
        json={"status": "suspended"},
    )

    assert_status(response, 200)

    assert response.json()["status"] == "suspended"

    response = request(
        context,
        "GET",
        "/auth/me",
        role="student",
    )

    assert_status(response, 401)


def test_admin_can_list_roles(context):
    response = request(context, "GET", "/roles")

    assert_status(response, 200)

    assert len(response.json()) >= 5


def test_admin_can_list_permissions(context):
    response = request(context, "GET", "/permissions")

    assert_status(response, 200)

    assert len(response.json()) >= 28


def test_student_cannot_list_permissions(context):
    response = request(
        context,
        "GET",
        "/permissions",
        role="student",
    )

    assert_status(response, 403)


def test_super_admin_can_create_university(context):
    response = request(
        context,
        "POST",
        "/universities",
        role="super_admin",
        json={
            "name": "New Integration University",
            "code": f"NEW-{uuid4().hex[:8]}",
        },
    )

    assert_status(response, 201)


def test_admin_cannot_create_university(context):
    response = request(
        context,
        "POST",
        "/universities",
        json={
            "name": "Unauthorized University",
            "code": f"NEW-{uuid4().hex[:8]}",
        },
    )

    assert_status(response, 403)


def test_student_university_list_isolation(context):
    response = request(
        context,
        "GET",
        "/universities",
        role="student",
    )

    assert_status(response, 200)

    items = response.json()["items"]

    assert len(items) == 1

    assert items[0]["id"] == str(context["university_a"])


def test_cross_university_read_denied(context):
    response = request(
        context,
        "GET",
        f"/universities/{context['university_b']}",
    )

    assert_status(response, 403)


def test_admin_can_create_college(context):
    response = request(
        context,
        "POST",
        "/colleges",
        json={
            "name": "Engineering College",
            "code": f"COL-{uuid4().hex[:8]}",
            "university_id": str(context["university_a"]),
        },
    )

    assert_status(response, 201)


def test_cross_university_college_creation_denied(context):
    response = request(
        context,
        "POST",
        "/colleges",
        json={
            "name": "Unauthorized College",
            "code": f"COL-{uuid4().hex[:8]}",
            "university_id": str(context["university_b"]),
        },
    )

    assert_status(response, 403)


def test_admin_can_create_department(context):
    college = create_college(context)

    response = request(
        context,
        "POST",
        "/departments",
        json={
            "name": "Artificial Intelligence",
            "code": "AI",
            "college_id": college["id"],
        },
    )

    assert_status(response, 201)


def test_cross_university_department_denied(context):
    college = create_college(
        context,
        context["university_b"],
    )

    response = request(
        context,
        "POST",
        "/departments",
        json={
            "name": "Unauthorized Department",
            "code": "AI",
            "college_id": college["id"],
        },
    )

    assert_status(response, 403)


def test_admin_can_create_central_library(context):
    response = request(
        context,
        "POST",
        "/libraries",
        json={
            "name": "Integration Central Library",
            "code": "CENTRAL",
            "university_id": str(context["university_a"]),
            "is_central": True,
        },
    )

    assert_status(response, 201)


def test_admin_can_create_college_library(context):
    college = create_college(context)

    response = request(
        context,
        "POST",
        "/libraries",
        json={
            "name": "Engineering Library",
            "code": "ENG-LIB",
            "university_id": str(context["university_a"]),
            "college_id": college["id"],
            "is_central": False,
        },
    )

    assert_status(response, 201)


def test_cross_university_library_affiliation_denied(context):
    college = create_college(
        context,
        context["university_b"],
    )

    response = request(
        context,
        "POST",
        "/libraries",
        json={
            "name": "Invalid Library",
            "code": "INVALID",
            "university_id": str(context["university_a"]),
            "college_id": college["id"],
            "is_central": False,
        },
    )

    assert_status(response, 400)


def test_admin_can_rename_college(context):
    college = create_college(context)

    response = request(
        context,
        "PATCH",
        f"/colleges/{college['id']}",
        json={"name": "Updated Engineering College"},
    )

    assert_status(response, 200)

    assert response.json()["name"] == "Updated Engineering College"


def test_college_ownership_change_rejected(context):
    college = create_college(context)

    response = request(
        context,
        "PATCH",
        f"/colleges/{college['id']}",
        json={"university_id": str(context["university_b"])},
    )

    assert_status(response, 422)


def test_user_creation_audit_log(context):
    response = request(
        context,
        "POST",
        "/users",
        json=user_payload(context),
    )

    assert_status(response, 201)

    user_id = response.json()["id"]
    audit = TABLES["audit_logs"]

    entity_id = UUID(user_id) if audit.c.entity_id.type.python_type is UUID else user_id

    log = (
        context["db"]
        .execute(
            select(audit).where(
                audit.c.action == "user.create",
                audit.c.entity_id == entity_id,
            )
        )
        .mappings()
        .first()
    )

    assert log is not None
    assert log["actor_id"] == context["admin"]
    assert log["university_id"] == context["university_a"]
    assert "password" not in log["new_values"]


def test_college_creation_audit_log(context):
    college = create_college(context)
    audit = TABLES["audit_logs"]

    entity_id = (
        UUID(college["id"])
        if audit.c.entity_id.type.python_type is UUID
        else college["id"]
    )

    log = (
        context["db"]
        .execute(
            select(audit).where(
                audit.c.action == "college.create",
                audit.c.entity_id == entity_id,
            )
        )
        .mappings()
        .first()
    )

    assert log is not None
    assert log["is_successful"] is True


def test_super_admin_removes_member_and_invalidates_access(context):
    member = context["student"]
    users = TABLES["users"]
    # A valid refresh token is issued before removal and must be revoked.
    from backend.app.services.auth.token_service import TokenService, hash_token

    tokens = TokenService(context["db"]).issue_tokens(member)
    context["db"].commit()
    response = request(context, "DELETE", f"/users/{member}", role="super_admin")
    assert_status(response, 204)
    assert response.content == b""
    row = (
        context["db"]
        .execute(select(users).where(users.c.id == member))
        .mappings()
        .one()
    )
    assert row["deleted_at"] is not None and row["status"] == "inactive"
    refresh = TABLES["refresh_tokens"]
    revoked = context["db"].scalar(
        select(refresh.c.revoked_at).where(
            refresh.c.token_hash == hash_token(tokens.refresh_token)
        )
    )
    assert revoked is not None
    assert_status(request(context, "GET", "/auth/me", role="student"), 401)
    assert_status(request(context, "GET", f"/users/{member}", role="super_admin"), 404)
    assert_status(
        request(context, "DELETE", f"/users/{member}", role="super_admin"), 404
    )
    listing = request(context, "GET", "/users?page_size=100", role="super_admin")
    assert_status(listing, 200)
    assert str(member) not in {item["id"] for item in listing.json()["items"]}


@pytest.mark.parametrize(
    "role,target",
    [
        ("student", "foreign_student"),
        ("librarian", "student"),
        ("admin", "student"),
        ("super_admin", "super_admin"),
        ("super_admin", "admin"),
    ],
)
def test_member_removal_protected_roles(context, role, target):
    response = request(context, "DELETE", f"/users/{context[target]}", role=role)
    assert_status(response, 403)


def test_super_admin_can_create_librarian(context):
    payload = user_payload(context)
    payload["role"] = "librarian"
    response = request(context, "POST", "/users", role="super_admin", json=payload)
    assert_status(response, 201)
    created = response.json()
    assert created["roles"] == ["librarian"]
    assert not created["is_verified"]
    response = request(
        context, "GET", "/users?role=librarian&page_size=100", role="super_admin"
    )
    assert_status(response, 200)
    assert created["id"] in {item["id"] for item in response.json()["items"]}


def test_librarian_cannot_appoint_another_librarian(context):
    payload = user_payload(context)
    payload["role"] = "librarian"
    response = request(context, "POST", "/users", role="librarian", json=payload)
    assert_status(response, 403)


def test_super_admin_can_remove_librarian(context):
    response = request(
        context, "DELETE", f"/users/{context['librarian']}", role="super_admin"
    )
    assert_status(response, 204)
    assert_status(request(context, "GET", "/auth/me", role="librarian"), 401)
