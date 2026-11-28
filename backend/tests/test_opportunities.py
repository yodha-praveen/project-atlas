import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.repositories.opportunity_repository import (
    create_opportunity,
    get_opportunity_by_application_url,
)
from app.schemas.opportunity import OpportunityCreate


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Opportunity Test User",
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


def add_opportunity(db_session, **overrides):
    data = {
        "title": "ML Engineer Intern",
        "company_name": "Example AI",
        "opportunity_type": "internship",
        "location": "Remote",
        "work_mode": "remote",
        "description": "Work on machine learning models.",
        "source_url": "https://example.com/jobs",
        "application_url": "https://example.com/apply/1",
        "posted_date": "2026-09-30",
    }
    data.update(overrides)

    return create_opportunity(db_session, OpportunityCreate(**data))


def test_list_opportunities_without_token(client):
    response = client.get("/api/v1/opportunities")

    assert response.status_code == 401


def test_get_opportunity_without_token(client):
    response = client.get("/api/v1/opportunities/1")

    assert response.status_code == 401


def test_list_opportunities_empty(client):
    headers = register_and_login(client, "empty-list@example.com")

    response = client.get("/api/v1/opportunities", headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_list_opportunities_newest_first(client, db_session):
    headers = register_and_login(client, "newest-first@example.com")

    add_opportunity(
        db_session,
        title="First",
        application_url="https://example.com/apply/first",
    )
    add_opportunity(
        db_session,
        title="Second",
        application_url="https://example.com/apply/second",
    )

    response = client.get("/api/v1/opportunities", headers=headers)

    assert response.status_code == 200
    assert [item["title"] for item in response.json()["items"]] == ["Second", "First"]


def test_get_opportunity_by_id(client, db_session):
    headers = register_and_login(client, "get-by-id@example.com")
    opportunity = add_opportunity(db_session)

    response = client.get(
        f"/api/v1/opportunities/{opportunity.id}",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == opportunity.id
    assert data["title"] == "ML Engineer Intern"
    assert data["company_name"] == "Example AI"
    assert data["opportunity_type"] == "internship"
    assert data["work_mode"] == "remote"
    assert data["application_url"] == "https://example.com/apply/1"
    assert data["posted_date"] == "2026-09-30"


def test_get_opportunity_not_found(client):
    headers = register_and_login(client, "not-found@example.com")

    response = client.get("/api/v1/opportunities/9999", headers=headers)

    assert response.status_code == 404
    assert response.json() == {"detail": "Opportunity not found"}


def test_list_opportunities_paging(client, db_session):
    headers = register_and_login(client, "paging@example.com")

    for title in ["One", "Two", "Three"]:
        add_opportunity(
            db_session,
            title=title,
            application_url=f"https://example.com/apply/{title.lower()}",
        )

    first_page = client.get(
        "/api/v1/opportunities?limit=2",
        headers=headers,
    )
    second_page = client.get(
        "/api/v1/opportunities?limit=2&offset=2",
        headers=headers,
    )

    assert [item["title"] for item in first_page.json()["items"]] == ["Three", "Two"]
    assert first_page.json()["total"] == 3
    assert [item["title"] for item in second_page.json()["items"]] == ["One"]
    assert second_page.json()["total"] == 3


def test_list_opportunities_invalid_paging(client):
    headers = register_and_login(client, "bad-paging@example.com")

    for query in ["limit=0", "limit=101", "offset=-1"]:
        response = client.get(
            f"/api/v1/opportunities?{query}",
            headers=headers,
        )

        assert response.status_code == 422


def test_duplicate_application_url_rejected(db_session):
    add_opportunity(db_session)

    with pytest.raises(IntegrityError):
        add_opportunity(db_session)

    db_session.rollback()


def test_invalid_opportunity_type_rejected():
    with pytest.raises(ValidationError):
        OpportunityCreate(
            title="Volunteer role",
            company_name="Example AI",
            opportunity_type="volunteer",
            application_url="https://example.com/apply/9",
        )

def test_get_opportunity_by_application_url(db_session):
    opportunity = add_opportunity(db_session)

    found = get_opportunity_by_application_url(
        db_session,
        "https://example.com/apply/1",
    )

    assert found is not None
    assert found.id == opportunity.id

    missing = get_opportunity_by_application_url(
        db_session,
        "https://example.com/apply/does-not-exist",
    )

    assert missing is None

def seed_filter_data(db_session):
    rows = [
        ("ML Engineer Intern", "Nimbus Labs", "internship", "remote"),
        ("Data Scientist", "Orchid Analytics", "job", "hybrid"),
        ("AI Research Intern", "Lumen Health", "internship", "onsite"),
        ("Backend Developer", "Harbor Data AI", "job", "remote"),
    ]

    for index, (title, company, kind, mode) in enumerate(rows, start=1):
        add_opportunity(
            db_session,
            title=title,
            company_name=company,
            opportunity_type=kind,
            work_mode=mode,
            application_url=f"https://example.com/filter/{index}",
        )


def titles(response):
    return [item["title"] for item in response.json()["items"]]


def test_filter_by_opportunity_type(client, db_session):
    headers = register_and_login(client, "filter-type@example.com")
    seed_filter_data(db_session)

    response = client.get(
        "/api/v1/opportunities",
        params={"opportunity_type": "internship"},
        headers=headers,
    )

    assert response.status_code == 200
    assert titles(response) == ["AI Research Intern", "ML Engineer Intern"]


def test_filter_by_work_mode(client, db_session):
    headers = register_and_login(client, "filter-mode@example.com")
    seed_filter_data(db_session)

    response = client.get(
        "/api/v1/opportunities",
        params={"work_mode": "remote"},
        headers=headers,
    )

    assert response.status_code == 200
    assert titles(response) == ["Backend Developer", "ML Engineer Intern"]


def test_search_matches_title_or_company_ignoring_case(client, db_session):
    headers = register_and_login(client, "filter-search@example.com")
    seed_filter_data(db_session)

    response = client.get(
        "/api/v1/opportunities",
        params={"search": "ai"},
        headers=headers,
    )

    assert response.status_code == 200
    assert titles(response) == ["Backend Developer", "AI Research Intern"]


def test_filters_combine(client, db_session):
    headers = register_and_login(client, "filter-combine@example.com")
    seed_filter_data(db_session)

    response = client.get(
        "/api/v1/opportunities",
        params={"opportunity_type": "job", "work_mode": "remote"},
        headers=headers,
    )

    assert response.status_code == 200
    assert titles(response) == ["Backend Developer"]


def test_filters_with_no_matches(client, db_session):
    headers = register_and_login(client, "filter-none@example.com")
    seed_filter_data(db_session)

    response = client.get(
        "/api/v1/opportunities",
        params={"opportunity_type": "job", "work_mode": "onsite"},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_search_treats_percent_as_literal_text(client, db_session):
    headers = register_and_login(client, "filter-percent@example.com")
    seed_filter_data(db_session)
    add_opportunity(
        db_session,
        title="Growth 100% Intern",
        application_url="https://example.com/filter/5",
    )

    response = client.get(
        "/api/v1/opportunities",
        params={"search": "%"},
        headers=headers,
    )

    assert response.status_code == 200
    assert titles(response) == ["Growth 100% Intern"]


def test_invalid_filter_values_rejected(client):
    headers = register_and_login(client, "filter-invalid@example.com")

    for params in [
        {"work_mode": "banana"},
        {"opportunity_type": "volunteer"},
        {"search": ""},
    ]:
        response = client.get(
            "/api/v1/opportunities",
            params=params,
            headers=headers,
        )

        assert response.status_code == 422