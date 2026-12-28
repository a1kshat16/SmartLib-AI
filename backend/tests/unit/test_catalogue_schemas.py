from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.schemas.catalogue import (
    AuthorCreate,
    AuthorUpdate,
    CategoryCreate,
    CategoryUpdate,
    PublisherCreate,
    PublisherUpdate,
)


def test_valid_author():
    author = AuthorCreate(
        name="Test Author",
        nationality="Indian",
    )

    assert author.name == "Test Author"


def test_author_name_normalization():
    author = AuthorCreate(name="  Test Author  ")

    assert author.name == "Test Author"


@pytest.mark.parametrize("name", ["", "A", " "])
def test_invalid_author_name(name):
    with pytest.raises(ValidationError):
        AuthorCreate(name=name)


def test_author_birth_date():
    author = AuthorCreate(
        name="Test Author",
        birth_date="1970-01-01",
    )

    assert author.birth_date.year == 1970


def test_invalid_author_birth_date():
    with pytest.raises(ValidationError):
        AuthorCreate(
            name="Test Author",
            birth_date="invalid-date",
        )


def test_author_update():
    data = AuthorUpdate(name="Updated Author")

    assert data.name == "Updated Author"


def test_valid_publisher():
    publisher = PublisherCreate(
        name="Test Publications",
        country="India",
    )

    assert publisher.country == "India"


def test_invalid_publisher_name():
    with pytest.raises(ValidationError):
        PublisherCreate(name="")


def test_publisher_update():
    publisher = PublisherUpdate(city="Udaipur")

    assert publisher.city == "Udaipur"


def test_valid_category():
    category = CategoryCreate(
        university_id=uuid4(),
        name="Artificial Intelligence",
        code="AI",
    )

    assert category.code == "AI"


def test_category_requires_university():
    with pytest.raises(ValidationError):
        CategoryCreate(
            name="Artificial Intelligence",
            code="AI",
        )


@pytest.mark.parametrize(
    "code",
    ["", "A", "AI DS", "AI@DS"],
)
def test_invalid_category_code(code):
    with pytest.raises(ValidationError):
        CategoryCreate(
            university_id=uuid4(),
            name="Artificial Intelligence",
            code=code,
        )


def test_category_with_parent():
    parent_id = uuid4()

    category = CategoryCreate(
        university_id=uuid4(),
        parent_id=parent_id,
        name="Deep Learning",
        code="DL",
    )

    assert category.parent_id == parent_id


def test_category_update():
    category = CategoryUpdate(name="Machine Learning")

    assert category.name == "Machine Learning"


def test_category_ownership_cannot_change():
    with pytest.raises(ValidationError):
        CategoryUpdate(university_id=uuid4())


def test_category_parent_cannot_change():
    with pytest.raises(ValidationError):
        CategoryUpdate(parent_id=uuid4())


def test_author_unknown_fields_rejected():
    with pytest.raises(ValidationError):
        AuthorCreate(
            name="Test Author",
            unexpected_field=True,
        )
