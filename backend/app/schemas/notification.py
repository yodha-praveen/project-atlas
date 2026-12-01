from pydantic import BaseModel, ConfigDict, Field, field_validator


class NotificationPreferenceUpdate(BaseModel):
    email_enabled: bool = False
    discord_webhook_url: str | None = Field(default=None, max_length=2048)
    digest_enabled: bool = True
    deadline_days: int = Field(default=3, ge=1, le=30)
    followup_days: int = Field(default=7, ge=1, le=90)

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
