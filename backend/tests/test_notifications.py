from contextlib import nullcontext
from datetime import date, datetime, timedelta, timezone

from app.models.application import Application
from app.models.notification_preference import NotificationPreference
from app.models.opportunity import Opportunity
from app.services.notification_service import send_due_notifications
from scripts import send_notifications

PREFS_URL = "/api/v1/notifications/preferences"
UNSUBSCRIBE_URL = "/api/v1/notifications/unsubscribe"


class FakeSender:
    def __init__(self):
        self.emails = []
        self.discords = []

    def send_email(self, to_email: str, subject: str, body: str) -> None:
        self.emails.append((to_email, subject, body))

    def send_discord(self, webhook_url: str, content: str) -> None:
        self.discords.append((webhook_url, content))


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Notify User", "password": password},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_preferences_default_to_opt_out_and_update(client):
    headers = register_and_login(client, "notify-prefs@example.com")

    initial = client.get(PREFS_URL, headers=headers)
    assert initial.status_code == 200
    assert initial.json()["email_enabled"] is False
    assert initial.json()["discord_webhook_url"] is None

    updated = client.put(
        PREFS_URL,
        json={
            "email_enabled": True,
            "discord_webhook_url": "https://discord.com/api/webhooks/123/abc",
            "digest_enabled": True,
            "deadline_days": 5,
            "followup_days": 10,
        },
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["email_enabled"] is True
    assert updated.json()["deadline_days"] == 5

    bad = client.put(
        PREFS_URL,
        json={"discord_webhook_url": "http://insecure.example.com/hook"},
        headers=headers,
    )
    assert bad.status_code == 422


def test_unsubscribe_token_opts_user_out(client, db_session):
    headers = register_and_login(client, "notify-unsub@example.com")
    client.put(
        PREFS_URL,
        json={"email_enabled": True, "digest_enabled": True},
        headers=headers,
    )
    pref = db_session.query(NotificationPreference).one()

    res = client.get(f"{UNSUBSCRIBE_URL}?token={pref.unsubscribe_token}")
    assert res.status_code == 200

    db_session.refresh(pref)
    assert pref.email_enabled is False
    assert pref.digest_enabled is False

    bad = client.get(f"{UNSUBSCRIBE_URL}?token=nonexistent")
    assert bad.status_code == 404


def test_send_due_notifications_includes_deadlines_followups_and_matches(
    client,
    db_session,
):
    headers = register_and_login(client, "notify-digest@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={
            "target_roles": ["ML Engineer"],
            "skills": ["Python"],
            "remote_preference": "remote",
        },
        headers=headers,
    )
    client.put(
        PREFS_URL,
        json={
            "email_enabled": True,
            "discord_webhook_url": "https://discord.com/api/webhooks/1/2",
            "digest_enabled": True,
            "deadline_days": 3,
            "followup_days": 7,
        },
        headers=headers,
    )

    opp1 = Opportunity(
        title="ML Engineer Intern",
        company_name="Acme AI",
        opportunity_type="internship",
        work_mode="remote",
        application_url="https://example.com/1",
    )
    opp2 = Opportunity(
        title="Data Analyst",
        company_name="Beta Co",
        opportunity_type="job",
        work_mode="onsite",
        application_url="https://example.com/2",
    )
    db_session.add_all([opp1, opp2])
    db_session.commit()

    user_id = client.get("/api/v1/users/me", headers=headers).json()["id"]
    now = datetime(2026, 12, 1, 9, 0)
    db_session.add(
        Application(
            user_id=user_id,
            opportunity_id=opp1.id,
            status="planned",
            deadline=date(2026, 12, 3),
        )
    )
    db_session.add(
        Application(
            user_id=user_id,
            opportunity_id=opp2.id,
            status="applied",
            updated_at=now - timedelta(days=10),
        )
    )
    db_session.commit()

    sender = FakeSender()
    summary = send_due_notifications(db_session, sender, now=now)

    assert summary.users_checked == 1
    assert summary.emails_sent == 1
    assert summary.discord_sent == 1
    assert summary.errors == 0

    _, _, body = sender.emails[0]
    assert "Upcoming Deadlines:" in body
    assert "ML Engineer Intern @ Acme AI" in body
    assert "Follow-up Reminders:" in body
    assert "Data Analyst @ Beta Co" in body
    assert "Top Matching Opportunities:" in body


