"""Member removal policy, session invalidation and audit regression checks."""

from datetime import UTC
from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    ResourceNotFoundError,
)
from backend.app.models.enums import UserStatus
from backend.app.models.user import User
from backend.app.services.auth import user_service


@pytest.fixture
def setup(monkeypatch):
    actor = User(id=uuid4(), username="smartlib_admin", status=UserStatus.ACTIVE)
    member = User(
        id=uuid4(),
        username="test_student",
        status=UserStatus.ACTIVE,
        university_id=uuid4(),
    )
    db = Mock()
    db.scalar.side_effect = [member, None]
    service = user_service.UserService(db)
    service.auth = Mock()
    service.auth.is_super_admin.return_value = True
    service.roles = Mock()
    service.roles.get_user_roles.return_value = ["student"]
    service.audit = Mock()
    circulation = Mock()
    circulation.count_active_loans.return_value = 0
    circulation.get_outstanding_fine.return_value = 0
    tokens = Mock()
    monkeypatch.setattr(user_service, "CirculationRepository", lambda db: circulation)
    monkeypatch.setattr(user_service, "TokenRepository", lambda db: tokens)
    return actor, member, db, service, circulation, tokens


def assert_unchanged(member, db, tokens):
    assert member.deleted_at is None
    assert member.status == UserStatus.ACTIVE
    db.commit.assert_not_called()
    tokens.revoke_all.assert_not_called()


def test_remove_member_retains_record_and_revokes_sessions(setup):
    actor, member, db, service, _, tokens = setup
    service.remove_user(actor, member.id)
    assert member.status == UserStatus.INACTIVE
    assert member.deleted_at.tzinfo == UTC
    assert not member.is_active
    service.auth.require_permission.assert_called_once_with(actor, "user.manage")
    service.auth.require_user_management.assert_called_once_with(actor, member)
    # The ORM row is retained, not physically deleted.
    db.delete.assert_not_called()
    tokens.revoke_all.assert_called_once_with(member.id)
    service.audit.record.assert_called_once()
    assert service.audit.record.call_args.kwargs["action"] == "user.remove"
    assert service.audit.record.call_args.kwargs["actor_id"] == actor.id
    db.commit.assert_called_once()


def test_non_admin_cannot_remove_member(setup):
    actor, member, db, service, _, tokens = setup
    service.auth.is_super_admin.return_value = False
    with pytest.raises(AuthorizationError):
        service.remove_user(actor, member.id)
    db.scalar.assert_not_called()
    assert_unchanged(member, db, tokens)


def test_permission_required(setup):
    actor, member, db, service, _, tokens = setup
    service.auth.require_permission.side_effect = AuthorizationError()
    with pytest.raises(AuthorizationError):
        service.remove_user(actor, member.id)
    db.scalar.assert_not_called()
    assert_unchanged(member, db, tokens)


@pytest.mark.parametrize("roles", [["super_admin"], ["university_admin"]])
def test_staff_protected(setup, roles):
    actor, member, db, service, _, tokens = setup
    service.roles.get_user_roles.return_value = roles
    with pytest.raises(AuthorizationError):
        service.remove_user(actor, member.id)
    assert_unchanged(member, db, tokens)


def test_fixed_admin_username_protected(setup):
    actor, member, db, service, _, tokens = setup
    member.username = "SMARTLIB_ADMIN"
    with pytest.raises(AuthorizationError):
        service.remove_user(actor, member.id)
    assert_unchanged(member, db, tokens)


def test_self_removal_denied(setup):
    actor, member, db, service, _, tokens = setup
    member.id = actor.id
    service.auth.require_user_management.side_effect = AuthorizationError()
    with pytest.raises(AuthorizationError):
        service.remove_user(actor, member.id)
    assert_unchanged(member, db, tokens)


def test_missing_or_already_removed_user(setup):
    actor, member, db, service, _, tokens = setup
    db.scalar.side_effect = [None]
    with pytest.raises(ResourceNotFoundError):
        service.remove_user(actor, member.id)
    assert_unchanged(member, db, tokens)


@pytest.mark.parametrize("obligation", ["loans", "reservations", "fines"])
def test_open_obligations_block_removal(setup, obligation):
    actor, member, db, service, circulation, tokens = setup
    if obligation == "loans":
        circulation.count_active_loans.return_value = 1
    elif obligation == "reservations":
        db.scalar.side_effect = [member, uuid4()]
    else:
        circulation.get_outstanding_fine.return_value = 25
    with pytest.raises(ConflictError):
        service.remove_user(actor, member.id)
    assert_unchanged(member, db, tokens)
    service.audit.record.assert_not_called()


@pytest.mark.parametrize("blocked", [False, True])
def test_remove_http_route(monkeypatch, blocked):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.app.api.v1.endpoints import users
    from backend.app.core.dependencies import get_current_user
    from backend.app.database.session import get_db

    actor = Mock()
    db = Mock()
    member_id = uuid4()
    service = Mock()
    if blocked:
        service.remove_user.side_effect = ConflictError("Settle outstanding fines")
    monkeypatch.setattr(users, "UserService", lambda db: service)
    app = FastAPI()
    app.include_router(users.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_db] = lambda: db
    response = TestClient(app).delete(f"/api/v1/users/{member_id}")
    service.remove_user.assert_called_once_with(actor, member_id)
    assert response.status_code == (409 if blocked else 204)
    if blocked:
        assert response.json()["detail"] == "Settle outstanding fines"
    else:
        assert response.content == b""


def test_admin_can_remove_librarian_preserving_audit(setup):
    actor, member, db, service, _, tokens = setup
    service.roles.get_user_roles.return_value = ["librarian"]
    service.remove_user(actor, member.id)
    assert member.deleted_at is not None
    assert member.status == UserStatus.INACTIVE
    tokens.revoke_all.assert_called_once_with(member.id)
    service.audit.record.assert_called_once()
    db.commit.assert_called_once()
