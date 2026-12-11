import json
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.main import app
from app.models.analysis import Analysis
from app.repositories.analysis_repository import count_analyses_since
from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate
from app.services.ai_client import (
    AIProviderError,
    UnavailableAIClient,
    get_ai_client,
)
from app.services.analysis_prompt import INSTRUCTIONS, prompt_fingerprint
from app.services.analysis_service import DAILY_ANALYSIS_LIMIT

VALID_REPLY = {
    "summary": "A strong fit for this internship.",
    "strengths": ["Python experience", "PyTorch projects"],
    "gaps": ["No SQL mentioned"],
    "tailoring_tips": ["Lead with your ML projects"],
    "micro_project": None,
}


class FakeAIClient:
    def __init__(self):
        self.calls = []
        self.reply = json.dumps(VALID_REPLY)
        self.error = None
        self.on_generate = None

    def generate(self, instructions, data):
        self.calls.append((instructions, data))

        if self.on_generate is not None:
            self.on_generate(instructions, data)

        if self.error is not None:
            raise self.error

        return self.reply


@pytest.fixture
def fake_ai(client):
    fake = FakeAIClient()
    app.dependency_overrides[get_ai_client] = lambda: fake

    return fake


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Analysis Test User",
            "password": password,
        },
    )

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    token = login_response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def get_user_id(client, headers) -> int:
    return client.get("/api/v1/users/me", headers=headers).json()["id"]


def save_profile(client, headers, **overrides):
    data = {
        "target_roles": ["ML Engineer"],
        "skills": ["Python", "PyTorch"],
        "remote_preference": "remote",
    }
    data.update(overrides)

    response = client.put("/api/v1/profiles/me", json=data, headers=headers)

    assert response.status_code == 200


def add_opportunity(db_session, number, title="ML Engineer Intern"):
    return create_opportunity(
        db_session,
        OpportunityCreate(
            title=title,
            company_name="Nimbus Labs",
            opportunity_type="internship",
            description="Build models with Python and PyTorch.",
            work_mode="remote",
            application_url=f"https://example.com/analysis/{number}",
        ),
    )


def analyze(client, headers, opportunity_id):
    return client.post(
        f"/api/v1/opportunities/{opportunity_id}/analysis",
        headers=headers,
    )


def seed_rows(db_session, user_id, opportunity_id, count, age):
    created = datetime.now(timezone.utc) - age

    for number in range(count):
        db_session.add(
            Analysis(
                user_id=user_id,
                opportunity_id=opportunity_id,
                input_hash=f"seed-{number}",
                content=VALID_REPLY,
                created_at=created,
            )
        )

    db_session.commit()


def stored_count(db_session, user_id):
    return count_analyses_since(db_session, user_id, datetime(2000, 1, 1))


# --- Errors ---


def test_analysis_requires_a_token(client):
    response = client.post("/api/v1/opportunities/1/analysis")

    assert response.status_code == 401


def test_analysis_reports_unconfigured_ai(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "ai_api_key", "")
    headers = register_and_login(client, "an-unconfigured@example.com")
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 503
    assert response.json() == {"detail": "AI analysis is not configured."}


def test_analysis_without_a_profile(client, db_session, fake_ai):
    headers = register_and_login(client, "an-no-profile@example.com")
    opportunity = add_opportunity(db_session, 1)

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 404
    assert response.json() == {"detail": "Profile not found"}
    assert fake_ai.calls == []


def test_analysis_of_an_unknown_opportunity(client, fake_ai):
    headers = register_and_login(client, "an-unknown@example.com")
    save_profile(client, headers)

    response = analyze(client, headers, 9999)

    assert response.status_code == 404
    assert response.json() == {"detail": "Opportunity not found"}
    assert fake_ai.calls == []


def test_provider_error_gives_502_and_stores_nothing(
    client,
    db_session,
    fake_ai,
):
    headers = register_and_login(client, "an-provider-error@example.com")
    user_id = get_user_id(client, headers)
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)
    fake_ai.error = AIProviderError()

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 502
    assert stored_count(db_session, user_id) == 0


