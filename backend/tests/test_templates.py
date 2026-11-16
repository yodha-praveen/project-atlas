import csv
from pathlib import Path

from app.schemas.opportunity import OpportunityCreate
from app.schemas.startup import StartupCreate
from app.services.import_service import (
    import_opportunities,
    import_startups,
    read_opportunity_rows,
    read_startup_rows,
)

TEMPLATES = Path(__file__).resolve().parent.parent / "data" / "templates"
OPPORTUNITY_TEMPLATE = TEMPLATES / "opportunities_template.csv"
STARTUP_TEMPLATE = TEMPLATES / "startups_template.csv"


def header_of(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return next(csv.reader(handle))


def write_filled_copy(template, values, tmp_path):
    columns = header_of(template)
    path = tmp_path / "filled.csv"

    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerow([values.get(column, "") for column in columns])

    return path


def test_opportunity_template_is_readable_and_empty():
    assert read_opportunity_rows(OPPORTUNITY_TEMPLATE) == []


def test_startup_template_is_readable_and_empty():
    assert read_startup_rows(STARTUP_TEMPLATE) == []


def test_opportunity_template_has_every_importable_column():
    header = header_of(OPPORTUNITY_TEMPLATE)
    importable = set(OpportunityCreate.model_fields) - {"startup_id"}

    assert len(header) == len(set(header))
    assert set(header) == importable


def test_startup_template_has_every_importable_column():
    header = header_of(STARTUP_TEMPLATE)

    assert len(header) == len(set(header))
    assert set(header) == set(StartupCreate.model_fields)


def test_filled_in_opportunity_template_imports(db_session, tmp_path):
    path = write_filled_copy(
        OPPORTUNITY_TEMPLATE,
        {
            "title": "ML Intern",
            "company_name": "Nimbus Labs",
            "opportunity_type": "internship",
            "application_url": "https://example.com/template/1",
            "work_mode": "remote",
            "posted_date": "2026-11-01",
        },
        tmp_path,
    )

    summary = import_opportunities(db_session, read_opportunity_rows(path))

    assert (summary.created, summary.invalid) == (1, 0)


def test_filled_in_startup_template_imports(db_session, tmp_path):
    path = write_filled_copy(
        STARTUP_TEMPLATE,
        {
            "name": "Nimbus Labs",
            "website": "https://example.com/template/s/1",
            "funding_stage": "seed",
            "is_hiring": "true",
            "founded_year": "2022",
        },
        tmp_path,
    )

    summary = import_startups(db_session, read_startup_rows(path))

    assert (summary.created, summary.invalid) == (1, 0)