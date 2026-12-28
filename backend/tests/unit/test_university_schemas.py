from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.schemas.university import (
    CollegeCreate,
    DepartmentCreate,
    InstitutionUpdate,
    LibraryCreate,
    UniversityCreate,
)


def test_valid_university():
    data = UniversityCreate(
        name="Test University",
        code="TEST-UNI",
    )

    assert data.name == "Test University"


def test_default_country():
    data = UniversityCreate(
        name="Test University",
        code="TEST-UNI",
    )

    assert data.country == "India"


def test_university_city():
    data = UniversityCreate(
        name="Test University",
        code="TEST-UNI",
        city="Udaipur",
    )

    assert data.city == "Udaipur"


@pytest.mark.parametrize(
    "code",
    ["A", "TEST UNI", "TEST@UNI", ""],
)
def test_invalid_institution_code(code):
    with pytest.raises(ValidationError):
        UniversityCreate(
            name="Test University",
            code=code,
        )


def test_invalid_university_name():
    with pytest.raises(ValidationError):
        UniversityCreate(
            name="A",
            code="TEST",
        )


def test_college_requires_university():
    with pytest.raises(ValidationError):
        CollegeCreate(
            name="Test College",
            code="COL",
        )


def test_valid_college():
    university_id = uuid4()

    data = CollegeCreate(
        name="Test College",
        code="COL",
        university_id=university_id,
    )

    assert data.university_id == university_id


def test_department_requires_college():
    with pytest.raises(ValidationError):
        DepartmentCreate(
            name="AI Department",
            code="AI",
        )


def test_valid_department():
    college_id = uuid4()

    data = DepartmentCreate(
        name="AI Department",
        code="AI",
        college_id=college_id,
    )

    assert data.college_id == college_id


def test_central_library():
    data = LibraryCreate(
        name="Central Library",
        code="CENTRAL",
        university_id=uuid4(),
        is_central=True,
    )

    assert data.is_central is True
    assert data.college_id is None


def test_college_library():
    college_id = uuid4()

    data = LibraryCreate(
        name="Engineering Library",
        code="ENG-LIB",
        university_id=uuid4(),
        college_id=college_id,
    )

    assert data.college_id == college_id


def test_valid_institution_update():
    data = InstitutionUpdate(name="Updated University")

    assert data.name == "Updated University"


def test_update_cannot_change_university():
    with pytest.raises(ValidationError):
        InstitutionUpdate(university_id=uuid4())
