from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from backend.app.database.base import Base
from backend.app.models.catalogue import Book, BookAuthor
from backend.app.models.enums import (
    AcquisitionType,
    BookCopyStatus,
    TransferStatus,
)
from backend.app.models.inventory import BookCopy


def test_catalogue_tables():
    expected = {
        "authors",
        "publishers",
        "categories",
        "books",
        "book_authors",
    }

    assert expected <= set(Base.metadata.tables)


def test_inventory_tables():
    expected = {
        "shelves",
        "book_copies",
        "book_transfers",
    }

    assert expected <= set(Base.metadata.tables)


def test_book_metadata():
    book = Book(
        university_id=uuid4(),
        title="Deep Learning",
        isbn13="9780262035613",
        publication_year=2016,
        language="en",
        page_count=800,
    )

    assert book.title == "Deep Learning"
    assert book.publication_year == 2016
    assert len(book.isbn13) == 13


def test_book_author_primary_key():
    columns = set(BookAuthor.__table__.primary_key.columns.keys())

    assert columns == {"book_id", "author_id"}


@pytest.mark.parametrize(
    "status",
    list(BookCopyStatus),
)
def test_book_copy_availability(status):
    copy = BookCopy(
        book_id=uuid4(),
        library_id=uuid4(),
        accession_number="ACC-0001",
        barcode="SMARTLIB-0001",
        status=status,
    )

    assert copy.is_available == (status == BookCopyStatus.AVAILABLE)


def test_transfer_status():
    assert TransferStatus.REQUESTED.value == "requested"
    assert TransferStatus.RECEIVED.value == "received"
    assert TransferStatus.IN_TRANSIT.value == "in_transit"


def test_acquisition_type():
    assert AcquisitionType.PURCHASE.value == "purchase"
    assert AcquisitionType.DONATION.value == "donation"


def test_postgresql_schema_compilation():
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))

        assert "CREATE TABLE" in ddl


def test_book_copy_barcode_unique():
    assert BookCopy.__table__.c.barcode.unique


def test_accession_number_unique():
    assert BookCopy.__table__.c.accession_number.unique
