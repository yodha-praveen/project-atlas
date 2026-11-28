from datetime import date

import pytest

from app.repositories.opportunity_repository import (
    get_opportunity_by_application_url,
    list_all_opportunities,
)
from app.repositories.startup_repository import (
    create_startup,
    get_startup_by_website,
    list_startups,
)
from app.schemas.startup import StartupCreate
from app.services.import_service import (
    ImportFileError,
    import_opportunities,
    import_startups,
    read_opportunity_rows,
    read_startup_rows,
)
from scripts import import_data

OPPORTUNITY_HEADER = (
    "title,company_name,opportunity_type,application_url,work_mode,posted_date"
)
STARTUP_HEADER = "name,website,is_hiring,founded_year,funding_stage"


def write_csv(tmp_path, text, encoding="utf-8"):
    path = tmp_path / "data.csv"
    path.write_bytes(text.encode(encoding))

    return path


def load_opportunities(tmp_path, *lines):
    text = OPPORTUNITY_HEADER + "\n" + "\n".join(lines) + "\n"

    return read_opportunity_rows(write_csv(tmp_path, text))


def load_startups(tmp_path, *lines):
    text = STARTUP_HEADER + "\n" + "\n".join(lines) + "\n"

    return read_startup_rows(write_csv(tmp_path, text))


# --- Reading the file ---


def test_read_rows_strips_spaces_and_drops_empty_cells(tmp_path):
    text = (
        "title,company_name,opportunity_type,application_url,location,"
        "posted_date\n"
        "  ML Intern , Nimbus Labs ,internship, https://example.com/1 ,,"
        "2026-09-30\n"
    )

    rows = read_opportunity_rows(write_csv(tmp_path, text))

    assert rows == [
        (
            2,
            {
                "title": "ML Intern",
                "company_name": "Nimbus Labs",
                "opportunity_type": "internship",
                "application_url": "https://example.com/1",
                "posted_date": "2026-09-30",
            },
            None,
        )
    ]


def test_read_rows_handles_the_excel_utf8_marker(tmp_path):
    text = (
        "title,company_name,opportunity_type,application_url\n"
        "A,Co,job,https://example.com/1\n"
    )

    rows = read_opportunity_rows(write_csv(tmp_path, text, "utf-8-sig"))

    assert rows[0][1]["title"] == "A"


def test_unknown_column_is_rejected(tmp_path):
    text = "title,company_name,opportunity_type,aplication_url\n"

    with pytest.raises(ImportFileError, match="aplication_url"):
        read_opportunity_rows(write_csv(tmp_path, text))


def test_missing_required_column_is_rejected(tmp_path):
    text = "title,company_name\nA,Co\n"

    with pytest.raises(ImportFileError, match="Missing required columns"):
        read_opportunity_rows(write_csv(tmp_path, text))


def test_startup_id_column_is_not_allowed_for_opportunities(tmp_path):
    text = (
        "title,company_name,opportunity_type,application_url,startup_id\n"
        "A,Co,job,https://example.com/1,5\n"
    )

    with pytest.raises(ImportFileError, match="startup_id"):
        read_opportunity_rows(write_csv(tmp_path, text))


def test_empty_file_is_rejected(tmp_path):
    with pytest.raises(ImportFileError, match="empty"):
        read_opportunity_rows(write_csv(tmp_path, ""))


def test_file_that_is_not_utf8_is_rejected(tmp_path):
    text = (
        "title,company_name,opportunity_type,application_url\n"
        "Café,Co,job,https://example.com/1\n"
    )

    with pytest.raises(ImportFileError, match="UTF-8"):
        read_opportunity_rows(write_csv(tmp_path, text, "cp1252"))


def test_row_with_extra_cells_is_flagged(tmp_path):
    text = (
        "title,company_name,opportunity_type,application_url\n"
        "A,Co,job,https://example.com/1,extra\n"
    )

    rows = read_opportunity_rows(write_csv(tmp_path, text))

    assert rows[0][0] == 2
    assert rows[0][1] is None
    assert "more cells" in rows[0][2]


