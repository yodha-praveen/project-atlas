from app.repositories.opportunity_repository import create_opportunity
from app.repositories.startup_repository import create_startup
from app.schemas.opportunity import OpportunityCreate
from app.schemas.startup import StartupCreate


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Country User", "password": password},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_country_filter_across_opportunities_recommendations_and_startups(
    client,
    db_session,
):
    headers = register_and_login(client, "country@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={
            "target_roles": ["Software Engineer"],
            "skills": ["Python"],
            "remote_preference": "any",
        },
        headers=headers,
    )

    create_opportunity(
        db_session,
        OpportunityCreate(
            title="Software Engineer",
            company_name="India Co",
            opportunity_type="job",
            location="Bengaluru, Karnataka",
            description="Python",
            application_url="https://example.com/in",
        ),
    )
    create_opportunity(
        db_session,
        OpportunityCreate(
            title="Software Engineer",
            company_name="US Co",
            opportunity_type="job",
            location="San Francisco, CA",
            description="Python",
            application_url="https://example.com/us",
        ),
    )
    create_startup(
        db_session,
        StartupCreate(
            name="India AI",
            website="https://india-ai.example.com",
            location="Bengaluru, India",
        ),
    )
    create_startup(
        db_session,
        StartupCreate(
            name="US AI",
            website="https://us-ai.example.com",
            location="San Francisco, USA",
        ),
    )

    opps_in = client.get("/api/v1/opportunities?country=India", headers=headers).json()
    assert [item["company_name"] for item in opps_in["items"]] == ["India Co"]

    recs_us = client.get("/api/v1/recommendations?country=United+States", headers=headers).json()
    assert [item["opportunity"]["company_name"] for item in recs_us["items"]] == ["US Co"]

    startups_in = client.get("/api/v1/startups?country=India", headers=headers).json()
    assert [item["name"] for item in startups_in["items"]] == ["India AI"]
