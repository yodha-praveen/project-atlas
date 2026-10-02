PROFILE_DATA = {
    "headline": "ML engineering student",
    "target_roles": ["ML Engineer Intern"],
    "skills": ["Python", "PyTorch"],
    "location": "Bengaluru",
    "remote_preference": "remote",
    "education": "B.Tech Computer Science",
    "graduation_year": 2027,
}


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Profile Test User",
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


def test_get_profile_without_token(client):
    response = client.get("/api/v1/profiles/me")

    assert response.status_code == 401


def test_put_profile_without_token(client):
    response = client.put("/api/v1/profiles/me", json=PROFILE_DATA)

    assert response.status_code == 401


def test_get_profile_before_creation(client):
    headers = register_and_login(client, "no-profile@example.com")

    response = client.get("/api/v1/profiles/me", headers=headers)

    assert response.status_code == 404
    assert response.json() == {"detail": "Profile not found"}


def test_create_profile(client):
    headers = register_and_login(client, "create-profile@example.com")

    response = client.put(
        "/api/v1/profiles/me",
        json=PROFILE_DATA,
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()
    me = client.get("/api/v1/users/me", headers=headers).json()

    assert data["user_id"] == me["id"]

    for field, value in PROFILE_DATA.items():
        assert data[field] == value


def test_update_profile_replaces_existing(client):
    headers = register_and_login(client, "update-profile@example.com")

    first = client.put(
        "/api/v1/profiles/me",
        json=PROFILE_DATA,
        headers=headers,
    )

    second = client.put(
        "/api/v1/profiles/me",
        json={"headline": "Updated headline", "skills": ["Python"]},
        headers=headers,
    )

    assert second.status_code == 200

    first_data = first.json()
    second_data = second.json()

    assert second_data["id"] == first_data["id"]
    assert second_data["headline"] == "Updated headline"
    assert second_data["skills"] == ["Python"]
    assert second_data["location"] is None
    assert second_data["target_roles"] == []


def test_get_profile_after_save(client):
    headers = register_and_login(client, "get-profile@example.com")

    client.put(
        "/api/v1/profiles/me",
        json=PROFILE_DATA,
        headers=headers,
    )

    response = client.get("/api/v1/profiles/me", headers=headers)

    assert response.status_code == 200

    data = response.json()

    for field, value in PROFILE_DATA.items():
        assert data[field] == value


def test_invalid_remote_preference(client):
    headers = register_and_login(client, "invalid-pref@example.com")

    response = client.put(
        "/api/v1/profiles/me",
        json={**PROFILE_DATA, "remote_preference": "banana"},
        headers=headers,
    )

    assert response.status_code == 422


def test_profiles_are_private_to_each_user(client):
    owner_headers = register_and_login(client, "owner@example.com")
    other_headers = register_and_login(client, "other@example.com")

    client.put(
        "/api/v1/profiles/me",
        json=PROFILE_DATA,
        headers=owner_headers,
    )

    response = client.get("/api/v1/profiles/me", headers=other_headers)

    assert response.status_code == 404