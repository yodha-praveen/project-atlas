from datetime import datetime

from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate
from app.services.import_service import import_opportunities

URL = "/api/v1/opportunities"
CLOSED_AT = datetime(2026, 11, 20, 9, 0)


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Closed Test User",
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


def add_opportunity(
    db_session,
    number,
    title="Open role",
    kind="internship",
    closed=False,
):
    opportunity = create_opportunity(
        db_session,
        OpportunityCreate(
            title=title,
            company_name="Example AI",
            opportunity_type=kind,
            description="Python",
            application_url=f"https://example.com/closed/{number}",
        ),
    )

    if closed:
        opportunity.closed_at = CLOSED_AT
        db_session.commit()

    return opportunity


def titles(response):
    return [item["title"] for item in response.json()["items"]]


def test_closed_opportunities_are_hidden_by_default(client, db_session):
    headers = register_and_login(client, "closed-hidden@example.com")
    add_opportunity(db_session, 1, "Open role")
    add_opportunity(db_session, 2, "Closed role", closed=True)

    response = client.get(URL, headers=headers)

    assert response.status_code == 200
    assert titles(response) == ["Open role"]


def test_include_closed_shows_closed_opportunities(client, db_session):
    headers = register_and_login(client, "closed-include@example.com")
    add_opportunity(db_session, 1, "Open role")
    add_opportunity(db_session, 2, "Closed role", closed=True)

    response = client.get(
        URL,
        params={"include_closed": "true"},
        headers=headers,
    )

    assert response.status_code == 200
    assert titles(response) == ["Closed role", "Open role"]


def test_include_closed_combines_with_other_filters(client, db_session):
    headers = register_and_login(client, "closed-combine@example.com")
    add_opportunity(db_session, 1, "Closed internship", closed=True)
    add_opportunity(db_session, 2, "Open internship")
    add_opportunity(db_session, 3, "Closed job", kind="job", closed=True)

    response = client.get(
        URL,
        params={"include_closed": "true", "opportunity_type": "internship"},
        headers=headers,
    )

    assert titles(response) == ["Open internship", "Closed internship"]


def test_invalid_include_closed_value_is_rejected(client):
    headers = register_and_login(client, "closed-invalid@example.com")

    response = client.get(
        URL,
        params={"include_closed": "maybe"},
        headers=headers,
    )

    assert response.status_code == 422


def test_a_closed_opportunity_is_still_available_by_id(client, db_session):
    headers = register_and_login(client, "closed-by-id@example.com")
    closed = add_opportunity(db_session, 1, "Closed role", closed=True)

    response = client.get(f"{URL}/{closed.id}", headers=headers)

    assert response.status_code == 200
    assert response.json()["closed_at"] == "2026-11-20T09:00:00Z"


def test_an_open_opportunity_has_no_closed_at(client, db_session):
    headers = register_and_login(client, "closed-open@example.com")
    opportunity = add_opportunity(db_session, 1, "Open role")

    response = client.get(f"{URL}/{opportunity.id}", headers=headers)

    assert response.json()["closed_at"] is None


def test_closed_opportunities_are_not_recommended(client, db_session):
    headers = register_and_login(client, "closed-recommend@example.com")
    profile = client.put(
        "/api/v1/profiles/me",
        json={
            "target_roles": ["role"],
            "skills": ["Python"],
            "remote_preference": "any",
        },
        headers=headers,
    )
    add_opportunity(db_session, 1, "Open role")
    add_opportunity(db_session, 2, "Closed role", closed=True)

    response = client.get("/api/v1/recommendations", headers=headers)

    assert profile.status_code == 200
    assert [
        item["opportunity"]["title"] for item in response.json()["items"]
    ] == ["Open role"]


def test_a_saved_opportunity_stays_in_the_list_after_it_closes(
    client,
    db_session,
):
    headers = register_and_login(client, "closed-saved@example.com")
    opportunity = add_opportunity(db_session, 1, "Saved role")

    saved = client.put(
        f"/api/v1/saved-opportunities/{opportunity.id}",
        headers=headers,
    )

    opportunity.closed_at = CLOSED_AT
    db_session.commit()

    response = client.get("/api/v1/saved-opportunities", headers=headers)

    assert saved.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["opportunity"]["title"] == "Saved role"
    assert response.json()["items"][0]["opportunity"]["closed_at"] == (
        "2026-11-20T09:00:00Z"
    )


def test_importing_a_closed_posting_again_is_a_duplicate(db_session):
    add_opportunity(db_session, 1, "Closed role", closed=True)

    rows = [
        (
            2,
            {
                "title": "Closed role",
                "company_name": "Example AI",
                "opportunity_type": "internship",
                "application_url": "https://example.com/closed/1",
            },
            None,
        )
    ]

    summary = import_opportunities(db_session, rows)

    assert (summary.created, summary.duplicates) == (0, 1)