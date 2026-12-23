import argparse
from pathlib import Path
import sys
import time

from app.database.connection import SessionLocal
from app.services.feed_service import (
    FeedFetchError,
    FeedSource,
    fetch_json_url,
    load_feed_sources,
    sync_feed_source,
)
from app.services.linking_service import link_opportunities_to_startups
from app.services.startup_seed_service import seed_curated_startups
from app.services.sync_runner_service import ensure_startup_for_source


def report(result, dry_run: bool) -> None:
    created_word = "would be created" if dry_run else "created"
    closed_word = "would be closed" if dry_run else "closed"
    print(
        f"{result.source.company_name} ({result.source.provider}/{result.source.board}): "
        f"{result.fetched} fetched, {result.created} {created_word}, "
        f"{result.duplicates} duplicates, {result.invalid} invalid, "
        f"{result.closed} {closed_word}."
    )
    for message in result.errors:
        print(f"  {message}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch opportunities from public Greenhouse/Lever job-board feeds."
    )
    parser.add_argument(
        "--config",
        help="Path to JSON file listing feed sources (see data/templates/feeds_template.json).",
    )
    parser.add_argument(
        "--preset",
        choices=["india-core", "india-workday", "india-jooble", "adzuna-india"],
        help="Use a built-in curated feed preset from backend/data/.",
    )
    parser.add_argument(
        "--provider",
        choices=[
            "greenhouse",
            "lever",
            "ashby",
            "smartrecruiters",
            "workable",
            "recruitee",
            "breezy",
            "workday",
            "jooble",
            "adzuna",
            "remotive",
            "arbeitnow",
        ],
        help="Single-board provider.",
    )
    parser.add_argument("--board", help="Single-board slug/token.")
    parser.add_argument("--company", help="Company name for single-board mode.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and validate without writing to the database.",
    )
    parser.add_argument(
        "--no-close-missing",
        action="store_true",
        help="Do not auto-close postings that disappeared from the feed.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Seconds to pause between boards (default: 1.0).",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.preset:
        preset_files = {
            "india-core": "feeds_india_core.json",
            "india-workday": "feeds_india_workday.json",
            "india-jooble": "feeds_india_jooble.json",
            "adzuna-india": "feeds_adzuna_india.json",
        }
        config_path = Path(__file__).resolve().parent.parent / "data" / preset_files[args.preset]
        sources = load_feed_sources(str(config_path))
    elif args.config:
        try:
            sources = load_feed_sources(args.config)
        except (OSError, ValueError, KeyError) as error:
            print(f"Cannot load feed config: {error}")
            return 1
    elif args.provider and args.board and args.company:
        sources = [
            FeedSource(
                provider=args.provider,
                board=args.board,
                company_name=args.company,
            )
        ]
    else:
        print("Provide --preset, --config, or all of --provider, --board, and --company.")
        return 1

    had_error = False
    with SessionLocal() as db:
        for index, source in enumerate(sources):
            if index > 0 and args.delay > 0:
                time.sleep(args.delay)
            try:
                result = sync_feed_source(
                    db,
                    source,
                    fetch_json=fetch_json_url,
                    dry_run=args.dry_run,
                    close_missing=not args.no_close_missing,
                )
                if not args.dry_run and result.fetched > 0:
                    ensure_startup_for_source(db, source)
                report(result, args.dry_run)
            except FeedFetchError as error:
                had_error = True
                print(
                    f"Failed to fetch {source.company_name} "
                    f"({source.provider}/{source.board}): {error}"
                )
        if not args.dry_run:
            if args.preset == "india-core":
                seed_curated_startups(db)
            link_opportunities_to_startups(db)

    return 1 if had_error else 0


if __name__ == "__main__":
    sys.exit(main())
