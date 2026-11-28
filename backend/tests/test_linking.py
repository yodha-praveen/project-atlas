from app.repositories.opportunity_repository import create_opportunity
from app.repositories.startup_repository import create_startup
from app.schemas.opportunity import OpportunityCreate
from app.schemas.startup import StartupCreate
from app.services.linking_service import (
    LinkSummary,
    link_opportunities_to_startups,
)

URL = "/api/v1/opportunities"


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Linking Test User",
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


def add_startup(db_session, name: str, number: int):
    return create_startup(
        db_session,
        StartupCreate(
            name=name,
            website=f"https://example.com/link/startup/{number}",
        ),
    )


def add_opportunity(db_session, number: int, **overrides):
    data = {
        "title": f"Opportunity {number}",
        "company_name": "Example AI",
        "opportunity_type": "internship",
        "application_url": f"https://example.com/link/opportunity/{number}",
    }
    data.update(overrides)

    return create_opportunity(db_session, OpportunityCreate(**data))


def titles(response):
    return [item["title"] for item in response.json()["items"]]


def test_link_matches_name_ignoring_case_and_spaces(db_session):
    startup = add_startup(db_session, "Nimbus Labs", 1)
    opportunity = add_opportunity(db_session, 1, company_name="  nimbus LABS ")

    summary = link_opportunities_to_startups(db_session)

    assert summary == LinkSummary(linked=1, unmatched=0, ambiguous=0)
    assert opportunity.startup_id == startup.id


def test_link_leaves_unmatched_opportunity_alone(db_session):
    add_startup(db_session, "Nimbus Labs", 1)
    opportunity = add_opportunity(db_session, 1, company_name="Unknown Co")

    summary = link_opportunities_to_startups(db_session)

    assert summary == LinkSummary(linked=0, unmatched=1, ambiguous=0)
    assert opportunity.startup_id is None


def test_link_skips_ambiguous_names(db_session):
    add_startup(db_session, "Acme", 1)
    add_startup(db_session, "ACME", 2)
    opportunity = add_opportunity(db_session, 1, company_name="Acme")

    summary = link_opportunities_to_startups(db_session)

    assert summary == LinkSummary(linked=0, unmatched=0, ambiguous=1)
    assert opportunity.startup_id is None


def test_link_never_overwrites_existing_link(db_session):
    first = add_startup(db_session, "First Co", 1)
    add_startup(db_session, "Second Co", 2)
    opportunity = add_opportunity(
        db_session,
        1,
        company_name="Second Co",
        startup_id=first.id,
    )

    summary = link_opportunities_to_startups(db_session)

    assert summary == LinkSummary()
    assert opportunity.startup_id == first.id


def test_link_twice_changes_nothing_the_second_time(db_session):
    add_startup(db_session, "Nimbus Labs", 1)
    add_opportunity(db_session, 1, company_name="Nimbus Labs")

    first_run = link_opportunities_to_startups(db_session)
    second_run = link_opportunities_to_startups(db_session)

    assert first_run.linked == 1
    assert second_run == LinkSummary()


def test_link_mixed_batch_counts(db_session):
    add_startup(db_session, "Alpha", 1)
    add_startup(db_session, "Beta", 2)
    add_startup(db_session, "Beta", 3)
    add_opportunity(db_session, 1, company_name="Alpha")
    add_opportunity(db_session, 2, company_name="Nowhere")
    add_opportunity(db_session, 3, company_name="Beta")

    summary = link_opportunities_to_startups(db_session)

    assert summary == LinkSummary(linked=1, unmatched=1, ambiguous=1)


def test_filter_by_startup_id(client, db_session):
    headers = register_and_login(client, "link-filter@example.com")
    first = add_startup(db_session, "First Co", 1)
    second = add_startup(db_session, "Second Co", 2)
    add_opportunity(db_session, 1, title="First A", startup_id=first.id)
    add_opportunity(db_session, 2, title="Second A", startup_id=second.id)
    add_opportunity(db_session, 3, title="First B", startup_id=first.id)
    add_opportunity(db_session, 4, title="Unlinked")

    response = client.get(
        URL,
        params={"startup_id": first.id},
        headers=headers,
    )

    assert response.status_code == 200
    assert titles(response) == ["First B", "First A"]


def test_startup_filter_combines_with_other_filters(client, db_session):
    headers = register_and_login(client, "link-combine@example.com")
    startup = add_startup(db_session, "First Co", 1)
    add_opportunity(
        db_session,
        1,
        title="Intern role",
        opportunity_type="internship",
        startup_id=startup.id,
    )
    add_opportunity(
        db_session,
        2,
        title="Job role",
        opportunity_type="job",
        startup_id=startup.id,
    )

    response = client.get(
        URL,
        params={"startup_id": startup.id, "opportunity_type": "job"},
        headers=headers,
    )

    assert response.status_code == 200
    assert titles(response) == ["Job role"]


def test_startup_filter_with_no_openings_is_empty(client, db_session):
    headers = register_and_login(client, "link-empty@example.com")
    startup = add_startup(db_session, "First Co", 1)
    add_opportunity(db_session, 1, title="Elsewhere")

    for startup_id in [startup.id, 9999]:
        response = client.get(
            URL,
            params={"startup_id": startup_id},
            headers=headers,
        )

        assert response.status_code == 200
        assert response.json()["items"] == []
        assert response.json()["total"] == 0


def test_invalid_startup_id_rejected(client):
    headers = register_and_login(client, "link-invalid@example.com")

    for value in [0, -1, "abc"]:
        response = client.get(
            URL,
            params={"startup_id": value},
            headers=headers,
        )

        assert response.status_code == 422, value


def test_response_includes_startup_id(client, db_session):
    headers = register_and_login(client, "link-response@example.com")
    startup = add_startup(db_session, "First Co", 1)
    linked = add_opportunity(db_session, 1, startup_id=startup.id)
    unlinked = add_opportunity(db_session, 2)

    linked_response = client.get(f"{URL}/{linked.id}", headers=headers)
    unlinked_response = client.get(f"{URL}/{unlinked.id}", headers=headers)

    assert linked_response.json()["startup_id"] == startup.id
    assert unlinked_response.json()["startup_id"] is None