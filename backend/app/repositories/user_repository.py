from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.models.user import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: UUID) -> User | None:
        statement = select(User).where(
            User.id == user_id,
            User.deleted_at.is_(None),
        )

        return self.db.scalar(statement)

    def get_by_identifier(self, identifier: str) -> User | None:
        identifier = identifier.strip()

        statement = (
            select(User)
            .where(
                or_(
                    User.username == identifier,
                    User.email == identifier,
                ),
                User.deleted_at.is_(None),
            )
            .limit(2)
        )

        users = self.db.scalars(statement).all()

        if len(users) != 1:
            return None

        return users[0]

    def get_by_email(self, email: str) -> User | None:
        statement = select(User).where(
            User.email == email.strip(),
        )

        return self.db.scalar(statement)

    def get_by_username(self, username: str) -> User | None:
        statement = select(User).where(
            User.username == username.strip(),
        )

        return self.db.scalar(statement)

    def update_last_login(self, user: User) -> None:
        user.last_login = datetime.now(UTC)
        self.db.flush()

    def update_password(
        self,
        user: User,
        password_hash: str,
    ) -> None:
        user.password_hash = password_hash
        self.db.flush()

    def create(self, **values) -> User:
        user = User(**values)

        self.db.add(user)
        self.db.flush()
        self.db.refresh(user)

        return user
