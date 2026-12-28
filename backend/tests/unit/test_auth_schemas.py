import pytest
from pydantic import ValidationError

from backend.app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    TokenResponse,
)
from backend.app.schemas.common import PaginationParams


def test_valid_login():
    request = LoginRequest(
        identifier="smartlib_admin",
        password="TestPassword123!",
    )

    assert request.identifier == "smartlib_admin"


def test_password_is_masked():
    request = LoginRequest(
        identifier="admin",
        password="TestPassword123!",
    )

    assert "TestPassword123!" not in repr(request)


def test_empty_identifier():
    with pytest.raises(ValidationError):
        LoginRequest(identifier="", password="password")


def test_empty_password():
    with pytest.raises(ValidationError):
        LoginRequest(identifier="admin", password="")


def test_short_new_password():
    with pytest.raises(ValidationError):
        ChangePasswordRequest(
            current_password="OldPassword123!",
            new_password="short",
        )


def test_valid_password_change():
    request = ChangePasswordRequest(
        current_password="OldPassword123!",
        new_password="NewPassword123!",
    )

    assert request.new_password.get_secret_value() == ("NewPassword123!")


def test_token_response():
    response = TokenResponse(
        access_token="test-access",
        refresh_token="test-refresh",
        expires_in=1800,
    )

    assert response.token_type == "bearer"


def test_default_pagination():
    params = PaginationParams()

    assert params.page == 1
    assert params.page_size == 20
    assert params.offset == 0


def test_pagination_offset():
    params = PaginationParams(page=3, page_size=20)

    assert params.offset == 40


def test_invalid_page():
    with pytest.raises(ValidationError):
        PaginationParams(page=0)


def test_invalid_page_size():
    with pytest.raises(ValidationError):
        PaginationParams(page_size=101)


def test_unknown_login_field():
    with pytest.raises(ValidationError):
        LoginRequest(
            identifier="admin",
            password="password",
            role="super_admin",
        )
