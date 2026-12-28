from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CatalogueSchema(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class AuthorCreate(CatalogueSchema):
    name: str = Field(min_length=2, max_length=250)
    biography: str | None = None
    nationality: str | None = Field(default=None, max_length=100)
    birth_date: date | None = None
    website: str | None = Field(default=None, max_length=500)


class AuthorUpdate(CatalogueSchema):
    name: str | None = Field(default=None, min_length=2, max_length=250)
    biography: str | None = None
    nationality: str | None = Field(default=None, max_length=100)
    birth_date: date | None = None
    website: str | None = Field(default=None, max_length=500)


class AuthorResponse(AuthorCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


class PublisherCreate(CatalogueSchema):
    name: str = Field(min_length=2, max_length=250)
    country: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=500)
    email: str | None = Field(default=None, max_length=250)
    phone: str | None = Field(default=None, max_length=30)


class PublisherUpdate(CatalogueSchema):
    name: str | None = Field(default=None, min_length=2, max_length=250)
    country: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=500)
    email: str | None = Field(default=None, max_length=250)
    phone: str | None = Field(default=None, max_length=30)


class PublisherResponse(PublisherCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


class CategoryCreate(CatalogueSchema):
    university_id: UUID
    parent_id: UUID | None = None

    name: str = Field(min_length=2, max_length=200)

    code: str = Field(
        min_length=2,
        max_length=50,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    description: str | None = None


class CategoryUpdate(CatalogueSchema):
    name: str | None = Field(default=None, min_length=2, max_length=200)

    description: str | None = None


class CategoryResponse(CategoryCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_active: bool
