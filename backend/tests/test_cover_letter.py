import json

from app.main import app
from app.models.opportunity import Opportunity
from app.services.ai_client import AIUnavailableError, get_ai_client


class _FakeCoverLetterClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def generate(self, instructions: str, data: str) -> str:
        self.calls.append((instructions, data))
        return json.dumps(
            {
                "subject_line": "Application: Firmware Intern — Demo Student",
                "why_us_answer": (
                    "Ather Energy's focus on real-time EV telemetry aligns with my "
                    "STM32 CAN-bus controller project on GitHub."
                ),
                "cover_letter": (
                    "Dear Hiring Team,\n\n"
                    "I am excited to apply for the Firmware Intern role at Ather Energy.\n\n"
                    "In my STM32 CAN-bus project, I built deterministic firmware in Embedded C.\n\n"
                    "Best regards,\nDemo Student"
                ),
                "key_proof_points": ["Embedded C", "STM32", "CAN-bus"],
            }
        )


def _auth_and_profile(client, email: str = "cover@example.com") -> dict[str, str]:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Demo Student", "password": password},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.put(
        "/api/v1/profiles/me",
        json={
            "headline": "ECE Final Year · Embedded Systems",
            "skills": ["Embedded C", "STM32", "RTOS"],
            "preferred_opportunity_types": ["internship"],
            "preferred_work_modes": ["onsite"],
        },
        headers=headers,
    )
    return headers


def test_cover_letter_requires_auth(client):
    res = client.post("/api/v1/opportunities/1/cover-letter", json={})
    assert res.status_code == 401


def test_cover_letter_generates_structured_output(client, db_session):
    headers = _auth_and_profile(client, "cover-ok@example.com")
    opp = Opportunity(
        title="Firmware Intern",
        company_name="Ather Energy",
        opportunity_type="internship",
        location="Bengaluru, India",
        description="Looking for Embedded C and RTOS skills.",
        application_url="https://example.com/ather-firmware",
    )
    db_session.add(opp)
    db_session.commit()
    db_session.refresh(opp)

    fake_ai = _FakeCoverLetterClient()
    app.dependency_overrides[get_ai_client] = lambda: fake_ai
    try:
        res = client.post(
            f"/api/v1/opportunities/{opp.id}/cover-letter",
            json={"tone": "technical", "custom_note": "Built a CAN-bus logger"},
            headers=headers,
        )
    finally:
        app.dependency_overrides.pop(get_ai_client, None)

    assert res.status_code == 200
    body = res.json()
    assert "Ather Energy" in body["why_us_answer"]
    assert "Firmware Intern" in body["cover_letter"]
    assert body["key_proof_points"] == ["Embedded C", "STM32", "CAN-bus"]
    assert len(fake_ai.calls) == 1
    assert "Built a CAN-bus logger" in fake_ai.calls[0][1]


def test_cover_letter_returns_503_when_ai_unconfigured(client, db_session):
    headers = _auth_and_profile(client, "cover-503@example.com")
    opp = Opportunity(
        title="Firmware Intern",
        company_name="Ather Energy",
        opportunity_type="internship",
        application_url="https://example.com/ather-firmware-2",
    )
    db_session.add(opp)
    db_session.commit()
    db_session.refresh(opp)

    class _DisabledAI:
        def generate(self, instructions: str, data: str) -> str:
            raise AIUnavailableError("not configured")

    app.dependency_overrides[get_ai_client] = lambda: _DisabledAI()
    try:
        res = client.post(
            f"/api/v1/opportunities/{opp.id}/cover-letter",
            json={"tone": "concise"},
            headers=headers,
        )
    finally:
        app.dependency_overrides.pop(get_ai_client, None)

    assert res.status_code == 503
