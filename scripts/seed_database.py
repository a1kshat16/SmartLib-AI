"""Idempotent initial roles, permissions, administrator and optional demo catalogue."""

import argparse
import getpass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.app.models  # noqa: F401
from backend.app.core.permissions import PERMISSIONS, ROLE_PERMISSIONS
from backend.app.core.security import hash_password
from backend.app.database.base import Base
from backend.app.database.session import SessionLocal

TABLES = Base.metadata.tables


def ensure_row(db: Session, name: str, key: dict, values: dict):
    table = TABLES[name]
    predicate = [table.c[k] == v for k, v in key.items()]
    existing = db.execute(select(table).where(*predicate)).mappings().first()
    if existing is not None:
        return existing
    return db.execute(
        table.insert().values(**values, **key).returning(table)
    ).mappings().one()


def ask_password(label):
    password = getpass.getpass(f"Choose password for {label} (12–128 characters): ")
    if not 12 <= len(password) <= 128:
        raise SystemExit("Password must be 12–128 characters. No seed data committed.")
    if password != getpass.getpass("Confirm password: "):
        raise SystemExit("Passwords do not match. No seed data committed.")
    return password


def ensure_user(db, username, name, university, role, **fields):
    table = TABLES["users"]
    user = db.execute(select(table).where(table.c.username == username)).mappings().first()
    if user is None:
        password = ask_password(username)
        user = ensure_row(
            db, "users", {"username": username},
            {
                "full_name": name, "email": f"{username}@example.com",
                "password_hash": hash_password(password), "university_id": university,
                "is_verified": True, "status": "active", **fields,
            },
        )
        ensure_row(db, "user_roles", {"user_id": user["id"], "role_id": role}, {})
        print(f"Created account: {username}")
    else:
        assignment = db.execute(
            select(TABLES["user_roles"]).where(
                TABLES["user_roles"].c.user_id == user["id"],
                TABLES["user_roles"].c.role_id == role,
            )
        ).first()
        if assignment is None:
            raise RuntimeError(f"Existing account {username} has a different role; not modifying it.")
        print(f"Existing account unchanged: {username}")
    return user


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Seed 10 sample titles, 30 copies and a student account.")
    args = parser.parse_args()
    with SessionLocal.begin() as db:
        permissions = {}
        for code, module in PERMISSIONS.items():
            permissions[code] = ensure_row(
                db, "permissions", {"code": code},
                {"name": code.replace(".", " ").title(), "module": module},
            )["id"]
        role_ids = {}
        for code, grants in ROLE_PERMISSIONS.items():
            role_ids[code] = ensure_row(
                db, "roles", {"code": code}, {"name": code.replace("_", " ").title()},
            )["id"]
            for grant in sorted(grants):
                ensure_row(
                    db, "role_permissions",
                    {"role_id": role_ids[code], "permission_id": permissions[grant]}, {},
                )
        university = ensure_row(db, "universities", {"code": "DEMO-UNI"}, {"name": "Demo University"})
        uni_id = university["id"]
        college = ensure_row(
            db, "colleges", {"university_id": uni_id, "code": "DEMO-ENG"},
            {"name": "Demo College of Engineering"},
        )
        department = ensure_row(
            db, "departments", {"college_id": college["id"], "code": "AI-DS"},
            {"name": "Artificial Intelligence and Data Science"},
        )
        library = ensure_row(
            db, "libraries", {"university_id": uni_id, "code": "CENTRAL"},
            {"name": "Central Library", "is_central": True},
        )
        second_library = ensure_row(
            db, "libraries", {"university_id": uni_id, "code": "ENGINEERING"},
            {"name": "Engineering Library", "college_id": college["id"]},
        )
        for role, role_id in role_ids.items():
            is_faculty = role == "faculty"
            ensure_row(
                db, "borrowing_policies", {"university_id": uni_id, "role_id": role_id},
                {"max_books": 10 if is_faculty else 5, "loan_days": 28 if is_faculty else 14,
                 "fine_per_day": Decimal("2.00")},
            )
        ensure_user(db, "smartlib_admin", "SmartLib Administrator", uni_id, role_ids["super_admin"])
        if args.demo:
            ensure_user(
                db, "demo_student", "Demo Student", uni_id, role_ids["student"],
                college_id=college["id"], department_id=department["id"], registration_number="DEMO-STUDENT-1",
            )
            category = ensure_row(
                db, "categories", {"university_id": uni_id, "code": "COMPUTING"},
                {"name": "Computing"},
            )
            shelf = ensure_row(
                db, "shelves", {"library_id": library["id"], "code": "CS-A"},
                {"name": "Computer Science", "floor": "Ground"},
            )
            titles = [
                "Introduction to Python Programming", "Algorithms and Data Structures",
                "Database Design and SQL", "Principles of Computer Networks",
                "Operating Systems Fundamentals", "Applied Machine Learning",
                "Artificial Intelligence Fundamentals", "Engineering Mathematics",
                "Information Security Essentials", "Distributed Systems",
            ]
            for i, title in enumerate(titles, 1):
                book = ensure_row(
                    db, "books", {"university_id": uni_id, "title": title},
                    {"category_id": category["id"], "language": "English",
                     "description": "Synthetic demonstration catalogue entry."},
                )
                for c in range(1, 4):
                    accession = f"DEMO-{i:02}-{c:02}"
                    ensure_row(
                        db, "book_copies", {"accession_number": accession},
                        {"book_id": book["id"], "library_id": library["id"],
                         "shelf_id": shelf["id"], "barcode": accession,
                         "status": "available", "acquisition_type": "purchase"},
                    )
        print(f"University ID: {uni_id}")
        print(f"Central Library ID: {library['id']}")
        print(f"Engineering Library ID: {second_library['id']}")
    print("Database seed committed.")


if __name__ == "__main__":
    main()
