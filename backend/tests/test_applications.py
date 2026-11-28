from datetime import datetime

from app.models.application import Application
from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate

URL = "/api/v1/applications"


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Application Test User",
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
            application_url=f"https://example.com/applications/{number}",
        ),
    )


def create_application_via_api(client, headers, opportunity_id, **fields):
    return client.post(
        URL,
        json={"opportunity_id": opportunity_id, **fields},
        headers=headers,
    )


def insert_application(db_session, user_id, opportunity_id, updated_at):
    application = Application(
        user_id=user_id,
        opportunity_id=opportunity_id,
        status="applied",
        updated_at=updated_at,
    )

    db_session.add(application)
    db_session.commit()

    return application


def test_all_endpoints_require_token(client):
    requests = [
        ("POST", URL, {"opportunity_id": 1}),
        ("GET", URL, None),
        ("GET", f"{URL}/1", None),
        ("PATCH", f"{URL}/1", {"status": "offer"}),
        ("DELETE", f"{URL}/1", None),
    ]

    for method, url, body in requests:
        response = client.request(method, url, json=body)

        assert response.status_code == 401, (method, url)


def test_create_application_defaults(client, db_session):
    headers = register_and_login(client, "app-defaults@example.com")
    opportunity = add_opportunity(db_session, 1)

    response = create_application_via_api(client, headers, opportunity.id)

    assert response.status_code == 201

    data = response.json()

    assert data["opportunity_id"] == opportunity.id
    assert data["status"] == "applied"
    assert data["applied_date"] is None
    assert data["deadline"] is None
    assert data["notes"] is None
    assert "id" in data
    assert data["created_at"].endswith("Z")
    assert data["updated_at"].endswith("Z")
    assert "user_id" not in data


def test_create_application_with_all_fields(client, db_session):
    headers = register_and_login(client, "app-all-fields@example.com")
    opportunity = add_opportunity(db_session, 1)

    response = create_application_via_api(
        client,
        headers,
        opportunity.id,
        status="interviewing",
        applied_date="2026-10-01",
        notes="Referred by a friend",
    )

    assert response.status_code == 201

    data = response.json()

    assert data["status"] == "interviewing"
    assert data["applied_date"] == "2026-10-01"
    assert data["notes"] == "Referred by a friend"


def test_create_application_nonexistent_opportunity(client):
    headers = register_and_login(client, "app-missing-opp@example.com")

    response = create_application_via_api(client, headers, 9999)

    assert response.status_code == 404
    assert response.json() == {"detail": "Opportunity not found"}


def test_create_duplicate_application(client, db_session):
    headers = register_and_login(client, "app-duplicate@example.com")
    opportunity = add_opportunity(db_session, 1)

    first = create_application_via_api(client, headers, opportunity.id)
    second = create_application_via_api(client, headers, opportunity.id)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == {
        "detail": "Application already exists for this opportunity"
    }


def test_different_users_can_apply_to_same_opportunity(client, db_session):
    first_headers = register_and_login(client, "app-first@example.com")
    second_headers = register_and_login(client, "app-second@example.com")
    opportunity = add_opportunity(db_session, 1)

    first = create_application_via_api(client, first_headers, opportunity.id)
    second = create_application_via_api(client, second_headers, opportunity.id)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] != second.json()["id"]


def test_create_application_invalid_status(client, db_session):
    headers = register_and_login(client, "app-bad-status@example.com")
    opportunity = add_opportunity(db_session, 1)

    response = create_application_via_api(
        client,
        headers,
        opportunity.id,
        status="banana",
    )

    assert response.status_code == 422


