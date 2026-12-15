from fastapi.testclient import TestClient

from app.main import app



def test_create_user(client):
    response = client.post(
        "/api/v1/users/",
        json={
            "email": "pytest-user@example.com",
            "full_name": "Pytest User",
            "password": "TestPassword123",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["email"] == "pytest-user@example.com"
    assert data["full_name"] == "Pytest User"
    assert "id" in data
    assert "password" not in data
    assert "password_hash" not in data


def test_duplicate_email(client):
    email = "duplicate-pytest@example.com"

    first_response = client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "First User",
            "password": "TestPassword123",
        },
    )

    assert first_response.status_code == 200

    second_response = client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Second User",
            "password": "TestPassword456"
        },
    )

    assert second_response.status_code == 409
    assert second_response.json() == {
        "detail": "Email already registered"
    }

def test_login_success(client):
    email = "login-test@example.com"
    password = "TestPassword123"

    register_response = client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Login Test User",
            "password": password,
        },
    )

    assert register_response.status_code == 200

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert login_response.status_code == 200

    data = login_response.json()

    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password(client):
    email = "wrong-password@example.com"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Wrong Password User",
            "password": "CorrectPassword123",
        },
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "WrongPassword123",
        },
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Invalid email or password"
    }


def test_login_nonexistent_user(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "does-not-exist@example.com",
            "password": "TestPassword123",
        },
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Invalid email or password"
    }


def test_users_me_without_token(client):
    response = client.get("/api/v1/users/me")

    assert response.status_code == 401


def test_users_me_with_valid_token(client):
    email = "me-test@example.com"
    password = "TestPassword123"

    client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Me Test User",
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

    response = client.get(
        "/api/v1/users/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["email"] == email
    assert data["full_name"] == "Me Test User"
    assert "password" not in data
    assert "password_hash" not in data


def test_users_me_with_invalid_token(client):
    response = client.get(
        "/api/v1/users/me",
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401


def test_patch_me_updates_full_name(client):
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": "rename-me@example.com", "full_name": "Praveen", "password": password},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "rename-me@example.com", "password": password},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    bad = client.patch("/api/v1/users/me", json={"full_name": "   "}, headers=headers)
    assert bad.status_code == 422

    res = client.patch(
        "/api/v1/users/me",
        json={"full_name": "Praveen Kumar"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["full_name"] == "Praveen Kumar"

    me = client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Praveen Kumar"
