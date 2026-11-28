from app.core.config import Settings


def test_allowed_origin_receives_cors_header(client):
    response = client.get(
        "/health",
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_preflight_allows_configured_origin(client):
    response = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization,Content-Type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_disallowed_origin_does_not_receive_cors_header(client):
    response = client.get(
        "/health",
        headers={"Origin": "https://evil.example.com"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_cors_origins_list_parses_and_strips():
    custom = Settings(
        database_url="sqlite://",
        secret_key="test-secret",
        cors_origins=" https://app.example.com , , http://localhost:3000 ",
    )

    assert custom.cors_origins_list == [
        "https://app.example.com",
        "http://localhost:3000",
    ]
