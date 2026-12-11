from datetime import date, datetime, timedelta, timezone

from app.models.feed_sync_run import FeedSyncRun
from app.models.opportunity import Opportunity
from app.models.startup import Startup
from app.models.user import User
from app.services.feed_service import FeedFetchError, FeedSource
from app.services.sync_runner_service import create_sync_run, execute_sync_run


def _register_and_login(
    client, db_session, email: str, is_admin: bool = False
) -> dict[str, str]:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Sync Tester", "password": password},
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


def test_non_admin_cannot_access_overview_or_sync(client, db_session):
    headers = _register_and_login(client, db_session, "user-sync@example.com")

    overview_res = client.get("/api/v1/admin/overview", headers=headers)
    assert overview_res.status_code == 403

    sync_res = client.post(
        "/api/v1/admin/sync-feeds", json={"preset": "india-core"}, headers=headers
    )
    assert sync_res.status_code == 403


def test_admin_overview_returns_counts_and_recent_runs(client, db_session):
    headers = _register_and_login(
        client, db_session, "admin-overview@example.com", is_admin=True
    )

    today = date.today()
    now = datetime.now(timezone.utc)
    db_session.add_all(
        [
            Opportunity(
                title="Fresh Role",
                company_name="Acme",
                opportunity_type="job",
                application_url="https://example.com/fresh",
                posted_date=today - timedelta(days=2),
            ),
            Opportunity(
                title="Stale Role",
                company_name="Acme",
                opportunity_type="job",
                application_url="https://example.com/stale",
                posted_date=today - timedelta(days=60),
            ),
            Opportunity(
                title="Closed Role",
                company_name="Acme",
                opportunity_type="internship",
                application_url="https://example.com/closed",
                closed_at=now - timedelta(days=1),
                posted_date=today - timedelta(days=10),
            ),
            Startup(name="Acme", website="https://acme.example.com", is_hiring=True),
        ]
    )
    db_session.commit()

    res = client.get("/api/v1/admin/overview", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total_users"] == 1
    assert body["total_opportunities"] == 3
    assert body["active_opportunities"] == 2
    assert body["closed_opportunities"] == 1
    assert body["stale_opportunities"] == 1
    assert body["total_startups"] == 1
    assert body["hiring_startups"] == 1
    assert isinstance(body["recent_sync_runs"], list)


def test_admin_trigger_sync_and_conflict_guard(client, db_session, monkeypatch):
    headers = _register_and_login(
        client, db_session, "admin-trigger@example.com", is_admin=True
    )

    scheduled_calls: list[tuple[int, str]] = []
    monkeypatch.setattr(
        "app.api.admin.run_preset_sync_background",
        lambda run_id, preset: scheduled_calls.append((run_id, preset)),
    )

    first = client.post(
        "/api/v1/admin/sync-feeds", json={"preset": "india-core"}, headers=headers
    )
    assert first.status_code == 202
    first_data = first.json()
    assert first_data["status"] == "running"
    assert first_data["trigger"] == "manual"
    assert first_data["sources_total"] > 0
    assert len(scheduled_calls) == 1

    second = client.post(
        "/api/v1/admin/sync-feeds", json={"preset": "india-core"}, headers=headers
    )
    assert second.status_code == 409


def test_execute_sync_run_records_partial_failures(db_session):
    sources = [
        FeedSource(provider="greenhouse", board="goodcorp", company_name="GoodCorp"),
        FeedSource(provider="greenhouse", board="badcorp", company_name="BadCorp"),
    ]
    run = create_sync_run(
        db_session,
        trigger="scheduled",
        preset="india-core",
        sources_total=len(sources),
    )

    def fake_fetch(url: str) -> object:
        if "badcorp" in url:
            raise FeedFetchError("HTTP 404")
        return {
            "jobs": [
                {
                    "id": 101,
                    "title": "Graduate Engineer",
                    "absolute_url": "https://boards.greenhouse.io/goodcorp/jobs/101",
                    "location": {"name": "Bengaluru, India"},
                    "updated_at": "2026-12-01T10:00:00Z",
                }
            ]
        }

    completed = execute_sync_run(
        db_session,
        run.id,
        sources,
        delay=0.0,
        fetch_json=fake_fetch,
    )
    assert completed.status == "partial"
    assert completed.sources_total == 2
    assert completed.sources_succeeded == 1
    assert completed.sources_failed == 1
    assert completed.fetched == 1
    assert completed.created == 1
    assert len(completed.failed_sources) == 1
    assert completed.failed_sources[0]["company_name"] == "BadCorp"
    assert completed.finished_at is not None

    persisted = db_session.get(FeedSyncRun, run.id)
    assert persisted is not None
    assert persisted.status == "partial"
