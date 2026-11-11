import argparse
import sys

from app.database.connection import SessionLocal
from app.services.import_service import (
    ImportFileError,
    import_opportunities,
    import_startups,
    read_opportunity_rows,
    read_startup_rows,
)
from app.services.linking_service import link_opportunities_to_startups


def report(kind, summary, dry_run):
    verb = "would be created" if dry_run else "created"

    print(
        f"{kind}: {summary.created} {verb}, "
        f"{summary.duplicates} duplicates skipped, "
        f"{summary.invalid} invalid."
    )

    for message in summary.errors:
        print(f"  {message}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Import opportunities or startups from a CSV file."
    )
    parser.add_argument("kind", choices=["opportunities", "startups"])
    parser.add_argument("path", help="Path to the CSV file.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Check the file and report, without writing anything.",
    )
    args = parser.parse_args(argv)

    if args.kind == "opportunities":
        read_rows, import_rows = read_opportunity_rows, import_opportunities
    else:
        read_rows, import_rows = read_startup_rows, import_startups

    try:
        rows = read_rows(args.path)
    except (ImportFileError, OSError) as error:
        print(f"Cannot import: {error}")
        return 1

    with SessionLocal() as db:
        summary = import_rows(db, rows, dry_run=args.dry_run)
        report(args.kind, summary, args.dry_run)

        if args.kind == "opportunities" and not args.dry_run and summary.created:
            link = link_opportunities_to_startups(db)
            print(
                f"Linking: {link.linked} linked, "
                f"{link.unmatched} unmatched, {link.ambiguous} ambiguous."
            )

    return 0


if __name__ == "__main__":
    sys.exit(main())