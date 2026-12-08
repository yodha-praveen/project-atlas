from datetime import date, timedelta

from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Eligibility Tester", "password": password},
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_freshness_filter_on_opportunities_and_recommendations(client, db_session):
    headers = register_and_login(client, "freshness@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "target_roles": ["Mechanical Engineer"],
            "skills": ["SolidWorks"],
            "location": "Bengaluru, India",
            "graduation_year": 2027,
        },
    )

    today = date.today()
    fresh_opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Mechanical Engineer",
            company_name="FreshCo",
            opportunity_type="job",
            location="Bengaluru, India",
            work_mode="onsite",
            application_url="https://example.com/fresh",
            posted_date=today - timedelta(days=1),
            description="SolidWorks CAD role.",
        ),
    )
    create_opportunity(
        db_session,
        OpportunityCreate(
            title="Mechanical Engineer",
            company_name="OldCo",
            opportunity_type="job",
            location="Bengaluru, India",
            work_mode="onsite",
            application_url="https://example.com/old",
            posted_date=today - timedelta(days=20),
            description="SolidWorks CAD role.",
        ),
    )

    opp_res = client.get(
        "/api/v1/opportunities?posted_within_days=2",
        headers=headers,
    )
    assert opp_res.status_code == 200
    assert opp_res.json()["total"] == 1
    assert opp_res.json()["items"][0]["id"] == fresh_opp.id

    rec_res = client.get(
        "/api/v1/recommendations?posted_within_days=2",
        headers=headers,
    )
    assert rec_res.status_code == 200
    assert rec_res.json()["total"] == 1
    assert rec_res.json()["items"][0]["opportunity"]["id"] == fresh_opp.id


def test_eligibility_guardrails(client, db_session):
    headers = register_and_login(client, "elig@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "target_roles": ["Embedded Engineer"],
            "skills": ["C", "RTOS"],
            "location": "Hyderabad, India",
            "graduation_year": 2027,
        },
    )

    today = date.today()

    us_only = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Embedded Software Engineer",
            company_name="DefenseCorp",
            opportunity_type="job",
            location="Austin, Texas, United States",
            work_mode="onsite",
            application_url="https://example.com/us-only",
            posted_date=today,
            description="Requires US citizenship and active security clearance (ITAR).",
        ),
    )
    grad_mismatch = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Embedded Intern (Class of 2026)",
            company_name="ChipIndia",
            opportunity_type="internship",
            location="Hyderabad, India",
            work_mode="hybrid",
            application_url="https://example.com/grad-2026",
            posted_date=today,
            description="Open to graduating batch of 2026 students.",
        ),
    )
    good_fit = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Embedded Systems Intern 2027",
            company_name="AutoIndia",
            opportunity_type="internship",
            location="Hyderabad, India",
            work_mode="hybrid",
            application_url="https://example.com/good-fit",
            posted_date=today,
            description="Looking for 2027 interns skilled in C and RTOS.",
        ),
    )

    r1 = client.get(f"/api/v1/opportunities/{us_only.id}/eligibility", headers=headers)
    assert r1.status_code == 200
    assert r1.json()["status"] == "unlikely"

    r2 = client.get(f"/api/v1/opportunities/{grad_mismatch.id}/eligibility", headers=headers)
    assert r2.status_code == 200
    assert r2.json()["status"] == "caution"

    r3 = client.get(f"/api/v1/opportunities/{good_fit.id}/eligibility", headers=headers)
    assert r3.status_code == 200
    assert r3.json()["status"] == "eligible"


def test_hiring_pulse_and_hide_stale(client, db_session):
    headers = register_and_login(client, "pulse@example.com")
    today = date.today()

    stale_opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Mechanical Engineer",
            company_name="SlowCorp",
            opportunity_type="job",
            location="Pune, India",
            work_mode="onsite",
            application_url="https://example.com/stale-75",
            posted_date=today - timedelta(days=75),
        ),
    )
    active_opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Robotics Intern",
            company_name="FastStartup",
            opportunity_type="internship",
            location="Bengaluru, India",
            work_mode="onsite",
            application_url="https://example.com/active-3",
            posted_date=today - timedelta(days=3),
        ),
    )

    p1 = client.get(f"/api/v1/opportunities/{stale_opp.id}/pulse", headers=headers)
    assert p1.status_code == 200
    assert p1.json()["status"] == "ghost_risk"

    p2 = client.get(f"/api/v1/opportunities/{active_opp.id}/pulse", headers=headers)
    assert p2.status_code == 200
    assert p2.json()["status"] == "active_hiring"

    filtered = client.get("/api/v1/opportunities?hide_stale=true", headers=headers)
    assert filtered.status_code == 200
    ids = {item["id"] for item in filtered.json()["items"]}
    assert active_opp.id in ids
    assert stale_opp.id not in ids


def test_experience_level_filter_across_opportunities_recommendations_and_startups(
    client, db_session
):
    from app.repositories.startup_repository import create_startup
    from app.schemas.startup import StartupCreate

    headers = register_and_login(client, "explevel@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "target_roles": ["Software Engineer"],
            "skills": ["Python"],
            "location": "Bengaluru, India",
        },
    )

    fresher_startup = create_startup(
        db_session,
        StartupCreate(
            name="FresherLab",
            website="https://fresherlab.example.com",
            location="Bengaluru, India",
            is_hiring=True,
        ),
    )
    senior_startup = create_startup(
        db_session,
        StartupCreate(
            name="SeniorLab",
            website="https://seniorlab.example.com",
            location="Bengaluru, India",
            is_hiring=True,
        ),
    )

    fresher_opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Software Engineer Intern",
            company_name="FresherLab",
            opportunity_type="internship",
            location="Bengaluru, India",
            work_mode="hybrid",
            application_url="https://example.com/fresher-opp",
            description="Python backend internship.",
            startup_id=fresher_startup.id,
        ),
    )
    senior_opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Senior Software Engineer",
            company_name="SeniorLab",
            opportunity_type="job",
            location="Bengaluru, India",
            work_mode="hybrid",
            application_url="https://example.com/senior-opp",
            description="Python backend lead role.",
            startup_id=senior_startup.id,
        ),
    )

    opp_fresher = client.get("/api/v1/opportunities?experience_level=fresher", headers=headers)
    assert opp_fresher.status_code == 200
    fresher_ids = {i["id"] for i in opp_fresher.json()["items"]}
    assert fresher_opp.id in fresher_ids
    assert senior_opp.id not in fresher_ids

    opp_exp = client.get("/api/v1/opportunities?experience_level=experienced", headers=headers)
    assert opp_exp.status_code == 200
    exp_ids = {i["id"] for i in opp_exp.json()["items"]}
    assert senior_opp.id in exp_ids
    assert fresher_opp.id not in exp_ids

    rec_fresher = client.get("/api/v1/recommendations?experience_level=fresher", headers=headers)
    assert rec_fresher.status_code == 200
    rec_ids = {i["opportunity"]["id"] for i in rec_fresher.json()["items"]}
    assert fresher_opp.id in rec_ids
    assert senior_opp.id not in rec_ids

    st_fresher = client.get("/api/v1/startups?experience_level=fresher", headers=headers)
    assert st_fresher.status_code == 200
    st_names = {s["name"] for s in st_fresher.json()["items"]}
    assert "FresherLab" in st_names
    assert "SeniorLab" not in st_names
