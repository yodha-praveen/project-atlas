from app.main import app
from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate
from app.services.github_service import GitHubUserNotFoundError, get_github_fetcher


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "GitHub Tester", "password": password},
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_sync_github_extracts_verified_skills_and_boosts_matching(client, db_session):
    headers = register_and_login(client, "gh_ok@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "target_roles": ["Robotics Engineer"],
            "skills": [],
            "portfolio_url": "https://grabcad.com/example",
        },
    )

    fake_repos = [
        {
            "name": "ros2-nav",
            "html_url": "https://github.com/tester/ros2-nav",
            "description": "Autonomous mobile robot navigation",
            "language": "C++",
            "topics": ["ros2", "robotics"],
            "stargazers_count": 15,
            "fork": False,
            "pushed_at": "2026-12-01T10:00:00Z",
        },
        {
            "name": "forked-noise",
            "html_url": "https://github.com/tester/forked-noise",
            "description": "Forked repo should be ignored",
            "language": "PHP",
            "topics": ["laravel"],
            "stargazers_count": 999,
            "fork": True,
            "pushed_at": "2026-12-02T10:00:00Z",
        },
    ]
    app.dependency_overrides[get_github_fetcher] = lambda: (lambda url: fake_repos)

    sync_res = client.post(
        "/api/v1/profiles/me/github",
        headers=headers,
        json={"github_username": "@tester"},
    )
    assert sync_res.status_code == 200
    body = sync_res.json()
    assert body["github_username"] == "tester"
    assert body["portfolio_url"] == "https://grabcad.com/example"
    assert "C++" in body["verified_skills"]
    assert "ros2" in body["verified_skills"]
    assert "PHP" not in body["verified_skills"]
    assert body["proof_of_work_summary"]["repo_count"] == 1

    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Robotics Engineer",
            company_name="BotWorks",
            opportunity_type="job",
            location="Bengaluru, India",
            work_mode="onsite",
            application_url="https://example.com/jobs/ros2",
            description="Looking for C++ and ROS2 experience.",
        ),
    )
    rec_res = client.get("/api/v1/recommendations", headers=headers)
    assert rec_res.status_code == 200
    assert rec_res.json()["total"] == 1
    assert rec_res.json()["items"][0]["opportunity"]["id"] == opp.id
    assert "C++" in rec_res.json()["items"][0]["reasons"]["matched_skills"]


def test_sync_github_invalid_and_not_found(client):
    headers = register_and_login(client, "gh_err@example.com")

    bad = client.post(
        "/api/v1/profiles/me/github",
        headers=headers,
        json={"github_username": "invalid user!!"},
    )
    assert bad.status_code == 400

    def raise_not_found(url: str):
        raise GitHubUserNotFoundError("GitHub user not found.")

    app.dependency_overrides[get_github_fetcher] = lambda: raise_not_found
    missing = client.post(
        "/api/v1/profiles/me/github",
        headers=headers,
        json={"github_username": "nobody-99999"},
    )
    assert missing.status_code == 404


def test_backchannel_playbook_uses_github_proof_and_skills(client, db_session):
    headers = register_and_login(client, "backchannel@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "target_roles": ["Embedded Firmware Engineer"],
            "skills": ["C", "RTOS"],
            "education": "B.Tech ECE",
            "graduation_year": 2027,
        },
    )
    fake_repos = [
        {
            "name": "stm32-canbus",
            "html_url": "https://github.com/tester/stm32-canbus",
            "description": "CAN bus firmware on STM32",
            "language": "C",
            "topics": ["stm32", "rtos"],
            "stargazers_count": 5,
            "fork": False,
            "pushed_at": "2026-12-01T10:00:00Z",
        }
    ]
    app.dependency_overrides[get_github_fetcher] = lambda: (lambda url: fake_repos)
    client.post(
        "/api/v1/profiles/me/github",
        headers=headers,
        json={"github_username": "tester"},
    )

    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Embedded Firmware Intern",
            company_name="Ather Energy",
            opportunity_type="internship",
            location="Bengaluru, India",
            work_mode="onsite",
            application_url="https://example.com/jobs/ather-fw",
        ),
    )

    res = client.get(f"/api/v1/opportunities/{opp.id}/backchannel", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["company_name"] == "Ather Energy"
    assert len(body["targets"]) == 3
    assert "linkedin.com/search/results/people/" in body["targets"][0]["linkedin_search_url"]
    assert "FACETED_SEARCH" in body["targets"][0]["linkedin_search_url"]
    assert "google.com/search" in body["targets"][0]["xray_search_url"]
    assert "stm32-canbus" in body["cold_email_body"]
    assert "Best regards," in body["cold_email_body"]
    assert len(body["linkedin_dm"]) <= 300


def test_public_profile_opt_in_and_slug_conflict(client):
    h1 = register_and_login(client, "pub1@example.com")
    h2 = register_and_login(client, "pub2@example.com")

    # Private by default -> 404
    client.put(
        "/api/v1/profiles/me",
        headers=h1,
        json={
            "headline": "Mechanical CAD Student",
            "skills": ["SolidWorks"],
            "public_slug": "praveen-mech",
            "is_public": False,
        },
    )
    assert client.get("/api/v1/profiles/public/praveen-mech").status_code == 404

    # Duplicate slug claimed by another user -> 409
    dup = client.put(
        "/api/v1/profiles/me",
        headers=h2,
        json={"public_slug": "praveen-mech", "is_public": True},
    )
    assert dup.status_code == 409

    # Opt-in public -> accessible without auth, no email exposed
    pub = client.put(
        "/api/v1/profiles/me",
        headers=h1,
        json={
            "headline": "Mechanical CAD Student",
            "skills": ["SolidWorks"],
            "public_slug": "praveen-mech",
            "is_public": True,
        },
    )
    assert pub.status_code == 200
    res = client.get("/api/v1/profiles/public/praveen-mech")
    assert res.status_code == 200
    body = res.json()
    assert body["headline"] == "Mechanical CAD Student"
    assert "email" not in body
