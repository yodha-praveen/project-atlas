from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from typing import Callable, Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sqlalchemy.orm import Session

from app.repositories.opportunity_repository import (
    list_open_opportunities_by_source_prefix,
    save_opportunity,
)
from app.services.import_service import import_opportunities
from app.services.linking_service import link_opportunities_to_startups

FeedProvider = Literal["greenhouse", "lever"]
USER_AGENT = "ProjectAtlas/0.1 (career-copilot; polite-feed-sync)"


class FeedFetchError(Exception):
    pass


@dataclass(frozen=True)
class FeedSource:
    provider: FeedProvider
    board: str
    company_name: str


@dataclass
class FeedSyncResult:
    source: FeedSource
    fetched: int = 0
    created: int = 0
    duplicates: int = 0
    invalid: int = 0
    closed: int = 0
    errors: list[str] = field(default_factory=list)


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def strip_html(raw: str | None) -> str | None:
    if not raw:
        return None
    parser = _TextExtractor()
    parser.feed(unescape(raw))
    parser.close()
    cleaned = re.sub(r"\s+", " ", " ".join(parser.parts)).strip()
    return cleaned or None


def infer_opportunity_type(title: str, commitment: str | None = None) -> str:
    combined = f"{title} {commitment or ''}".lower()
    if re.search(r"\b(intern|internship)\b", combined):
        return "internship"
    return "job"


def infer_work_mode(*parts: str | None) -> str | None:
    combined = " ".join(part for part in parts if part).lower()
    if not combined:
        return None
    if re.search(r"\bhybrid\b", combined):
        return "hybrid"
    if re.search(r"\bremote\b", combined):
        return "remote"
    if re.search(r"\b(onsite|on-site)\b", combined):
        return "onsite"
    return None


def board_source_prefix(source: FeedSource) -> str:
    if source.provider == "greenhouse":
        return f"https://boards-api.greenhouse.io/v1/boards/{source.board}"
    if source.provider == "lever":
        return f"https://api.lever.co/v0/postings/{source.board}"
    raise ValueError(f"Unsupported provider: {source.provider}")


def feed_url(source: FeedSource) -> str:
    prefix = board_source_prefix(source)
    if source.provider == "greenhouse":
        return f"{prefix}/jobs?content=true"
    if source.provider == "lever":
        return f"{prefix}?mode=json"
    raise ValueError(f"Unsupported provider: {source.provider}")


def fetch_json_url(url: str, timeout: float = 15.0):
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as error:
        raise FeedFetchError(str(error)) from error


def parse_greenhouse_jobs(source: FeedSource, payload: dict) -> list[tuple[int, dict, None]]:
    jobs = payload.get("jobs", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("Greenhouse response 'jobs' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(jobs, start=1):
        title = (job.get("title") or "").strip()
        application_url = (job.get("absolute_url") or "").strip()
        location = ((job.get("location") or {}).get("name") or "").strip() or None
        description = strip_html(job.get("content"))
        updated_at = (job.get("updated_at") or "").strip()
        posted_date = updated_at[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", updated_at) else None

        row = {
            "title": title,
            "company_name": source.company_name,
            "opportunity_type": infer_opportunity_type(title),
            "location": location,
            "work_mode": infer_work_mode(location, title),
            "description": description,
            "source_url": source_prefix,
            "application_url": application_url,
            "posted_date": posted_date,
        }
        rows.append((index, row, None))

    return rows


def parse_lever_jobs(source: FeedSource, payload: list) -> list[tuple[int, dict, None]]:
    if not isinstance(payload, list):
        raise FeedFetchError("Lever response is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(payload, start=1):
        title = (job.get("text") or "").strip()
        application_url = (job.get("hostedUrl") or "").strip()
        categories = job.get("categories") or {}
        location = (categories.get("location") or "").strip() or None
        commitment = (categories.get("commitment") or "").strip() or None
        workplace_type = (job.get("workplaceType") or "").strip() or None
        description = (job.get("descriptionPlain") or "").strip() or strip_html(
            job.get("description")
        )

        created_ms = job.get("createdAt")
        posted_date = None
        if isinstance(created_ms, (int, float)) and created_ms > 0:
            posted_date = datetime.fromtimestamp(
                created_ms / 1000,
                tz=timezone.utc,
            ).strftime("%Y-%m-%d")

        row = {
            "title": title,
            "company_name": source.company_name,
            "opportunity_type": infer_opportunity_type(title, commitment),
            "location": location,
            "work_mode": infer_work_mode(workplace_type, location, title),
            "description": description,
            "source_url": source_prefix,
            "application_url": application_url,
            "posted_date": posted_date,
        }
        rows.append((index, row, None))

    return rows


def sync_feed_source(
    db: Session,
    source: FeedSource,
    *,
    fetch_json: Callable[[str], object] = fetch_json_url,
    dry_run: bool = False,
    close_missing: bool = True,
) -> FeedSyncResult:
    payload = fetch_json(feed_url(source))
    if source.provider == "greenhouse":
        rows = parse_greenhouse_jobs(source, payload)
    elif source.provider == "lever":
        rows = parse_lever_jobs(source, payload)
    else:
        raise ValueError(f"Unsupported provider: {source.provider}")

    summary = import_opportunities(db, rows, dry_run=dry_run)
    if not dry_run and summary.created:
        link_opportunities_to_startups(db)

    closed_count = 0
    if close_missing and rows:
        active_urls = {
            row["application_url"]
            for _, row, problem in rows
            if not problem and row.get("application_url")
        }
        open_existing = list_open_opportunities_by_source_prefix(
            db,
            board_source_prefix(source),
        )
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        for opportunity in open_existing:
            if opportunity.application_url not in active_urls:
                closed_count += 1
                if not dry_run:
                    opportunity.closed_at = now
                    save_opportunity(db, opportunity)

    return FeedSyncResult(
        source=source,
        fetched=len(rows),
        created=summary.created,
        duplicates=summary.duplicates,
        invalid=summary.invalid,
        closed=closed_count,
        errors=summary.errors,
    )


def load_feed_sources(path: str | Path) -> list[FeedSource]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Feed config must be a JSON list")

    sources: list[FeedSource] = []
    for item in data:
        provider = item["provider"]
        if provider not in ("greenhouse", "lever"):
            raise ValueError(f"Unsupported provider: {provider}")
        sources.append(
            FeedSource(
                provider=provider,
                board=item["board"].strip(),
                company_name=item["company_name"].strip(),
            )
        )
    return sources
