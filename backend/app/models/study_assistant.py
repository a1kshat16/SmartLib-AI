from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.circulation import enum_type
from backend.app.models.enums import (
    AIProvider,
    DifficultyLevel,
    QuizAttemptStatus,
    StudyMaterialType,
    SummaryType,
)
from backend.app.models.mixins import TimestampMixin, UUIDMixin


class DocumentSummary(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "document_summaries"

    __table_args__ = (
        CheckConstraint(
            "(page_start IS NULL AND page_end IS NULL) OR "
            "(page_start IS NOT NULL AND page_end IS NOT NULL "
            "AND page_start > 0 AND page_end >= page_start)",
            name="valid_summary_pages",
        ),
        CheckConstraint(
            "word_count >= 0",
            name="valid_summary_word_count",
        ),
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        index=True,
    )

    generated_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    summary_type: Mapped[SummaryType] = mapped_column(
        enum_type(SummaryType, "document_summary_type")
    )

    title: Mapped[str] = mapped_column(String(500))
    content: Mapped[str] = mapped_column(Text)

    chapter_title: Mapped[str | None] = mapped_column(String(500))

    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)

    language: Mapped[str] = mapped_column(String(30), default="en")

    word_count: Mapped[int] = mapped_column(Integer, default=0)

    provider: Mapped[AIProvider] = mapped_column(
        enum_type(AIProvider, "summary_provider")
    )

    model_name: Mapped[str] = mapped_column(String(250))

    source_references: Mapped[list | None] = mapped_column(JSONB)


class StudyMaterial(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "study_materials"

    __table_args__ = (
        CheckConstraint(
            "marks IS NULL OR marks IN (5, 8, 12, 15, 20)",
            name="valid_exam_marks",
        ),
        CheckConstraint(
            "material_type <> 'exam_answer' OR marks IS NOT NULL",
            name="exam_answer_requires_marks",
        ),
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        index=True,
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    material_type: Mapped[StudyMaterialType] = mapped_column(
        enum_type(StudyMaterialType, "study_material_type")
    )

    title: Mapped[str] = mapped_column(String(500))
    topic: Mapped[str | None] = mapped_column(String(500))

    question: Mapped[str | None] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)

    marks: Mapped[int | None] = mapped_column(Integer)

    language: Mapped[str] = mapped_column(String(30), default="en")

    provider: Mapped[AIProvider] = mapped_column(
        enum_type(AIProvider, "study_material_provider")
    )

    model_name: Mapped[str] = mapped_column(String(250))

    source_references: Mapped[list | None] = mapped_column(JSONB)


class Quiz(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "quizzes"

    __table_args__ = (
        CheckConstraint(
            "time_limit_minutes IS NULL OR time_limit_minutes > 0",
            name="valid_quiz_time_limit",
        ),
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        index=True,
    )

    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    title: Mapped[str] = mapped_column(String(500))
    topic: Mapped[str | None] = mapped_column(String(500))

    difficulty: Mapped[DifficultyLevel] = mapped_column(
        enum_type(DifficultyLevel, "quiz_difficulty"),
        default=DifficultyLevel.MEDIUM,
    )

    time_limit_minutes: Mapped[int | None] = mapped_column(Integer)

    is_published: Mapped[bool] = mapped_column(Boolean, default=False)

    language: Mapped[str] = mapped_column(String(30), default="en")


class QuizQuestion(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "quiz_questions"

    __table_args__ = (
        UniqueConstraint("quiz_id", "question_number"),
        CheckConstraint(
            "question_number > 0",
            name="positive_question_number",
        ),
        CheckConstraint(
            "marks > 0",
            name="positive_question_marks",
        ),
        CheckConstraint(
            "correct_option BETWEEN 0 AND 3",
            name="valid_correct_option",
        ),
        CheckConstraint(
            "jsonb_typeof(options) = 'array' AND jsonb_array_length(options) = 4",
            name="four_mcq_options",
        ),
    )

    quiz_id: Mapped[UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        index=True,
    )

    question_number: Mapped[int] = mapped_column(Integer)
    question: Mapped[str] = mapped_column(Text)

    options: Mapped[list] = mapped_column(JSONB)

    correct_option: Mapped[int] = mapped_column(Integer)

    explanation: Mapped[str | None] = mapped_column(Text)

    marks: Mapped[int] = mapped_column(Integer, default=1)

    source_references: Mapped[list | None] = mapped_column(JSONB)


class QuizAttempt(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "quiz_attempts"

    __table_args__ = (
        CheckConstraint(
            "score >= 0 AND total_marks >= 0 AND score <= total_marks",
            name="valid_quiz_score",
        ),
        CheckConstraint(
            "time_taken_seconds >= 0",
            name="valid_attempt_duration",
        ),
    )

    quiz_id: Mapped[UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        index=True,
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    status: Mapped[QuizAttemptStatus] = mapped_column(
        enum_type(QuizAttemptStatus, "quiz_attempt_status"),
        default=QuizAttemptStatus.IN_PROGRESS,
    )

    answers: Mapped[dict] = mapped_column(JSONB, default=dict)

    score: Mapped[int] = mapped_column(Integer, default=0)
    total_marks: Mapped[int] = mapped_column(Integer, default=0)

    time_taken_seconds: Mapped[int] = mapped_column(Integer, default=0)

    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def percentage(self) -> float:
        if not self.total_marks:
            return 0.0
        return round((self.score or 0) / self.total_marks * 100, 2)


class Flashcard(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "flashcards"

    __table_args__ = (
        CheckConstraint(
            "review_count >= 0 AND interval_days >= 0",
            name="valid_flashcard_review",
        ),
        CheckConstraint(
            "ease_factor >= 1.3",
            name="valid_ease_factor",
        ),
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        index=True,
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    topic: Mapped[str | None] = mapped_column(String(500))

    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)

    difficulty: Mapped[DifficultyLevel] = mapped_column(
        enum_type(DifficultyLevel, "flashcard_difficulty"),
        default=DifficultyLevel.MEDIUM,
    )

    review_count: Mapped[int] = mapped_column(Integer, default=0)

    interval_days: Mapped[int] = mapped_column(Integer, default=0)

    ease_factor: Mapped[float] = mapped_column(default=2.5)

    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    next_review_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True
    )

    source_references: Mapped[list | None] = mapped_column(JSONB)
