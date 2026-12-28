from uuid import UUID

from sqlalchemy import (
    Boolean,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import Base
from backend.app.models.mixins import TimestampMixin, UUIDMixin


class University(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "universities"

    name: Mapped[str] = mapped_column(String(250), nullable=False)

    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)

    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(100))

    country: Mapped[str] = mapped_column(String(100), default="India")

    website: Mapped[str | None] = mapped_column(String(500))

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    colleges: Mapped[list["College"]] = relationship(back_populates="university")

    libraries: Mapped[list["Library"]] = relationship(back_populates="university")


class College(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "colleges"

    __table_args__ = (UniqueConstraint("university_id", "code"),)

    university_id: Mapped[UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(250), nullable=False)

    code: Mapped[str] = mapped_column(String(30), nullable=False)

    address: Mapped[str | None] = mapped_column(Text)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    university: Mapped["University"] = relationship(back_populates="colleges")

    departments: Mapped[list["Department"]] = relationship(back_populates="college")

    libraries: Mapped[list["Library"]] = relationship(
        back_populates="college", foreign_keys="Library.college_id"
    )


class Department(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "departments"

    __table_args__ = (UniqueConstraint("college_id", "code"),)

    college_id: Mapped[UUID] = mapped_column(
        ForeignKey("colleges.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)

    code: Mapped[str] = mapped_column(String(30), nullable=False)

    description: Mapped[str | None] = mapped_column(Text)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    college: Mapped["College"] = relationship(back_populates="departments")


class Library(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "libraries"

    __table_args__ = (UniqueConstraint("university_id", "code"),)

    university_id: Mapped[UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    college_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("colleges.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(250), nullable=False)

    code: Mapped[str] = mapped_column(String(30), nullable=False)

    location: Mapped[str | None] = mapped_column(String(250))
    description: Mapped[str | None] = mapped_column(Text)

    is_central: Mapped[bool] = mapped_column(Boolean, default=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    university: Mapped["University"] = relationship(back_populates="libraries")

    college: Mapped["College | None"] = relationship(
        back_populates="libraries", foreign_keys="Library.college_id"
    )