def test_send_due_notifications_skips_empty_digest_and_cli_dry_run(
    client,
    db_session,
    monkeypatch,
    capsys,
):
    headers = register_and_login(client, "notify-empty@example.com")
    client.put(
        PREFS_URL,
        json={"email_enabled": True, "digest_enabled": True},
        headers=headers,
    )

    sender = FakeSender()
    summary = send_due_notifications(db_session, sender)
    assert summary.users_checked == 1
    assert summary.skipped_empty == 1
    assert sender.emails == []

    monkeypatch.setattr(send_notifications, "SessionLocal", lambda: nullcontext(db_session))
    assert send_notifications.main(["--dry-run"]) == 0
    assert "Checked 1 user(s):" in capsys.readouterr().out


def test_notification_feed_test_endpoint_and_frequency_respect(client, db_session):
    from app.api.notifications import get_notification_sender
    from app.main import app

    headers = register_and_login(client, "notify-feed@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["Backend Engineer"], "skills": ["Python", "FastAPI"]},
        headers=headers,
    )
    client.put(
        PREFS_URL,
        json={
            "email_enabled": True,
            "discord_webhook_url": "https://discord.com/api/webhooks/123/xyz",
            "digest_enabled": True,
            "frequency": "weekly",
            "min_match_score": 40,
            "include_deadlines": True,
            "include_followups": True,
            "include_matches": True,
        },
        headers=headers,
    )
    db_session.add(
        Opportunity(
            title="Backend Engineer",
            company_name="CloudScale",
            opportunity_type="job",
            description="Python and FastAPI services",
            application_url="https://cloudscale.example.com/jobs/1",
        )
    )
    db_session.commit()

    feed_res = client.get("/api/v1/notifications/feed", headers=headers)
    assert feed_res.status_code == 200
    feed = feed_res.json()
    assert feed["total_count"] == 1
    assert feed["top_matches"][0]["title"] == "Backend Engineer @ CloudScale"

    fake_sender = FakeSender()
    app.dependency_overrides[get_notification_sender] = lambda: fake_sender
    try:
        test_res = client.post("/api/v1/notifications/test", headers=headers)
    finally:
        app.dependency_overrides.pop(get_notification_sender, None)
    assert test_res.status_code == 200
    assert test_res.json()["emails_sent"] == 1
    assert test_res.json()["discord_sent"] == 1
    assert len(fake_sender.emails) == 1
    assert len(fake_sender.discords) == 1

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    first = send_due_notifications(db_session, fake_sender, now=now, respect_frequency=True)
    assert first.emails_sent == 1
    _, _, digest_body = fake_sender.emails[-1]
    assert "/opportunities/" in digest_body
    assert "https://cloudscale.example.com/jobs/1" in digest_body
    second = send_due_notifications(
        db_session,
        fake_sender,
        now=now + timedelta(days=2),
        respect_frequency=True,
    )
    assert second.users_checked == 0


