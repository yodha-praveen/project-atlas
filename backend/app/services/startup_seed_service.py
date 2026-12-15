import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.startup import Startup

CURATED_STARTUPS_PATH = (
    Path(__file__).resolve().parent.parent.parent / "data" / "startups_india_curated.json"
)


def seed_curated_startups(
    db: Session,
    path: Path = CURATED_STARTUPS_PATH,
) -> int:
    if not path.exists():
        return 0
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        return 0

    existing_names = {
        name.lower()
        for name in db.scalars(select(Startup.name)).all()
        if isinstance(name, str)
    }
    existing_websites = {
        site.lower()
        for site in db.scalars(select(Startup.website)).all()
        if isinstance(site, str)
    }

    created = 0
    for item in rows:
        if not isinstance(item, dict):
            continue
        name = (item.get("name") or "").strip()
        website = (item.get("website") or "").strip()
        if not name or not website:
            continue
        if name.lower() in existing_names or website.lower() in existing_websites:
            continue
        startup = Startup(
            name=name[:255],
            website=website[:2048],
            careers_url=(item.get("careers_url") or website)[:2048],
            focus_area=(item.get("focus_area") or None),
            funding_stage=(item.get("funding_stage") or None),
            location=(item.get("location") or None),
            is_hiring=bool(item.get("is_hiring", True)),
        )
        db.add(startup)
        existing_names.add(name.lower())
        existing_websites.add(website.lower())
        created += 1

    if created:
        db.commit()
    return created


def count_startups(db: Session) -> int:
    return db.scalar(select(func.count(Startup.id))) or 0
