import json

from app.main import app
from app.models.opportunity import Opportunity
from app.services.ai_client import get_ai_client


def _auth_and_profile(client, email: str = "scout@example.com") -> dict[str, str]:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Scout Student", "password": password},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.put(
        "/api/v1/profiles/me",
        json={
            "headline": "Backend & Python Engineer",
            "target_roles": ["Backend Engineer"],
            "skills": ["Python", "FastAPI", "PostgreSQL"],
            "preferred_opportunity_types": ["job"],
            "preferred_work_modes": ["remote"],
            "location": "Bengaluru, India",
        },
        headers=headers,
    )
    return headers


def test_ai_scout_requires_auth(client):
    res = client.post("/api/v1/recommendations/ai-scout", json={})
    assert res.status_code == 401


def test_ai_scout_ranks_out_of_100_and_filters_above_80(client, db_session):
    headers = _auth_and_profile(client, "scout-ok@example.com")
    opp_high = Opportunity(
        title="Backend Engineer",
        company_name="Sarvam AI",
        opportunity_type="job",
        work_mode="remote",
        location="Bengaluru, India",
        description="Python, FastAPI, PostgreSQL",
        application_url="https://example.com/scout-high",
    )
    opp_mid = Opportunity(
        title="Backend Engineer (Frontend Heavy)",
        company_name="OtherCo",
        opportunity_type="job",
        work_mode="remote",
        location="Bengaluru, India",
        description="React and CSS",
        application_url="https://example.com/scout-mid",
    )
    db_session.add_all([opp_high, opp_mid])
    db_session.commit()
    db_session.refresh(opp_high)
    db_session.refresh(opp_mid)

    class _FakeScoutAI:
        def generate(self, instructions: str, data: str) -> str:
            return json.dumps(
                {
                    "evaluations": [
                        {
                            "opportunity_id": opp_mid.id,
                            "breakdown": {
                                "role_alignment": 14,
                                "skill_overlap": 10,
                                "seniority_fit": 16,
                                "proof_of_work": 12,
                                "role_clarity": 16,
                            },
                            "verdict": "Mostly frontend despite backend title.",
                            "matched_highlights": ["Backend title"],
                            "missing_or_risks": ["Heavy React focus"],
                        },
                        {
                            "opportunity_id": opp_high.id,
                            "breakdown": {
                                "role_alignment": 19,
                                "skill_overlap": 18,
                                "seniority_fit": 18,
                                "proof_of_work": 17,
                                "role_clarity": 18,
                            },
                            "verdict": "Strong FastAPI + PostgreSQL match.",
                            "matched_highlights": ["Python", "FastAPI", "PostgreSQL"],
                            "missing_or_risks": [],
                        },
                    ]
                }
            )

    app.dependency_overrides[get_ai_client] = lambda: _FakeScoutAI()
    try:
        res = client.post(
            "/api/v1/recommendations/ai-scout",
            json={"min_score": 80, "target_roles": ["Backend Engineer"]},
            headers=headers,
        )
    finally:
        app.dependency_overrides.pop(get_ai_client, None)

    assert res.status_code == 200
    body = res.json()
    assert body["min_score"] == 80
    assert body["evaluated_count"] == 2
    assert body["qualified_count"] == 1
    assert body["highest_score_found"] == 90
    assert len(body["items"]) == 1
    assert body["items"][0]["opportunity"]["id"] == opp_high.id
    assert body["items"][0]["ai_score"] == 90
    assert body["items"][0]["breakdown"]["role_alignment"] == 19


def test_ai_scout_batches_beyond_20_matching_jobs(client, db_session):
    headers = _auth_and_profile(client, "scout-batch@example.com")
    opps = []
    for idx in range(25):
        opp = Opportunity(
            title=f"Backend Engineer #{idx}",
            company_name=f"Startup {idx}",
            opportunity_type="job",
            work_mode="remote",
            location="Bengaluru, India",
            description="Python and FastAPI",
            application_url=f"https://example.com/scout-batch-{idx}",
        )
        opps.append(opp)
    db_session.add_all(opps)
    db_session.commit()
    for opp in opps:
        db_session.refresh(opp)

    batch_sizes: list[int] = []

    class _BatchScoutAI:
        def generate(self, instructions: str, data: str) -> str:
            marker = "<shortlisted_opportunities>\n"
            raw_list = data.split(marker, 1)[1].rsplit("\n</shortlisted_opportunities>", 1)[0]
            batch = json.loads(raw_list)
            batch_sizes.append(len(batch))
            return json.dumps(
                {
                    "evaluations": [
                        {
                            "opportunity_id": item["opportunity_id"],
                            "breakdown": {
                                "role_alignment": 18 if idx == 0 else 12,
                                "skill_overlap": 18 if idx == 0 else 12,
                                "seniority_fit": 16,
                                "proof_of_work": 16,
                                "role_clarity": 16,
                            },
                            "verdict": "Evaluated in batch.",
                            "matched_highlights": ["Python"],
                            "missing_or_risks": [],
                        }
                        for idx, item in enumerate(batch)
                    ]
                }
            )

    app.dependency_overrides[get_ai_client] = lambda: _BatchScoutAI()
    try:
        res = client.post(
            "/api/v1/recommendations/ai-scout",
            json={"min_score": 80},
            headers=headers,
        )
    finally:
        app.dependency_overrides.pop(get_ai_client, None)

    assert res.status_code == 200
    body = res.json()
    assert batch_sizes == [20, 5]
    assert body["evaluated_count"] == 25
    assert body["qualified_count"] == 2
