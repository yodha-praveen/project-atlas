import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UTCDatetime

RemotePreference = Literal["remote", "hybrid", "onsite", "any"]
PUBLIC_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,58}[a-z0-9]$")


class ProfileUpdate(BaseModel):
    headline: str | None = Field(default=None, max_length=255)
    target_roles: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    location: str | None = Field(default=None, max_length=255)
    remote_preference: RemotePreference | None = None
    education: str | None = Field(default=None, max_length=255)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    portfolio_url: str | None = Field(default=None, max_length=2048)
    public_slug: str | None = Field(default=None, max_length=60)
    is_public: bool = False

    @field_validator("public_slug", mode="before")
    @classmethod
    def validate_slug(cls, value):
        if value is None:
            return None
        cleaned = str(value).strip().lower()
        if not cleaned:
            return None
        if not PUBLIC_SLUG_RE.match(cleaned):
            raise ValueError(
                "Public handle must be 3-60 characters using lowercase letters, numbers, and hyphens."
            )
        return cleaned


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    headline: str | None
    target_roles: list[str]
    skills: list[str]
    location: str | None
    remote_preference: RemotePreference | None
    education: str | None
    graduation_year: int | None
    resume_filename: str | None = None
    resume_updated_at: UTCDatetime | None = None
    github_username: str | None = None
    portfolio_url: str | None = None
    verified_skills: list[str] = Field(default_factory=list)
    proof_of_work_summary: dict | None = None
    public_slug: str | None = None
    is_public: bool = False


class PublicProfileResponse(BaseModel):
    full_name: str
    headline: str | None
    education: str | None
    graduation_year: int | None
    location: str | None
    target_roles: list[str]
    skills: list[str]
    verified_skills: list[str]
    github_username: str | None
    portfolio_url: str | None
    proof_of_work_summary: dict | None
    public_slug: str


class GitHubSyncRequest(BaseModel):
    github_username: str = Field(min_length=1, max_length=100)


class ResumeSuggestedProfile(BaseModel):
    headline: str | None = None
    target_roles: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    location: str | None = None
    education: str | None = None
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)


class ResumeUploadResponse(BaseModel):
    resume_filename: str
    resume_updated_at: UTCDatetime
    extracted_chars: int
    suggested_profile: ResumeSuggestedProfile | None = None
    ai_warning: str | None = None
    profile: ProfileResponse | None = None


class InferTargetRolesResponse(BaseModel):
    target_roles: list[str] = Field(default_factory=list)
    detected_skills: list[str] = Field(default_factory=list)