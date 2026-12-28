"""Exercise real aggregate queries against isolated sample rows; no live DB required."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pymupdf
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from backend.app.analytics import reports
from backend.app.analytics.export import export_pdf, export_xlsx
from backend.app.core.exceptions import AuthorizationError
from backend.app.main import app


@pytest.fixture
def sample(monkeypatch):
    db_engine = create_engine("sqlite://")

    # Test the production SQL aggregations. SQLite's shim mirrors PostgreSQL's
    # timezone('UTC', timestamp); the seeded timestamps are already UTC.
    @event.listens_for(db_engine, "connect")
    def timezone(connection, _):
        connection.create_function("timezone", 2, lambda zone, value: value)

    auth = Mock()
    auth.is_super_admin.return_value = False
    monkeypatch.setattr(reports, "AuthorizationService", lambda db: auth)
    uni, foreign = uuid4(), uuid4()
    student, other, foreign_student = uuid4(), uuid4(), uuid4()
    lib, foreign_lib = uuid4(), uuid4()
    book, other_book = uuid4(), uuid4()
    copy, copy2, foreign_copy = uuid4(), uuid4(), uuid4()
    role = uuid4()
    fine, foreign_fine = uuid4(), uuid4()
    yesterday = datetime.now(UTC).date() - timedelta(days=1)
    timestamp = yesterday.isoformat() + " 12:00:00.000000"
    old = (yesterday - timedelta(days=20)).isoformat() + " 12:00:00.000000"
    due = (yesterday + timedelta(days=1)).isoformat() + " 00:00:00.000000"
    with Session(db_engine) as db:
        conn = db.connection()
        for table, cols in {
            "libraries": "id text, university_id text",
            "users": "id text, university_id text, created_at text, deleted_at text, status text",
            "user_roles": "user_id text, role_id text",
            "roles": "id text, code text",
            "books": "id text, title text, isbn13 text",
            "book_copies": "id text, book_id text, library_id text, status text",
            "loans": "id text, user_id text, book_copy_id text, library_id text, issued_at text, returned_at text, due_at text, status text",
            "reservations": "id text, user_id text, book_id text, library_id text, created_at text, status text",
            "fines": "id text, user_id text, currency text, amount numeric, paid_amount numeric, waived_amount numeric, status text",
            "fine_payments": "id text, fine_id text, paid_at text, amount numeric",
        }.items():
            conn.exec_driver_sql(f"create table {table} ({cols})")

        def add(table, *values):
            row = tuple(v.hex if hasattr(v, "hex") else v for v in values)
            conn.exec_driver_sql(
                f"insert into {table} values ({','.join('?' for _ in row)})", row
            )

        add("libraries", lib, uni)
        add("libraries", foreign_lib, foreign)
        add("users", student, uni, timestamp, None, "active")
        add("users", other, uni, old, None, "active")
        add("users", foreign_student, foreign, timestamp, None, "active")
        add("roles", role, "student")
        for user in (student, other, foreign_student):
            add("user_roles", user, role)
        add("books", book, "=Study & शिक्षा", "9781234567897")
        add("books", other_book, "Foreign book", None)
        add("book_copies", copy, book, lib, "issued")
        add("book_copies", copy2, book, lib, "available")
        add("book_copies", foreign_copy, other_book, foreign_lib, "issued")
        add("loans", uuid4(), student, copy, lib, timestamp, None, old, "active")
        add(
            "loans", uuid4(), student, copy2, lib, timestamp, timestamp, due, "returned"
        )
        add("loans", uuid4(), other, copy2, lib, old, timestamp, due, "returned")
        add(
            "loans",
            uuid4(),
            foreign_student,
            foreign_copy,
            foreign_lib,
            timestamp,
            None,
            due,
            "active",
        )
        add("reservations", uuid4(), student, book, lib, timestamp, "cancelled")
        add(
            "reservations",
            uuid4(),
            foreign_student,
            other_book,
            foreign_lib,
            timestamp,
            "pending",
        )
        add("fines", fine, student, "INR", 100, 30, 10, "partially_paid")
        add("fines", foreign_fine, foreign_student, "INR", 500, 50, 0, "partially_paid")
        add("fine_payments", uuid4(), fine, timestamp, 20)
        add("fine_payments", uuid4(), fine, old, 10)
        add("fine_payments", uuid4(), foreign_fine, timestamp, 50)
        yield db, SimpleNamespace(university_id=uni), auth, yesterday
    db_engine.dispose()


def test_report_counts_and_scope(sample):
    db, actor, auth, day = sample
    report = reports.library_analytics(db, actor, day, day)
    auth.require_permission.assert_called_once_with(actor, "analytics.read")
    assert report["activity"] == {
        "issued": 2,
        "returned": 2,
        "reservations": 1,
        "unique_borrowers": 1,
        "student_borrowers": 1,
        "new_students": 1,
    }
    assert report["snapshot"] == {
        "active_loans": 1,
        "overdue_loans": 1,
        "waiting_reservations": 0,
        "active_students": 2,
    }
    assert report["daily"] == [
        {"date": day.isoformat(), "issued": 2, "returned": 2, "reservations": 1}
    ]
    assert report["top_borrowed"][0]["count"] == 2
    assert len(report["top_borrowed"]) == len(report["top_reserved"]) == 1
    assert report["top_reserved"][0]["count"] == 1
    assert report["collected"] == [
        {"currency": "INR", "amount": "20.00", "payments": 1}
    ]
    assert report["outstanding"] == [{"currency": "INR", "amount": "60.00"}]
    assert sum(r["count"] for r in report["inventory"]) == 2


def test_global_administrator_includes_other_university(sample):
    db, actor, auth, day = sample
    auth.is_super_admin.return_value = True
    report = reports.library_analytics(db, actor, day, day)
    assert report["activity"]["issued"] == 3
    assert report["activity"]["student_borrowers"] == 2
    assert report["collected"][0]["amount"] == "70.00"
    assert report["outstanding"][0]["amount"] == "510.00"
    auth.require_university.assert_not_called()


def test_empty_period_zero_filled_and_snapshot_unchanged(sample):
    db, actor, _, day = sample
    report = reports.library_analytics(
        db, actor, day - timedelta(days=3), day - timedelta(days=1)
    )
    assert len(report["daily"]) == 3
    assert all(
        r["issued"] == r["returned"] == r["reservations"] == 0 for r in report["daily"]
    )
    assert report["collected"] == []
    assert report["snapshot"]["active_loans"] == 1


def test_denied_before_query(sample):
    db, actor, auth, day = sample
    auth.require_permission.side_effect = AuthorizationError("Permission denied")
    with pytest.raises(AuthorizationError):
        reports.library_analytics(db, actor, day, day)


@pytest.mark.parametrize(
    "start,end",
    [
        (date(2026, 1, 2), date(2026, 1, 1)),
        (date(2024, 1, 1), date(2026, 1, 1)),
        (date(2026, 1, 1), date(2026, 1, 2)),
    ],
)
def test_invalid_dates(start, end):
    with pytest.raises(HTTPException) as exc:
        reports.report_window(start, end, date(2026, 1, 1))
    assert exc.value.status_code == 422


def test_default_window():
    start, end = reports.report_window(None, None, date(2026, 1, 1))
    assert (end - start).days == 29
    assert reports.money(Decimal("0.1")) == "0.10"


def test_excel_is_real_workbook_and_titles_are_not_formulas(sample):
    db, actor, _, day = sample
    content = export_xlsx(reports.library_analytics(db, actor, day, day))
    with ZipFile(BytesIO(content)) as z:
        assert z.testzip() is None
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        sheets = ET.fromstring(z.read("xl/workbook.xml")).findall(".//m:sheet", ns)
        assert len(sheets) == 7
        title_sheet = ET.fromstring(z.read("xl/worksheets/sheet3.xml"))
        assert title_sheet.find(".//m:c[@r='A2']", ns).attrib["t"] == "inlineStr"
        assert title_sheet.find(".//m:c[@r='A2']/m:is/m:t", ns).text == "=Study & शिक्षा"
        assert not title_sheet.findall(".//m:f", ns)
        assert title_sheet.find(".//m:c[@r='C2']/m:v", ns).text == "2"


def test_pdf_contains_actual_report(sample):
    db, actor, _, day = sample
    report = reports.library_analytics(db, actor, day, day)
    with pymupdf.open(stream=export_pdf(report), filetype="pdf") as doc:
        content = "\n".join(p.get_text() for p in doc)
        assert "SmartLib AI | Library analytics" in content
        assert "Payments received" in content and "20.00" in content
        assert "Outstanding now" in content and "60.00" in content


@pytest.mark.parametrize(
    "path",
    ["admin-analytics", "admin-analytics/export/xlsx", "admin-analytics/export/pdf"],
)
def test_routes_require_authentication(path):
    assert TestClient(app).get("/api/v1/portal/" + path).status_code == 401


def test_export_needs_export_permission(monkeypatch):
    from backend.app.api.v1.endpoints import portal

    auth = Mock()
    auth.require_permission.side_effect = AuthorizationError("Permission denied")
    monkeypatch.setattr(portal, "AuthorizationService", lambda db: auth)
    report_builder = Mock()
    monkeypatch.setattr(portal, "library_analytics", report_builder)
    actor = Mock()
    with pytest.raises(AuthorizationError):
        portal.admin_analytics_export("xlsx", actor, Mock())
    auth.require_permission.assert_called_once_with(actor, "report.export")
    report_builder.assert_not_called()


@pytest.mark.parametrize(
    "file_format,media",
    [
        ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("pdf", "application/pdf"),
    ],
)
def test_export_response_headers(sample, monkeypatch, file_format, media):
    from backend.app.api.v1.endpoints import portal

    db, actor, auth, day = sample
    monkeypatch.setattr(portal, "AuthorizationService", lambda db: auth)
    response = portal.admin_analytics_export(file_format, actor, db, day, day)
    assert response.headers["content-type"] == media
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-disposition"].endswith(f'.{file_format}"')
    assert response.body.startswith(b"PK" if file_format == "xlsx" else b"%PDF")
    assert [call.args[1] for call in auth.require_permission.call_args_list] == [
        "report.export",
        "analytics.read",
    ]
