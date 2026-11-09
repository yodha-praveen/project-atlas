from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.repositories.opportunity_repository import (
    list_unlinked_opportunities,
    set_opportunity_startup,
)
from app.repositories.startup_repository import list_startups_by_name


@dataclass
class LinkSummary:
    linked: int = 0
    unmatched: int = 0
    ambiguous: int = 0


def link_opportunities_to_startups(db: Session) -> LinkSummary:
    summary = LinkSummary()

    for opportunity in list_unlinked_opportunities(db):
        matches = list_startups_by_name(db, opportunity.company_name)

        if len(matches) == 1:
            set_opportunity_startup(db, opportunity, matches[0].id)
            summary.linked += 1
        elif len(matches) == 0:
            summary.unmatched += 1
        else:
            summary.ambiguous += 1

    return summary