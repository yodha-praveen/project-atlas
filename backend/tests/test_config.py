import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_short_or_placeholder_secret():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_url="postgresql+psycopg://u:p@localhost/atlas",
            secret_key="short",
        )

    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_url="postgresql+psycopg://u:p@localhost/atlas",
            secret_key="change-this-in-development-but-long-enough",
        )


def test_production_accepts_strong_secret():
    cfg = Settings(
        environment="production",
        database_url="postgresql+psycopg://u:p@localhost/atlas",
        secret_key="x" * 48,
    )
    assert cfg.environment == "production"
