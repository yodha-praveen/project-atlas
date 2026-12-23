from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import threading
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import SessionLocal
from app.models.application import Application
from app.models.feed_sync_run import FeedSyncRun
from app.models.opportunity import Opportunity
from app.models.startup import Startup
from app.models.user import User
from app.repositories.startup_repository import list_startups_by_name
from app.schemas.admin import AdminOverviewResponse
from app.services.feed_service import (
    FeedFetchError,
    FeedSource,
    fetch_json_url,
    load_feed_sources,
    sync_feed_source,
)
from app.services.linking_service import link_opportunities_to_startups
from app.services.startup_seed_service import seed_curated_startups

PRESET_FILES = {
    "india-core": "feeds_india_core.json",
    "india-workday": "feeds_india_workday.json",
    "india-jooble": "feeds_india_jooble.json",
    "adzuna-india": "feeds_adzuna_india.json",
}

STALE_OPPORTUNITY_DAYS = 45
_sync_lock = threading.Lock()


def resolve_preset_path(preset: str) -> Path:
    if preset not in PRESET_FILES:
        raise ValueError(f"Unknown feed preset: {preset}")
    return Path(__file__).resolve().parent.parent.parent / "data" / PRESET_FILES[preset]


def load_preset_sources(preset: str) -> list[FeedSource]:
    return load_feed_sources(str(resolve_preset_path(preset)))


def careers_url_for_source(source: FeedSource) -> str:
    if source.provider == "greenhouse":
        return f"https://boards.greenhouse.io/{source.board}"
    if source.provider == "lever":
        return f"https://jobs.lever.co/{source.board}"
    if source.provider == "smartrecruiters":
        return f"https://jobs.smartrecruiters.com/{source.board}"
    if source.provider == "workable":
        return f"https://apply.workable.com/{source.board}"
    if source.provider == "recruitee":
        return f"https://{source.board}.recruitee.com"
    if source.provider == "breezy":
        return f"https://{source.board}.breezy.hr"
    return f"https://jobs.ashbyhq.com/{source.board}"


def ensure_startup_for_source(db: Session, source: FeedSource) -> None:
    if source.provider not in (
        "greenhouse",
        "lever",
        "ashby",
        "smartrecruiters",
        "workable",
        "recruitee",
        "breezy",
    ):
        return
    if list_startups_by_name(db, source.company_name):
        return
    careers_url = careers_url_for_source(source)
    existing_url = db.scalar(select(Startup).where(Startup.website == careers_url))
    if existing_url is not None:
        return
    sample_loc = db.scalar(
        select(Opportunity.location)
        .where(
            Opportunity.company_name == source.company_name,
            Opportunity.location.is_not(None),
        )
        .limit(1)
    )
    startup = Startup(
        name=source.company_name,
        website=careers_url,
        careers_url=careers_url,
        location=sample_loc,
        is_hiring=True,
    )
    db.add(startup)
    db.commit()


def get_running_sync(db: Session) -> FeedSyncRun | None:
    return db.scalar(
        select(FeedSyncRun)
        .where(FeedSyncRun.status == "running")
        .order_by(FeedSyncRun.started_at.desc())
        .limit(1)
    )


