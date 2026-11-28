from datetime import datetime

from app.models.saved_opportunity import SavedOpportunity
from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Saved Test User",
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


def get_user_id(client, headers: dict) -> int:
    return client.get("/api/v1/users/me", headers=headers).json()["id"]


def add_opportunity(db_session, number: int):
    return create_opportunity(
        db_session,
        OpportunityCreate(
            title=f"Opportunity {number}",
            company_name="Example AI",
            opportunity_type="internship",
            application_url=f"https://example.com/saved/{number}",
        ),
    )


def insert_saved(db_session, user_id, opportunity_id, saved_at):
    db_session.add(
        SavedOpportunity(
            user_id=user_id,
            opportunity_id=opportunity_id,
            saved_at=saved_at,
        )
    )
    db_session.commit()


def test_list_saved_without_token(client):
    response = client.get("/api/v1/saved-opportunities")

    assert response.status_code == 401


def test_save_without_token(client):
    response = client.put("/api/v1/saved-opportunities/1")

    assert response.status_code == 401


def test_unsave_without_token(client):
    response = client.delete("/api/v1/saved-opportunities/1")

    assert response.status_code == 401


def test_list_saved_empty(client):
    headers = register_and_login(client, "saved-empty@example.com")

    response = client.get("/api/v1/saved-opportunities", headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_save_opportunity(client, db_session):
    headers = register_and_login(client, "saved-save@example.com")
    opportunity = add_opportunity(db_session, 1)

    response = client.put(
        f"/api/v1/saved-opportunities/{opportunity.id}",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["saved_at"].endswith("Z")
    assert data["opportunity"]["id"] == opportunity.id
    assert data["opportunity"]["title"] == "Opportunity 1"

    listing = client.get("/api/v1/saved-opportunities", headers=headers)

    assert [item["opportunity"]["id"] for item in listing.json()["items"]] == [
        opportunity.id
    ]


def test_save_nonexistent_opportunity(client):
    headers = register_and_login(client, "saved-missing@example.com")

    response = client.put(
        "/api/v1/saved-opportunities/9999",
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Opportunity not found"}


def test_save_twice_is_idempotent(client, db_session):
    headers = register_and_login(client, "saved-twice@example.com")
    opportunity = add_opportunity(db_session, 1)
    url = f"/api/v1/saved-opportunities/{opportunity.id}"

    first = client.put(url, headers=headers)
    second = client.put(url, headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["saved_at"] == first.json()["saved_at"]

    listing = client.get("/api/v1/saved-opportunities", headers=headers)

    assert len(listing.json()["items"]) == 1
    assert listing.json()["total"] == 1


def test_saved_list_is_newest_saved_first(client, db_session):
    headers = register_and_login(client, "saved-order@example.com")
    user_id = get_user_id(client, headers)
    first = add_opportunity(db_session, 1)
    second = add_opportunity(db_session, 2)

    insert_saved(db_session, user_id, second.id, datetime(2026, 10, 1, 9, 0))
    insert_saved(db_session, user_id, first.id, datetime(2026, 10, 2, 9, 0))

    response = client.get("/api/v1/saved-opportunities", headers=headers)

    assert response.status_code == 200
    assert [item["opportunity"]["title"] for item in response.json()["items"]] == [
        "Opportunity 1",
        "Opportunity 2",
    ]


def test_saved_list_paging(client, db_session):
    headers = register_and_login(client, "saved-paging@example.com")
    user_id = get_user_id(client, headers)

    for number in [1, 2, 3]:
        opportunity = add_opportunity(db_session, number)
        insert_saved(
            db_session,
            user_id,
            opportunity.id,
            datetime(2026, 10, number, 9, 0),
        )

    first_page = client.get(
        "/api/v1/saved-opportunities?limit=2",
        headers=headers,
    )
    second_page = client.get(
        "/api/v1/saved-opportunities?limit=2&offset=2",
        headers=headers,
    )

    assert [i["opportunity"]["title"] for i in first_page.json()["items"]] == [
        "Opportunity 3",
        "Opportunity 2",
    ]
    assert first_page.json()["total"] == 3
    assert [i["opportunity"]["title"] for i in second_page.json()["items"]] == [
        "Opportunity 1",
    ]
    assert second_page.json()["total"] == 3


def test_saved_list_invalid_paging(client):
    headers = register_and_login(client, "saved-bad-paging@example.com")

    for query in ["limit=0", "limit=101", "offset=-1"]:
        response = client.get(
            f"/api/v1/saved-opportunities?{query}",
            headers=headers,
        )

        assert response.status_code == 422


def test_unsave_opportunity(client, db_session):
    headers = register_and_login(client, "saved-unsave@example.com")
    opportunity = add_opportunity(db_session, 1)
    url = f"/api/v1/saved-opportunities/{opportunity.id}"

    client.put(url, headers=headers)

    response = client.delete(url, headers=headers)

    assert response.status_code == 204
    assert response.content == b""

    listing = client.get("/api/v1/saved-opportunities", headers=headers)

    assert listing.json()["items"] == []
    assert listing.json()["total"] == 0


def test_unsave_when_not_saved(client, db_session):
    headers = register_and_login(client, "saved-not-saved@example.com")
    opportunity = add_opportunity(db_session, 1)

    response = client.delete(
        f"/api/v1/saved-opportunities/{opportunity.id}",
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Saved opportunity not found"}


def test_saved_lists_are_private_to_each_user(client, db_session):
    owner_headers = register_and_login(client, "saved-owner@example.com")
    other_headers = register_and_login(client, "saved-other@example.com")
    opportunity = add_opportunity(db_session, 1)
    url = f"/api/v1/saved-opportunities/{opportunity.id}"

    client.put(url, headers=owner_headers)

    other_listing = client.get(
        "/api/v1/saved-opportunities",
        headers=other_headers,
    )
    other_delete = client.delete(url, headers=other_headers)
    owner_listing = client.get(
        "/api/v1/saved-opportunities",
        headers=owner_headers,
    )

    assert other_listing.json()["items"] == []
    assert other_delete.status_code == 404
    assert len(owner_listing.json()["items"]) == 1