from contextlib import nullcontext
import json

import pytest

from app.core.config import settings
from app.models.opportunity import Opportunity
from app.repositories.opportunity_repository import list_all_opportunities
from app.services.feed_service import (
    FeedFetchError,
    FeedSource,
    sync_feed_source,
)
from scripts import fetch_feeds


GREENHOUSE_PAYLOAD = {
    "jobs": [
        {
            "title": "ML Engineer Intern",
            "absolute_url": "https://boards.greenhouse.io/acme/jobs/101",
            "location": {"name": "Remote - India"},
            "content": "<p>Build <b>PyTorch</b> models.</p>",
            "updated_at": "2026-11-25T10:00:00Z",
        },
        {
            "title": "Backend Engineer",
            "absolute_url": "https://boards.greenhouse.io/acme/jobs/102",
            "location": {"name": "Bengaluru (Hybrid)"},
            "content": "<p>FastAPI services.</p>",
            "updated_at": "2026-11-26T10:00:00Z",
        },
    ]
}

LEVER_PAYLOAD = [
    {
        "text": "Research Intern - NLP",
        "hostedUrl": "https://jobs.lever.co/nimbus/abc-1",
        "categories": {"location": "Bengaluru", "commitment": "Internship"},
        "workplaceType": "onsite",
        "descriptionPlain": "Work on NLP pipelines.",
        "createdAt": 1764000000000,
    }
]


def test_sync_greenhouse_imports_parses_and_deduplicates(db_session):
    source = FeedSource(provider="greenhouse", board="acme", company_name="Acme AI")

    first = sync_feed_source(
        db_session,
        source,
        fetch_json=lambda url: GREENHOUSE_PAYLOAD,
    )
    second = sync_feed_source(
        db_session,
        source,
        fetch_json=lambda url: GREENHOUSE_PAYLOAD,
    )

    assert (first.fetched, first.created, first.duplicates, first.closed) == (2, 2, 0, 0)
    assert (second.fetched, second.created, second.duplicates, second.closed) == (2, 0, 2, 0)

    opps = {o.title: o for o in list_all_opportunities(db_session)}
    assert opps["ML Engineer Intern"].opportunity_type == "internship"
    assert opps["ML Engineer Intern"].work_mode == "remote"
    assert opps["ML Engineer Intern"].description == "Build PyTorch models."
    assert opps["Backend Engineer"].opportunity_type == "job"
    assert opps["Backend Engineer"].work_mode == "hybrid"


def test_sync_lever_imports_and_detects_type_and_work_mode(db_session):
    source = FeedSource(provider="lever", board="nimbus", company_name="Nimbus")

    result = sync_feed_source(
        db_session,
        source,
        fetch_json=lambda url: LEVER_PAYLOAD,
    )

    assert (result.fetched, result.created) == (1, 1)
    opp = list_all_opportunities(db_session)[0]
    assert opp.opportunity_type == "internship"
    assert opp.work_mode == "onsite"
    assert opp.description == "Work on NLP pipelines."


def test_sync_auto_closes_disappeared_postings_for_same_board_only(db_session):
    acme = FeedSource(provider="greenhouse", board="acme", company_name="Acme AI")
    other = Opportunity(
        title="Manual Role",
        company_name="Other Co",
        opportunity_type="job",
        application_url="https://other.example.com/1",
        source_url="https://other.example.com",
    )
    db_session.add(other)
    db_session.commit()

    sync_feed_source(db_session, acme, fetch_json=lambda url: GREENHOUSE_PAYLOAD)

    # Job 102 disappears from the feed on the next sync
    reduced_payload = {"jobs": [GREENHOUSE_PAYLOAD["jobs"][0]]}
    second = sync_feed_source(db_session, acme, fetch_json=lambda url: reduced_payload)

    assert second.closed == 1
    open_titles = {o.title for o in list_all_opportunities(db_session)}
    all_opps = {o.title: o for o in list_all_opportunities(db_session, include_closed=True)}
    assert open_titles == {"ML Engineer Intern", "Manual Role"}
    assert all_opps["Backend Engineer"].closed_at is not None
    assert all_opps["Manual Role"].closed_at is None


def test_sync_dry_run_writes_nothing_and_empty_feed_does_not_close(db_session):
    source = FeedSource(provider="greenhouse", board="acme", company_name="Acme AI")

    dry = sync_feed_source(
        db_session,
        source,
        fetch_json=lambda url: GREENHOUSE_PAYLOAD,
        dry_run=True,
    )
    assert dry.created == 2
    assert list_all_opportunities(db_session) == []

    # Now import for real, then simulate an empty feed response
    sync_feed_source(db_session, source, fetch_json=lambda url: GREENHOUSE_PAYLOAD)
    empty_sync = sync_feed_source(
        db_session,
        source,
        fetch_json=lambda url: {"jobs": []},
    )
    assert empty_sync.closed == 0
    assert len(list_all_opportunities(db_session)) == 2


