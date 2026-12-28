from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InstitutionBase(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(min_length=2, max_length=150)
    code: str = Field(
        min_length=2,
        max_length=30,
        pattern=r"^[A-Za-z0-9_-]+$",
    )


class UniversityCreate(InstitutionBase):
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str = Field(default="India", max_length=100)
    website: str | None = Field(default=None, max_length=255)


class CollegeCreate(InstitutionBase):
    university_id: UUID
    address: str | None = None


class DepartmentCreate(InstitutionBase):
    college_id: UUID
    description: str | None = None


class LibraryCreate(InstitutionBase):
    university_id: UUID
    college_id: UUID | None = None
    location: str | None = Field(default=None, max_length=255)
    description: str | None = None
    is_central: bool = False


class InstitutionUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
    )


class InstitutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    is_active: bool


class UniversityResponse(InstitutionResponse):
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str
    website: str | None = None


class CollegeResponse(InstitutionResponse):
    university_id: UUID
    address: str | None = None


class DepartmentResponse(InstitutionResponse):
    college_id: UUID
    description: str | None = None


class LibraryResponse(InstitutionResponse):
    university_id: UUID
    college_id: UUID | None = None
    location: str | None = None
    description: str | None = None
    is_central: bool