def test_unusable_replies_give_502_and_store_nothing(
    client,
    db_session,
    fake_ai,
):
    headers = register_and_login(client, "an-bad-replies@example.com")
    user_id = get_user_id(client, headers)
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)

    for reply in [
        "",
        "no json here",
        '{"summary": "cut off", ',
        "[1, 2, 3]",
        '{"summary": "no lists"}',
        json.dumps({**VALID_REPLY, "strengths": "Python"}),
    ]:
        fake_ai.reply = reply

        response = analyze(client, headers, opportunity.id)

        assert response.status_code == 502, reply

    assert stored_count(db_session, user_id) == 0


# --- A successful analysis ---


def test_successful_analysis(client, db_session, fake_ai):
    headers = register_and_login(client, "an-success@example.com")
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 200

    data = response.json()

    assert data["opportunity_id"] == opportunity.id
    assert data["cached"] is False
    assert data["analysis"] == VALID_REPLY
    assert "created_at" in data
    assert data["created_at"].endswith("Z")
    assert len(fake_ai.calls) == 1


def test_the_model_gets_the_facts_but_not_the_identity(
    client,
    db_session,
    fake_ai,
):
    email = "an-identity@example.com"
    headers = register_and_login(client, email)
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)

    analyze(client, headers, opportunity.id)

    instructions, data = fake_ai.calls[0]

    assert instructions == INSTRUCTIONS
    assert "Nimbus Labs" in data
    assert "ML Engineer Intern" in data
    assert "PyTorch" in data
    assert "Analysis Test User" not in data
    assert email not in data


def test_messy_but_valid_reply_is_cleaned(client, db_session, fake_ai):
    headers = register_and_login(client, "an-messy@example.com")
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)
    messy = {**VALID_REPLY, "strengths": [f"s{n}" for n in range(8)]}
    fake_ai.reply = "```json\n" + json.dumps(messy) + "\n```"

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 200
    assert response.json()["analysis"]["strengths"] == [
        "s0",
        "s1",
        "s2",
        "s3",
        "s4",
    ]


# --- The cache ---


def test_repeating_a_question_uses_the_stored_answer(
    client,
    db_session,
    fake_ai,
):
    headers = register_and_login(client, "an-cached@example.com")
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)

    first = analyze(client, headers, opportunity.id)
    second = analyze(client, headers, opportunity.id)

    assert first.json()["cached"] is False
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert second.json()["analysis"] == first.json()["analysis"]
    assert second.json()["created_at"] == first.json()["created_at"]
    assert len(fake_ai.calls) == 1


def test_stored_answer_is_served_even_if_the_provider_goes_away(
    client,
    db_session,
    fake_ai,
):
    headers = register_and_login(client, "an-cache-offline@example.com")
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)

    analyze(client, headers, opportunity.id)
    app.dependency_overrides[get_ai_client] = lambda: UnavailableAIClient()

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 200
    assert response.json()["cached"] is True


def test_changing_the_profile_triggers_a_new_analysis(
    client,
    db_session,
    fake_ai,
):
    headers = register_and_login(client, "an-profile-change@example.com")
    user_id = get_user_id(client, headers)
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)

    analyze(client, headers, opportunity.id)
    save_profile(client, headers, skills=["Python"])
    second = analyze(client, headers, opportunity.id)

    assert second.json()["cached"] is False
    assert len(fake_ai.calls) == 2
    assert stored_count(db_session, user_id) == 2


def test_each_opportunity_is_analysed_separately(
    client,
    db_session,
    fake_ai,
):
    headers = register_and_login(client, "an-two-opps@example.com")
    save_profile(client, headers)
    first = add_opportunity(db_session, 1)
    second = add_opportunity(db_session, 2, title="Data Intern")

    analyze(client, headers, first.id)
    response = analyze(client, headers, second.id)

    assert response.json()["cached"] is False
    assert response.json()["opportunity_id"] == second.id
    assert len(fake_ai.calls) == 2


