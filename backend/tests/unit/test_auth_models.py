from sqlalchemy.orm import configure_mappers

from backend.app.core.permissions import (
    PERMISSIONS,
    ROLE_PERMISSIONS,
    get_role_permissions,
)
from backend.app.database.base import Base
from backend.app.models.enums import UserStatus
from backend.app.models.user import User


def test_authentication_tables():
    expected = {
        "users",
        "roles",
        "permissions",
        "user_roles",
        "role_permissions",
        "refresh_tokens",
    }

    assert expected <= set(Base.metadata.tables)


def test_model_configuration():
    configure_mappers()


def test_permission_registry():
    assert len(PERMISSIONS) == 28

    for permissions in ROLE_PERMISSIONS.values():
        assert permissions <= set(PERMISSIONS)


def test_role_registry():
    assert len(ROLE_PERMISSIONS) == 5


def test_super_admin_permissions():
    assert get_role_permissions("super_admin") == set(PERMISSIONS)


def test_student_restrictions():
    permissions = get_role_permissions("student")

    assert "ai.chat" in permissions
    assert "ai.summary" in permissions
    assert "system.manage" not in permissions
    assert "user.manage" not in permissions
    assert "loan.manage" not in permissions


def test_librarian_permissions():
    permissions = get_role_permissions("librarian")

    assert "loan.manage" in permissions
    assert "inventory.manage" in permissions
    assert "system.manage" not in permissions


def test_unknown_role():
    assert get_role_permissions("unknown") == set()


def test_active_user():
    user = User(
        full_name="Test Student",
        email="student@example.com",
        username="teststudent",
        password_hash="test-placeholder",
        status=UserStatus.ACTIVE,
    )

    assert user.is_active


def test_suspended_user():
    user = User(
        full_name="Test Student",
        email="student@example.com",
        username="teststudent",
        password_hash="test-placeholder",
        status=UserStatus.SUSPENDED,
    )

    assert not user.is_active
