from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate

URL = "/api/v1/recommendations"


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Recommendation Test User",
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


def save_profile(client, headers, **fields):
    data = {"target_roles": [], "skills": [], "remote_preference": None}
    data.update(fields)

    response = client.put("/api/v1/profiles/me", json=data, headers=headers)

    assert response.status_code == 200


def save_ranking_profile(client, headers):
    save_profile(
        client,
        headers,
        target_roles=["ML Engineer"],
        skills=["Python", "PyTorch", "SQL"],
        remote_preference="remote",
    )


def add_opportunity(db_session, number, title, description=None, work_mode=None):
    return create_opportunity(
        db_session,
        OpportunityCreate(
            title=title,
            company_name="Example AI",
            opportunity_type="internship",
            description=description,
            work_mode=work_mode,
            application_url=f"https://example.com/recommendations/{number}",
        ),
    )


def seed_ranking_data(db_session):
    rows = [
        ("Data Analyst", "SQL and Python", "remote"),
        ("ML Engineer", "Python PyTorch SQL", "remote"),
        ("Chef", "Cooking", "remote"),
        ("Backend Developer", "Python", None),
        ("Junior ML Engineer", "Python", "onsite"),
    ]

    for number, (title, description, work_mode) in enumerate(rows, start=1):
        add_opportunity(db_session, number, title, description, work_mode)


def titles(response):
    return [item["opportunity"]["title"] for item in response.json()["items"]]


def test_recommendations_without_token(client):
    response = client.get(URL)

    assert response.status_code == 401


def test_recommendations_without_profile(client):
    headers = register_and_login(client, "rec-no-profile@example.com")

    response = client.get(URL, headers=headers)

    assert response.status_code == 404
    assert response.json() == {"detail": "Profile not found"}


def test_recommendations_are_ranked_by_score(client, db_session):
    headers = register_and_login(client, "rec-ranking@example.com")
    save_ranking_profile(client, headers)
    seed_ranking_data(db_session)

    response = client.get(URL, headers=headers)

    assert response.status_code == 200
    assert titles(response) == [
        "ML Engineer",
        "Junior ML Engineer",
        "Data Analyst",
        "Backend Developer",
    ]
    assert [item["score"] for item in response.json()["items"]] == [84, 48, 36, 18]


def test_recommendation_reasons(client, db_session):
    headers = register_and_login(client, "rec-reasons@example.com")
    save_ranking_profile(client, headers)
    seed_ranking_data(db_session)

    items = client.get(URL, headers=headers).json()["items"]
    by_title = {item["opportunity"]["title"]: item for item in items}

    best = by_title["ML Engineer"]

    assert best["reasons"] == {
        "matched_roles": ["ML Engineer"],
        "matched_skills": ["Python", "PyTorch", "SQL"],
        "work_mode": "match",
        "location_match": False,
        "experience_mismatch": False,
    }
    assert best["opportunity"]["application_url"] == (
        "https://example.com/recommendations/2"
    )

    assert by_title["Junior ML Engineer"]["reasons"]["work_mode"] == "mismatch"
    assert by_title["Backend Developer"]["reasons"]["work_mode"] == "unknown"
    assert by_title["Data Analyst"]["reasons"]["matched_roles"] == []


def test_irrelevant_opportunities_are_excluded(client, db_session):
    headers = register_and_login(client, "rec-irrelevant@example.com")
    save_ranking_profile(client, headers)
    seed_ranking_data(db_session)

    response = client.get(URL, headers=headers)

    assert "Chef" not in titles(response)


def test_ties_are_broken_by_newest_first(client, db_session):
    headers = register_and_login(client, "rec-ties@example.com")
    save_profile(client, headers, skills=["Python"], remote_preference="any")
    add_opportunity(db_session, 1, "Alpha Role", "Python")
    add_opportunity(db_session, 2, "Beta Role", "Python")

    response = client.get(URL, headers=headers)

    assert [item["score"] for item in response.json()["items"]] == [28, 28]
    assert titles(response) == ["Beta Role", "Alpha Role"]


def test_empty_profile_gets_no_recommendations(client, db_session):
    headers = register_and_login(client, "rec-empty-profile@example.com")
    save_profile(client, headers)
    seed_ranking_data(db_session)

    response = client.get(URL, headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_recommendations_paging(client, db_session):
    headers = register_and_login(client, "rec-paging@example.com")
    save_ranking_profile(client, headers)
    seed_ranking_data(db_session)

    first_page = client.get(URL, params={"limit": 2}, headers=headers)
    second_page = client.get(
        URL,
        params={"limit": 2, "offset": 2},
        headers=headers,
    )
    past_the_end = client.get(URL, params={"offset": 10}, headers=headers)

    assert titles(first_page) == ["ML Engineer", "Junior ML Engineer"]
    assert first_page.json()["total"] == 4
    assert titles(second_page) == ["Data Analyst", "Backend Developer"]
    assert past_the_end.status_code == 200
    assert past_the_end.json()["items"] == []
    assert past_the_end.json()["total"] == 4


def test_invalid_paging(client):
    headers = register_and_login(client, "rec-bad-paging@example.com")
    save_ranking_profile(client, headers)

    for params in [{"limit": 0}, {"limit": 101}, {"offset": -1}]:
        response = client.get(URL, params=params, headers=headers)

        assert response.status_code == 422, params


def test_recommendations_follow_profile_changes(client, db_session):
    headers = register_and_login(client, "rec-changes@example.com")
    save_ranking_profile(client, headers)
    seed_ranking_data(db_session)

    before = client.get(URL, headers=headers)

    save_profile(
        client,
        headers,
        skills=["Cooking"],
        remote_preference="remote",
    )

    after = client.get(URL, headers=headers)

    assert len(titles(before)) == 4
    assert titles(after) == ["Chef"]
    assert after.json()["items"][0]["score"] == 28


def test_recommendations_are_private_to_each_user(client, db_session):
    first_headers = register_and_login(client, "rec-first@example.com")
    second_headers = register_and_login(client, "rec-second@example.com")
    third_headers = register_and_login(client, "rec-third@example.com")
    seed_ranking_data(db_session)

    save_ranking_profile(client, first_headers)
    save_profile(
        client,
        second_headers,
        skills=["Cooking"],
        remote_preference="remote",
    )

    first = client.get(URL, headers=first_headers)
    second = client.get(URL, headers=second_headers)
    third = client.get(URL, headers=third_headers)

    assert "Chef" not in titles(first)
    assert titles(second) == ["Chef"]
    assert third.status_code == 404