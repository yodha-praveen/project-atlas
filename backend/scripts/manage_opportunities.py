import argparse
import sys

from pydantic import ValidationError

from app.database.connection import SessionLocal
from app.repositories.opportunity_repository import list_all_opportunities
from app.schemas.opportunity import OpportunityUpdate
from app.services.opportunity_management_service import (
    DuplicateApplicationUrlError,
    OpportunityInUseError,
    close_opportunity,
    remove_opportunity,
    reopen_opportunity,
    update_opportunity,
)
from app.services.opportunity_service import (
    OpportunityNotFoundError,
    get_opportunity,
)

UPDATE_FIELDS = (
    "title",
    "company_name",
    "opportunity_type",
    "location",
    "work_mode",
    "description",
    "source_url",
    "application_url",
    "posted_date",
)
NULLABLE_UPDATE_FIELDS = {
    "location",
    "work_mode",
    "description",
    "source_url",
    "posted_date",
}


def format_summary(opportunity) -> str:
    status = f"CLOSED ({opportunity.closed_at:%Y-%m-%d})" if opportunity.closed_at else "OPEN"
    return (
        f"[{opportunity.id}] {opportunity.title} @ {opportunity.company_name} "
        f"({opportunity.opportunity_type}) [{status}]"
    )


def format_detail(opportunity) -> str:
    lines = [
        f"ID: {opportunity.id}",
        f"Title: {opportunity.title}",
        f"Company: {opportunity.company_name}",
        f"Type: {opportunity.opportunity_type}",
        f"Location: {opportunity.location or '-'}",
        f"Work mode: {opportunity.work_mode or '-'}",
        f"Posted date: {opportunity.posted_date or '-'}",
        f"Startup ID: {opportunity.startup_id or '-'}",
        f"Source URL: {opportunity.source_url or '-'}",
        f"Application URL: {opportunity.application_url}",
        f"Closed at: {opportunity.closed_at or '-'}",
        f"Description: {opportunity.description or '-'}",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage opportunities in the local database."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="List opportunities.")
    list_parser.add_argument(
        "--include-closed",
        action="store_true",
        help="Include closed opportunities.",
    )

    show_parser = subparsers.add_parser("show", help="Show one opportunity.")
    show_parser.add_argument("id", type=int)

    close_parser = subparsers.add_parser("close", help="Close an opportunity.")
    close_parser.add_argument("id", type=int)

    reopen_parser = subparsers.add_parser("reopen", help="Reopen an opportunity.")
    reopen_parser.add_argument("id", type=int)

    update_parser = subparsers.add_parser("update", help="Update fields on an opportunity.")
    update_parser.add_argument("id", type=int)
    update_parser.add_argument("--title")
    update_parser.add_argument("--company-name")
    update_parser.add_argument("--opportunity-type")
    update_parser.add_argument("--location")
    update_parser.add_argument("--work-mode")
    update_parser.add_argument("--description")
    update_parser.add_argument("--source-url")
    update_parser.add_argument("--application-url")
    update_parser.add_argument("--posted-date")

    delete_parser = subparsers.add_parser("delete", help="Delete an unreferenced opportunity.")
    delete_parser.add_argument("id", type=int)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        if args.command == "list":
            opportunities = list_all_opportunities(
                db,
                include_closed=args.include_closed,
            )
            if not opportunities:
                print("No opportunities found.")
                return 0
            for opportunity in opportunities:
                print(format_summary(opportunity))
            return 0

        try:
            if args.command == "show":
                print(format_detail(get_opportunity(db, args.id)))
                return 0

            if args.command == "close":
                opportunity = close_opportunity(db, args.id)
                print(f"Closed: {format_summary(opportunity)}")
                return 0

            if args.command == "reopen":
                opportunity = reopen_opportunity(db, args.id)
                print(f"Reopened: {format_summary(opportunity)}")
                return 0

            if args.command == "update":
                raw_updates = {}
                for field_name in UPDATE_FIELDS:
                    value = getattr(args, field_name)
                    if value is not None:
                        if field_name in NULLABLE_UPDATE_FIELDS and value == "":
                            raw_updates[field_name] = None
                        else:
                            raw_updates[field_name] = value

                if not raw_updates:
                    print("No fields provided to update.")
                    return 1

                updates = OpportunityUpdate(**raw_updates)
                opportunity = update_opportunity(db, args.id, updates)
                print(f"Updated: {format_summary(opportunity)}")
                return 0

            if args.command == "delete":
                remove_opportunity(db, args.id)
                print(f"Deleted opportunity {args.id}.")
                return 0
        except OpportunityNotFoundError:
            print(f"Opportunity {args.id} not found.")
            return 1
        except DuplicateApplicationUrlError:
            print("Cannot update: application_url already belongs to another opportunity.")
            return 1
        except OpportunityInUseError as error:
            print(f"Cannot delete opportunity {args.id}: referenced by {', '.join(error.references)}.")
            return 1
        except ValidationError as error:
            print(f"Invalid update: {error}")
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