def test_quoted_commas_stay_inside_the_cell(tmp_path):
    text = (
        "title,company_name,opportunity_type,application_url,description\n"
        'A,Co,job,https://example.com/1,"Python, SQL and Git"\n'
    )

    rows = read_opportunity_rows(write_csv(tmp_path, text))

    assert rows[0][1]["description"] == "Python, SQL and Git"


# --- Importing opportunities ---


def test_import_creates_opportunities(db_session, tmp_path):
    rows = load_opportunities(
        tmp_path,
        "ML Intern,Nimbus Labs,internship,https://example.com/1,remote,2026-09-30",
        "Data Job,Orchid,job,https://example.com/2,,",
    )

    summary = import_opportunities(db_session, rows)

    assert (summary.created, summary.duplicates, summary.invalid) == (2, 0, 0)
    assert summary.errors == []

    first = get_opportunity_by_application_url(
        db_session,
        "https://example.com/1",
    )
    second = get_opportunity_by_application_url(
        db_session,
        "https://example.com/2",
    )

    assert first.title == "ML Intern"
    assert first.work_mode == "remote"
    assert first.posted_date == date(2026, 9, 30)
    assert second.work_mode is None
    assert second.posted_date is None


def test_importing_the_same_rows_twice_skips_duplicates(db_session, tmp_path):
    rows = load_opportunities(
        tmp_path,
        "A,Co,job,https://example.com/1,,",
        "B,Co,job,https://example.com/2,,",
    )

    first = import_opportunities(db_session, rows)
    second = import_opportunities(db_session, rows)

    assert (first.created, first.duplicates) == (2, 0)
    assert (second.created, second.duplicates) == (0, 2)
    assert len(list_all_opportunities(db_session)) == 2


def test_duplicate_inside_the_file_is_counted_once(db_session, tmp_path):
    rows = load_opportunities(
        tmp_path,
        "A,Co,job,https://example.com/1,,",
        "B,Co,job,https://example.com/1,,",
    )

    summary = import_opportunities(db_session, rows)

    assert (summary.created, summary.duplicates) == (1, 1)
    assert len(list_all_opportunities(db_session)) == 1


def test_dry_run_writes_nothing(db_session, tmp_path):
    rows = load_opportunities(
        tmp_path,
        "A,Co,job,https://example.com/1,,",
        "B,Co,job,https://example.com/1,,",
        "C,Co,job,https://example.com/2,,",
    )

    summary = import_opportunities(db_session, rows, dry_run=True)

    assert (summary.created, summary.duplicates) == (2, 1)
    assert list_all_opportunities(db_session) == []


def test_invalid_rows_are_reported_and_valid_rows_still_import(
    db_session,
    tmp_path,
):
    rows = load_opportunities(
        tmp_path,
        "A,Co,job,https://example.com/1,remote,",
        "B,Co,job,https://example.com/2,banana,",
        "C,Co,job,https://example.com/3,onsite,",
    )

    summary = import_opportunities(db_session, rows)

    assert (summary.created, summary.invalid) == (2, 1)
    assert len(summary.errors) == 1
    assert "row 3" in summary.errors[0]
    assert "work_mode" in summary.errors[0]
    assert get_opportunity_by_application_url(
        db_session,
        "https://example.com/2",
    ) is None


def test_empty_required_cell_is_invalid(db_session, tmp_path):
    rows = load_opportunities(
        tmp_path,
        ",Co,job,https://example.com/1,,",
    )

    summary = import_opportunities(db_session, rows)

    assert (summary.created, summary.invalid) == (0, 1)
    assert "row 2" in summary.errors[0]
    assert "title" in summary.errors[0]


def test_row_numbers_follow_the_lines_of_the_file(db_session, tmp_path):
    text = (
        "title,company_name,opportunity_type,application_url\n"
        "A,Co,job,https://example.com/1\n"
        "\n"
        "B,Co,job\n"
    )

    rows = read_opportunity_rows(write_csv(tmp_path, text))
    summary = import_opportunities(db_session, rows)

    assert (summary.created, summary.invalid) == (1, 1)
    assert "row 4" in summary.errors[0]
    assert "application_url" in summary.errors[0]


# --- Importing startups ---


