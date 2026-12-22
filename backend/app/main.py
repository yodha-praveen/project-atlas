import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.observability import (
    RequestContextMiddleware,
    configure_structured_logging,
    init_sentry,
)
from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.profiles import router as profiles_router
from app.api.opportunities import router as opportunities_router
from app.api.saved_opportunities import router as saved_opportunities_router
from app.api.applications import router as applications_router
from app.api.startups import router as startups_router
from app.api.recommendations import router as recommendations_router
from app.api.analysis import router as analysis_router
from app.api.notifications import router as notifications_router
from app.api.admin import router as admin_router
from app.services.scheduler_service import auto_sync_loop, notification_digest_loop


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_structured_logging(settings.log_level)
    init_sentry(settings.sentry_dsn, settings.environment)
    sync_task: asyncio.Task[None] | None = None
    digest_task: asyncio.Task[None] | None = None
    if settings.auto_sync_enabled:
        sync_task = asyncio.create_task(
            auto_sync_loop(
                interval_hours=settings.auto_sync_interval_hours,
                preset=settings.auto_sync_preset,
            )
        )
        digest_task = asyncio.create_task(notification_digest_loop())
    try:
        yield
    finally:
        for task in (sync_task, digest_task):
            if task is not None:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


app = FastAPI(
    title = "KinetRole API",
    description = "AI-powered career intelligence platform",
    version = "0.1.0",
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"^chrome-extension://[a-z]{32}$",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(profiles_router, prefix="/api/v1")
app.include_router(opportunities_router, prefix="/api/v1")
app.include_router(saved_opportunities_router, prefix="/api/v1")
app.include_router(applications_router, prefix="/api/v1")
app.include_router(startups_router, prefix="/api/v1")
app.include_router(recommendations_router, prefix="/api/v1")
app.include_router(analysis_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")

@app.exception_handler(RequestValidationError)
def validation_exception_handler(request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Validation error",
            "errors": jsonable_encoder(exc.errors()),
        },
    )


@app.get("/health")
def health_check():
    return {"status": "healthy"}