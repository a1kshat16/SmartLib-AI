from fastapi import APIRouter

from backend.app.api.v1.endpoints import (
    auth,
    authors,
    book_copies,
    books,
    borrowing_policies,
    categories,
    circulation,
    colleges,
    departments,
    email_auth,
    labels,
    learning,
    libraries,
    library_operations,
    loans,
    portal,
    publishers,
    registration,
    roles,
    shelves,
    system,
    universities,
    users,
)

api_router = APIRouter()

api_router.include_router(system.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(universities.router)
api_router.include_router(colleges.router)
api_router.include_router(departments.router)
api_router.include_router(libraries.router)
api_router.include_router(authors.router)
api_router.include_router(publishers.router)
api_router.include_router(categories.router)
api_router.include_router(books.router)

api_router.include_router(shelves.router)

api_router.include_router(book_copies.router)

api_router.include_router(labels.router)

api_router.include_router(borrowing_policies.router)

api_router.include_router(circulation.router)

api_router.include_router(loans.router)

api_router.include_router(library_operations.router)

api_router.include_router(email_auth.router)
api_router.include_router(registration.router)
api_router.include_router(learning.router)
api_router.include_router(portal.router)
