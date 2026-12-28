from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import fitz
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.models import Document
from backend.app.services.learning.library import access_filter
from backend.app.services.learning.processing import (
    chunks,
    extract_pdf,
    normalize_photo,
)
from backend.app.services.learning.provider import generate, parse_json, provider_name
from backend.app.services.notifications import mailer


def test_pdf_text_extraction():
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text(
            (72, 72),
            "Machine learning uses data to identify patterns and support decisions.",
        )
        data = pdf.tobytes()
    pages = extract_pdf(data)
    assert len(pages) == 1
    assert "Machine learning" in pages[0]["text"]
    assert pages[0]["number"] == 1


def test_invalid_pdf_rejected():
    with pytest.raises(HTTPException) as exc:
        extract_pdf(b"not a pdf")
    assert exc.value.status_code == 400


def test_image_normalization():
    source = BytesIO()
    Image.new("RGB", (350, 500), "white").save(source, format="PNG")
    jpg = normalize_photo(source.getvalue())
    assert jpg.startswith(b"\xff\xd8")
    with Image.open(BytesIO(jpg)) as image:
        assert image.size == (350, 500)


def test_invalid_image_rejected():
    with pytest.raises(HTTPException):
        normalize_photo(b"invalid image")


def test_chunks_preserve_overlap_and_hash():
    text = " ".join(f"word{i}" for i in range(30))
    result = list(chunks(text, size=10, overlap=2))
    assert result[0][0].split()[-2:] == result[1][0].split()[:2]
    assert len(result[0][2]) == 64


def test_structured_model_json():
    assert parse_json('{"summary":"One page"}')["summary"] == "One page"
    with pytest.raises(HTTPException) as exc:
        parse_json("not json")
    assert exc.value.status_code == 502


def test_cloud_consent_is_required(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "ALLOW_CLOUD_PROCESSING", False)
    with pytest.raises(HTTPException) as exc:
        provider_name(True)
    assert exc.value.status_code == 403


def test_local_model_request(monkeypatch):
    from backend.app.services.learning import provider

    monkeypatch.setattr(settings, "AI_PROVIDER", "ollama")
    monkeypatch.setattr(settings, "OLLAMA_TEXT_MODEL", "test-model")
    sent = {}

    class Client:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, json):
            sent.update(url=url, payload=json)
            return SimpleNamespace(
                raise_for_status=lambda: None,
                json=lambda: {"message": {"content": "Test answer"}},
            )

    monkeypatch.setattr(provider.httpx, "Client", Client)
    assert generate("Use evidence", "What is ML?") == (
        "Test answer",
        "ollama",
        "test-model",
    )
    assert sent["url"].endswith("/api/chat")
    assert sent["payload"]["stream"] is False


def test_private_document_access_predicate_scoped():
    actor = SimpleNamespace(university_id=uuid4(), id=uuid4(), department_id=uuid4())
    stmt = select(Document).where(access_filter(actor))
    sql = str(stmt.compile(dialect=postgresql.dialect()))
    assert "documents.university_id" in sql
    assert "documents.uploaded_by" in sql
    assert "documents.deleted_at IS NULL" in sql
    assert "documents.department_id" in sql


def test_smtp_html_is_escaped(monkeypatch):
    sent = {}
    monkeypatch.setattr(settings, "SMTP_ENABLED", True)
    monkeypatch.setattr(settings, "SMTP_SECURITY", "none")
    monkeypatch.setattr(settings, "SMTP_USERNAME", "")
    monkeypatch.setattr(settings, "SMTP_ALLOW_DEMO_RECIPIENTS", True)

    class Transport:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def send_message(self, message):
            sent["message"] = message
            return {}

    monkeypatch.setattr(mailer.smtplib, "SMTP", Transport)
    mailer.send_email("student@example.com", "Test", "Hello <script>")
    parts = list(sent["message"].iter_parts())
    assert "&lt;script&gt;" in parts[1].get_content()
    assert "<script>" not in parts[1].get_content()


def test_protected_new_routes():
    with TestClient(app) as client:
        assert client.get("/api/v1/portal/admin-overview").status_code == 401
        assert client.get("/api/v1/learning/documents").status_code == 401
        assert client.get("/api/v1/portal/email-log").status_code == 401
        assert (
            client.post(
                "/api/v1/learning/ask", json={"question": "Explain"}
            ).status_code
            == 401
        )
