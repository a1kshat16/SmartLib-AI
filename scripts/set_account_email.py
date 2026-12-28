"""Local operator utility: update a demo account to a real institutional email."""
import argparse

from sqlalchemy import select

from backend.app.database.session import SessionLocal
from backend.app.models import User
from backend.app.repositories.token_repository import TokenRepository


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    parser.add_argument("email")
    args = parser.parse_args()
    email = args.email.strip().lower()
    if email.count("@") != 1 or "." not in email.partition("@")[2] or any(c.isspace() for c in email):
        raise SystemExit("Invalid email.")
    with SessionLocal.begin() as db:
        user = db.scalar(select(User).where(User.username == args.username).with_for_update())
        if not user:
            raise SystemExit("Account not found.")
        if db.scalar(select(User.id).where(User.email == email, User.id != user.id)):
            raise SystemExit("Email belongs to another account.")
        user.email = email
        user.is_verified = False
        TokenRepository(db).revoke_all(user.id)
    print("Email updated and marked unverified. Sign in and request verification.")


if __name__ == "__main__":
    main()
