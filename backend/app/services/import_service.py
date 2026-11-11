import csv
from dataclasses import dataclass, field

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.repositories.opportunity_repository import (
    create_opportunity,
    get_opportunity_by_application_url,
)
from app.repositories.startup_repository import (
    create_startup,
    get_startup_by_website,
)
from app.schemas.opportunity import OpportunityCreate
from app.schemas.startup import StartupCreate

EXTRA_CELLS = "__extra__"


class ImportFileError(Exception):
    pass


@dataclass
class ImportSummary:
    created: int = 0
    duplicates: int = 0
    invalid: int = 0
    errors: list[str] = field(default_factory=list)


def read_rows(path, schema: type[BaseModel], excluded=()):
    allowed = [name for name in schema.model_fields if name not in excluded]
    required = [
        name for name in allowed if schema.model_fields[name].is_required()
    ]

    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle, restkey=EXTRA_CELLS)

            if reader.fieldnames is None:
                raise ImportFileError("The file is empty.")

            reader.fieldnames = [name.strip() for name in reader.fieldnames]

            unknown = [
                name
                for name in reader.fieldnames
                if name and name not in allowed
            ]
            missing = [
                name for name in required if name not in reader.fieldnames
            ]

            if unknown:
                raise ImportFileError(
                    "Unknown columns: " + ", ".join(unknown)
                )

            if missing:
                raise ImportFileError(
                    "Missing required columns: " + ", ".join(missing)
                )

            rows = []

            for raw in reader:
                row_number = reader.line_num
                if EXTRA_CELLS in raw:
                    rows.append(
                        (
                            row_number,
                            None,
                            "has more cells than the header "
                            "(an unquoted comma?)",
                        )
                    )
                    continue

                row = {
                    key: value.strip()
                    for key, value in raw.items()
                    if key and value and value.strip()
                }

                if row:
                    rows.append((row_number, row, None))
    except UnicodeDecodeError:
        raise ImportFileError(
            "The file is not UTF-8 text. In Excel, save it as 'CSV UTF-8'."
        )

    return rows


def read_opportunity_rows(path):
    return read_rows(path, OpportunityCreate, excluded=("startup_id",))


def read_startup_rows(path):
    return read_rows(path, StartupCreate)


def describe(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
        for item in error.errors()
    )


def import_rows(db: Session, rows, schema, key_field, exists, create, dry_run):
    summary = ImportSummary()
    seen = set()

    for row_number, row, problem in rows:
        if problem:
            summary.invalid += 1
            summary.errors.append(f"row {row_number}: {problem}")
            continue

        try:
            data = schema(**row)
        except ValidationError as error:
            summary.invalid += 1
            summary.errors.append(f"row {row_number}: {describe(error)}")
            continue

        key = getattr(data, key_field)

        if key in seen or exists(db, key):
            summary.duplicates += 1
            continue

        seen.add(key)

        if not dry_run:
            create(db, data)

        summary.created += 1

    return summary


def import_opportunities(db: Session, rows, dry_run: bool = False):
    return import_rows(
        db,
        rows,
        OpportunityCreate,
        "application_url",
        get_opportunity_by_application_url,
        create_opportunity,
        dry_run,
    )


def import_startups(db: Session, rows, dry_run: bool = False):
    return import_rows(
        db,
        rows,
        StartupCreate,
        "website",
        get_startup_by_website,
        create_startup,
        dry_run,
    )