import asyncio
from datetime import datetime, timedelta, timezone
import logging

from sqlalchemy import select

from app.database.connection import SessionLocal
from app.models.feed_sync_run import FeedSyncRun
from app.services.notification_sender import StdlibNotificationSender
from app.services.notification_service import send_due_notifications
from app.services.sync_runner_service import run_scheduled_preset_sync

logger = logging.getLogger(__name__)


def should_run_scheduled_sync(interval_hours: float) -> bool:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=interval_hours)
    with SessionLocal() as db:
        latest = db.scalar(
            select(FeedSyncRun)
            .order_by(FeedSyncRun.started_at.desc(), FeedSyncRun.id.desc())
            .limit(1)
        )
        if latest is None:
            return True
        started_at = latest.started_at
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=timezone.utc)
        return started_at <= cutoff


async def auto_sync_loop(
    *,
    interval_hours: float = 12.0,
    preset: str = "india-core",
    startup_delay_seconds: float = 30.0,
) -> None:
    interval_seconds = max(60.0, interval_hours * 3600.0)
    try:
        if startup_delay_seconds > 0:
            await asyncio.sleep(startup_delay_seconds)
        while True:
            try:
                due = await asyncio.to_thread(should_run_scheduled_sync, interval_hours)
                if due:
                    await asyncio.to_thread(run_scheduled_preset_sync, preset)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Scheduled feed sync iteration failed")
            await asyncio.sleep(interval_seconds)
    except asyncio.CancelledError:
        return


def run_scheduled_notifications() -> None:
    with SessionLocal() as db:
        send_due_notifications(
            db,
            StdlibNotificationSender(),
            respect_frequency=True,
        )


async def notification_digest_loop(
    *,
    check_interval_hours: float = 1.0,
    startup_delay_seconds: float = 60.0,
) -> None:
    interval_seconds = max(60.0, check_interval_hours * 3600.0)
    try:
        if startup_delay_seconds > 0:
            await asyncio.sleep(startup_delay_seconds)
        while True:
            try:
                await asyncio.to_thread(run_scheduled_notifications)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Scheduled notification digest iteration failed")
            await asyncio.sleep(interval_seconds)
    except asyncio.CancelledError:
        return
