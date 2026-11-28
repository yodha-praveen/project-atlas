from contextlib import nullcontext
from datetime import date

import pytest

from app.models.analysis import Analysis
from app.models.application import Application
from app.models.opportunity import Opportunity
from app.models.saved_opportunity import SavedOpportunity
from app.models.user import User
from scripts import manage_opportunities


def create_user(db_session, email="user@example.com") -> User:
    user = User(
        email=email,
        full_name="Test User",
        password_hash="hashed",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def create_opportunity(
    db_session,
    *,
    title="ML Intern",
    company_name="Acme AI",
    opportunity_type="internship",
    application_url="https://example.com/jobs/1",
    location="Bengaluru",
    work_mode="remote",
) -> Opportunity:
    opportunity = Opportunity(
        title=title,
        company_name=company_name,
        opportunity_type=opportunity_type,
        application_url=application_url,
        location=location,
        work_mode=work_mode,
    )
    db_session.add(opportunity)
    db_session.commit()
    db_session.refresh(opportunity)
    return opportunity


@pytest.fixture
def cli_session(db_session, monkeypatch):
    monkeypatch.setattr(
        manage_opportunities,
        "SessionLocal",
        lambda: nullcontext(db_session),
    )
    return db_session


def test_cli_list_hides_closed_by_default_and_shows_with_flag(cli_session, capsys):
    open_opp = create_opportunity(
        cli_session,
        title="Open Role",
        application_url="https://example.com/open",
    )
    closed_opp = create_opportunity(
        cli_session,
        title="Closed Role",
        application_url="https://example.com/closed",
    )
    assert manage_opportunities.main(["close", str(closed_opp.id)]) == 0
    capsys.readouterr()

    assert manage_opportunities.main(["list"]) == 0
    out_open = capsys.readouterr().out
    assert "Open Role" in out_open
    assert "Closed Role" not in out_open

    assert manage_opportunities.main(["list", "--include-closed"]) == 0
    out_all = capsys.readouterr().out
    assert "Open Role" in out_all
    assert "Closed Role" in out_all
    assert f"[{open_opp.id}]" in out_all


def test_cli_show_displays_details_and_404_returns_nonzero(cli_session, capsys):
    opp = create_opportunity(cli_session, title="Research Intern")

    assert manage_opportunities.main(["show", str(opp.id)]) == 0
    output = capsys.readouterr().out
    assert "Research Intern" in output
    assert "https://example.com/jobs/1" in output

    assert manage_opportunities.main(["show", "9999"]) == 1
    assert "not found" in capsys.readouterr().out


def test_cli_close_and_reopen_toggle_closed_at(cli_session, capsys):
    opp = create_opportunity(cli_session)

    assert manage_opportunities.main(["close", str(opp.id)]) == 0
    cli_session.refresh(opp)
    assert opp.closed_at is not None
    assert "Closed:" in capsys.readouterr().out

    assert manage_opportunities.main(["reopen", str(opp.id)]) == 0
    cli_session.refresh(opp)
    assert opp.closed_at is None
    assert "Reopened:" in capsys.readouterr().out


def test_cli_update_modifies_fields_and_clears_nullable_fields(cli_session, capsys):
    opp = create_opportunity(cli_session)

    code = manage_opportunities.main([
        "update",
        str(opp.id),
        "--title",
        "AI Engineer Intern",
        "--work-mode",
        "hybrid",
        "--posted-date",
        "2026-11-20",
        "--location",
        "",
    ])
    assert code == 0
    cli_session.refresh(opp)
    assert opp.title == "AI Engineer Intern"
    assert opp.work_mode == "hybrid"
    assert opp.posted_date == date(2026, 11, 20)
    assert opp.location is None
    assert "Updated:" in capsys.readouterr().out


def test_cli_update_rejects_duplicate_url_and_invalid_values(cli_session, capsys):
    opp1 = create_opportunity(cli_session, application_url="https://example.com/1")
    opp2 = create_opportunity(cli_session, application_url="https://example.com/2")

    assert manage_opportunities.main([
        "update",
        str(opp2.id),
        "--application-url",
        opp1.application_url,
    ]) == 1
    assert "already belongs" in capsys.readouterr().out

    assert manage_opportunities.main([
        "update",
        str(opp2.id),
        "--work-mode",
        "invalid_mode",
    ]) == 1
    assert "Invalid update" in capsys.readouterr().out

    assert manage_opportunities.main(["update", str(opp2.id)]) == 1
    assert "No fields provided" in capsys.readouterr().out


def test_cli_delete_succeeds_when_unreferenced(cli_session, capsys):
    opp = create_opportunity(cli_session)

    assert manage_opportunities.main(["delete", str(opp.id)]) == 0
    assert "Deleted opportunity" in capsys.readouterr().out
    assert cli_session.get(Opportunity, opp.id) is None


@pytest.mark.parametrize("ref_kind", ["saved", "application", "analysis"])
def test_cli_delete_blocked_when_referenced(cli_session, capsys, ref_kind):
    user = create_user(cli_session)
    opp = create_opportunity(cli_session)

    if ref_kind == "saved":
        cli_session.add(SavedOpportunity(user_id=user.id, opportunity_id=opp.id))
    elif ref_kind == "application":
        cli_session.add(
            Application(user_id=user.id, opportunity_id=opp.id, status="applied")
        )
    elif ref_kind == "analysis":
        cli_session.add(
            Analysis(
                user_id=user.id,
                opportunity_id=opp.id,
                input_hash="abc123",
                content={
                    "summary": "Good fit",
                    "strengths": [],
                    "gaps": [],
                    "tailoring_tips": [],
                },
            )
        )
    cli_session.commit()

    assert manage_opportunities.main(["delete", str(opp.id)]) == 1
    assert "Cannot delete" in capsys.readouterr().out
    assert cli_session.get(Opportunity, opp.id) is not None