def test_cli_runs_with_config_and_handles_fetch_errors(
    db_session,
    monkeypatch,
    tmp_path,
    capsys,
):
    config_path = tmp_path / "feeds.json"
    config_path.write_text(
        json.dumps([
            {"provider": "greenhouse", "board": "acme", "company_name": "Acme AI"},
            {"provider": "lever", "board": "broken", "company_name": "Broken Co"},
        ]),
        encoding="utf-8",
    )

    def fake_fetch(url: str):
        if "greenhouse" in url:
            return GREENHOUSE_PAYLOAD
        raise FeedFetchError("HTTP 404")

    monkeypatch.setattr(fetch_feeds, "SessionLocal", lambda: nullcontext(db_session))
    monkeypatch.setattr(fetch_feeds, "fetch_json_url", fake_fetch)

    code = fetch_feeds.main(["--config", str(config_path), "--delay", "0"])
    output = capsys.readouterr().out

    assert code == 1
    assert "Acme AI (greenhouse/acme): 2 fetched, 2 created" in output
    assert "Failed to fetch Broken Co (lever/broken): HTTP 404" in output


def test_sync_ashby_imports_remote_and_internships(db_session):
    source = FeedSource(provider="ashby", board="stealthco", company_name="Stealth Co")
    payload = {
        "jobs": [
            {
                "title": "Embedded Systems Intern",
                "jobUrl": "https://jobs.ashbyhq.com/stealthco/1",
                "location": "Bengaluru, India",
                "employmentType": "Intern",
                "isRemote": True,
                "descriptionPlain": "Work on STM32 and RTOS.",
                "publishedAt": "2026-12-01T08:00:00Z",
            }
        ]
    }

    result = sync_feed_source(db_session, source, fetch_json=lambda url: payload)
    assert (result.fetched, result.created) == (1, 1)
    opp = list_all_opportunities(db_session)[0]
    assert opp.opportunity_type == "internship"
    assert opp.work_mode == "remote"


def test_sync_adzuna_india_imports_engineering_jobs(db_session, monkeypatch):
    monkeypatch.setattr(settings, "adzuna_app_id", "id123")
    monkeypatch.setattr(settings, "adzuna_app_key", "key123")
    source = FeedSource(provider="adzuna", board="mechanical engineer", company_name="in")
    payload = {
        "results": [
            {
                "title": "CAD / Mechanical Engineer",
                "redirect_url": "https://www.adzuna.in/details/999",
                "company": {"display_name": "Bharat Robotics"},
                "location": {"display_name": "Pune, Maharashtra"},
                "description": "SolidWorks and ANSYS experience.",
                "created": "2026-12-01T10:00:00Z",
            }
        ]
    }

    result = sync_feed_source(db_session, source, fetch_json=lambda url: payload)
    assert (result.fetched, result.created, result.closed) == (1, 1, 0)
    opp = list_all_opportunities(db_session)[0]
    assert opp.company_name == "Bharat Robotics"
    assert opp.location == "Pune, Maharashtra"


def test_sync_remotive_and_arbeitnow_import_multi_company_jobs(db_session):
    remotive_payload = {
        "jobs": [
            {
                "title": "Software Engineer Intern",
                "company_name": "Remote Startup",
                "url": "https://remotive.com/remote-jobs/1",
                "candidate_required_location": "India / Worldwide",
                "description": "<p>Python and FastAPI</p>",
                "publication_date": "2026-12-01T09:00:00",
                "job_type": "internship",
            }
        ]
    }
    arbeitnow_payload = {
        "data": [
            {
                "title": "Mechanical Design Engineer",
                "company_name": "EuroTech GmbH",
                "url": "https://www.arbeitnow.com/jobs/2",
                "location": "Remote",
                "description": "<p>AutoCAD and SolidWorks</p>",
                "remote": True,
                "created_at": 1764000000,
                "job_types": ["full time"],
            }
        ]
    }

    r1 = sync_feed_source(
        db_session,
        FeedSource(provider="remotive", board="software-dev", company_name="Remotive"),
        fetch_json=lambda url: remotive_payload,
    )
    r2 = sync_feed_source(
        db_session,
        FeedSource(provider="arbeitnow", board="all", company_name="Arbeitnow"),
        fetch_json=lambda url: arbeitnow_payload,
    )

    assert (r1.fetched, r1.created, r1.closed) == (1, 1, 0)
    assert (r2.fetched, r2.created, r2.closed) == (1, 1, 0)
    titles = {o.title for o in list_all_opportunities(db_session)}
    assert "Software Engineer Intern" in titles
    assert "Mechanical Design Engineer" in titles


def test_infer_opportunity_type_handles_plural_and_student_variants():
    from app.services.feed_service import infer_opportunity_type

    assert infer_opportunity_type("Summer 2027 Internships - Engineering") == "internship"
    assert infer_opportunity_type("Graduate Engineer Trainee") == "internship"
    assert infer_opportunity_type("Working Student - Mechanical CAD") == "internship"
    assert infer_opportunity_type("Senior Backend Engineer") == "job"


