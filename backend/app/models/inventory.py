from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.enums import (
    AcquisitionType,
    BookCopyStatus,
    TransferStatus,
)
from backend.app.models.mixins import (
    TimestampMixin,
    UUIDMixin,
)


class Shelf(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "shelves"

    __table_args__ = (UniqueConstraint("library_id", "code"),)

    library_id: Mapped[UUID] = mapped_column(
        ForeignKey("libraries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    code: Mapped[str] = mapped_column(String(50), nullable=False)

    name: Mapped[str] = mapped_column(String(150), nullable=False)

    floor: Mapped[str | None] = mapped_column(String(30))
    section: Mapped[str | None] = mapped_column(String(100))
    rack: Mapped[str | None] = mapped_column(String(50))

    description: Mapped[str | None] = mapped_column(Text)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BookCopy(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "book_copies"

    __table_args__ = (
        CheckConstraint(
            "purchase_price IS NULL OR purchase_price >= 0",
            name="nonnegative_purchase_price",
        ),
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

    shelf_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("shelves.id", ondelete="SET NULL"),
        index=True,
    )

    accession_number: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )

    barcode: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    qr_code: Mapped[str | None] = mapped_column(String(500), unique=True)

    status: Mapped[BookCopyStatus] = mapped_column(
        Enum(
            BookCopyStatus,
            name="book_copy_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=BookCopyStatus.AVAILABLE,
        nullable=False,
        index=True,
    )

    acquisition_type: Mapped[AcquisitionType] = mapped_column(
        Enum(
            AcquisitionType,
            name="acquisition_type",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=AcquisitionType.PURCHASE,
        nullable=False,
    )

    acquisition_date: Mapped[date | None] = mapped_column(Date)

    purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))

    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)

    supplier: Mapped[str | None] = mapped_column(String(250))
    invoice_number: Mapped[str | None] = mapped_column(String(100))

    condition: Mapped[str] = mapped_column(String(50), default="good", nullable=False)

    notes: Mapped[str | None] = mapped_column(Text)

    last_inventory_check: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    @property
    def is_available(self) -> bool:
        return self.status == BookCopyStatus.AVAILABLE


class BookTransfer(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "book_transfers"

    __table_args__ = (
        CheckConstraint(
            "source_library_id <> destination_library_id",
            name="different_transfer_libraries",
        ),
    )

    book_copy_id: Mapped[UUID] = mapped_column(
        ForeignKey("book_copies.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source_library_id: Mapped[UUID] = mapped_column(
        ForeignKey("libraries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    destination_library_id: Mapped[UUID] = mapped_column(
        ForeignKey("libraries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    requested_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    approved_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    received_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    status: Mapped[TransferStatus] = mapped_column(
        Enum(
            TransferStatus,
            name="transfer_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=TransferStatus.REQUESTED,
        nullable=False,
        index=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    reason: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
