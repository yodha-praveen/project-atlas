from app.core.config import settings
from app.core.rate_limit import auth_rate_limiter
from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate
from tests.test_analysis import FakeAIClient, register_and_login, save_profile
from app.main import app
from app.services.ai_client import get_ai_client


def test_auth_rate_limiter_blocks_excess_requests(client, monkeypatch):
    monkeypatch.setattr(auth_rate_limiter, "max_requests", 2)
    auth_rate_limiter.reset()

    first = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrongpassword"},
    )
    second = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrongpassword"},
    )
    third = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrongpassword"},
    )

    assert first.status_code == 401
    assert second.status_code == 401
    assert third.status_code == 429
    assert third.json() == {"detail": "Too many requests. Please try again later."}


def test_register_rejects_overlong_password(client):
    response = client.post(
        "/api/v1/users/",
        json={
            "email": "longpass@example.com",
            "full_name": "Long Pass",
            "password": "a" * 129,
        },
    )
    assert response.status_code == 422


def test_global_daily_analysis_limit_protects_ai_quota(
    client,
    db_session,
    monkeypatch,
):
    monkeypatch.setattr(settings, "daily_global_analysis_limit", 1)
    fake = FakeAIClient()
    app.dependency_overrides[get_ai_client] = lambda: fake

    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="ML Intern",
            company_name="Acme",
            opportunity_type="internship",
            application_url="https://example.com/global-limit",
        ),
    )

    user1 = register_and_login(client, "quota1@example.com")
    save_profile(client, user1)
    first = client.post(f"/api/v1/opportunities/{opp.id}/analysis", headers=user1)
    assert first.status_code == 200

    user2 = register_and_login(client, "quota2@example.com")
    save_profile(client, user2)
    second = client.post(f"/api/v1/opportunities/{opp.id}/analysis", headers=user2)
    assert second.status_code == 429