def create_sync_run(
    db: Session,
    *,
    trigger: str,
    preset: str,
    sources_total: int,
) -> FeedSyncRun:
    run = FeedSyncRun(
        trigger=trigger,
        preset=preset,
        status="running",
        sources_total=sources_total,
        failed_sources=[],
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def execute_sync_run(
    db: Session,
    run_id: int,
    sources: list[FeedSource],
    *,
    delay: float = 0.5,
    fetch_json: Callable[[str], object] = fetch_json_url,
    close_missing: bool = True,
) -> FeedSyncRun:
    run = db.get(FeedSyncRun, run_id)
    if run is None:
        raise ValueError(f"FeedSyncRun {run_id} not found")

    failed_sources: list[dict[str, str]] = []
    sources_succeeded = 0
    fetched = 0
    created = 0
    duplicates = 0
    closed = 0

    try:
        for index, source in enumerate(sources):
            if index > 0 and delay > 0:
                time.sleep(delay)
            try:
                result = sync_feed_source(
                    db,
                    source,
                    fetch_json=fetch_json,
                    dry_run=False,
                    close_missing=close_missing,
                )
                if result.fetched > 0:
                    ensure_startup_for_source(db, source)
                sources_succeeded += 1
                fetched += result.fetched
                created += result.created
                duplicates += result.duplicates
                closed += result.closed
            except FeedFetchError as error:
                failed_sources.append(
                    {
                        "company_name": source.company_name,
                        "provider": source.provider,
                        "board": source.board,
                        "error": str(error),
                    }
                )
        if run.preset == "india-core":
            seed_curated_startups(db)
        link_opportunities_to_startups(db)
    except Exception as exc:
        db.rollback()
        failed_sources.append(
            {
                "company_name": "sync_runner",
                "provider": "system",
                "board": run.preset,
                "error": str(exc),
            }
        )
        run.status = "failed"
    else:
        if failed_sources and sources_succeeded == 0:
            run.status = "failed"
        elif failed_sources:
            run.status = "partial"
        else:
            run.status = "completed"

    run.sources_succeeded = sources_succeeded
    run.sources_failed = len(failed_sources)
    run.fetched = fetched
    run.created = created
    run.duplicates = duplicates
    run.closed = closed
    run.failed_sources = failed_sources
    run.finished_at = datetime.now(timezone.utc)
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def run_preset_sync_background(
    run_id: int,
    preset: str = "india-core",
    *,
    delay: float = 0.5,
    fetch_json: Callable[[str], object] = fetch_json_url,
) -> None:
    with _sync_lock:
        sources = load_preset_sources(preset)
        with SessionLocal() as db:
            execute_sync_run(
                db,
                run_id,
                sources,
                delay=delay,
                fetch_json=fetch_json,
            )


def run_scheduled_preset_sync(
    preset: str = "india-core",
    *,
    delay: float = 0.5,
    fetch_json: Callable[[str], object] = fetch_json_url,
) -> FeedSyncRun | None:
    if not _sync_lock.acquire(blocking=False):
        return None
    try:
        sources = load_preset_sources(preset)
        with SessionLocal() as db:
            if get_running_sync(db) is not None:
                return None
            run = create_sync_run(
                db,
                trigger="scheduled",
                preset=preset,
                sources_total=len(sources),
            )
            return execute_sync_run(
                db,
                run.id,
                sources,
                delay=delay,
                fetch_json=fetch_json,
            )
    finally:
        _sync_lock.release()


def get_admin_overview(db: Session) -> AdminOverviewResponse:
    stale_cutoff = date.today() - timedelta(days=STALE_OPPORTUNITY_DAYS)

    total_users = db.scalar(select(func.count(User.id))) or 0
    verified_users = (
        db.scalar(select(func.count(User.id)).where(User.is_verified.is_(True))) or 0
    )
    total_opportunities = db.scalar(select(func.count(Opportunity.id))) or 0
    active_opportunities = (
        db.scalar(
            select(func.count(Opportunity.id)).where(Opportunity.closed_at.is_(None))
        )
        or 0
    )
    closed_opportunities = total_opportunities - active_opportunities
    stale_opportunities = (
        db.scalar(
            select(func.count(Opportunity.id)).where(
                Opportunity.closed_at.is_(None),
                Opportunity.posted_date.is_not(None),
                Opportunity.posted_date <= stale_cutoff,
            )
        )
        or 0
    )
    total_startups = db.scalar(select(func.count(Startup.id))) or 0
    hiring_startups = (
        db.scalar(
            select(func.count(Startup.id)).where(Startup.is_hiring.is_(True))
        )
        or 0
    )
    total_applications = db.scalar(select(func.count(Application.id))) or 0

    recent_runs = list(
        db.scalars(
            select(FeedSyncRun)
            .order_by(FeedSyncRun.started_at.desc(), FeedSyncRun.id.desc())
            .limit(10)
        ).all()
    )

    return AdminOverviewResponse(
        total_users=total_users,
        verified_users=verified_users,
        total_opportunities=total_opportunities,
        active_opportunities=active_opportunities,
        closed_opportunities=closed_opportunities,
        stale_opportunities=stale_opportunities,
        total_startups=total_startups,
        hiring_startups=hiring_startups,
        total_applications=total_applications,
        auto_sync_enabled=settings.auto_sync_enabled,
        auto_sync_interval_hours=settings.auto_sync_interval_hours,
        recent_sync_runs=recent_runs,
    )
