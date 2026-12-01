from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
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

app = FastAPI(
    title = "Project Atlas API",
    description = "AI-powered career intelligence platform",
    version = "0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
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