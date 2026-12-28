"""Run email delivery and due-date reminders in a separate service process."""

import argparse
import time

from backend.app.core.logging import logger
from backend.app.services.notifications.worker import deliver_one, schedule_messages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=int, default=30)
    args = parser.parse_args()
    while True:
        try:
            schedule_messages()
            for _ in range(40):
                if not deliver_one():
                    break
        except Exception:
            if not args.watch:
                raise
            logger.exception("Notification worker cycle failed")
        if not args.watch:
            return
        time.sleep(max(10, args.interval))


if __name__ == "__main__":
    main()
