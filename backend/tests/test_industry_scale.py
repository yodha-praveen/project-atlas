import json
import logging

from app.core.observability import JsonLogFormatter, init_sentry
from app.models.opportunity import Opportunity
from scripts import run_worker


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Scale User", "password": password},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_request_id_header_and_json_formatter(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers.get("x-request-id")

    echo = client.get("/health", headers={"X-Request-ID": "trace-abc-123"})
    assert echo.headers.get("x-request-id") == "trace-abc-123"

    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="kinetrole.http",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Request completed",
        args=(),
        exc_info=None,
    )
    record.method = "GET"
    record.path = "/health"
    record.status_code = 200
    record.duration_ms = 1.25
    parsed = json.loads(formatter.format(record))
    assert parsed["method"] == "GET"
    assert parsed["status_code"] == 200
    assert parsed["duration_ms"] == 1.25

    assert init_sentry("", "production") is False


def test_semantic_search_ranks_conceptually_matching_roles(client, db_session):
    headers = register_and_login(client, "semantic@example.com")
    db_session.add_all(
        [
            Opportunity(
                title="AI Engineer - Agentic Workflows",
                company_name="Sarvam AI",
                opportunity_type="job",
                location="Bengaluru, India",
                description="Design autonomous multi-step GenAI agents using Python.",
                application_url="https://sarvam.example.com/jobs/agentic",
            ),
            Opportunity(
                title="Account Executive",
                company_name="SalesCo",
                opportunity_type="job",
                location="Bengaluru, India",
                description="Manage enterprise B2B SaaS sales pipeline and quotas.",
                application_url="https://salesco.example.com/jobs/ae",
            ),
        ]
    )
    db_session.commit()

    res = client.get(
        "/api/v1/opportunities/semantic-search",
        params={"q": "building llm agents", "country": "India"},
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["opportunity"]["title"] == "AI Engineer - Agentic Workflows"
    assert body["items"][0]["similarity_score"] > 0


def test_worker_entrypoint_available():
    assert callable(run_worker.run_worker)
    assert callable(run_worker.main)
