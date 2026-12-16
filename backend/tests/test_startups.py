import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.repositories.startup_repository import (
    create_startup,
    get_startup_by_website,
)
from app.schemas.startup import StartupCreate

URL = "/api/v1/startups"


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Startup Test User",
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


def add_startup(db_session, **overrides):
    data = {
        "name": "Example Startup",
        "website": "https://example.com/startups/1",
    }
    data.update(overrides)

    return create_startup(db_session, StartupCreate(**data))


def seed_filter_data(db_session):
    rows = [
        ("Nimbus Labs", "Applied AI", "seed", True),
        ("Orchid Analytics", "Forecasting", "series_a", False),
        ("Lumen Health AI", "Medical imaging", "seed", False),
        ("harbor robotics", "Computer vision", "series_b", True),
    ]

    for index, (name, focus, stage, hiring) in enumerate(rows, start=1):
        add_startup(
            db_session,
            name=name,
            website=f"https://example.com/filter/{index}",
            focus_area=focus,
            funding_stage=stage,
            is_hiring=hiring,
        )


def names(response):
    return [item["name"] for item in response.json()["items"]]


def test_list_startups_without_token(client):
    response = client.get(URL)

    assert response.status_code == 401


def test_get_startup_without_token(client):
    response = client.get(f"{URL}/1")

    assert response.status_code == 401