def test_list_applications_empty(client):
    headers = register_and_login(client, "app-empty@example.com")

    response = client.get(URL, headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_list_applications_most_recently_updated_first(client, db_session):
    headers = register_and_login(client, "app-order@example.com")
    user_id = get_user_id(client, headers)
    first = add_opportunity(db_session, 1)
    second = add_opportunity(db_session, 2)

    insert_application(db_session, user_id, first.id, datetime(2026, 10, 3, 9, 0))
    insert_application(db_session, user_id, second.id, datetime(2026, 10, 2, 9, 0))

    response = client.get(URL, headers=headers)

    assert response.status_code == 200
    assert [item["opportunity_id"] for item in response.json()["items"]] == [
        first.id,
        second.id,
    ]


def test_list_applications_paging(client, db_session):
    headers = register_and_login(client, "app-paging@example.com")
    user_id = get_user_id(client, headers)
    opportunities = []

    for number in [1, 2, 3]:
        opportunity = add_opportunity(db_session, number)
        opportunities.append(opportunity)
        insert_application(
            db_session,
            user_id,
            opportunity.id,
            datetime(2026, 10, number, 9, 0),
        )

    first_page = client.get(URL, params={"limit": 2}, headers=headers)
    second_page = client.get(
        URL,
        params={"limit": 2, "offset": 2},
        headers=headers,
    )

    assert [i["opportunity_id"] for i in first_page.json()["items"]] == [
        opportunities[2].id,
        opportunities[1].id,
    ]
    assert first_page.json()["total"] == 3
    assert [i["opportunity_id"] for i in second_page.json()["items"]] == [
        opportunities[0].id,
    ]
    assert second_page.json()["total"] == 3


def test_list_applications_invalid_paging(client):
    headers = register_and_login(client, "app-bad-paging@example.com")

    for query in ["limit=0", "limit=101", "offset=-1"]:
        response = client.get(f"{URL}?{query}", headers=headers)

        assert response.status_code == 422


def test_list_applications_filtered_by_status(client, db_session):
    headers = register_and_login(client, "app-filter@example.com")
    opportunities = [add_opportunity(db_session, n) for n in [1, 2, 3]]

    for opportunity, status in zip(
        opportunities,
        ["applied", "offer", "rejected"],
    ):
        create_application_via_api(
            client,
            headers,
            opportunity.id,
            status=status,
        )

    response = client.get(URL, params={"status": "offer"}, headers=headers)
    invalid = client.get(URL, params={"status": "banana"}, headers=headers)

    assert response.status_code == 200
    assert [item["opportunity_id"] for item in response.json()["items"]] == [
        opportunities[1].id
    ]
    assert response.json()["total"] == 1
    assert invalid.status_code == 422


def test_get_application(client, db_session):
    headers = register_and_login(client, "app-get@example.com")
    opportunity = add_opportunity(db_session, 1)
    created = create_application_via_api(client, headers, opportunity.id).json()

    response = client.get(f"{URL}/{created['id']}", headers=headers)

    assert response.status_code == 200
    assert response.json() == created


def test_get_application_not_found(client):
    headers = register_and_login(client, "app-get-missing@example.com")

    response = client.get(f"{URL}/9999", headers=headers)

    assert response.status_code == 404
    assert response.json() == {"detail": "Application not found"}


def test_patch_changes_only_sent_fields(client, db_session):
    headers = register_and_login(client, "app-patch@example.com")
    opportunity = add_opportunity(db_session, 1)
    created = create_application_via_api(
        client,
        headers,
        opportunity.id,
        applied_date="2026-10-01",
        notes="Initial notes",
    ).json()

    response = client.patch(
        f"{URL}/{created['id']}",
        json={"status": "interviewing"},
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == created["id"]
    assert data["opportunity_id"] == opportunity.id
    assert data["status"] == "interviewing"
    assert data["notes"] == "Initial notes"
    assert data["applied_date"] == "2026-10-01"


def test_patch_null_notes_clears_them(client, db_session):
    headers = register_and_login(client, "app-patch-null@example.com")
    opportunity = add_opportunity(db_session, 1)
    created = create_application_via_api(
        client,
        headers,
        opportunity.id,
        status="offer",
        notes="Some notes",
    ).json()

    response = client.patch(
        f"{URL}/{created['id']}",
        json={"notes": None},
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["notes"] is None
    assert data["status"] == "offer"


def test_patch_empty_body_changes_nothing(client, db_session):
    headers = register_and_login(client, "app-patch-empty@example.com")
    opportunity = add_opportunity(db_session, 1)
    created = create_application_via_api(
        client,
        headers,
        opportunity.id,
        status="offer",
        notes="Keep me",
    ).json()

    response = client.patch(
        f"{URL}/{created['id']}",
        json={},
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "offer"
    assert data["notes"] == "Keep me"


def test_patch_null_status_rejected(client, db_session):
    headers = register_and_login(client, "app-patch-null-status@example.com")
    opportunity = add_opportunity(db_session, 1)
    created = create_application_via_api(client, headers, opportunity.id).json()
    url = f"{URL}/{created['id']}"

    response = client.patch(url, json={"status": None}, headers=headers)
    after = client.get(url, headers=headers)

    assert response.status_code == 422
    assert after.json()["status"] == "applied"


def test_patch_invalid_status_rejected(client, db_session):
    headers = register_and_login(client, "app-patch-bad@example.com")
    opportunity = add_opportunity(db_session, 1)
    created = create_application_via_api(client, headers, opportunity.id).json()

    response = client.patch(
        f"{URL}/{created['id']}",
        json={"status": "banana"},
        headers=headers,
    )

    assert response.status_code == 422


def test_patch_application_not_found(client):
    headers = register_and_login(client, "app-patch-missing@example.com")

    response = client.patch(
        f"{URL}/9999",
        json={"status": "offer"},
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Application not found"}


def test_delete_application(client, db_session):
    headers = register_and_login(client, "app-delete@example.com")
    opportunity = add_opportunity(db_session, 1)
    created = create_application_via_api(client, headers, opportunity.id).json()
    url = f"{URL}/{created['id']}"

    response = client.delete(url, headers=headers)
    after = client.get(url, headers=headers)

    assert response.status_code == 204
    assert response.content == b""
    assert after.status_code == 404


def test_delete_application_not_found(client):
    headers = register_and_login(client, "app-delete-missing@example.com")

    response = client.delete(f"{URL}/9999", headers=headers)

    assert response.status_code == 404
    assert response.json() == {"detail": "Application not found"}


def test_applications_are_private_to_each_user(client, db_session):
    owner_headers = register_and_login(client, "app-owner@example.com")
    other_headers = register_and_login(client, "app-other@example.com")
    opportunity = add_opportunity(db_session, 1)
    created = create_application_via_api(
        client,
        owner_headers,
        opportunity.id,
    ).json()
    url = f"{URL}/{created['id']}"

    other_get = client.get(url, headers=other_headers)
    other_patch = client.patch(
        url,
        json={"status": "rejected"},
        headers=other_headers,
    )
    other_delete = client.delete(url, headers=other_headers)
    other_list = client.get(URL, headers=other_headers)
    owner_get = client.get(url, headers=owner_headers)

    assert other_get.status_code == 404
    assert other_patch.status_code == 404
    assert other_delete.status_code == 404
    assert other_list.json()["items"] == []
    assert owner_get.status_code == 200
    assert owner_get.json()["status"] == "applied"


def test_planned_application_with_deadline_and_transition(client, db_session):
    headers = register_and_login(client, "app-planned@example.com")
    opportunity = add_opportunity(db_session, 1)

    created = create_application_via_api(
        client,
        headers,
        opportunity.id,
        status="planned",
        deadline="2026-12-05",
        notes="Tailor resume first",
    )
    assert created.status_code == 201
    data = created.json()
    assert data["status"] == "planned"
    assert data["deadline"] == "2026-12-05"

    filtered = client.get(f"{URL}?status=planned", headers=headers)
    assert filtered.status_code == 200
    assert [item["id"] for item in filtered.json()["items"]] == [data["id"]]

    updated = client.patch(
        f"{URL}/{data['id']}",
        json={
            "status": "applied",
            "applied_date": "2026-12-01",
            "deadline": None,
        },
        headers=headers,
    )
    assert updated.status_code == 200
    updated_data = updated.json()
    assert updated_data["status"] == "applied"
    assert updated_data["applied_date"] == "2026-12-01"
    assert updated_data["deadline"] is None