from enum import StrEnum


class UserRole(StrEnum):
    SUPER_ADMIN = "super_admin"
    UNIVERSITY_ADMIN = "university_admin"
    LIBRARIAN = "librarian"
    FACULTY = "faculty"
    STUDENT = "student"


class UserStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class BookCopyStatus(StrEnum):
    AVAILABLE = "available"
    ISSUED = "issued"
    RESERVED = "reserved"
    DAMAGED = "damaged"
    LOST = "lost"
    MAINTENANCE = "maintenance"
    IN_TRANSIT = "in_transit"


class LoanStatus(StrEnum):
    ACTIVE = "active"
    RETURNED = "returned"
    OVERDUE = "overdue"
    LOST = "lost"


class ReservationStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class FineStatus(StrEnum):
    UNPAID = "unpaid"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    WAIVED = "waived"


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentVisibility(StrEnum):
    PRIVATE = "private"
    DEPARTMENT = "department"
    UNIVERSITY = "university"


class ChunkType(StrEnum):
    TEXT = "text"
    TABLE = "table"
    IMAGE = "image"
    EQUATION = "equation"
    OCR = "ocr"


class AIProvider(StrEnum):
    OLLAMA = "ollama"
    GEMINI = "gemini"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SummaryType(StrEnum):
    BOOK = "book"
    CHAPTER = "chapter"
    PAGE = "page"
    REVISION = "revision"
    CUSTOM = "custom"


class NotificationType(StrEnum):
    OVERDUE = "overdue"
    DUE_REMINDER = "due_reminder"
    RESERVATION = "reservation"
    FINE = "fine"
    DOCUMENT_READY = "document_ready"
    SYSTEM = "system"


class TransferStatus(StrEnum):
    REQUESTED = "requested"
    APPROVED = "approved"
    IN_TRANSIT = "in_transit"
    RECEIVED = "received"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class AcquisitionType(StrEnum):
    PURCHASE = "purchase"
    DONATION = "donation"
    EXCHANGE = "exchange"
    OTHER = "other"


class FineType(StrEnum):
    OVERDUE = "overdue"
    LOST_BOOK = "lost_book"
    DAMAGED_BOOK = "damaged_book"
    OTHER = "other"


class PaymentMethod(StrEnum):
    CASH = "cash"
    UPI = "upi"
    CARD = "card"
    BANK_TRANSFER = "bank_transfer"
    OTHER = "other"


class StudyMaterialType(StrEnum):
    SHORT_NOTES = "short_notes"
    REVISION_NOTES = "revision_notes"
    EXAM_ANSWER = "exam_answer"
    IMPORTANT_QUESTIONS = "important_questions"
    SIMPLIFIED_EXPLANATION = "simplified_explanation"
    COMPARISON = "comparison"
    STUDY_PLAN = "study_plan"


class DifficultyLevel(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class QuizAttemptStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"
