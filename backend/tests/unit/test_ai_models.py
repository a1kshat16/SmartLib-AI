import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from backend.app.database.base import Base
from backend.app.models.audit import AuditLog
from backend.app.models.conversation import (
    AIFeedback,
    ChatSession,
    ChatSessionDocument,
    MessageCitation,
)
from backend.app.models.enums import (
    DifficultyLevel,
    MessageRole,
    QuizAttemptStatus,
    StudyMaterialType,
    SummaryType,
)
from backend.app.models.notification import Notification
from backend.app.models.study_assistant import (
    Flashcard,
    QuizAttempt,
    QuizQuestion,
    StudyMaterial,
)


def test_ai_conversation_tables():
    expected = {
        "chat_sessions",
        "chat_session_documents",
        "chat_messages",
        "message_citations",
        "ai_feedback",
    }
    assert expected <= set(Base.metadata.tables)


def test_study_assistant_tables():
    expected = {
        "document_summaries",
        "study_materials",
        "quizzes",
        "quiz_questions",
        "quiz_attempts",
        "flashcards",
    }
    assert expected <= set(Base.metadata.tables)


def test_administration_tables():
    assert {"notifications", "audit_logs"} <= set(Base.metadata.tables)


def test_chat_document_composite_key():
    columns = ChatSessionDocument.__table__.primary_key.columns
    assert set(columns.keys()) == {"session_id", "document_id"}


def test_chat_cloud_disabled():
    assert ChatSession.__table__.c.allow_cloud_processing.default.arg is False


def test_message_roles():
    assert MessageRole.USER.value == "user"
    assert MessageRole.ASSISTANT.value == "assistant"
    assert MessageRole.SYSTEM.value == "system"


def test_citation_page_constraint():
    ddl = str(
        CreateTable(MessageCitation.__table__).compile(dialect=postgresql.dialect())
    )
    assert "page_end >= page_start" in ddl


def test_feedback_rating_constraint():
    ddl = str(CreateTable(AIFeedback.__table__).compile(dialect=postgresql.dialect()))
    assert "rating BETWEEN 1 AND 5" in ddl


def test_summary_types():
    assert SummaryType.BOOK.value == "book"
    assert SummaryType.CHAPTER.value == "chapter"
    assert SummaryType.PAGE.value == "page"


def test_exam_answer_marks():
    ddl = str(
        CreateTable(StudyMaterial.__table__).compile(dialect=postgresql.dialect())
    )
    assert "marks IN (5, 8, 12, 15, 20)" in ddl


def test_study_material_types():
    assert StudyMaterialType.EXAM_ANSWER.value == "exam_answer"
    assert StudyMaterialType.SHORT_NOTES.value == "short_notes"


def test_quiz_difficulty():
    assert DifficultyLevel.EASY.value == "easy"
    assert DifficultyLevel.MEDIUM.value == "medium"
    assert DifficultyLevel.HARD.value == "hard"


def test_quiz_option_constraint():
    ddl = str(CreateTable(QuizQuestion.__table__).compile(dialect=postgresql.dialect()))
    assert "jsonb_array_length(options) = 4" in ddl


@pytest.mark.parametrize(
    "score,total,expected",
    [
        (0, 0, 0.0),
        (0, 10, 0.0),
        (5, 10, 50.0),
        (8, 10, 80.0),
        (10, 10, 100.0),
    ],
)
def test_quiz_percentage(score, total, expected):
    attempt = QuizAttempt(score=score, total_marks=total)
    assert attempt.percentage == expected


def test_quiz_attempt_status():
    assert QuizAttemptStatus.IN_PROGRESS.value == "in_progress"
    assert QuizAttemptStatus.COMPLETED.value == "completed"


def test_flashcard_defaults():
    assert Flashcard.__table__.c.review_count.default.arg == 0
    assert Flashcard.__table__.c.ease_factor.default.arg == 2.5


def test_notification_unread_default():
    assert Notification.__table__.c.is_read.default.arg is False


def test_notification_deduplication():
    assert Notification.__table__.c.deduplication_key.unique


def test_audit_log_timestamp():
    assert AuditLog.__table__.c.created_at.server_default is not None


def test_complete_database_schema():
    assert len(Base.metadata.tables) == 47

    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
        assert "CREATE TABLE" in ddl
