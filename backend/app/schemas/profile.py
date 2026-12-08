from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UTCDatetime

RemotePreference = Literal["remote", "hybrid", "onsite", "any"]


class ProfileUpdate(BaseModel):
    headline: str | None = Field(default=None, max_length=255)
    target_roles: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    location: str | None = Field(default=None, max_length=255)
    remote_preference: RemotePreference | None = None
    education: str | None = Field(default=None, max_length=255)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    portfolio_url: str | None = Field(default=None, max_length=2048)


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