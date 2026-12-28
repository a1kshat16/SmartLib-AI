"""Database-backed learning tests, with the model response explicitly mocked."""

from io import BytesIO
from uuid import uuid4

import fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.v1.endpoints import learning
from backend.app.core.config import settings
from backend.app.core.security import create_access_token
from backend.app.database.session import engine, get_db
from backend.app.main import app
from backend.app.models import User


@pytest.fixture
def learning_context(monkeypatch, tmp_path):
    connection = engine.connect()
    tx = connection.begin()
    db = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )
    monkeypatch.setattr(settings, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(settings, "AI_EMBED_MODEL", "")
    monkeypatch.setattr(settings, "AI_PROVIDER", "ollama")
    monkeypatch.setattr(settings, "OLLAMA_VISION_MODEL", "mock-vision")
    monkeypatch.setattr(learning, "enforce_rate_limit", lambda *a: None)

    def override():
        yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    student = db.scalar(select(User).where(User.username == "demo_student"))
    admin = db.scalar(select(User).where(User.username == "smartlib_admin"))
    assert student and admin, "Run seed_database --demo before integration tests"
    headers = lambda u: {"Authorization": "Bearer " + create_access_token(str(u.id))}
    with TestClient(app) as client:
        yield client, headers(student), headers(admin)
    db.close()
    tx.rollback()
    connection.close()


def test_pdf_upload_private_and_page_scoped_ask(learning_context, monkeypatch):
    client, student, admin = learning_context
    with fitz.open() as pdf:
        pdf.new_page().insert_text(
            (70, 70),
            "Machine learning estimates models from data and evaluates prediction quality.",
        )
        pdf.new_page().insert_text(
            (70, 70),
            "Database indexing speeds retrieval of rows using keys and filters.",
        )
        content = pdf.tobytes()
    upload = client.post(
        "/api/v1/learning/documents",
        headers=student,
        files={"file": ("demo.pdf", content, "application/pdf")},
        data={"title": "Learning fixture " + uuid4().hex},
    )
    assert upload.status_code == 201, upload.text
    doc = upload.json()["id"]
    assert (
        client.get(f"/api/v1/learning/documents/{doc}", headers=admin).status_code
        == 404
    )
    seen = {}

    def model(system, prompt, **kw):
        seen["prompt"] = prompt
        return "Learning methods use data [1].", "ollama", "mock"

    monkeypatch.setattr(learning, "generate", model)
    answer = client.post(
        "/api/v1/learning/ask",
        headers=student,
        json={"question": "What is machine learning?", "document_id": doc, "page": 1},
    )
    assert answer.status_code == 200, answer.text
    assert answer.json()["sources"][0]["page"] == 1
    assert "Database indexing" not in seen["prompt"]


def test_scan_and_reject_multiple_pages(learning_context, monkeypatch):
    client, student, _ = learning_context
    image = BytesIO()
    Image.new("RGB", (300, 400), "white").save(image, format="PNG")

    def model(system, prompt, **kw):
        return (
            '{"single_page":true,"extracted_text":"Learning patterns from data.",'
            '"summary":"Learning from data.","key_points":["Data"],'
            '"questions":[{"question":"What is learned?","answer":"Patterns."}],"warning":""}',
            "ollama",
            "mock",
        )

    monkeypatch.setattr(learning, "generate", model)
    upload = client.post(
        "/api/v1/learning/scan",
        headers=student,
        files={"file": ("page.png", image.getvalue(), "image/png")},
        data={"single_page_confirmed": "true"},
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["document"]["pages"] == 1
    assert len(upload.json()["analysis"]["questions"]) == 1
    monkeypatch.setattr(
        learning,
        "generate",
        lambda *a, **kw: ('{"single_page":false}', "ollama", "mock"),
    )
    rejected = client.post(
        "/api/v1/learning/scan",
        headers=student,
        files={"file": ("page.png", image.getvalue(), "image/png")},
        data={"single_page_confirmed": "true"},
    )
    assert rejected.status_code == 422
