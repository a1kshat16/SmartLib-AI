"""Verify the single administrator without blocking university-scoped librarians."""

from sqlalchemy import select

from backend.app.database.session import SessionLocal
from backend.app.models import Role, User, UserRoleAssignment

STAFF = ("super_admin", "university_admin", "librarian")


def validate_admin_assignments(rows):
    administrators = [
        (name, code, active) for name, code, active in rows if code != "librarian"
    ]
    if len(administrators) != 1:
        raise RuntimeError(
            "Exactly one administrator role assignment is required; no accounts were changed."
        )
    username, code, active = administrators[0]
    if str(username).lower() != "smartlib_admin" or code != "super_admin" or not active:
        raise RuntimeError(
            "The administrator must be active smartlib_admin with super_admin. No users were changed."
        )
    if any(
        str(name).lower() == "smartlib_admin" and code == "librarian"
        for name, code, _ in rows
    ):
        raise RuntimeError(
            "The designated administrator cannot also hold the librarian role."
        )


def main():
    with SessionLocal() as db:
        results = db.execute(
            select(User, Role.code, Role.is_active)
            .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
            .join(Role, Role.id == UserRoleAssignment.role_id)
            .where(Role.code.in_(STAFF))
        ).all()
        validate_admin_assignments(
            [
                (user.username, code, user.is_active and role_active)
                for user, code, role_active in results
            ]
        )
        if any(
            code == "librarian"
            and user.is_active
            and (user.university_id is None or not role_active)
            for user, code, role_active in results
        ):
            raise RuntimeError(
                "Active librarians require a university affiliation and an active librarian role."
            )
        librarians = sum(
            code == "librarian" and user.is_active and active
            for user, code, active in results
        )
    print(f"Single administrator verified. Active librarians: {librarians}.")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
