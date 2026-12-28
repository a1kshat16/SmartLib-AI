"""Advanced learning tests use controlled AI outputs, not live model calls."""

import json
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from backend.app.main import app
from backend.app.schemas.library_operations import SearchResult
from backend.app.services.learning import study


@pytest.fixture
def mocked(monkeypatch):
    auth = Mock()
    actor = SimpleNamespace(id=uuid4(), university_id=uuid4())
    db = Mock()
    rate = Mock()
    provider = Mock(return_value="ollama")
    model = Mock()
    monkeypatch.setattr(study, "AuthorizationService", lambda db: auth)
    monkeypatch.setattr(study, "enforce_rate_limit", rate)
    monkeypatch.setattr(study, "provider_name", provider)
    monkeypatch.setattr(study, "generate", model)
    return actor, db, auth, model


def quiz(source=None):
    return {
        "items": [
            {
                "question": "What is the key concept?",
                "options": ["Alpha", "Beta", "Gamma", "Delta"],
                "correct_index": 1,
                "explanation": "Beta is supported by the passage.",
                "source_number": source,
            }
        ],
        "warning": "",
    }


def doc_sample():
    return SimpleNamespace(
        id=uuid4(),
        title="A study PDF",
        page_count=3,
        allow_cloud_processing=False,
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"mode": "quiz"},
        {"mode": "quiz", "page": 1, "focus": "ML"},
        {"mode": "flashcards", "focus": "ML", "quantity": 100},
        {"mode": "notes", "focus": "ML", "language": "unsupported"},
        {"mode": "quiz", "focus": "ML", "role": "super_admin"},
    ],
)
def test_invalid_study_input(payload):
    with pytest.raises(ValidationError):
        study.StudyRequest(**payload)


def test_general_quiz_uses_language_and_validated_answers(mocked):
    actor, db, auth, model = mocked
    model.return_value = (json.dumps(quiz()), "ollama", "fixture")
    result = study.create_study(
        study.StudyRequest(
            mode="quiz", focus="ML", language="Hindi", quantity=3, difficulty="exam"
        ),
        actor,
        db,
        "system rules",
    )
    auth.require_permission.assert_called_once_with(actor, "ai.study")
    assert result["items"][0]["correct_index"] == 1
    assert result["sources"] == [] and result["model"] == "fixture"
    assert result["warning"]  # Only one valid item, not the requested three.
    assert "Hindi" in model.call_args.args[1] and "exam" in model.call_args.args[1]
    assert '"source_number":null' in model.call_args.args[1]
    assert model.call_args.kwargs["structured"] is True


def test_requires_study_permission_before_provider(mocked):
    actor, db, auth, model = mocked
    auth.require_permission.side_effect = HTTPException(403)
    with pytest.raises(HTTPException) as exc:
        study.create_study(
            study.StudyRequest(mode="quiz", focus="AI"), actor, db, "system"
        )
    assert exc.value.status_code == 403
    model.assert_not_called()


def test_exact_page_is_source_only(monkeypatch, mocked):
    actor, db, _, model = mocked
    doc = doc_sample()
    require = Mock(return_value=doc)
    retrieve = Mock(
        side_effect=AssertionError("Exact page must not retrieve other pages")
    )
    monkeypatch.setattr(study, "require_document", require)
    monkeypatch.setattr(study, "retrieve", retrieve)
    db.scalar.return_value = SimpleNamespace(
        extracted_text="Unique evidence from selected page number two."
    )
    model.return_value = (json.dumps(quiz(1)), "ollama", "fixture")
    payload = study.StudyRequest(mode="quiz", document_id=doc.id, page=2)
    result = study.create_study(payload, actor, db, "system")
    require.assert_called_once_with(db, actor, doc.id)
    retrieve.assert_not_called()
    assert result["sources"][0]["page"] == 2 and result["page"] == 2
    statement = db.scalar.call_args.args[0].compile(dialect=postgresql.dialect())
    assert "document_pages.document_id" in str(statement)
    assert "document_pages.page_number" in str(statement)
    assert doc.id in statement.params.values() and 2 in statement.params.values()
    assert "Unique evidence" in model.call_args.args[1]


