from backend.app.models.enums import UserRole

PERMISSIONS = {
    "university.manage": "university",
    "college.manage": "university",
    "department.manage": "university",
    "library.manage": "library",
    "user.read": "users",
    "user.manage": "users",
    "role.manage": "security",
    "book.read": "catalogue",
    "book.create": "catalogue",
    "book.update": "catalogue",
    "book.delete": "catalogue",
    "inventory.manage": "inventory",
    "loan.read": "circulation",
    "loan.manage": "circulation",
    "reservation.create": "circulation",
    "reservation.manage": "circulation",
    "fine.read": "circulation",
    "fine.manage": "circulation",
    "document.upload": "digital_library",
    "document.read": "digital_library",
    "document.manage": "digital_library",
    "ai.chat": "artificial_intelligence",
    "ai.summary": "artificial_intelligence",
    "ai.study": "artificial_intelligence",
    "analytics.read": "analytics",
    "report.export": "reports",
    "audit.read": "administration",
    "system.manage": "administration",
}


STUDENT_PERMISSIONS = {
    "book.read",
    "loan.read",
    "reservation.create",
    "fine.read",
    "document.upload",
    "document.read",
    "ai.chat",
    "ai.summary",
    "ai.study",
}


FACULTY_PERMISSIONS = STUDENT_PERMISSIONS.copy()


LIBRARIAN_PERMISSIONS = STUDENT_PERMISSIONS | {
    "user.read",
    "book.create",
    "book.update",
    "book.delete",
    "inventory.manage",
    "loan.manage",
    "reservation.manage",
    "fine.manage",
    "document.manage",
    "analytics.read",
    "report.export",
}


UNIVERSITY_ADMIN_PERMISSIONS = LIBRARIAN_PERMISSIONS | {
    "college.manage",
    "department.manage",
    "library.manage",
    "user.manage",
    "audit.read",
}


ROLE_PERMISSIONS = {
    UserRole.SUPER_ADMIN.value: set(PERMISSIONS),
    UserRole.UNIVERSITY_ADMIN.value: (UNIVERSITY_ADMIN_PERMISSIONS),
    UserRole.LIBRARIAN.value: LIBRARIAN_PERMISSIONS,
    UserRole.FACULTY.value: FACULTY_PERMISSIONS,
    UserRole.STUDENT.value: STUDENT_PERMISSIONS,
}


def get_role_permissions(role: str) -> set[str]:
    return set(ROLE_PERMISSIONS.get(role, set()))
