from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DigestFrequency = Literal["daily", "every_3_days", "weekly"]


class NotificationPreferenceUpdate(BaseModel):
    email_enabled: bool = False
    discord_webhook_url: str | None = Field(default=None, max_length=2048)
    digest_enabled: bool = True
    deadline_days: int = Field(default=3, ge=1, le=30)
    followup_days: int = Field(default=7, ge=1, le=90)
    frequency: DigestFrequency = "daily"
    min_match_score: int = Field(default=60, ge=0, le=100)
    include_deadlines: bool = True
    include_followups: bool = True
    include_matches: bool = True
    preferred_country: str | None = Field(default=None, max_length=100)

    @field_validator("preferred_country", mode="before")
    @classmethod
    def normalize_country(cls, value):
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @field_validator("discord_webhook_url", mode="before")
    @classmethod
    def normalize_webhook_url(cls, value):
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @field_validator("discord_webhook_url")
    @classmethod
    def validate_https_webhook(cls, value):
        if value is not None and not value.startswith("https://"):
            raise ValueError("discord_webhook_url must start with https://")
        return value


class NotificationPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email_enabled: bool
    discord_webhook_url: str | None
    digest_enabled: bool
    deadline_days: int
    followup_days: int
    frequency: DigestFrequency = "daily"
    min_match_score: int = 60
    include_deadlines: bool = True
    include_followups: bool = True
    include_matches: bool = True
    preferred_country: str | None = None


class NotificationFeedItem(BaseModel):
    category: Literal["deadline", "followup", "match"]
    title: str
    detail: str
    opportunity_id: int | None = None
    application_id: int | None = None
    score: int | None = None


class NotificationFeedResponse(BaseModel):
    total_count: int
    deadlines: list[NotificationFeedItem] = Field(default_factory=list)
    followups: list[NotificationFeedItem] = Field(default_factory=list)
    top_matches: list[NotificationFeedItem] = Field(default_factory=list)


class NotificationTestResponse(BaseModel):
    emails_sent: int
    discord_sent: int
    detail: str
