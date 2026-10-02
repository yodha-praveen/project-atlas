from app.database.connection import SessionLocal
from app.repositories.opportunity_repository import (
    create_opportunity,
    get_opportunity_by_application_url,
)
from app.schemas.opportunity import OpportunityCreate


SAMPLE_OPPORTUNITIES = [
    {
        "title": "Machine Learning Intern",
        "company_name": "Nimbus Labs",
        "opportunity_type": "internship",
        "location": "Bengaluru, India",
        "work_mode": "hybrid",
        "description": "Sample listing: help train and evaluate NLP models.",
        "source_url": "https://example.com/sample/nimbus-labs",
        "application_url": "https://example.com/sample/nimbus-labs/ml-intern",
        "posted_date": "2026-09-28",
    },
    {
        "title": "Junior ML Engineer",
        "company_name": "Orchid Analytics",
        "opportunity_type": "job",
        "location": "Remote (Asia)",
        "work_mode": "remote",
        "description": "Sample listing: build and deploy forecasting pipelines.",
        "source_url": "https://example.com/sample/orchid-analytics",
        "application_url": "https://example.com/sample/orchid-analytics/junior-ml",
        "posted_date": "2026-09-25",
    },
    {
        "title": "Computer Vision Intern",
        "company_name": "Kestrel Robotics",
        "opportunity_type": "internship",
        "location": "Chennai, India",
        "work_mode": "onsite",
        "description": "Sample listing: work on object detection for robots.",
        "source_url": None,
        "application_url": "https://example.com/sample/kestrel-robotics/cv-intern",
        "posted_date": "2026-09-20",
    },
    {
        "title": "AI Research Intern",
        "company_name": "Lumen Health AI",
        "opportunity_type": "internship",
        "location": "Remote",
        "work_mode": "remote",
        "description": "Sample listing: assist with medical imaging research.",
        "source_url": "https://example.com/sample/lumen-health",
        "application_url": "https://example.com/sample/lumen-health/research-intern",
        "posted_date": None,
    },
    {
        "title": "Data Scientist",
        "company_name": "Harbor Data",
        "opportunity_type": "job",
        "location": None,
        "work_mode": None,
        "description": None,
        "source_url": None,
        "application_url": "https://example.com/sample/harbor-data/data-scientist",
        "posted_date": "2026-09-15",
    },
]


def seed() -> None:
    created = 0
    skipped = 0

    with SessionLocal() as db:
        for item in SAMPLE_OPPORTUNITIES:
            data = OpportunityCreate(**item)

            if get_opportunity_by_application_url(db, data.application_url):
                skipped += 1
                continue

            create_opportunity(db, data)
            created += 1

    print(f"Seed complete: {created} created, {skipped} skipped (already existed).")


if __name__ == "__main__":
    seed()