def test_list_startups_empty(client):
    headers = register_and_login(client, "startup-empty@example.com")

    response = client.get(URL, headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_startup_defaults(client, db_session):
    headers = register_and_login(client, "startup-defaults@example.com")
    startup = add_startup(db_session)

    response = client.get(f"{URL}/{startup.id}", headers=headers)

    assert response.status_code == 200

    data = response.json()

    assert data["is_hiring"] is False
    assert data["description"] is None
    assert data["funding_stage"] is None
    assert data["founded_year"] is None


def test_list_startups_alphabetical_ignoring_case(client, db_session):
    headers = register_and_login(client, "startup-order@example.com")
    seed_filter_data(db_session)

    response = client.get(URL, headers=headers)

    assert response.status_code == 200
    assert names(response) == [
        "harbor robotics",
        "Lumen Health AI",
        "Nimbus Labs",
        "Orchid Analytics",
    ]


def test_filter_by_funding_stage(client, db_session):
    headers = register_and_login(client, "startup-stage@example.com")
    seed_filter_data(db_session)

    response = client.get(
        URL,
        params={"funding_stage": "seed"},
        headers=headers,
    )

    assert response.status_code == 200
    assert names(response) == ["Lumen Health AI", "Nimbus Labs"]


def test_filter_by_is_hiring_true(client, db_session):
    headers = register_and_login(client, "startup-hiring@example.com")
    seed_filter_data(db_session)

    response = client.get(
        URL,
        params={"is_hiring": "true"},
        headers=headers,
    )

    assert response.status_code == 200
    assert names(response) == ["harbor robotics", "Nimbus Labs"]


def test_filter_by_is_hiring_false(client, db_session):
    headers = register_and_login(client, "startup-not-hiring@example.com")
    seed_filter_data(db_session)

    response = client.get(
        URL,
        params={"is_hiring": "false"},
        headers=headers,
    )

    assert response.status_code == 200
    assert names(response) == ["Lumen Health AI", "Orchid Analytics"]


def test_filters_combine(client, db_session):
    headers = register_and_login(client, "startup-combine@example.com")
    seed_filter_data(db_session)

    response = client.get(
        URL,
        params={"funding_stage": "seed", "is_hiring": "false"},
        headers=headers,
    )

    assert response.status_code == 200
    assert names(response) == ["Lumen Health AI"]


def test_filters_with_no_matches(client, db_session):
    headers = register_and_login(client, "startup-none@example.com")
    seed_filter_data(db_session)

    response = client.get(
        URL,
        params={"funding_stage": "series_a", "is_hiring": "true"},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_search_matches_name_or_focus_area_ignoring_case(client, db_session):
    headers = register_and_login(client, "startup-search@example.com")
    seed_filter_data(db_session)

    response = client.get(
        URL,
        params={"search": "ai"},
        headers=headers,
    )

    assert response.status_code == 200
    assert names(response) == ["Lumen Health AI", "Nimbus Labs"]


def test_search_treats_percent_as_literal_text(client, db_session):
    headers = register_and_login(client, "startup-percent@example.com")
    seed_filter_data(db_session)
    add_startup(
        db_session,
        name="Growth 100% Labs",
        website="https://example.com/filter/5",
    )

    response = client.get(
        URL,
        params={"search": "%"},
        headers=headers,
    )

    assert response.status_code == 200
    assert names(response) == ["Growth 100% Labs"]


def test_list_startups_paging(client, db_session):
    headers = register_and_login(client, "startup-paging@example.com")
    seed_filter_data(db_session)

    first_page = client.get(URL, params={"limit": 2}, headers=headers)
    second_page = client.get(
        URL,
        params={"limit": 2, "offset": 2},
        headers=headers,
    )
    last_item = client.get(
        URL,
        params={"limit": 2, "offset": 3},
        headers=headers,
    )

    assert names(first_page) == ["harbor robotics", "Lumen Health AI"]
    assert names(second_page) == ["Nimbus Labs", "Orchid Analytics"]
    assert names(last_item) == ["Orchid Analytics"]


def test_invalid_query_values_rejected(client):
    headers = register_and_login(client, "startup-invalid@example.com")

    for params in [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"funding_stage": "banana"},
        {"is_hiring": "maybe"},
        {"search": ""},
    ]:
        response = client.get(URL, params=params, headers=headers)

        assert response.status_code == 422, params


def test_get_startup_by_id(client, db_session):
    headers = register_and_login(client, "startup-get@example.com")
    startup = add_startup(
        db_session,
        name="Nimbus Labs",
        website="https://example.com/nimbus",
        description="Sample listing: language models for support teams.",
        focus_area="NLP",
        funding_stage="seed",
        location="Bengaluru, India",
        is_hiring=True,
        careers_url="https://example.com/nimbus/careers",
        founded_year=2022,
    )

    response = client.get(f"{URL}/{startup.id}", headers=headers)

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == startup.id
    assert data["name"] == "Nimbus Labs"
    assert data["website"] == "https://example.com/nimbus"
    assert data["focus_area"] == "NLP"
    assert data["funding_stage"] == "seed"
    assert data["location"] == "Bengaluru, India"
    assert data["is_hiring"] is True
    assert data["careers_url"] == "https://example.com/nimbus/careers"
    assert data["founded_year"] == 2022


def test_get_startup_not_found(client):
    headers = register_and_login(client, "startup-missing@example.com")

    response = client.get(f"{URL}/9999", headers=headers)

    assert response.status_code == 404
    assert response.json() == {"detail": "Startup not found"}


def test_duplicate_website_rejected(db_session):
    add_startup(db_session)

    with pytest.raises(IntegrityError):
        add_startup(db_session)

    db_session.rollback()


def test_invalid_funding_stage_rejected():
    with pytest.raises(ValidationError):
        StartupCreate(
            name="Example Startup",
            website="https://example.com/startups/9",
            funding_stage="unicorn",
        )

def test_get_startup_by_website(db_session):
    startup = add_startup(db_session)

    found = get_startup_by_website(
        db_session,
        "https://example.com/startups/1",
    )

    assert found is not None
    assert found.id == startup.id

    missing = get_startup_by_website(
        db_session,
        "https://example.com/startups/does-not-exist",
    )

    assert missing is None


def test_startups_target_roles_only_filter(client, db_session):
    from app.models.opportunity import Opportunity

    headers = register_and_login(client, "startup-roles@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["Embedded Engineer"], "skills": ["C"]},
        headers=headers,
    )

    s_match = create_startup(
        db_session,
        StartupCreate(name="Ather Energy", website="https://ather.example.com", is_hiring=True),
    )
    s_other = create_startup(
        db_session,
        StartupCreate(name="Other Startup", website="https://other.example.com", is_hiring=True),
    )
    db_session.add_all(
        [
            Opportunity(
                title="Embedded Engineer Intern",
                company_name="Ather Energy",
                opportunity_type="internship",
                application_url="https://ather.example.com/jobs/1",
                startup_id=s_match.id,
            ),
            Opportunity(
                title="Sales Executive",
                company_name="Other Startup",
                opportunity_type="job",
                application_url="https://other.example.com/jobs/1",
                startup_id=s_other.id,
            ),
        ]
    )
    db_session.commit()

    all_res = client.get(URL, headers=headers)
    assert all_res.status_code == 200
    assert all_res.json()["total"] == 2

    filtered = client.get(URL, params={"target_roles_only": True}, headers=headers)
    assert filtered.status_code == 200
    assert [item["name"] for item in filtered.json()["items"]] == ["Ather Energy"]


def test_seed_curated_startups_populates_over_100_and_is_idempotent(db_session):
    from app.services.startup_seed_service import count_startups, seed_curated_startups

    first = seed_curated_startups(db_session)
    assert first >= 100
    total = count_startups(db_session)
    assert total >= 100

    second = seed_curated_startups(db_session)
    assert second == 0
    assert count_startups(db_session) == total


def test_startup_orbit_assigns_rings_and_sectors(client, db_session):
    from app.models.opportunity import Opportunity

    headers = register_and_login(client, "orbit@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["Robotics Engineer"], "skills": ["ROS2", "C++"]},
        headers=headers,
    )

    s_inner = create_startup(
        db_session,
        StartupCreate(
            name="GreyOrange",
            website="https://greyorange.example.com",
            focus_area="Warehouse Robotics & AI",
            is_hiring=True,
        ),
    )
    s_outer = create_startup(
        db_session,
        StartupCreate(
            name="PixelShop",
            website="https://pixelshop.example.com",
            focus_area="D2C Retail",
            is_hiring=False,
        ),
    )
    db_session.add(
        Opportunity(
            title="Robotics Engineer Intern",
            company_name="GreyOrange",
            opportunity_type="internship",
            description="ROS2 and C++ navigation",
            application_url="https://greyorange.example.com/jobs/1",
            startup_id=s_inner.id,
        )
    )
    db_session.commit()

    res = client.get(f"{URL}/orbit", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total_startups"] == 2
    assert body["inner_count"] == 1
    assert body["outer_count"] == 1
    by_id = {n["id"]: n for n in body["nodes"]}
    assert by_id[s_inner.id]["ring"] == "inner"
    assert by_id[s_inner.id]["sector"] == "EV & Robotics"
    assert by_id[s_inner.id]["open_roles_count"] == 1
    assert by_id[s_outer.id]["ring"] == "outer"


def test_startup_readiness_suggests_high_roi_skills(client, db_session):
    from app.models.opportunity import Opportunity

    headers = register_and_login(client, "readiness@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["Backend Engineer"], "skills": ["Python"]},
        headers=headers,
    )

    s_now = create_startup(
        db_session,
        StartupCreate(
            name="NowCo",
            website="https://nowco.example.com",
            focus_area="Python Backend",
            is_hiring=True,
        ),
    )
    s_unlock = create_startup(
        db_session,
        StartupCreate(
            name="CloudCo",
            website="https://cloudco.example.com",
            focus_area="Cloud Infrastructure",
            is_hiring=True,
        ),
    )
    db_session.add_all(
        [
            Opportunity(
                title="Backend Engineer",
                company_name="NowCo",
                opportunity_type="job",
                description="Python and REST APIs",
                application_url="https://nowco.example.com/jobs/1",
                startup_id=s_now.id,
            ),
            Opportunity(
                title="Platform Engineer",
                company_name="CloudCo",
                opportunity_type="job",
                description="Build Kubernetes and Docker clusters",
                application_url="https://cloudco.example.com/jobs/1",
                startup_id=s_unlock.id,
            ),
        ]
    )
    db_session.commit()

    res = client.get(f"{URL}/readiness", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total_startups"] == 2
    assert body["unlocked_now"] == 1
    assert body["readiness_percent"] == 50
    suggested_skills = {opt["skill"]: opt for opt in body["suggestions"]}
    assert "Docker" in suggested_skills
    assert suggested_skills["Docker"]["newly_unlocked_count"] == 1
    assert s_unlock.id in suggested_skills["Docker"]["newly_unlocked_startup_ids"]


def test_engineering_frontiers_groups_sectors_and_roles(client, db_session):
    from app.models.opportunity import Opportunity

    headers = register_and_login(client, "frontier@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["AI Engineer"], "skills": ["Python", "PyTorch"]},
        headers=headers,
    )

    s_ai = create_startup(
        db_session,
        StartupCreate(
            name="Sarvam AI",
            website="https://sarvam.example.com",
            focus_area="Indic LLM & Voice AI",
            is_hiring=True,
        ),
    )
    s_ev = create_startup(
        db_session,
        StartupCreate(
            name="Ather Energy",
            website="https://ather.example.com",
            focus_area="EV & Embedded Systems",
            is_hiring=True,
        ),
    )
    db_session.add_all(
        [
            Opportunity(
                title="AI Engineer Intern",
                company_name="Sarvam AI",
                opportunity_type="internship",
                description="Python PyTorch LLM inference pipelines",
                application_url="https://sarvam.example.com/jobs/1",
                startup_id=s_ai.id,
            ),
            Opportunity(
                title="Embedded Firmware Engineer",
                company_name="Ather Energy",
                opportunity_type="job",
                description="RTOS and Embedded C for EV battery management",
                application_url="https://ather.example.com/jobs/1",
                startup_id=s_ev.id,
            ),
        ]
    )
    db_session.commit()

    res = client.get(f"{URL}/frontier", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total_startups"] == 2
    assert body["total_open_roles"] == 2
    tracks = {track["sector"]: track for track in body["tracks"]}
    assert "AI & LLMs" in tracks
    assert "EV & Robotics" in tracks
    assert tracks["AI & LLMs"]["fresher_roles_count"] == 1
    assert "Python" in tracks["AI & LLMs"]["top_skills"]
    assert tracks["AI & LLMs"]["your_fit_percent"] > 0
    assert tracks["EV & Robotics"]["sample_roles"][0]["startup_name"] == "Ather Energy"


def test_engineering_frontiers_includes_sde_and_software_track(client, db_session):
    from app.models.opportunity import Opportunity

    headers = register_and_login(client, "frontier-sde@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["SDE"], "skills": ["TypeScript", "Node.js", "PostgreSQL"]},
        headers=headers,
    )

    s_fintech = create_startup(
        db_session,
        StartupCreate(
            name="Razorpay",
            website="https://razorpay.example.com",
            focus_area="Fintech Payments",
            is_hiring=True,
        ),
    )
    db_session.add(
        Opportunity(
            title="Software Engineer - Backend",
            company_name="Razorpay",
            opportunity_type="job",
            description="Build distributed APIs with Go, Node.js, and PostgreSQL",
            application_url="https://razorpay.example.com/jobs/1",
            startup_id=s_fintech.id,
        )
    )
    db_session.commit()

    res = client.get(f"{URL}/frontier", headers=headers)
    assert res.status_code == 200
    tracks = {track["sector"]: track for track in res.json()["tracks"]}
    assert "SDE & Software" in tracks
    assert "Fintech" in tracks
    assert tracks["SDE & Software"]["open_roles_count"] == 1
    assert tracks["SDE & Software"]["your_fit_percent"] > 0
