from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.enums import (
    FineStatus,
    FineType,
    LoanStatus,
    PaymentMethod,
    ReservationStatus,
)
from backend.app.models.mixins import (
    TimestampMixin,
    UUIDMixin,
)


def enum_type(enum_class, name):
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        values_callable=lambda enum: [item.value for item in enum],
    )


class BorrowingPolicy(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "borrowing_policies"

    __table_args__ = (
        UniqueConstraint("university_id", "role_id"),
        CheckConstraint(
            "max_books > 0",
            name="positive_max_books",
        ),
        CheckConstraint(
            "loan_days > 0",
            name="positive_loan_days",
        ),
        CheckConstraint(
            "max_renewals >= 0",
            name="valid_max_renewals",
        ),
        CheckConstraint(
            "renewal_days > 0",
            name="positive_renewal_days",
        ),
        CheckConstraint(
            "fine_per_day >= 0 AND max_fine >= 0",
            name="valid_fine_amounts",
        ),
        CheckConstraint(
            "reservation_hold_hours > 0",
            name="positive_hold_hours",
        ),
    )

    university_id: Mapped[UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    role_id: Mapped[UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False,
    )

    max_books: Mapped[int] = mapped_column(Integer, default=5, nullable=False)

    loan_days: Mapped[int] = mapped_column(Integer, default=14, nullable=False)

    max_renewals: Mapped[int] = mapped_column(Integer, default=2, nullable=False)

    renewal_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)

    fine_per_day: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("2.00"),
        nullable=False,
    )

    max_fine: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("500.00"),
        nullable=False,
    )

    reservation_hold_hours: Mapped[int] = mapped_column(
        Integer, default=48, nullable=False
    )

    block_on_unpaid_fine: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Loan(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "loans"

    __table_args__ = (
        CheckConstraint(
            "due_at > issued_at",
            name="valid_due_date",
        ),
        CheckConstraint(
            "returned_at IS NULL OR returned_at >= issued_at",
            name="valid_return_date",
        ),
        CheckConstraint(
            "renewal_count >= 0",
            name="valid_renewal_count",
        ),
        CheckConstraint(
            "fine_per_day >= 0",
            name="nonnegative_fine_rate",
        ),
        CheckConstraint(
            "max_fine >= 0",
            name="nonnegative_fine_limit",
        ),
        CheckConstraint(
            "status <> 'returned' OR returned_at IS NOT NULL",
            name="returned_status_requires_date",
        ),
        Index(
            "uq_loans_active_book_copy",
            "book_copy_id",
            unique=True,
            postgresql_where=text("status IN ('active', 'overdue')"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    book_copy_id: Mapped[UUID] = mapped_column(
        ForeignKey("book_copies.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    library_id: Mapped[UUID] = mapped_column(
        ForeignKey("libraries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    issued_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    returned_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    status: Mapped[LoanStatus] = mapped_column(
        enum_type(LoanStatus, "loan_status"),
        default=LoanStatus.ACTIVE,
        nullable=False,
        index=True,
    )

    renewal_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    fine_per_day: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("2.00"),
        nullable=False,
    )

    max_fine: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("500.00"),
        nullable=False,
    )

    issue_condition: Mapped[str | None] = mapped_column(String(100))

    return_condition: Mapped[str | None] = mapped_column(String(100))

    notes: Mapped[str | None] = mapped_column(Text)

    @property
    def is_overdue(self) -> bool:
        return self.status in {
            LoanStatus.ACTIVE,
            LoanStatus.OVERDUE,
        } and self.due_at < datetime.now(UTC)


class LoanRenewal(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "loan_renewals"

    __table_args__ = (
        CheckConstraint(
            "new_due_at > previous_due_at",
            name="valid_renewal_date",
        ),
    )

    loan_id: Mapped[UUID] = mapped_column(
        ForeignKey("loans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    renewed_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    previous_due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    new_due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    reason: Mapped[str | None] = mapped_column(Text)


class Reservation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "reservations"

    __table_args__ = (
        Index(
            "uq_reservations_active_user_book",
            "user_id",
            "book_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'ready')"),
        ),
        Index(
            "uq_reservations_ready_copy",
            "allocated_copy_id",
            unique=True,
            postgresql_where=text("status = 'ready'"),
        ),
        CheckConstraint(
            "status <> 'ready' OR "
            "(allocated_copy_id IS NOT NULL "
            "AND expires_at IS NOT NULL)",
            name="ready_requires_copy_and_expiry",
        ),
        Index(
            "ix_reservations_waiting_queue",
            "book_id",
            "library_id",
            "status",
            "created_at",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    book_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    library_id: Mapped[UUID] = mapped_column(
        ForeignKey("libraries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    allocated_copy_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("book_copies.id", ondelete="RESTRICT")
    )

    status: Mapped[ReservationStatus] = mapped_column(
        enum_type(ReservationStatus, "reservation_status"),
        default=ReservationStatus.PENDING,
        nullable=False,
        index=True,
    )

    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        index=True,
    )

    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    notes: Mapped[str | None] = mapped_column(Text)


class Fine(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "fines"

    __table_args__ = (
        CheckConstraint(
            "amount >= 0",
            name="nonnegative_fine",
        ),
        CheckConstraint(
            "paid_amount >= 0 AND waived_amount >= 0",
            name="nonnegative_settlement",
        ),
        CheckConstraint(
            "paid_amount + waived_amount <= amount",
            name="settlement_not_above_fine",
        ),
        Index(
            "uq_fines_overdue_per_loan",
            "loan_id",
            unique=True,
            postgresql_where=text("fine_type = 'overdue' AND loan_id IS NOT NULL"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    loan_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("loans.id", ondelete="RESTRICT"),
        index=True,
    )

    fine_type: Mapped[FineType] = mapped_column(
        enum_type(FineType, "fine_type"),
        default=FineType.OVERDUE,
        nullable=False,
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )

    waived_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)

    status: Mapped[FineStatus] = mapped_column(
        enum_type(FineStatus, "fine_status"),
        default=FineStatus.UNPAID,
        nullable=False,
        index=True,
    )

    waived_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    waiver_reason: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)

    @property
    def outstanding_amount(self) -> Decimal:
        return (
            self.amount
            - (self.paid_amount or Decimal("0.00"))
            - (self.waived_amount or Decimal("0.00"))
        )


class FinePayment(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "fine_payments"

    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="positive_payment_amount",
        ),
    )

    fine_id: Mapped[UUID] = mapped_column(
        ForeignKey("fines.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    received_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    payment_method: Mapped[PaymentMethod] = mapped_column(
        enum_type(PaymentMethod, "payment_method"),
        nullable=False,
    )

    receipt_number: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )

    transaction_reference: Mapped[str | None] = mapped_column(String(200), unique=True)

    paid_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    notes: Mapped[str | None] = mapped_column(Text)
