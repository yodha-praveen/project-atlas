import json

from app.main import app
from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate
from app.services.ai_client import AIProviderError, get_ai_client


class FakePrepAIClient:
    def __init__(self, reply: str):
        self.calls = []
        self.reply = reply
        self.error = None

    def generate(self, instructions, data):
        self.calls.append((instructions, data))
        if self.error is not None:
            raise self.error
        return self.reply


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Prep Tester", "password": password},
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_interview_prep_requires_profile(client, db_session):
    headers = register_and_login(client, "prep_noprofile@example.com")
    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Mechanical Design Intern",
            company_name="AeroWorks",
            opportunity_type="internship",
            location="Bengaluru, India",
            work_mode="onsite",
            application_url="https://example.com/jobs/10",
            description="CAD modeling in SolidWorks and FEA stress analysis.",
        ),
    )

    app.dependency_overrides[get_ai_client] = lambda: FakePrepAIClient("{}")
    res = client.post(f"/api/v1/opportunities/{opp.id}/interview-prep", headers=headers)
    assert res.status_code == 404


def test_interview_prep_generates_stream_specific_plan_and_caches(client, db_session):
    headers = register_and_login(client, "prep_ok@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "headline": "Mechanical Engineering Student",
            "target_roles": ["Mechanical Design Engineer"],
            "skills": ["SolidWorks", "AutoCAD"],
            "education": "B.Tech in Mechanical Engineering",
            "graduation_year": 2027,
        },
    )
    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Mechanical Design Engineer",
            company_name="EV Motors",
            opportunity_type="job",
            location="Pune, India",
            work_mode="onsite",
            application_url="https://example.com/jobs/11",
            description="Design battery enclosures in SolidWorks, run ANSYS FEA, and apply GD&T.",
        ),
    )

    fake_reply = json.dumps(
        {
            "focus_areas": ["SolidWorks Assemblies", "ANSYS FEA", "GD&T"],
            "questions": [
                {
                    "question": "What is the difference between unilateral and bilateral GD&T tolerances?",
                    "category": "technical",
                    "difficulty": "easy",
                    "what_interviewer_looks_for": "Clear definition and drawing callout example.",
                },
                {
                    "question": "How do you validate boundary conditions in an FEA simulation of a battery bracket?",
                    "category": "technical",
                    "difficulty": "medium",
                    "what_interviewer_looks_for": "Constraints, load paths, mesh convergence, and factor of safety checks.",
                },
                {
                    "question": "How would you redesign an EV battery enclosure to pass vibration & thermal shock while cutting 15% mass?",
                    "category": "system_or_domain",
                    "difficulty": "advanced",
                    "what_interviewer_looks_for": "Modal analysis, rib stiffeners, material trade-offs, and DFM.",
                },
            ],
            "gap_closing_plan": [
                {
                    "topic": "ANSYS Structural FEA",
                    "timeframe": "Days 1-3",
                    "action": "Run static & modal FEA on a bracket assembly with mesh convergence study.",
                    "deliverable": "2-page PDF simulation report with safety factor plots.",
                }
            ],
        }
    )
    fake_ai = FakePrepAIClient(fake_reply)
    app.dependency_overrides[get_ai_client] = lambda: fake_ai

    first = client.post(f"/api/v1/opportunities/{opp.id}/interview-prep", headers=headers)
    assert first.status_code == 200
    body = first.json()
    assert body["cached"] is False
    assert "ANSYS FEA" in body["prep"]["focus_areas"]
    assert [q["difficulty"] for q in body["prep"]["questions"]] == [
        "easy",
        "medium",
        "advanced",
    ]
    assert body["prep"]["gap_closing_plan"][0]["timeframe"] == "Days 1-3"
    assert body["prep"]["gap_closing_plan"][0]["deliverable"]
    assert len(body["prep"]["questions"]) == 3
    assert "B.Tech in Mechanical Engineering" in fake_ai.calls[0][1]

    calls_after_first = len(fake_ai.calls)
    second = client.post(f"/api/v1/opportunities/{opp.id}/interview-prep", headers=headers)
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert len(fake_ai.calls) == calls_after_first


def test_interview_prep_ai_error_returns_502(client, db_session):
    headers = register_and_login(client, "prep_err@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={"headline": "ECE Student", "skills": ["Verilog"]},
    )
    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="RTL Design Engineer",
            company_name="ChipCo",
            opportunity_type="job",
            location="Hyderabad, India",
            work_mode="onsite",
            application_url="https://example.com/jobs/12",
            description="Verilog RTL and static timing analysis.",
        ),
    )

    fake_ai = FakePrepAIClient("{}")
    fake_ai.error = AIProviderError("upstream error")
    app.dependency_overrides[get_ai_client] = lambda: fake_ai

    res = client.post(f"/api/v1/opportunities/{opp.id}/interview-prep", headers=headers)
    assert res.status_code == 502


def test_grade_interview_answer(client, db_session):
    headers = register_and_login(client, "prep_grade@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={"headline": "ECE Student", "education": "B.Tech ECE", "skills": ["Verilog"]},
    )
    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="RTL Design Engineer",
            company_name="ChipCo",
            opportunity_type="job",
            location="Hyderabad, India",
            work_mode="onsite",
            application_url="https://example.com/jobs/13",
            description="Verilog RTL and static timing analysis.",
        ),
    )

    fake_grade = json.dumps(
        {
            "score": 8,
            "verdict": "Strong",
            "strengths": ["Clear explanation of setup vs hold timing"],
            "missed_points": ["Mention clock skew impact"],
            "improved_sample_answer": "Setup time requires data to be stable before the clock edge, while hold time requires stability after. Accounting for clock skew ensures zero timing violations across PVT corners.",
        }
    )
    app.dependency_overrides[get_ai_client] = lambda: FakePrepAIClient(fake_grade)

    res = client.post(
        f"/api/v1/opportunities/{opp.id}/interview-prep/grade",
        headers=headers,
        json={
            "question": "Explain setup and hold time violations.",
            "what_interviewer_looks_for": "Setup/hold definitions, clock skew, and fixes.",
            "answer": "Setup time is before the clock edge and hold time is after the clock edge.",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["score"] == 8
    assert body["verdict"] == "Strong"
    assert len(body["strengths"]) == 1
    assert len(body["missed_points"]) == 1
