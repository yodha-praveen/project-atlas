from collections.abc import Callable
from datetime import date
import html as html_lib
import ipaddress
import json
import re
import socket
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.repositories.opportunity_repository import (
    create_opportunity,
    get_opportunity_by_application_url,
)
from app.schemas.opportunity import (
    ExternalJobImportRequest,
    ExternalJobImportResponse,
    OpportunityCreate,
)
from app.services.feed_service import (
    infer_opportunity_type,
    infer_work_mode,
    strip_html,
)
from app.services.linking_service import link_opportunities_to_startups

MAX_RESPONSE_BYTES = 1_000_000
FETCH_TIMEOUT_SECONDS = 12.0
_GREENHOUSE_RE = re.compile(
    r"^https?://(?:job-)?boards\.greenhouse\.io/([^/]+)/jobs/(\d+)", re.IGNORECASE
)
_LEVER_RE = re.compile(
    r"^https?://jobs\.lever\.co/([^/]+)/([0-9a-f-]+)", re.IGNORECASE
)
_JSON_LD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_META_RE = re.compile(
    r'<meta[^>]+(?:property|name)=["\']([^"\']+)["\'][^>]+content=["\']([^"\']*)["\']',
    re.IGNORECASE,
)


class ExternalJobImportError(Exception):
    pass


