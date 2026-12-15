import argparse
import json
import re
import sys

from app.services.feed_service import (
    FeedFetchError,
    FeedSource,
    feed_url,
    fetch_json_url,
)

ATS_PROVIDERS = (
    "greenhouse",
    "lever",
    "ashby",
    "smartrecruiters",
    "workable",
    "recruitee",
    "breezy",
)


def slugify_company(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.strip().lower())


def _count_jobs(provider: str, payload: object) -> int:
    if provider in ("greenhouse", "ashby", "workable") and isinstance(payload, dict):
        jobs = payload.get("jobs")
        return len(jobs) if isinstance(jobs, list) else 0
    if provider == "lever" and isinstance(payload, list):
        return len(payload)
    if provider == "smartrecruiters" and isinstance(payload, dict):
        content = payload.get("content")
        return len(content) if isinstance(content, list) else 0
    if provider == "recruitee" and isinstance(payload, dict):
        offers = payload.get("offers")
        return len(offers) if isinstance(offers, list) else 0
    if provider == "breezy" and isinstance(payload, list):
        return len(payload)
    return 0


def discover_company_ats(
    company_name: str,
    *,
    fetch_json=fetch_json_url,
) -> tuple[FeedSource, int] | None:
    slug = slugify_company(company_name)
    if not slug:
        return None
    for provider in ATS_PROVIDERS:
        source = FeedSource(provider=provider, board=slug, company_name=company_name.strip())
        try:
            payload = fetch_json(feed_url(source))
        except FeedFetchError:
            continue
        count = _count_jobs(provider, payload)
        if count > 0:
            return source, count
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Discover public ATS job boards across Greenhouse, Lever, Ashby, SmartRecruiters, and Workable."
    )
    parser.add_argument(
        "companies",
        nargs="+",
        help="Company names to probe (e.g. 'Razorpay' 'Ather Energy')",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output discovered sources as JSON ready for fetch_feeds.py --config.",
    )
    args = parser.parse_args(argv)

    discovered: list[dict] = []
    for name in args.companies:
        match = discover_company_ats(name)
        if match is None:
            if not args.json:
                print(f"MISS {name}")
            continue
        source, count = match
        if args.json:
            discovered.append(
                {
                    "provider": source.provider,
                    "board": source.board,
                    "company_name": source.company_name,
                }
            )
        else:
            print(f"FOUND {source.company_name}: {source.provider}/{source.board} ({count} open roles)")

    if args.json:
        print(json.dumps(discovered, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
