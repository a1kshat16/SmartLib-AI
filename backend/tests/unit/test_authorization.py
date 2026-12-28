from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.app.core.authorization import (
    AuthorizationService,
    get_role_level,
)
from backend.app.core.exceptions import AuthorizationError
from backend.app.services.audit_service import sanitize_audit_data


@pytest.fixture
def service():
    return AuthorizationService(Mock())


def make_user(university_id=None):
    user = Mock()
    user.id = uuid4()
    user.university_id = university_id
    user.is_active = True
    return user


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        ("super_admin", 100),
        ("university_admin", 80),
        ("librarian", 60),
        ("faculty", 20),
        ("student", 10),
        ("unknown", 0),
    ],
)
def test_role_hierarchy(role, expected):
    assert get_role_level([role]) == expected


def test_empty_roles():
    assert get_role_level([]) == 0


def test_multiple_roles():
    assert get_role_level(["student", "librarian"]) == 60


def test_same_university(service):
    university_id = uuid4()
    user = make_user(university_id)

    service.roles.get_user_roles = Mock(return_value=["university_admin"])

    service.require_university(user, university_id)


def test_cross_university_denied(service):
    user = make_user(uuid4())

    service.roles.get_user_roles = Mock(return_value=["university_admin"])

    with pytest.raises(AuthorizationError):
        service.require_university(user, uuid4())


def test_super_admin_cross_university(service):
    user = make_user(uuid4())

    service.roles.get_user_roles = Mock(return_value=["super_admin"])

    service.require_university(user, uuid4())


def test_permission_denied(service):
    user = make_user()

    service.roles.has_permission = Mock(return_value=False)

    with pytest.raises(AuthorizationError):
        service.require_permission(user, "user.manage")


def test_permission_granted(service):
    user = make_user()

    service.roles.has_permission = Mock(return_value=True)

    service.require_permission(user, "user.manage")


def test_lower_role_assignment(service):
    user = make_user()

    service.roles.has_permission = Mock(return_value=True)
    service.roles.get_user_roles = Mock(return_value=["university_admin"])

    service.require_role_assignment(user, "student")


def test_equal_role_assignment_denied(service):
    user = make_user()

    service.roles.has_permission = Mock(return_value=True)
    service.roles.get_user_roles = Mock(return_value=["university_admin"])

    with pytest.raises(AuthorizationError):
        service.require_role_assignment(user, "university_admin")


def test_super_admin_assignment_denied(service):
    user = make_user()

    service.roles.has_permission = Mock(return_value=True)
    service.roles.get_user_roles = Mock(return_value=["university_admin"])

    with pytest.raises(AuthorizationError):
        service.require_role_assignment(user, "super_admin")


def test_administrative_self_modification(service):
    user = make_user(uuid4())

    service.roles.has_permission = Mock(return_value=True)
    service.roles.get_user_roles = Mock(return_value=["university_admin"])

    with pytest.raises(AuthorizationError):
        service.require_user_management(user, user)


def test_audit_password_redaction():
    result = sanitize_audit_data(
        {"username": "student", "password": "private-password"}
    )

    assert result["username"] == "student"
    assert result["password"] == "[REDACTED]"


def test_nested_audit_redaction():
    result = sanitize_audit_data({"session": {"refresh_token": "private-token"}})

    assert result["session"]["refresh_token"] == "[REDACTED]"


def test_audit_uuid_serialization():
    identifier = uuid4()

    result = sanitize_audit_data({"user_id": identifier})

    assert result["user_id"] == str(identifier)