def test_whole_pdf_uses_bounded_retrieved_passages(monkeypatch, mocked):
    actor, db, _, model = mocked
    doc = doc_sample()
    monkeypatch.setattr(study, "require_document", Mock(return_value=doc))
    retrieve = Mock(
        return_value=[SimpleNamespace(page_start=2, content="x" * 10000)] * 8
    )
    monkeypatch.setattr(study, "retrieve", retrieve)
    model.return_value = (json.dumps(quiz(1)), "ollama", "fixture")
    result = study.create_study(
        study.StudyRequest(mode="quiz", document_id=doc.id, focus="networks"),
        actor,
        db,
        "system",
    )
    retrieve.assert_called_once_with(db, doc, "networks")
    assert "not every page" in result["coverage_warning"]
    assert len(result["sources"]) <= 6
    assert sum(len(s["excerpt"]) for s in result["sources"]) <= study.MAX_SOURCE_CHARS


@pytest.mark.parametrize(
    "page,text,expected", [(4, "readable content", 400), (1, "", 422)]
)
def test_invalid_page_fails_before_model(monkeypatch, mocked, page, text, expected):
    actor, db, _, model = mocked
    doc = doc_sample()
    monkeypatch.setattr(study, "require_document", Mock(return_value=doc))
    db.scalar.return_value = SimpleNamespace(extracted_text=text)
    with pytest.raises(HTTPException) as exc:
        study.create_study(
            study.StudyRequest(mode="notes", document_id=doc.id, page=page),
            actor,
            db,
            "system",
        )
    assert exc.value.status_code == expected
    model.assert_not_called()


def test_inaccessible_document_never_reaches_model(monkeypatch, mocked):
    actor, db, _, model = mocked
    monkeypatch.setattr(study, "require_document", Mock(side_effect=HTTPException(404)))
    with pytest.raises(HTTPException) as exc:
        study.create_study(
            study.StudyRequest(mode="notes", document_id=uuid4(), page=1),
            actor,
            db,
            "system",
        )
    assert exc.value.status_code == 404
    model.assert_not_called()


def test_document_cloud_consent_separately_required(monkeypatch, mocked):
    actor, db, _, model = mocked
    doc = doc_sample()
    monkeypatch.setattr(study, "provider_name", Mock(return_value="gemini"))
    monkeypatch.setattr(study, "require_document", Mock(return_value=doc))
    with pytest.raises(HTTPException) as exc:
        study.create_study(
            study.StudyRequest(mode="notes", document_id=doc.id, cloud_consent=True),
            actor,
            db,
            "system",
        )
    assert exc.value.status_code == 403
    model.assert_not_called()


@pytest.mark.parametrize(
    "problem",
    [
        "index",
        "duplicates",
        "extra_option",
        "bad_source",
        "no_source",
        "duplicate_question",
    ],
)
def test_invalid_model_quiz_rejected(problem):
    source = [{"number": 1}]
    result = quiz(1)
    item = result["items"][0]
    if problem == "index":
        item["correct_index"] = 4
    elif problem == "duplicates":
        item["options"] = ["Alpha", "alpha", "Beta", "Gamma"]
    elif problem == "extra_option":
        item["options"].append("Zeta")
    elif problem == "bad_source":
        item["source_number"] = 9
    elif problem == "no_source":
        item.pop("source_number")
    else:
        result["items"].append(item.copy())
    with pytest.raises(HTTPException) as exc:
        study.validate_study_answer(
            json.dumps(result),
            study.StudyRequest(mode="quiz", document_id=uuid4()),
            source,
        )
    assert exc.value.status_code == 502


def test_general_material_cannot_claim_source():
    with pytest.raises(HTTPException) as exc:
        study.validate_study_answer(
            json.dumps(quiz(1)), study.StudyRequest(mode="quiz", focus="AI"), []
        )
    assert exc.value.status_code == 502


