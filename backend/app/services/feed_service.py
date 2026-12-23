from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from typing import Callable, Literal
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories.opportunity_repository import (
    list_open_opportunities_by_source_prefix,
    save_opportunity,
)
from app.services.import_service import import_opportunities
from app.services.linking_service import link_opportunities_to_startups

FeedProvider = Literal[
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
]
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
    _BLOCK_TAGS = frozenset(
        {"p", "div", "section", "article", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}
    )

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        if t == "li":
            self.parts.append("\n• ")
        elif t in self._BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._BLOCK_TAGS or t in ("ul", "ol", "li"):
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def strip_html(raw: str | None) -> str | None:
    if not raw:
        return None
    parser = _TextExtractor()
    parser.feed(unescape(raw))
    parser.close()
    joined = "".join(parser.parts)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in joined.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned or None


def infer_opportunity_type(title: str, commitment: str | None = None) -> str:
    combined = f"{title} {commitment or ''}".lower()
    if re.search(
        r"\b(intern|interns|internship|internships|co-op|coop|trainee|apprentice|werkstudent|working student)\b",
        combined,
    ):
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


def _clean_location(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    return cleaned[:255]


def board_source_prefix(source: FeedSource) -> str:
    if source.provider == "greenhouse":
        return f"https://boards-api.greenhouse.io/v1/boards/{source.board}"
    if source.provider == "lever":
        return f"https://api.lever.co/v0/postings/{source.board}"
    if source.provider == "ashby":
        return f"https://api.ashbyhq.com/posting-api/job-board/{source.board}"
    if source.provider == "smartrecruiters":
        return f"https://api.smartrecruiters.com/v1/companies/{source.board}/postings"
    if source.provider == "workable":
        return f"https://apply.workable.com/api/v1/widget/accounts/{source.board}"
    if source.provider == "recruitee":
        return f"https://{source.board}.recruitee.com/api/offers"
    if source.provider == "breezy":
        return f"https://{source.board}.breezy.hr/json"
    if source.provider == "workday":
        parts = source.board.strip().strip("/").split("/", 2)
        if len(parts) != 3:
            raise ValueError(
                "Workday board must be '<host>/<tenant>/<site>', e.g. 'nvidia.wd5.myworkdayjobs.com/nvidia/NVIDIAExternalCareerSite'"
            )
        host, tenant, site = parts
        return f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    if source.provider == "jooble":
        return "https://jooble.org/api"
    if source.provider == "adzuna":
        country = source.company_name.strip().lower() or "in"
        return f"https://api.adzuna.com/v1/api/jobs/{country}/search"
    if source.provider == "remotive":
        return "https://remotive.com/api/remote-jobs"
    if source.provider == "arbeitnow":
        return "https://www.arbeitnow.com/api/job-board-api"
    raise ValueError(f"Unsupported provider: {source.provider}")


def feed_url(source: FeedSource) -> str:
    prefix = board_source_prefix(source)
    if source.provider == "greenhouse":
        return f"{prefix}/jobs?content=true"
    if source.provider == "lever":
        return f"{prefix}?mode=json"
    if source.provider == "ashby":
        return prefix
    if source.provider == "smartrecruiters":
        return f"{prefix}?limit=100"
    if source.provider == "workable":
        return prefix
    if source.provider == "recruitee":
        return prefix
    if source.provider == "breezy":
        return prefix
    if source.provider == "workday":
        return prefix
    if source.provider == "jooble":
        if not settings.jooble_api_key.strip():
            raise FeedFetchError("JOOBLE_API_KEY is required for Jooble feeds")
        return f"{prefix}/{settings.jooble_api_key.strip()}"
    if source.provider == "adzuna":
        if not settings.adzuna_app_id.strip() or not settings.adzuna_app_key.strip():
            raise FeedFetchError("ADZUNA_APP_ID and ADZUNA_APP_KEY are required for Adzuna feeds")
        return (
            f"{prefix}/1?app_id={quote_plus(settings.adzuna_app_id.strip())}"
            f"&app_key={quote_plus(settings.adzuna_app_key.strip())}"
            f"&what={quote_plus(source.board)}&results_per_page=50"
        )
    if source.provider == "remotive":
        category = source.board.strip()
        if category and category.lower() != "all":
            return f"{prefix}?category={quote_plus(category)}"
        return prefix
    if source.provider == "arbeitnow":
        return prefix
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


def fetch_json_post_url(url: str, body: dict, timeout: float = 20.0, retries: int = 2):
    data = json.dumps(body).encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        request = Request(
            url,
            data=data,
            method="POST",
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            last_error = error
            if error.code == 429 and attempt < retries:
                retry_after = error.headers.get("Retry-After") if error.headers else None
                wait_seconds = min(
                    10.0,
                    float(retry_after) if retry_after and retry_after.isdigit() else 3.0 * (attempt + 1),
                )
                time.sleep(wait_seconds)
                continue
            raise FeedFetchError(str(error)) from error
        except (URLError, TimeoutError, json.JSONDecodeError) as error:
            raise FeedFetchError(str(error)) from error
    raise FeedFetchError(str(last_error or "POST request failed"))


def parse_workday_jobs(source: FeedSource, payload: dict) -> list[tuple[int, dict, None]]:
    jobs = payload.get("jobPostings", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("Workday response 'jobPostings' is not a list")

    host, _tenant, site = source.board.strip().strip("/").split("/", 2)
    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(jobs, start=1):
        if not isinstance(job, dict):
            continue
        title = (job.get("title") or "").strip()
        external_path = (job.get("externalPath") or "").strip()
        if not external_path:
            continue
        application_url = f"https://{host}/en-US/{site}{external_path}"
        location = _clean_location(job.get("locationsText"))
        posted_on = (job.get("postedOn") or "").strip()
        description = f"Posted: {posted_on}" if posted_on else None

        rows.append(
            (
                index,
                {
                    "title": title,
                    "company_name": source.company_name,
                    "opportunity_type": infer_opportunity_type(title),
                    "location": location,
                    "work_mode": infer_work_mode(location, title),
                    "description": description,
                    "source_url": source_prefix,
                    "application_url": application_url,
                    "posted_date": None,
                },
                None,
            )
        )
    return rows


def parse_jooble_jobs(source: FeedSource, payload: dict) -> list[tuple[int, dict, None]]:
    jobs = payload.get("jobs", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("Jooble response 'jobs' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(jobs, start=1):
        if not isinstance(job, dict):
            continue
        title = strip_html(job.get("title")) or ""
        application_url = (job.get("link") or "").strip()
        company_name = (job.get("company") or "").strip() or "Unknown"
        location = _clean_location(job.get("location"))
        description = strip_html(job.get("snippet"))
        job_type = (job.get("type") or "").strip() or None
        updated = (job.get("updated") or "").strip()
        posted_date = updated[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", updated) else None

        rows.append(
            (
                index,
                {
                    "title": title,
                    "company_name": company_name,
                    "opportunity_type": infer_opportunity_type(title, job_type),
                    "location": location,
                    "work_mode": infer_work_mode(location, title, description),
                    "description": description,
                    "source_url": source_prefix,
                    "application_url": application_url,
                    "posted_date": posted_date,
                },
                None,
            )
        )
    return rows


def parse_greenhouse_jobs(source: FeedSource, payload: dict) -> list[tuple[int, dict, None]]:
    jobs = payload.get("jobs", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("Greenhouse response 'jobs' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(jobs, start=1):
        title = (job.get("title") or "").strip()
        application_url = (job.get("absolute_url") or "").strip()
        location = _clean_location((job.get("location") or {}).get("name"))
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


def parse_ashby_jobs(source: FeedSource, payload: dict) -> list[tuple[int, dict, None]]:
    jobs = payload.get("jobs", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("Ashby response 'jobs' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(jobs, start=1):
        title = (job.get("title") or "").strip()
        application_url = (job.get("jobUrl") or job.get("applyUrl") or "").strip()
        location = (job.get("location") or "").strip() or None
        employment_type = (job.get("employmentType") or "").strip() or None
        description = (job.get("descriptionPlain") or "").strip() or strip_html(
            job.get("descriptionHtml")
        )
        published = (job.get("publishedAt") or "").strip()
        posted_date = published[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", published) else None

        work_mode = "remote" if job.get("isRemote") is True else infer_work_mode(location, title)

        row = {
            "title": title,
            "company_name": source.company_name,
            "opportunity_type": infer_opportunity_type(title, employment_type),
            "location": location,
            "work_mode": work_mode,
            "description": description,
            "source_url": source_prefix,
            "application_url": application_url,
            "posted_date": posted_date,
        }
        rows.append((index, row, None))

    return rows


def parse_adzuna_jobs(source: FeedSource, payload: dict) -> list[tuple[int, dict, None]]:
    results = payload.get("results", [])
    if not isinstance(results, list):
        raise FeedFetchError("Adzuna response 'results' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(results, start=1):
        title = strip_html(job.get("title")) or ""
        application_url = (job.get("redirect_url") or "").strip()
        company_name = ((job.get("company") or {}).get("display_name") or "").strip() or "Unknown"
        location = ((job.get("location") or {}).get("display_name") or "").strip() or None
        description = strip_html(job.get("description"))
        created = (job.get("created") or "").strip()
        posted_date = created[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", created) else None

        row = {
            "title": title,
            "company_name": company_name,
            "opportunity_type": infer_opportunity_type(title),
            "location": location,
            "work_mode": infer_work_mode(location, title, description),
            "description": description,
            "source_url": source_prefix,
            "application_url": application_url,
            "posted_date": posted_date,
        }
        rows.append((index, row, None))

    return rows


def parse_remotive_jobs(source: FeedSource, payload: dict) -> list[tuple[int, dict, None]]:
    jobs = payload.get("jobs", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("Remotive response 'jobs' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(jobs, start=1):
        title = (job.get("title") or "").strip()
        application_url = (job.get("url") or "").strip()
        company_name = (job.get("company_name") or "").strip() or "Unknown"
        location = _clean_location(job.get("candidate_required_location"))
        description = strip_html(job.get("description"))
        pub_date = (job.get("publication_date") or "").strip()
        posted_date = pub_date[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", pub_date) else None
        job_type = (job.get("job_type") or "").strip() or None

        row = {
            "title": title,
            "company_name": company_name,
            "opportunity_type": infer_opportunity_type(title, job_type),
            "location": location,
            "work_mode": "remote",
            "description": description,
            "source_url": source_prefix,
            "application_url": application_url,
            "posted_date": posted_date,
        }
        rows.append((index, row, None))

    return rows


def parse_arbeitnow_jobs(source: FeedSource, payload: dict) -> list[tuple[int, dict, None]]:
    jobs = payload.get("data", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("Arbeitnow response 'data' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(jobs, start=1):
        title = (job.get("title") or "").strip()
        application_url = (job.get("url") or "").strip()
        company_name = (job.get("company_name") or "").strip() or "Unknown"
        location = _clean_location(job.get("location"))
        description = strip_html(job.get("description"))
        job_types = " ".join(job.get("job_types") or [])
        created_ts = job.get("created_at")
        posted_date = None
        if isinstance(created_ts, (int, float)) and created_ts > 0:
            posted_date = datetime.fromtimestamp(created_ts, tz=timezone.utc).strftime("%Y-%m-%d")

        work_mode = "remote" if job.get("remote") is True else infer_work_mode(location, title)

        row = {
            "title": title,
            "company_name": company_name,
            "opportunity_type": infer_opportunity_type(title, job_types),
            "location": location,
            "work_mode": work_mode,
            "description": description,
            "source_url": source_prefix,
            "application_url": application_url,
            "posted_date": posted_date,
        }
        rows.append((index, row, None))

    return rows


def parse_smartrecruiters_jobs(
    source: FeedSource, payload: dict
) -> list[tuple[int, dict, None]]:
    jobs = payload.get("content", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("SmartRecruiters response 'content' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []
    for index, job in enumerate(jobs, start=1):
        title = (job.get("name") or "").strip()
        job_id = str(job.get("id") or "").strip()
        app_url = (
            f"https://jobs.smartrecruiters.com/{source.board}/{job_id}"
            if job_id
            else ""
        )
        loc_obj = job.get("location") or {}
        loc_parts = [
            p.strip()
            for p in (loc_obj.get("city"), loc_obj.get("region"), loc_obj.get("country"))
            if isinstance(p, str) and p.strip()
        ]
        location = _clean_location(", ".join(loc_parts)) if loc_parts else None
        is_remote = bool(loc_obj.get("remote"))
        emp = (job.get("typeOfEmployment") or {}).get("label")
        work_mode = "remote" if is_remote else infer_work_mode(location, title)
        posted_raw = job.get("releasedDate")
        posted_date = posted_raw[:10] if isinstance(posted_raw, str) and len(posted_raw) >= 10 else None
        rows.append(
            (
                index,
                {
                    "title": title,
                    "company_name": source.company_name,
                    "opportunity_type": infer_opportunity_type(title, emp),
                    "location": location,
                    "work_mode": work_mode,
                    "description": None,
                    "source_url": source_prefix,
                    "application_url": app_url,
                    "posted_date": posted_date,
                },
                None,
            )
        )
    return rows


def parse_workable_jobs(
    source: FeedSource, payload: dict
) -> list[tuple[int, dict, None]]:
    jobs = payload.get("jobs", [])
    if not isinstance(jobs, list):
        raise FeedFetchError("Workable response 'jobs' is not a list")

    source_prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []
    for index, job in enumerate(jobs, start=1):
        title = (job.get("title") or "").strip()
        shortcode = (job.get("shortcode") or "").strip()
        app_url = (
            job.get("url")
            or (f"https://apply.workable.com/{source.board}/j/{shortcode}/" if shortcode else "")
        ).strip()
        loc_parts = [
            p.strip()
            for p in (job.get("city"), job.get("state"), job.get("country"))
            if isinstance(p, str) and p.strip()
        ]
        location = _clean_location(", ".join(loc_parts)) if loc_parts else None
        is_remote = bool(job.get("telecommuting"))
        emp = job.get("employment_type")
        work_mode = "remote" if is_remote else infer_work_mode(location, title)
        posted_raw = job.get("published_on")
        posted_date = posted_raw[:10] if isinstance(posted_raw, str) and len(posted_raw) >= 10 else None
        rows.append(
            (
                index,
                {
                    "title": title,
                    "company_name": source.company_name,
                    "opportunity_type": infer_opportunity_type(title, emp),
                    "location": location,
                    "work_mode": work_mode,
                    "description": None,
                    "source_url": source_prefix,
                    "application_url": app_url,
                    "posted_date": posted_date,
                },
                None,
            )
        )
    return rows


def parse_recruitee_jobs(
    source: FeedSource, payload: object
) -> list[tuple[int, dict, None]]:
    offers = payload.get("offers", []) if isinstance(payload, dict) else []
    prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(offers, start=1):
        title = (job.get("title") or "").strip()
        app_url = (job.get("careers_url") or "").strip()
        location = _clean_location(job.get("location"))
        remote_flag = "remote" if job.get("remote") else None
        description = strip_html(job.get("description") or job.get("requirements"))
        posted_date = None
        published_at = job.get("published_at") or job.get("created_at")
        if isinstance(published_at, str) and len(published_at) >= 10:
            try:
                posted_date = datetime.fromisoformat(published_at[:10]).date()
            except ValueError:
                posted_date = None
        rows.append(
            (
                index,
                {
                    "title": title,
                    "company_name": source.company_name,
                    "opportunity_type": infer_opportunity_type(
                        title, job.get("employment_type_code")
                    ),
                    "location": location,
                    "work_mode": infer_work_mode(remote_flag, location, description),
                    "description": description,
                    "source_url": f"{prefix}?job={job.get('id', index)}",
                    "application_url": app_url,
                    "posted_date": posted_date,
                },
                None,
            )
        )
    return rows


def parse_breezy_jobs(
    source: FeedSource, payload: object
) -> list[tuple[int, dict, None]]:
    jobs = payload if isinstance(payload, list) else []
    prefix = board_source_prefix(source)
    rows: list[tuple[int, dict, None]] = []

    for index, job in enumerate(jobs, start=1):
        title = (job.get("name") or "").strip()
        app_url = (job.get("url") or "").strip()
        loc_obj = job.get("location") or {}
        location = (
            _clean_location(loc_obj.get("name"))
            if isinstance(loc_obj, dict)
            else None
        )
        remote_flag = (
            "remote"
            if isinstance(loc_obj, dict) and loc_obj.get("is_remote")
            else None
        )
        comp = job.get("type") or {}
        commitment = comp.get("name") if isinstance(comp, dict) else None
        description = strip_html(job.get("description"))
        posted_date = None
        published = job.get("published_date")
        if isinstance(published, str) and len(published) >= 10:
            try:
                posted_date = datetime.fromisoformat(published[:10]).date()
            except ValueError:
                posted_date = None
        rows.append(
            (
                index,
                {
                    "title": title,
                    "company_name": source.company_name,
                    "opportunity_type": infer_opportunity_type(title, commitment),
                    "location": location,
                    "work_mode": infer_work_mode(remote_flag, location, description),
                    "description": description,
                    "source_url": f"{prefix}?job={job.get('id', index)}",
                    "application_url": app_url,
                    "posted_date": posted_date,
                },
                None,
            )
        )
    return rows


def sync_feed_source(
    db: Session,
    source: FeedSource,
    *,
    fetch_json: Callable[[str], object] = fetch_json_url,
    dry_run: bool = False,
    close_missing: bool = True,
) -> FeedSyncResult:
    url = feed_url(source)
    if source.provider == "workday":
        if fetch_json is fetch_json_url:
            all_postings: list[dict] = []
            for page in range(5):
                if page > 0:
                    time.sleep(1.5)
                page_payload = fetch_json_post_url(
                    url,
                    {
                        "appliedFacets": {},
                        "limit": 20,
                        "offset": page * 20,
                        "searchText": "India",
                    },
                )
                batch = page_payload.get("jobPostings", []) if isinstance(page_payload, dict) else []
                if not batch:
                    break
                all_postings.extend(batch)
                if len(batch) < 20:
                    break
            payload = {"jobPostings": all_postings}
        else:
            payload = fetch_json(url)
        rows = parse_workday_jobs(source, payload)
        close_missing = False
    elif source.provider == "jooble":
        if fetch_json is fetch_json_url:
            payload = fetch_json_post_url(
                url,
                {
                    "keywords": source.board,
                    "location": source.company_name or "India",
                    "page": 1,
                },
            )
        else:
            payload = fetch_json(url)
        rows = parse_jooble_jobs(source, payload)
        close_missing = False
    else:
        payload = fetch_json(url)
        if source.provider == "greenhouse":
            rows = parse_greenhouse_jobs(source, payload)
        elif source.provider == "lever":
            rows = parse_lever_jobs(source, payload)
        elif source.provider == "ashby":
            rows = parse_ashby_jobs(source, payload)
        elif source.provider == "smartrecruiters":
            rows = parse_smartrecruiters_jobs(source, payload)
        elif source.provider == "workable":
            rows = parse_workable_jobs(source, payload)
        elif source.provider == "recruitee":
            rows = parse_recruitee_jobs(source, payload)
        elif source.provider == "breezy":
            rows = parse_breezy_jobs(source, payload)
        elif source.provider == "adzuna":
            rows = parse_adzuna_jobs(source, payload)
            close_missing = False
        elif source.provider == "remotive":
            rows = parse_remotive_jobs(source, payload)
            close_missing = False
        elif source.provider == "arbeitnow":
            rows = parse_arbeitnow_jobs(source, payload)
            close_missing = False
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
        if provider not in (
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
        ):
            raise ValueError(f"Unsupported provider: {provider}")
        sources.append(
            FeedSource(
                provider=provider,
                board=item["board"].strip(),
                company_name=item["company_name"].strip(),
            )
        )
    return sources
