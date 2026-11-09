EMAIL = "form-login@example.com"
PASSWORD = "TestPassword123"
TOKEN_URL = "/api/v1/auth/token"
INVALID = {"detail": "Invalid email or password"}


def register(client):
    response = client.post(
        "/api/v1/users/",
        json={
            "email": EMAIL,
            "full_name": "Form Login User",
            "password": PASSWORD,
        },
    )

    assert response.status_code == 200


def test_form_login_success(client):
    register(client)

    response = client.post(
        TOKEN_URL,
        data={"username": EMAIL, "password": PASSWORD},
    )

    assert response.status_code == 200

    data = response.json()

    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_form_login_token_works_on_protected_endpoint(client):
    register(client)

    login = client.post(
        TOKEN_URL,
        data={
            "grant_type": "password",
            "username": EMAIL,
            "password": PASSWORD,
        },
    )
    token = login.json()["access_token"]

    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


def test_form_login_wrong_password(client):
    register(client)

    response = client.post(
        TOKEN_URL,
        data={"username": EMAIL, "password": "WrongPassword123"},
    )

    assert response.status_code == 401
    assert response.json() == INVALID


def test_form_login_unknown_user_looks_like_wrong_password(client):
    register(client)

    unknown = client.post(
        TOKEN_URL,
        data={"username": "nobody@example.com", "password": PASSWORD},
    )
    wrong_password = client.post(
        TOKEN_URL,
        data={"username": EMAIL, "password": "WrongPassword123"},
    )

    assert unknown.status_code == 401
    assert unknown.json() == INVALID
    assert unknown.json() == wrong_password.json()


def test_form_login_username_that_is_not_an_email(client):
    response = client.post(
        TOKEN_URL,
        data={"username": "not-an-email", "password": PASSWORD},
    )

    assert response.status_code == 401
    assert response.json() == INVALID


def test_form_login_missing_fields(client):
    for data in [{"username": EMAIL}, {"password": PASSWORD}, {}]:
        response = client.post(TOKEN_URL, data=data)

        assert response.status_code == 422, data


def test_form_login_rejects_json_body(client):
    register(client)

    response = client.post(
        TOKEN_URL,
        json={"email": EMAIL, "password": PASSWORD},
    )

    assert response.status_code == 422


def test_docs_authorize_points_at_form_login(client):
    schema = client.get("/openapi.json").json()

    scheme = schema["components"]["securitySchemes"]["OAuth2PasswordBearer"]

    assert scheme["flows"]["password"]["tokenUrl"] == TOKEN_URL