def validate_public_http_url(url: str) -> str:
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ExternalJobImportError("Please enter a valid http:// or https:// job URL.")

    hostname = parsed.hostname
    if not hostname:
        raise ExternalJobImportError("URL is missing a valid hostname.")

    lowered = hostname.lower()
    if lowered == "localhost" or lowered.endswith(".local") or lowered.endswith(".internal"):
        raise ExternalJobImportError("Local or internal URLs are not allowed.")

    try:
        addr_infos = socket.getaddrinfo(hostname, None)
    except OSError as exc:
        raise ExternalJobImportError(f"Could not resolve host '{hostname}'.") from exc

    for info in addr_infos:
        ip_str = info[4][0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise ExternalJobImportError("Private or internal network URLs are not allowed.")

    return cleaned


class _SafeRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_public_http_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_public_url(url: str) -> tuple[str, str]:
    validate_public_http_url(url)
    opener = build_opener(_SafeRedirectHandler)
    request = Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        },
    )
    try:
        with opener.open(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
            content_type = response.headers.get("Content-Type", "")
            raw = response.read(MAX_RESPONSE_BYTES).decode("utf-8", errors="ignore")
            return content_type, raw
    except HTTPError as exc:
        raise ExternalJobImportError(
            f"Site returned HTTP {exc.code}. Try pasting the job description text below."
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ExternalJobImportError(
            "Could not reach that URL. Try pasting the job description text below."
        ) from exc


def _parse_greenhouse_payload(payload: dict, source_url: str) -> dict:
    title = (payload.get("title") or "").strip()
    location_obj = payload.get("location") or {}
    location = (
        location_obj.get("name", "").strip()
        if isinstance(location_obj, dict)
        else None
    )
    company_name = (payload.get("company_name") or "").strip()
    if not company_name:
        match = _GREENHOUSE_RE.match(source_url)
        if match:
            company_name = match.group(1).replace("-", " ").title()
    description = strip_html(payload.get("content"))
    return {
        "title": title,
        "company_name": company_name,
        "location": location or None,
        "description": description,
        "opportunity_type": infer_opportunity_type(title),
        "work_mode": infer_work_mode(location, description),
    }


def _parse_lever_payload(payload: dict, source_url: str) -> dict:
    title = (payload.get("text") or "").strip()
    categories = payload.get("categories") or {}
    location = (
        categories.get("location", "").strip()
        if isinstance(categories, dict)
        else None
    )
    commitment = (
        categories.get("commitment", "").strip()
        if isinstance(categories, dict)
        else None
    )
    match = _LEVER_RE.match(source_url)
    company_name = match.group(1).replace("-", " ").title() if match else ""
    description = strip_html(
        payload.get("descriptionPlain") or payload.get("description")
    )
    return {
        "title": title,
        "company_name": company_name,
        "location": location or None,
        "description": description,
        "opportunity_type": infer_opportunity_type(title, commitment),
        "work_mode": infer_work_mode(
            payload.get("workplaceType"), location, description
        ),
    }


def _find_job_posting_ld(obj: object) -> dict | None:
    if isinstance(obj, dict):
        obj_type = obj.get("@type")
        if obj_type == "JobPosting" or (
            isinstance(obj_type, list) and "JobPosting" in obj_type
        ):
            return obj
        if "@graph" in obj:
            found = _find_job_posting_ld(obj["@graph"])
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_job_posting_ld(item)
            if found:
                return found
    return None


def _extract_location_from_ld(job_ld: dict) -> str | None:
    loc = job_ld.get("jobLocation")
    if isinstance(loc, list) and loc:
        loc = loc[0]
    if not isinstance(loc, dict):
        return None
    addr = loc.get("address")
    if isinstance(addr, str):
        return addr.strip() or None
    if isinstance(addr, dict):
        parts = [
            addr.get("addressLocality"),
            addr.get("addressRegion"),
            addr.get("addressCountry"),
        ]
        cleaned = [str(p).strip() for p in parts if p and str(p).strip()]
        return ", ".join(cleaned) or None
    return None


def _parse_html_page(raw_html: str, source_url: str) -> dict:
    for block in _JSON_LD_RE.findall(raw_html):
        try:
            data = json.loads(block.strip())
        except json.JSONDecodeError:
            continue
        job_ld = _find_job_posting_ld(data)
        if job_ld:
            title = html_lib.unescape(str(job_ld.get("title") or "")).strip()
            org = job_ld.get("hiringOrganization")
            company_name = (
                html_lib.unescape(str(org.get("name") or "")).strip()
                if isinstance(org, dict)
                else ""
            )
            location = _extract_location_from_ld(job_ld)
            description = strip_html(job_ld.get("description"))
            emp_type = str(job_ld.get("employmentType") or "")
            loc_type = str(job_ld.get("jobLocationType") or "")
            work_mode = (
                "remote"
                if "TELECOMMUTE" in loc_type.upper()
                else infer_work_mode(location, description)
            )
            return {
                "title": title,
                "company_name": company_name,
                "location": location,
                "description": description,
                "opportunity_type": infer_opportunity_type(title, emp_type),
                "work_mode": work_mode,
            }

    meta = {k.lower(): html_lib.unescape(v).strip() for k, v in _META_RE.findall(raw_html)}
    title_match = _TITLE_RE.search(raw_html)
    page_title = html_lib.unescape(strip_html(title_match.group(1)) or "").strip() if title_match else ""
    og_title = meta.get("og:title") or page_title
    company_name = meta.get("og:site_name") or ""

    if " - " in og_title and not company_name:
        parts = [p.strip() for p in og_title.split(" - ") if p.strip()]
        if len(parts) >= 2:
            og_title = parts[0]
            company_name = parts[-1]
    elif " at " in og_title and not company_name:
        parts = og_title.split(" at ", 1)
        og_title = parts[0].strip()
        company_name = parts[1].strip()

    body_text = strip_html(
        re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.IGNORECASE | re.DOTALL)
    )
    description = (body_text or meta.get("description") or "")[:8000] or None

    return {
        "title": og_title[:255],
        "company_name": company_name[:255],
        "location": None,
        "description": description,
        "opportunity_type": infer_opportunity_type(og_title),
        "work_mode": infer_work_mode(og_title, description),
    }


def _fallback_company_from_url(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    host = re.sub(r"^(www|jobs|careers|apply|boards)\.", "", host)
    root = host.split(".")[0] if host else ""
    return root.replace("-", " ").title() if root else "External Company"


def import_external_job(
    db: Session,
    payload: ExternalJobImportRequest,
    *,
    fetcher: Callable[[str], tuple[str, str]] = fetch_public_url,
) -> ExternalJobImportResponse:
    url = validate_public_http_url(payload.url)

    existing: Opportunity | None = get_opportunity_by_application_url(db, url)
    if existing is not None:
        return ExternalJobImportResponse(opportunity=existing, already_existed=True)

    extracted: dict = {}
    has_manual_details = bool(payload.description and payload.description.strip())
    if not has_manual_details:
        gh_match = _GREENHOUSE_RE.match(url)
        lever_match = _LEVER_RE.match(url)
        if gh_match:
            board, job_id = gh_match.groups()
            api_url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}"
            _, raw = fetcher(api_url)
            try:
                extracted = _parse_greenhouse_payload(json.loads(raw), url)
            except json.JSONDecodeError as exc:
                raise ExternalJobImportError("Could not parse Greenhouse job JSON.") from exc
        elif lever_match:
            board, job_id = lever_match.groups()
            api_url = f"https://api.lever.co/v0/postings/{board}/{job_id}"
            _, raw = fetcher(api_url)
            try:
                extracted = _parse_lever_payload(json.loads(raw), url)
            except json.JSONDecodeError as exc:
                raise ExternalJobImportError("Could not parse Lever job JSON.") from exc
        else:
            content_type, raw = fetcher(url)
            if "json" in content_type.lower():
                raise ExternalJobImportError("Unsupported JSON endpoint; paste the JD text instead.")
            extracted = _parse_html_page(raw, url)

    title = (payload.title or extracted.get("title") or "").strip()
    if not title:
        raise ExternalJobImportError(
            "Could not detect the job title from that URL. Please enter the Title or paste the JD text."
        )

    company_name = (
        payload.company_name
        or extracted.get("company_name")
        or _fallback_company_from_url(url)
    ).strip()
    description = (
        payload.description.strip()
        if payload.description and payload.description.strip()
        else extracted.get("description")
    )
    location = (
        payload.location.strip()
        if payload.location and payload.location.strip()
        else extracted.get("location")
    )
    opportunity_type = payload.opportunity_type or extracted.get("opportunity_type") or infer_opportunity_type(title)
    work_mode = payload.work_mode or extracted.get("work_mode") or infer_work_mode(location, description)

    created = create_opportunity(
        db,
        OpportunityCreate(
            title=title[:255],
            company_name=company_name[:255],
            opportunity_type=opportunity_type,
            location=location[:255] if location else None,
            work_mode=work_mode,
            description=description,
            source_url=url,
            application_url=url,
            posted_date=date.today(),
        ),
    )
    link_opportunities_to_startups(db)
    db.refresh(created)
    return ExternalJobImportResponse(opportunity=created, already_existed=False)
