from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    environment: str = "development"
    database_url: str
    secret_key: str
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    app_base_url: str = "http://localhost:5173"
    require_email_verification: bool = False
    ai_provider: str = "gemini"
    ai_api_key: str = ""
    ai_model: str = "gemini-3.8-flash"
    ai_timeout_seconds: float = 30.0
    daily_global_analysis_limit: int = 500
    openai_api_key: str =""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    jooble_api_key: str = ""
    auto_sync_enabled: bool = False
    auto_sync_interval_hours: float = 12.0
    auto_sync_preset: str = "india-core"
    sentry_dsn: str = ""
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @model_validator(mode="after")
    def validate_production_secret(self):
        if self.environment.strip().lower() == "production":
            if len(self.secret_key) < 32 or "change-this" in self.secret_key:
                raise ValueError(
                    "In production, SECRET_KEY must be at least 32 characters and not a placeholder"
                )
        return self

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

settings = Settings()