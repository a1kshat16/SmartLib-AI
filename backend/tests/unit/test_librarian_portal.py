"""Single-admin and scoped librarian account policy regressions."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from backend.app.api.v1.endpoints import users
from backend.app.core.authorization import AuthorizationService
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import AuthorizationError, ValidationError
from backend.app.core.permissions import LIBRARIAN_PERMISSIONS
from backend.app.database.session import get_db
from backend.app.main import app
from backend.app.repositories.role_repository import RoleRepository
from backend.app.services.auth.user_service import UserService
from scripts.check_single_admin import validate_admin_assignments


def actor_for(roles, university_id=None):
    auth = AuthorizationService(Mock())
    auth.roles.get_user_roles = Mock(return_value=roles)
    auth.roles.has_permission = Mock(return_value=True)
    actor = SimpleNamespace(
        id=uuid4(), is_active=True, university_id=university_id or uuid4()
    )
    return auth, actor


def test_super_admin_can_appoint_librarian():
    auth, actor = actor_for(["super_admin"])
    auth.require_role_assignment(actor, "librarian")


@pytest.mark.parametrize(
    "role", ["university_admin", "librarian", "student", "faculty"]
)
def test_only_super_admin_can_appoint_librarian_even_with_accidental_permission(role):
    auth, actor = actor_for([role])
    with pytest.raises(AuthorizationError):
        auth.require_role_assignment(actor, "librarian")


@pytest.mark.parametrize("role", ["super_admin", "university_admin"])
def test_even_super_admin_cannot_create_other_administrator(role):
    auth, actor = actor_for(["super_admin"])
    with pytest.raises(AuthorizationError):
        auth.require_role_assignment(actor, role)


def test_startup_allows_multiple_active_and_inactive_librarians():
    validate_admin_assignments(
        [
            ("smartlib_admin", "super_admin", True),
            ("librarian_one", "librarian", True),
            ("librarian_two", "librarian", True),
            ("former_librarian", "librarian", False),
        ]
    )


@pytest.mark.parametrize(
    "rows",
    [
        [("librarian_only", "librarian", True)],
        [("smartlib_admin", "super_admin", True), ("another", "super_admin", True)],
        [
            ("smartlib_admin", "super_admin", True),
            ("another", "university_admin", False),
        ],
        [
            ("smartlib_admin", "super_admin", True),
            ("smartlib_admin", "librarian", True),
        ],
    ],
)
def test_startup_rejects_extra_admins(rows):
    with pytest.raises(RuntimeError):
        validate_admin_assignments(rows)


@pytest.mark.parametrize(
    "permission",
    [
        "user.manage",
        "book.delete",
        "role.manage",
        "system.manage",
        "audit.read",
        "university.manage",
        "library.manage",
        "college.manage",
        "department.manage",
    ],
)
def test_librarian_does_not_gain_admin_permissions_from_extra_grant(permission):
    db = Mock()
    repo = RoleRepository(db)
    db.scalars.return_value.all.return_value = ["loan.manage", permission]
    repo.get_user_roles = Mock(return_value=["librarian"])
    assert repo.get_user_permissions(uuid4()) == ["loan.manage"]


def test_librarian_grants_include_circulation_analytics_and_ai():
    assert {
        "loan.manage",
        "book.create",
        "book.update",
        "inventory.manage",
        "reservation.manage",
        "fine.manage",
        "analytics.read",
        "report.export",
        "ai.chat",
        "user.read",
    } <= LIBRARIAN_PERMISSIONS
    assert (
        not {"user.manage", "system.manage", "role.manage", "library.manage"}
        & LIBRARIAN_PERMISSIONS
    )


def test_librarian_university_scope():
    auth, actor = actor_for(["librarian"])
    auth.require_university(actor, actor.university_id)
    with pytest.raises(AuthorizationError):
        auth.require_university(actor, uuid4())


def test_conversion_to_librarian_requires_university():
    service = UserService(Mock())
    service.auth = Mock()
    service.get_target = Mock(return_value=SimpleNamespace(university_id=None))
    with pytest.raises(ValidationError, match="university"):
        service.change_role(Mock(), uuid4(), "librarian")
    service.db.execute.assert_not_called()


def test_role_filtered_member_list_keeps_tenant_scope():
    db = Mock()
    db.scalar.return_value = 0
    db.scalars.return_value.all.return_value = []
    auth, actor = actor_for(["librarian"])
    service = UserService(db)
    service.auth = auth
    service.list_users(actor, role="librarian")
    statement = db.scalars.call_args.args[0].compile(dialect=postgresql.dialect())
    sql = str(statement)
    assert "users.university_id" in sql and "user_roles" in sql and "roles.code" in sql
    assert actor.university_id in statement.params.values()
    assert "librarian" in statement.params.values()


def test_role_filter_api_validation(monkeypatch):
    service = Mock()
    service.list_users.return_value = {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
        "total_pages": 0,
    }
    monkeypatch.setattr(users, "UserService", lambda db: service)
    actor, db = Mock(), Mock()
    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        assert client.get("/api/v1/users?role=librarian").status_code == 200
        service.list_users.assert_called_once_with(actor, 1, 20, None, "librarian")
        assert client.get("/api/v1/users?role=owner").status_code == 422
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)