@pytest.mark.parametrize(
    "mode,data",
    [
        (
            "flashcards",
            {"items": [{"front": "Define ML", "back": "Learning from data"}]},
        ),
        ("notes", {"summary": "One topic", "items": [{"text": "Important concept"}]}),
    ],
)
def test_valid_structured_study_modes(mode, data):
    result = study.validate_study_answer(
        json.dumps(data), study.StudyRequest(mode=mode, focus="ML"), []
    )
    assert result["items"][0]["source_number"] is None


def book(actor, title, university_id=None):
    return SearchResult(
        id=uuid4(),
        university_id=university_id or actor.university_id,
        title=title,
        subtitle=None,
        isbn10=None,
        isbn13=None,
        language="English",
        publication_year=2024,
        category_id=None,
        publisher_id=None,
        is_reference_only=False,
        authors=["Test Author"],
        available_copies=2,
        total_copies=3,
        relevance=1.0,
    )


def test_candidates_deduplicate_and_scope(monkeypatch, mocked):
    actor, db, _, _ = mocked
    real = book(actor, "Data science")
    foreign = book(actor, "Foreign title", uuid4())
    search = Mock()
    search.search.return_value = {"items": [real, real, foreign]}
    monkeypatch.setattr(study, "SearchService", lambda db: search)
    result = study.candidate_books(
        db, actor, study.RecommendRequest(topic="Data science", available_only=True)
    )
    assert [item.id for item in result] == [real.id]
    assert all(call.args[7] is True for call in search.search.call_args_list)


def test_recommendation_cannot_invent_book_ids():
    actor = SimpleNamespace(university_id=uuid4())
    real = book(actor, "Real title")
    result = study.validate_recommendations(
        '{"items":[{"candidate_number":1,"reason":"Matches topic"}]}', [real]
    )
    assert result[0]["id"] == real.id and result[0]["title"] == "Real title"
    for raw in [
        '{"items":[{"candidate_number":2,"reason":"Invented"}]}',
        '{"items":[{"candidate_number":1,"reason":"A"},{"candidate_number":1,"reason":"B"}]}',
    ]:
        with pytest.raises(ValueError):
            study.validate_recommendations(raw, [real])


def test_recommendations_are_real_and_ai_ranked(monkeypatch, mocked):
    actor, db, auth, model = mocked
    a, b = book(actor, "Python"), book(actor, "Machine Learning")
    monkeypatch.setattr(study, "candidate_books", Mock(return_value=[a, b]))
    model.return_value = (
        '{"items":[{"candidate_number":2,"reason":"Topic match"}]}',
        "ollama",
        "fixture",
    )
    result = study.recommend_books(
        study.RecommendRequest(topic="ML"), actor, db, "system"
    )
    assert result["ranked_by"] == "ai" and result["items"][0]["id"] == b.id
    assert [call.args[1] for call in auth.require_permission.call_args_list] == [
        "ai.study",
        "book.read",
    ]


def test_ai_failure_explicit_catalogue_fallback(monkeypatch, mocked):
    actor, db, _, model = mocked
    real = book(actor, "Actual catalogue title")
    monkeypatch.setattr(study, "candidate_books", Mock(return_value=[real]))
    model.side_effect = HTTPException(503)
    result = study.recommend_books(
        study.RecommendRequest(topic="ML"), actor, db, "system"
    )
    assert result["ranked_by"] == "catalogue" and result["items"][0]["id"] == real.id
    assert result["model"] is None and "unavailable" in result["warning"]


def test_no_matches_does_not_call_model(monkeypatch, mocked):
    actor, db, _, model = mocked
    monkeypatch.setattr(study, "candidate_books", Mock(return_value=[]))
    result = study.recommend_books(
        study.RecommendRequest(topic="ML"), actor, db, "system"
    )
    assert result["items"] == [] and result["warning"]
    model.assert_not_called()


def test_new_routes_require_authentication():
    client = TestClient(app)
    assert (
        client.post(
            "/api/v1/learning/study", json={"mode": "quiz", "focus": "ML"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/learning/recommendations", json={"topic": "ML"}
        ).status_code
        == 401
    )