def test_the_cache_is_per_user(client, db_session, fake_ai):
    first_headers = register_and_login(client, "an-user-a@example.com")
    second_headers = register_and_login(client, "an-user-b@example.com")
    save_profile(client, first_headers)
    save_profile(client, second_headers)
    opportunity = add_opportunity(db_session, 1)

    analyze(client, first_headers, opportunity.id)
    response = analyze(client, second_headers, opportunity.id)

    assert response.json()["cached"] is False
    assert len(fake_ai.calls) == 2


def test_a_request_that_saved_first_wins_the_race(
    client,
    db_session,
    fake_ai,
):
    headers = register_and_login(client, "an-race@example.com")
    user_id = get_user_id(client, headers)
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)
    opportunity_id = opportunity.id
    other = {**VALID_REPLY, "summary": "Saved by the other request."}

    def save_first(instructions, data):
        db_session.add(
            Analysis(
                user_id=user_id,
                opportunity_id=opportunity_id,
                input_hash=prompt_fingerprint(instructions, data),
                content=other,
            )
        )
        db_session.commit()

    fake_ai.on_generate = save_first

    response = analyze(client, headers, opportunity_id)

    assert response.status_code == 200
    assert response.json()["cached"] is True
    assert response.json()["analysis"]["summary"] == "Saved by the other request."
    assert stored_count(db_session, user_id) == 1


# --- The daily limit ---


def test_the_daily_limit_is_enforced(client, db_session, fake_ai):
    headers = register_and_login(client, "an-limit@example.com")
    user_id = get_user_id(client, headers)
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)
    seed_rows(
        db_session,
        user_id,
        opportunity.id,
        DAILY_ANALYSIS_LIMIT,
        timedelta(hours=1),
    )

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 429
    assert response.json() == {
        "detail": "Daily analysis limit reached. Try again later."
    }
    assert fake_ai.calls == []


def test_rows_older_than_24_hours_do_not_count(client, db_session, fake_ai):
    headers = register_and_login(client, "an-old-rows@example.com")
    user_id = get_user_id(client, headers)
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)
    seed_rows(
        db_session,
        user_id,
        opportunity.id,
        DAILY_ANALYSIS_LIMIT,
        timedelta(hours=25),
    )

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 200
    assert len(fake_ai.calls) == 1


def test_rows_inside_the_24_hour_window_count(client, db_session, fake_ai):
    headers = register_and_login(client, "an-recent-rows@example.com")
    user_id = get_user_id(client, headers)
    save_profile(client, headers)
    opportunity = add_opportunity(db_session, 1)
    seed_rows(
        db_session,
        user_id,
        opportunity.id,
        DAILY_ANALYSIS_LIMIT,
        timedelta(hours=23),
    )

    response = analyze(client, headers, opportunity.id)

    assert response.status_code == 429


def test_one_more_is_allowed_just_below_the_limit(
    client,
    db_session,
    fake_ai,
):
    headers = register_and_login(client, "an-boundary@example.com")
    user_id = get_user_id(client, headers)
    save_profile(client, headers)
    first = add_opportunity(db_session, 1)
    second = add_opportunity(db_session, 2, title="Data Intern")
    seed_rows(
        db_session,
        user_id,
        first.id,
        DAILY_ANALYSIS_LIMIT - 1,
        timedelta(hours=1),
    )

    allowed = analyze(client, headers, first.id)
    refused = analyze(client, headers, second.id)
    repeated = analyze(client, headers, first.id)

    assert allowed.status_code == 200
    assert refused.status_code == 429
    assert repeated.status_code == 200
    assert repeated.json()["cached"] is True
    assert len(fake_ai.calls) == 1


def test_the_limit_is_per_user(client, db_session, fake_ai):
    first_headers = register_and_login(client, "an-limit-a@example.com")
    second_headers = register_and_login(client, "an-limit-b@example.com")
    first_id = get_user_id(client, first_headers)
    save_profile(client, first_headers)
    save_profile(client, second_headers)
    opportunity = add_opportunity(db_session, 1)
    seed_rows(
        db_session,
        first_id,
        opportunity.id,
        DAILY_ANALYSIS_LIMIT,
        timedelta(hours=1),
    )

    blocked = analyze(client, first_headers, opportunity.id)
    allowed = analyze(client, second_headers, opportunity.id)

    assert blocked.status_code == 429
    assert allowed.status_code == 200