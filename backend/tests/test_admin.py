from contextlib import nullcontext

from app.models.saved_opportunity import SavedOpportunity
from app.models.user import User
from scripts import make_admin

ADMIN_OPPS_URL = "/api/v1/admin/opportunities"


def register_and_login(client, db_session, email: str, is_admin: bool = False) -> dict:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Admin Test", "password": password},
    )
    if is_admin:
        user = db_session.query(User).filter(User.email == email).one()
        user.is_admin = True
        db_session.commit()

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_non_admin_gets_403(client, db_session):
    headers = register_and_login(client, db_session, "regular@example.com")

    res = client.post(
        ADMIN_OPPS_URL,
        json={
            "title": "ML Intern",
            "company_name": "Acme",
            "opportunity_type": "internship",
            "application_url": "https://example.com/1",
        },
        headers=headers,
    )
    assert res.status_code == 403
    assert res.json() == {"detail": "Admin access required"}


def test_admin_can_create_update_close_reopen_and_delete(client, db_session):
    headers = register_and_login(client, db_session, "admin@example.com", is_admin=True)

    created = client.post(
        ADMIN_OPPS_URL,
        json={
            "title": "ML Intern",
            "company_name": "Acme",
            "opportunity_type": "internship",
            "application_url": "https://example.com/admin-1",
        },
        headers=headers,
    )
    assert created.status_code == 201
    opp_id = created.json()["id"]

    updated = client.patch(
        f"{ADMIN_OPPS_URL}/{opp_id}",
        json={"title": "AI Intern"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "AI Intern"

    closed = client.post(f"{ADMIN_OPPS_URL}/{opp_id}/close", headers=headers)
    assert closed.status_code == 200
    assert closed.json()["closed_at"] is not None

    reopened = client.post(f"{ADMIN_OPPS_URL}/{opp_id}/reopen", headers=headers)
    assert reopened.status_code == 200
    assert reopened.json()["closed_at"] is None

    deleted = client.delete(f"{ADMIN_OPPS_URL}/{opp_id}", headers=headers)
    assert deleted.status_code == 204


def test_admin_delete_blocked_when_referenced(client, db_session):
    headers = register_and_login(client, db_session, "admin-ref@example.com", is_admin=True)
    created = client.post(
        ADMIN_OPPS_URL,
        json={
            "title": "ML Intern",
            "company_name": "Acme",
            "opportunity_type": "internship",
            "application_url": "https://example.com/admin-ref",
        },
        headers=headers,
    )
    opp_id = created.json()["id"]
    user = db_session.query(User).filter(User.email == "admin-ref@example.com").one()
    db_session.add(SavedOpportunity(user_id=user.id, opportunity_id=opp_id))
    db_session.commit()

    res = client.delete(f"{ADMIN_OPPS_URL}/{opp_id}", headers=headers)
    assert res.status_code == 409


def test_make_admin_cli_grants_and_revokes(client, db_session, monkeypatch, capsys):
    register_and_login(client, db_session, "cli-admin@example.com")
    monkeypatch.setattr(make_admin, "SessionLocal", lambda: nullcontext(db_session))

    assert make_admin.main(["cli-admin@example.com"]) == 0
    assert "granted" in capsys.readouterr().out
    user = db_session.query(User).filter(User.email == "cli-admin@example.com").one()
    assert user.is_admin is True

    assert make_admin.main(["cli-admin@example.com", "--revoke"]) == 0
    db_session.refresh(user)
    assert user.is_admin is False
