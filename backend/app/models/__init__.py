from backend.app.models.catalogue import (
    Author,
    Book,
    BookAuthor,
    Category,
    Publisher,
)
from backend.app.models.inventory import (
    BookCopy,
    BookTransfer,
    Shelf,
)
from backend.app.models.role import (
    Permission,
    Role,
    RolePermission,
    UserRoleAssignment,
)
from backend.app.models.university import (
    College,
    Department,
    Library,
    University,
)
from backend.app.models.user import (
    RefreshToken,
    User,
)

__all__ = [
    "Author",
    "Book",
    "BookAuthor",
    "BookCopy",
    "BookTransfer",
    "Category",
    "College",
    "Department",
    "Library",
    "Permission",
    "Publisher",
    "RefreshToken",
    "Role",
    "RolePermission",
    "Shelf",
    "University",
    "User",
    "UserRoleAssignment",
]


from backend.app.models.circulation import (
    BorrowingPolicy,
    Fine,
    FinePayment,
    Loan,
    LoanRenewal,
    Reservation,
)

__all__ += [
    "BorrowingPolicy",
    "Fine",
    "FinePayment",
    "Loan",
    "LoanRenewal",
    "Reservation",
]


from backend.app.models.digital_library import (
    Bookmark,
    Document,
    DocumentPermission,
    ReadingHistory,
)
from backend.app.models.document import (
    DocumentChunk,
    DocumentImage,
    DocumentPage,
    DocumentTable,
)
from backend.app.models.embedding import DocumentEmbedding
from backend.app.models.processing_job import DocumentProcessingJob

__all__ += [
    "Bookmark",
    "Document",
    "DocumentChunk",
    "DocumentEmbedding",
    "DocumentImage",
    "DocumentPage",
    "DocumentPermission",
    "DocumentProcessingJob",
    "DocumentTable",
    "ReadingHistory",
]


from backend.app.models.audit import AuditLog
from backend.app.models.conversation import (
    AIFeedback,
    ChatMessage,
    ChatSession,
    ChatSessionDocument,
    MessageCitation,
)
from backend.app.models.notification import Notification
from backend.app.models.study_assistant import (
    DocumentSummary,
    Flashcard,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    StudyMaterial,
)

__all__ += [
    "AIFeedback",
    "AuditLog",
    "ChatMessage",
    "ChatSession",
    "ChatSessionDocument",
    "DocumentSummary",
    "Flashcard",
    "MessageCitation",
    "Notification",
    "Quiz",
    "QuizAttempt",
    "QuizQuestion",
    "StudyMaterial",
]


from backend.app.models.integrity import register_integrity_constraints

register_integrity_constraints()


from backend.app.models.integrity import normalize_unique_constraint_names

normalize_unique_constraint_names()
