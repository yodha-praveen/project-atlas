from fastapi.testclient import TestClient

from app.main import app



def test_create_user(client):
    response = client.post(
        "/api/v1/users/",
        json={
            "email": "pytest-user@example.com",
            "full_name": "Pytest User",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["email"] == "pytest-user@example.com"
    assert data["full_name"] == "Pytest User"
    assert "id" in data


def test_duplicate_email(client):
    email = "duplicate-pytest@example.com"

    first_response = client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "First User",
        },
    )

    assert first_response.status_code == 200

    second_response = client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "full_name": "Second User",
        },
    )

    assert second_response.status_code == 409
    assert second_response.json() == {
        "detail": "Email already registered"
    }