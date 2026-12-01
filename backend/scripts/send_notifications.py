import argparse
import sys

from app.database.connection import SessionLocal
from app.services.notification_sender import StdlibNotificationSender
from app.services.notification_service import send_due_notifications


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Send Project Atlas career digests to opted-in users."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Check who would receive digests without sending.",
    )
    args = parser.parse_args(argv)

    sender = StdlibNotificationSender()
    with SessionLocal() as db:
        summary = send_due_notifications(db, sender, dry_run=args.dry_run)

    verb = "would be sent" if args.dry_run else "sent"
    print(
        f"Checked {summary.users_checked} user(s): "
        f"{summary.emails_sent} email(s) {verb}, "
        f"{summary.discord_sent} Discord message(s) {verb}, "
        f"{summary.skipped_empty} skipped (empty), "
        f"{summary.errors} error(s)."
    )
    return 1 if summary.errors else 0


if __name__ == "__main__":
    sys.exit(main())
