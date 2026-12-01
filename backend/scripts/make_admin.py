import argparse
import sys

from app.database.connection import SessionLocal
from app.repositories.user_repository import get_user_by_email


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Grant or revoke admin privileges for a user."
    )
    parser.add_argument("email", help="User email address.")
    parser.add_argument(
        "--revoke",
        action="store_true",
        help="Revoke admin privileges instead of granting them.",
    )
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        user = get_user_by_email(db, args.email)
        if user is None:
            print(f"User not found: {args.email}")
            return 1
        user.is_admin = not args.revoke
        db.commit()
        state = "revoked" if args.revoke else "granted"
        print(f"Admin privileges {state} for {user.email}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