def test_startup_import_converts_types(db_session, tmp_path):
    rows = load_startups(
        tmp_path,
        "Nimbus Labs,https://example.com/s/1,TRUE,2022,seed",
        "Orchid,https://example.com/s/2,,,",
    )

    summary = import_startups(db_session, rows)

    assert (summary.created, summary.duplicates, summary.invalid) == (2, 0, 0)

    first = get_startup_by_website(db_session, "https://example.com/s/1")
    second = get_startup_by_website(db_session, "https://example.com/s/2")

    assert first.is_hiring is True
    assert first.founded_year == 2022
    assert first.funding_stage == "seed"
    assert second.is_hiring is False
    assert second.founded_year is None
    assert second.funding_stage is None


def test_startup_with_invalid_funding_stage_is_reported(db_session, tmp_path):
    rows = load_startups(
        tmp_path,
        "Nimbus Labs,https://example.com/s/1,,,unicorn",
    )

    summary = import_startups(db_session, rows)

    assert (summary.created, summary.invalid) == (0, 1)
    assert "funding_stage" in summary.errors[0]


def test_existing_startup_is_skipped_and_never_overwritten(
    db_session,
    tmp_path,
):
    create_startup(
        db_session,
        StartupCreate(name="Existing", website="https://example.com/s/1"),
    )
    rows = load_startups(
        tmp_path,
        "Replacement,https://example.com/s/1,true,2020,seed",
    )

    summary = import_startups(db_session, rows)

    assert (summary.created, summary.duplicates) == (0, 1)

    startups, total = list_startups(db_session, 100, 0)

    assert len(startups) == 1
    assert total == 1
    assert startups[0].name == "Existing"


# --- The command-line script ---


@pytest.fixture
def run_cli(monkeypatch, db_session):
    monkeypatch.setattr(import_data, "SessionLocal", lambda: db_session)

    return import_data.main


def test_cli_imports_startups(run_cli, db_session, tmp_path, capsys):
    path = write_csv(
        tmp_path,
        STARTUP_HEADER
        + "\nNimbus Labs,https://example.com/s/1,true,2022,seed"
        + "\nOrchid,https://example.com/s/2,,,\n",
    )

    exit_code = run_cli(["startups", str(path)])
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "startups: 2 created, 0 duplicates skipped, 0 invalid." in output
    assert get_startup_by_website(db_session, "https://example.com/s/1")


def test_cli_dry_run_writes_nothing(run_cli, db_session, tmp_path, capsys):
    path = write_csv(
        tmp_path,
        STARTUP_HEADER + "\nNimbus Labs,https://example.com/s/1,true,2022,seed\n",
    )

    exit_code = run_cli(["startups", str(path), "--dry-run"])
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "1 would be created" in output
    assert list_startups(db_session, 100, 0) == ([], 0)


def test_cli_reports_a_missing_file(run_cli, tmp_path, capsys):
    exit_code = run_cli(["startups", str(tmp_path / "missing.csv")])
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "Cannot import" in output


def test_cli_lists_invalid_rows(run_cli, tmp_path, capsys):
    path = write_csv(
        tmp_path,
        STARTUP_HEADER
        + "\nNimbus Labs,https://example.com/s/1,true,2022,seed"
        + "\nBad Row,https://example.com/s/2,true,2022,unicorn\n",
    )

    run_cli(["startups", str(path)])
    output = capsys.readouterr().out

    assert "1 created" in output
    assert "1 invalid" in output
    assert "row 3" in output


def test_cli_links_imported_opportunities_to_startups(
    run_cli,
    db_session,
    tmp_path,
    capsys,
):
    startup = create_startup(
        db_session,
        StartupCreate(name="Nimbus Labs", website="https://example.com/s/1"),
    )
    startup_id = startup.id
    path = write_csv(
        tmp_path,
        OPPORTUNITY_HEADER
        + "\nML Intern,Nimbus Labs,internship,https://example.com/1,,\n",
    )

    exit_code = run_cli(["opportunities", str(path)])
    output = capsys.readouterr().out

    opportunity = get_opportunity_by_application_url(
        db_session,
        "https://example.com/1",
    )

    assert exit_code == 0
    assert "Linking: 1 linked" in output
    assert opportunity.startup_id == startup_id