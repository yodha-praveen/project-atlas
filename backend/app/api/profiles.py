from typing import Callable

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.profile import (
    GitHubSyncRequest,
    InferTargetRolesResponse,
    ProfileResponse,
    ProfileUpdate,
    PublicProfileResponse,
    ResumeUploadResponse,
)
from app.services.ai_client import AIClient, get_ai_client
from app.services.github_service import (
    GitHubSyncError,
    GitHubUserNotFoundError,
    InvalidGitHubUsernameError,
    get_github_fetcher,
    sync_github_proof_of_work,
)
from app.services.profile_service import (
    DuplicatePublicSlugError,
    ProfileNotFoundError,
    get_public_profile_by_slug,
    get_user_profile,
    save_user_profile,
)
from app.services.resume_service import (
    InvalidResumeError,
    delete_user_resume,
    infer_profile_target_roles_from_resume,
    upload_user_resume,
)


router = APIRouter(
    prefix="/profiles",
    tags=["Profiles"],
)


@router.get("/me", response_model=ProfileResponse)
def read_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return get_user_profile(db, current_user.id)
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )


@router.put("/me", response_model=ProfileResponse)
def save_my_profile(
    profile_data: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return save_user_profile(db, current_user.id, profile_data)
    except DuplicatePublicSlugError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


@router.get("/public/{slug}", response_model=PublicProfileResponse)
def read_public_profile(
    slug: str,
    db: Session = Depends(get_db),
):
    try:
        return get_public_profile_by_slug(db, slug)
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Public profile not found",
        )


@router.post("/me/resume", response_model=ResumeUploadResponse)
async def upload_my_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    client: AIClient = Depends(get_ai_client),
    fetch_github: Callable[[str], object] = Depends(get_github_fetcher),
):
    content = await file.read(5 * 1024 * 1024 + 1)
    try:
        return upload_user_resume(
            db,
            current_user.id,
            file.filename,
            content,
            client,
            fetch_github=fetch_github,
        )
    except InvalidResumeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )


@router.delete("/me/resume", response_model=ProfileResponse)
def remove_my_resume(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return delete_user_resume(db, current_user.id)
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )


@router.post("/me/infer-roles", response_model=InferTargetRolesResponse)
def infer_my_target_roles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return infer_profile_target_roles_from_resume(db, current_user.id)
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )


@router.post("/me/github", response_model=ProfileResponse)
def sync_my_github(
    body: GitHubSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    fetch_json: Callable[[str], object] = Depends(get_github_fetcher),
):
    try:
        return sync_github_proof_of_work(
            db,
            current_user.id,
            body.github_username,
            fetch_json=fetch_json,
        )
    except InvalidGitHubUsernameError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except GitHubUserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except GitHubSyncError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))