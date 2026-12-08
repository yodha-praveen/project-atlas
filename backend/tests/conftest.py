import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.rate_limit import auth_rate_limiter
from app.database.base import Base
from app.database.connection import get_db
from app.main import app
from app.services.account_token_service import get_notification_sender


class _NoOpNotificationSender:
    def send_email(self, to_email: str, subject: str, body: str) -> None:
        pass

    def send_discord(self, webhook_url: str, content: str) -> None:
        pass


TEST_DATABASE_URL = "sqlite://"


engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@pytest.fixture
def db_session():
    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        yield session

    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session):
    auth_rate_limiter.reset()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    if get_notification_sender not in app.dependency_overrides:
        app.dependency_overrides[get_notification_sender] = _NoOpNotificationSender

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()