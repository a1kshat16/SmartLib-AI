"""Refuse to launch with missing or additional privileged accounts, without editing data."""

from sqlalchemy import select

from backend.app.database.session import SessionLocal
from backend.app.models import Role, User, UserRoleAssignment

STAFF = ("super_admin", "university_admin", "librarian")


def validate_admin_assignments(rows):
    if len(rows) != 1:
        raise RuntimeError("Exactly one privileged role assignment is required. Review existing staff accounts; no users were changed.")
    username, code, active = rows[0]
    if str(username).lower() != "smartlib_admin" or code != "super_admin" or not active:
        raise RuntimeError("The sole privileged account must be active smartlib_admin with super_admin. No users were changed.")


def main():
    with SessionLocal() as db:
        results = db.execute(
            select(User, Role.code, Role.is_active)
            .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
            .join(Role, Role.id == UserRoleAssignment.role_id)
            .where(Role.code.in_(STAFF))
        ).all()
        validate_admin_assignments([(user.username, code, user.is_active and role_active) for user, code, role_active in results])
    print("Single administrator verified.")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
