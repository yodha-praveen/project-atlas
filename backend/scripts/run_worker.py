"""Dedicated background worker process for KinetRole.

Runs ATS feed synchronization and scheduled notification digests isolated from
the FastAPI web server process so API memory stays flat and predictable.

Usage:
    /app/.venv/bin/python -m scripts.run_worker
"""

import asyncio
import logging
import signal

from app.core.config import settings
from app.core.observability import configure_structured_logging, init_sentry
from app.services.scheduler_service import auto_sync_loop, notification_digest_loop

logger = logging.getLogger("kinetrole.worker")


async def run_worker() -> None:
    configure_structured_logging()
    init_sentry(settings.sentry_dsn, settings.environment)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    logger.info(
        "Starting KinetRole background worker (preset=%s, interval_hours=%s)",
        settings.auto_sync_preset,
        settings.auto_sync_interval_hours,
    )

    tasks = [
        asyncio.create_task(
            auto_sync_loop(
                interval_hours=settings.auto_sync_interval_hours,
                preset=settings.auto_sync_preset,
                startup_delay_seconds=10.0,
            )
        ),
        asyncio.create_task(notification_digest_loop(startup_delay_seconds=20.0)),
    ]

    try:
        await stop_event.wait()
    finally:
        logger.info("Stopping KinetRole background worker")
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def main() -> int:
    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
