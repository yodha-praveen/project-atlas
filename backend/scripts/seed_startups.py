from app.database.connection import SessionLocal
from app.repositories.startup_repository import (
    create_startup,
    get_startup_by_website,
)
from app.schemas.startup import StartupCreate


SAMPLE_STARTUPS = [
    {
        "name": "Nimbus Labs",
        "website": "https://example.com/sample/nimbus-labs",
        "description": "Sample startup: language models for support teams.",
        "focus_area": "NLP",
        "funding_stage": "seed",
        "location": "Bengaluru, India",
        "is_hiring": True,
        "careers_url": "https://example.com/sample/nimbus-labs/careers",
        "founded_year": 2022,
    },
    {
        "name": "Orchid Analytics",
        "website": "https://example.com/sample/orchid-analytics",
        "description": "Sample startup: demand forecasting for retailers.",
        "focus_area": "Forecasting",
        "funding_stage": "series_a",
        "location": "Remote (Asia)",
        "is_hiring": True,
        "careers_url": "https://example.com/sample/orchid-analytics/careers",
        "founded_year": 2020,
    },
    {
        "name": "Kestrel Robotics",
        "website": "https://example.com/sample/kestrel-robotics",
        "description": "Sample startup: vision systems for warehouse robots.",
        "focus_area": "Computer vision",
        "funding_stage": "seed",
        "location": "Chennai, India",
        "is_hiring": True,
        "careers_url": None,
        "founded_year": 2021,
    },
    {
        "name": "Lumen Health AI",
        "website": "https://example.com/sample/lumen-health",
        "description": "Sample startup: AI tools for medical imaging.",
        "focus_area": "Medical imaging",
        "funding_stage": "series_b",
        "location": "Remote",
        "is_hiring": True,
        "careers_url": "https://example.com/sample/lumen-health/careers",
        "founded_year": 2018,
    },
    {
        "name": "Harbor Data",
        "website": "https://example.com/sample/harbor-data",
        "description": None,
        "focus_area": None,
        "funding_stage": None,
        "location": None,
        "is_hiring": True,
        "careers_url": None,
        "founded_year": None,
    },
    {
        "name": "Willow Systems",
        "website": "https://example.com/sample/willow-systems",
        "description": "Sample startup: developer tools for ML teams.",
        "focus_area": "ML tooling",
        "funding_stage": "later",
        "location": "Pune, India",
        "is_hiring": False,
        "careers_url": None,
        "founded_year": 2015,
    },
]


def seed() -> None:
    created = 0
    skipped = 0

    with SessionLocal() as db:
        for item in SAMPLE_STARTUPS:
            data = StartupCreate(**item)

            if get_startup_by_website(db, data.website):
                skipped += 1
                continue

            create_startup(db, data)
            created += 1

    print(f"Seed complete: {created} created, {skipped} skipped (already existed).")


if __name__ == "__main__":
    seed()