from app.database.connection import SessionLocal
from app.services.linking_service import link_opportunities_to_startups


def link() -> None:
    with SessionLocal() as db:
        summary = link_opportunities_to_startups(db)

    print(
        f"Linking complete: {summary.linked} linked, "
        f"{summary.unmatched} unmatched, {summary.ambiguous} ambiguous."
    )


if __name__ == "__main__":
    link()