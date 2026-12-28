"""Optional maintenance process. Run from the repo root with python -m scripts.expire_reservations."""

import argparse
import time

from sqlalchemy import select

from backend.app.core.authorization import AuthorizationService
from backend.app.database.session import SessionLocal
from backend.app.models.user import User
from backend.app.services.circulation.reservation_service import (
    ACTIVE_RESERVATIONS,
    ReservationService,
)


def run_once(username):
    with SessionLocal() as db:
        actor = db.scalar(select(User).where(User.username == username))
        if actor is None or not AuthorizationService(db).is_super_admin(actor):
            raise RuntimeError("An existing super administrator username is required")
        service = ReservationService(db)
        table = service.repository.table("reservations")
        pairs = db.execute(
            select(table.c.book_id, table.c.library_id)
            .where(table.c.status.in_(ACTIVE_RESERVATIONS))
            .distinct()
            .order_by(table.c.book_id, table.c.library_id)
        ).all()
        actor_id = actor.id
    totals = {"expired": 0, "allocated": 0, "cancelled": 0}
    # Separate transactions prevent the worker from holding multiple book locks.
    for book_id, library_id in pairs:
        with SessionLocal() as db:
            actor = db.get(User, actor_id)
            if actor is None or not AuthorizationService(db).is_super_admin(actor):
                raise RuntimeError("Maintenance operator is no longer authorized")
            result = ReservationService(db).refresh(actor, book_id, library_id)
            for key, value in result.items():
                totals[key] += value
    print("Reservation maintenance:", totals, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--actor", required=True, help="Existing super administrator username"
    )
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=int, default=60)
    args = parser.parse_args()
    if args.interval < 10:
        parser.error("--interval must be at least 10 seconds")
    while True:
        run_once(args.actor)
        if not args.watch:
            return
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