def test_curated_presets_load_cleanly():
    from pathlib import Path
    from app.services.feed_service import load_feed_sources

    data_dir = Path(__file__).resolve().parent.parent / "data"
    india_core = load_feed_sources(str(data_dir / "feeds_india_core.json"))
    adzuna_india = load_feed_sources(str(data_dir / "feeds_adzuna_india.json"))

    assert len(india_core) >= 10
    assert any(s.company_name == "Groww" for s in india_core)
    assert any(s.company_name == "SpaceX" for s in india_core)
    assert len(adzuna_india) >= 5
    assert all(s.provider == "adzuna" and s.company_name == "in" for s in adzuna_india)


def test_sync_smartrecruiters_and_workable(db_session):
    smart_payload = {
        "content": [
            {
                "id": "sr-101",
                "name": "Embedded Firmware Intern",
                "location": {"city": "Bengaluru", "country": "India", "remote": False},
                "typeOfEmployment": {"label": "Intern"},
                "releasedDate": "2026-12-01T10:00:00Z",
            }
        ]
    }
    workable_payload = {
        "jobs": [
            {
                "title": "Mechanical CAD Engineer",
                "shortcode": "W123",
                "url": "https://apply.workable.com/ather/j/W123/",
                "city": "Bengaluru",
                "country": "India",
                "telecommuting": True,
                "employment_type": "Full-time",
                "published_on": "2026-12-02",
            }
        ]
    }

    r1 = sync_feed_source(
        db_session,
        FeedSource(provider="smartrecruiters", board="boschindia", company_name="Bosch India"),
        fetch_json=lambda url: smart_payload,
    )
    r2 = sync_feed_source(
        db_session,
        FeedSource(provider="workable", board="ather", company_name="Ather"),
        fetch_json=lambda url: workable_payload,
    )

    assert (r1.fetched, r1.created) == (1, 1)
    assert (r2.fetched, r2.created) == (1, 1)
    opps = {o.title: o for o in list_all_opportunities(db_session)}
    assert opps["Embedded Firmware Intern"].opportunity_type == "internship"
    assert opps["Mechanical CAD Engineer"].work_mode == "remote"


def test_discover_company_ats():
    from app.services.feed_service import FeedFetchError
    from scripts.discover_ats import discover_company_ats

    def fake_fetch(url: str):
        if "apply.workable.com" in url:
            return {"jobs": [{"title": "Software Engineer"}, {"title": "QA Engineer"}]}
        raise FeedFetchError("404")

    result = discover_company_ats("Acme India", fetch_json=fake_fetch)
    assert result is not None
    source, count = result
    assert source.provider == "workable"
    assert source.board == "acmeindia"
    assert count == 2



def test_sync_recruitee_board(db_session):
    source = FeedSource(provider="recruitee", board="acmecorp", company_name="Acme India")
    payload = {
        "offers": [
            {
                "id": 501,
                "title": "Backend Engineer Intern",
                "careers_url": "https://acmecorp.recruitee.com/o/backend-intern",
                "location": "Bengaluru, India",
                "remote": False,
                "employment_type_code": "internship",
                "description": "<p>Python and FastAPI</p>",
                "published_at": "2026-12-10T10:00:00Z",
            }
        ]
    }
    res = sync_feed_source(db_session, source, fetch_json=lambda _u: payload)
    assert res.created == 1


def test_sync_breezy_board(db_session):
    source = FeedSource(provider="breezy", board="betacorp", company_name="Beta Robotics")
    payload = [
        {
            "id": "b1",
            "name": "Robotics Software Engineer",
            "url": "https://betacorp.breezy.hr/p/b1-robotics",
            "location": {"name": "Pune, India", "is_remote": True},
            "type": {"name": "Full-Time"},
            "description": "<p>ROS2 and C++</p>",
            "published_date": "2026-12-12T00:00:00Z",
        }
    ]
    res = sync_feed_source(db_session, source, fetch_json=lambda _u: payload)
    assert res.created == 1


def test_sync_workday_board(db_session):
    source = FeedSource(
        provider="workday",
        board="nvidia.wd5.myworkdayjobs.com/nvidia/NVIDIAExternalCareerSite",
        company_name="NVIDIA",
    )
    payload = {
        "total": 1,
        "jobPostings": [
            {
                "title": "Software Engineer - AI",
                "externalPath": "/job/India-Bengaluru/Software-Engineer_JR1001",
                "locationsText": "India, Bengaluru",
                "postedOn": "Posted Today",
            }
        ],
    }
    res = sync_feed_source(db_session, source, fetch_json=lambda _u: payload)
    assert res.created == 1
    assert res.closed == 0


def test_sync_jooble_feed(db_session, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "jooble_api_key", "test-jooble-key")
    source = FeedSource(
        provider="jooble",
        board="Software Engineer",
        company_name="India",
    )
    payload = {
        "totalCount": 1,
        "jobs": [
            {
                "title": "Backend Engineer",
                "location": "Hyderabad, India",
                "snippet": "<b>Python</b> and distributed systems",
                "company": "Infosys",
                "updated": "2026-12-22T10:00:00.0000000",
                "link": "https://jooble.org/jdp/12345",
                "type": "Full-time",
            }
        ],
    }
    res = sync_feed_source(db_session, source, fetch_json=lambda _u: payload)
    assert res.created == 1
    assert res.closed == 0
