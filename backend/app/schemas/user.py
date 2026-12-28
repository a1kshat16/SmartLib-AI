from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

AssignableRole = Literal[
    "university_admin",
    "librarian",
    "faculty",
    "student",
]

AccountStatus = Literal["active", "inactive", "suspended"]


class UserCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    full_name: str = Field(min_length=2, max_length=200)
    email: str = Field(min_length=5, max_length=254)
    username: str = Field(
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_.-]+$",
    )
    password: SecretStr = Field(min_length=12, max_length=128)

    university_id: UUID
    college_id: UUID | None = None
    department_id: UUID | None = None

    role: AssignableRole = "student"

    registration_number: str | None = Field(default=None, max_length=50)
    semester: int | None = Field(default=None, ge=1, le=12)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str):
        local, separator, domain = value.rpartition("@")

        if (
            not separator
            or not local
            or "." not in domain
            or value.count("@") != 1
            or any(char.isspace() for char in value)
        ):
            raise ValueError("Invalid email address")

        return value.lower()


class UserUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, max_length=20)
    semester: int | None = Field(default=None, ge=1, le=12)


class UserStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: AccountStatus


class UserRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: AssignableRole


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    username: str

    university_id: UUID | None = None
    college_id: UUID | None = None
    department_id: UUID | None = None

    registration_number: str | None = None
    semester: int | None = None
    phone: str | None = None

    status: str
    is_verified: bool

    roles: list[str] = Field(default_factory=list)
