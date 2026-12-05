from urllib.parse import parse_qs, urlparse

from app.core.config import settings
from app.main import app
from app.services.account_token_service import get_notification_sender


class FakeEmailSender:
    def __init__(self):
        self.emails: list[tuple[str, str, str]] = []

    def send_email(self, to_email: str, subject: str, body: str) -> None:
        self.emails.append((to_email, subject, body))

    def send_discord(self, webhook_url: str, content: str) -> None:
        pass


def _extract_token(body: str) -> str:
    for word in body.split():
        if word.startswith("http"):
            qs = parse_qs(urlparse(word).query)
            if "token" in qs:
                return qs["token"][0]
    raise AssertionError(f"No token URL found in: {body}")


def test_forgot_and_reset_password_flow(client):
    sender = FakeEmailSender()
    app.dependency_overrides[get_notification_sender] = lambda: sender

    client.post(
        "/api/v1/users/",
        json={
            "email": "resetuser@example.com",
            "full_name": "Reset User",
            "password": "OldPassword123",
        },
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "resetuser@example.com", "password": "OldPassword123"},
    )
    assert login_res.status_code == 200
    old_refresh = login_res.json()["refresh_token"]

    # Unknown email returns generic 200 without sending email
    unknown_res = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nobody@example.com"},
    )
    assert unknown_res.status_code == 200

    forgot_res = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "resetuser@example.com"},
    )
    assert forgot_res.status_code == 200
    assert any("Reset your password" in subj for _, subj, _ in sender.emails)

    reset_email_body = [b for _, s, b in sender.emails if "Reset" in s][-1]
    token = _extract_token(reset_email_body)

    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "NewPassword456"},
    )
    assert reset_res.status_code == 200

    # Token is single-use
    reuse_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "AnotherPassword789"},
    )
    assert reuse_res.status_code == 400

    # Old refresh token was revoked
    refresh_res = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_refresh},
    )
    assert refresh_res.status_code == 401

    # Can log in with new password
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "resetuser@example.com", "password": "NewPassword456"},
    )
    assert new_login.status_code == 200


def test_email_verification_and_enforcement(client, monkeypatch):
    sender = FakeEmailSender()
    app.dependency_overrides[get_notification_sender] = lambda: sender

    reg_res = client.post(
        "/api/v1/users/",
        json={
            "email": "verifyme@example.com",
            "full_name": "Verify User",
            "password": "TestPassword123",
        },
    )
    assert reg_res.status_code == 200
    assert reg_res.json()["is_verified"] is False
    assert len(sender.emails) == 1

    monkeypatch.setattr(settings, "require_email_verification", True)
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "verifyme@example.com", "password": "TestPassword123"},
    )
    assert blocked.status_code == 403

    token = _extract_token(sender.emails[0][2])
    verify_res = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verify_res.status_code == 200

    allowed = client.post(
        "/api/v1/auth/login",
        json={"email": "verifyme@example.com", "password": "TestPassword123"},
    )
    assert allowed.status_code == 200
    headers = {"Authorization": f"Bearer {allowed.json()['access_token']}"}
    me = client.get("/api/v1/users/me", headers=headers)
    assert me.json()["is_verified"] is True