def test_daily_digest_rotates_to_next_top_5_roles(client, db_session):
    headers = register_and_login(client, "notify-rotate@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["Software Engineer"], "skills": ["Python"]},
        headers=headers,
    )
    client.put(
        PREFS_URL,
        json={"email_enabled": True, "digest_enabled": True, "min_match_score": 40},
        headers=headers,
    )
    for idx in range(1, 11):
        db_session.add(
            Opportunity(
                title=f"Software Engineer #{idx}",
                company_name=f"Company{idx}",
                opportunity_type="job",
                description="Python backend services",
                application_url=f"https://example.com/rotate/{idx}",
            )
        )
    db_session.commit()

    sender = FakeSender()
    day1 = datetime(2026, 12, 20, 8, 0, 0)
    send_due_notifications(db_session, sender, now=day1, respect_frequency=True)
    assert len(sender.emails) == 1
    body_day1 = sender.emails[0][2]
    for idx in range(6, 11):
        assert f"Company{idx}" in body_day1

    day2 = day1 + timedelta(days=1)
    send_due_notifications(db_session, sender, now=day2, respect_frequency=True)
    assert len(sender.emails) == 2
    body_day2 = sender.emails[1][2]
    for idx in range(1, 6):
        assert f"Company{idx}" in body_day2
    for idx in range(6, 11):
        assert f"Company{idx}" not in body_day2


def test_notification_country_filter_restricts_matches(client, db_session):
    headers = register_and_login(client, "notify-india@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["Software Engineer"], "skills": ["Python"]},
        headers=headers,
    )
    res_prefs = client.put(
        PREFS_URL,
        json={
            "email_enabled": True,
            "digest_enabled": True,
            "min_match_score": 40,
            "preferred_country": "India",
        },
        headers=headers,
    )
    assert res_prefs.status_code == 200
    assert res_prefs.json()["preferred_country"] == "India"

    db_session.add_all(
        [
            Opportunity(
                title="Software Engineer",
                company_name="IndiaCo",
                opportunity_type="job",
                location="Bengaluru, India",
                description="Python backend",
                application_url="https://example.com/india/1",
            ),
            Opportunity(
                title="Software Engineer",
                company_name="USCo",
                opportunity_type="job",
                location="San Francisco, USA",
                description="Python backend",
                application_url="https://example.com/us/1",
            ),
        ]
    )
    db_session.commit()

    feed_res = client.get("/api/v1/notifications/feed", headers=headers)
    assert feed_res.status_code == 200
    titles = [item["title"] for item in feed_res.json()["top_matches"]]
    assert titles == ["Software Engineer @ IndiaCo"]


def test_digest_deduplicates_same_role_and_notes_fewer_than_5(client, db_session):
    headers = register_and_login(client, "notify-dedup@example.com")
    client.put(
        "/api/v1/profiles/me",
        json={"target_roles": ["Software Engineer"], "skills": ["Python"]},
        headers=headers,
    )
    client.put(
        PREFS_URL,
        json={"email_enabled": True, "digest_enabled": True, "min_match_score": 60},
        headers=headers,
    )
    # 4 duplicate postings of the same role at the same company + 1 other unique role + 1 below 60
    for idx in range(1, 5):
        db_session.add(
            Opportunity(
                title="Software Engineer",
                company_name="Swiggy",
                opportunity_type="job",
                description="Python backend microservices",
                application_url=f"https://swiggy.example.com/jobs/{idx}",
            )
        )
    db_session.add(
        Opportunity(
            title="Software Engineer - Platform",
            company_name="Razorpay",
            opportunity_type="job",
            description="Python distributed systems",
            application_url="https://razorpay.example.com/jobs/1",
        )
    )
    db_session.add(
        Opportunity(
            title="Senior Software Engineer",
            company_name="LowScoreCo",
            opportunity_type="job",
            work_mode="onsite",
            description="Java only",
            application_url="https://lowscore.example.com/jobs/1",
        )
    )
    db_session.commit()

    sender = FakeSender()
    summary = send_due_notifications(db_session, sender)
    assert summary.emails_sent == 1
    _, _, body = sender.emails[0]
    assert body.count("Software Engineer @ Swiggy") == 1
    assert "Software Engineer - Platform @ Razorpay" in body
    assert "LowScoreCo" not in body
    assert "Today there are only 2 job roles available for your matchings (score 60+)." in body
