from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from app.core.security import ALGORITHM, create_access_token, hash_refresh_token
from app.models.refresh_token import RefreshToken
from app.repositories.refresh_token_repository import get_refresh_token_by_hash

USERS_URL = "/api/v1/users/"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
PASSWORD = "TestPassword123"


def register_and_login(client, email: str) -> dict:
    register = client.post(
        USERS_URL,
        json={
            "email": email,
            "full_name": "Refresh Test User",
            "password": PASSWORD,
        },
    )
    assert register.status_code == 200

    login = client.post(
        LOGIN_URL,
        json={"email": email, "password": PASSWORD},
    )
    assert login.status_code == 200
    return login.json()


def test_access_token_lifetime_uses_setting(monkeypatch):
    monkeypatch.setattr(settings, "access_token_expire_minutes", 5)

    before = datetime.now(timezone.utc).replace(microsecond=0)
    token = create_access_token(42)
    payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])

    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    delta_minutes = (exp - before).total_seconds() / 60
    assert 4.9 <= delta_minutes <= 5.1


def test_login_stores_hashed_refresh_token_not_raw(client, db_session):
    tokens = register_and_login(client, "refresh-hash@example.com")
    raw_refresh = tokens["refresh_token"]

    assert raw_refresh
    assert get_refresh_token_by_hash(db_session, raw_refresh) is None
    stored = get_refresh_token_by_hash(db_session, hash_refresh_token(raw_refresh))
    assert stored is not None
    assert stored.revoked_at is None


def test_refresh_rotates_token_and_new_access_token_works(client):
    tokens = register_and_login(client, "refresh-rotate@example.com")
    first_refresh = tokens["refresh_token"]

    refreshed = client.post(
        REFRESH_URL,
        json={"refresh_token": first_refresh},
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["refresh_token"] != first_refresh
    assert new_tokens["token_type"] == "bearer"

    me = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "refresh-rotate@example.com"


def test_reusing_rotated_refresh_token_revokes_session(client):
    tokens = register_and_login(client, "refresh-reuse@example.com")
    first_refresh = tokens["refresh_token"]

    second_tokens = client.post(
        REFRESH_URL,
        json={"refresh_token": first_refresh},
    ).json()

    replay = client.post(
        REFRESH_URL,
        json={"refresh_token": first_refresh},
    )
    assert replay.status_code == 401

    after_replay = client.post(
        REFRESH_URL,
        json={"refresh_token": second_tokens["refresh_token"]},
    )
    assert after_replay.status_code == 401


def test_expired_refresh_token_is_rejected(client, db_session):
    tokens = register_and_login(client, "refresh-expired@example.com")
    stored = db_session.query(RefreshToken).one()
    stored.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    db_session.commit()

    response = client.post(
        REFRESH_URL,
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert response.status_code == 401


def test_unknown_refresh_token_is_rejected(client):
    response = client.post(
        REFRESH_URL,
        json={"refresh_token": "does-not-exist"},
    )
    assert response.status_code == 401


def test_logout_revokes_refresh_token(client):
    tokens = register_and_login(client, "refresh-logout@example.com")
    refresh_token = tokens["refresh_token"]

    logout = client.post(
        LOGOUT_URL,
        json={"refresh_token": refresh_token},
    )
    assert logout.status_code == 204

    after_logout = client.post(
        REFRESH_URL,
        json={"refresh_token": refresh_token},
    )
    assert after_logout.status_code == 401
