from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.models.startup import Startup
from app.repositories.profile_repository import get_profile_by_user_id
from app.repositories.startup_repository import (
    get_startup_by_id,
    list_startups,
)
from app.services.matching_service import opportunity_matches_target_roles


class StartupNotFoundError(Exception):
    pass


def get_startup(db: Session, startup_id: int) -> Startup:
    startup = get_startup_by_id(db, startup_id)

    if startup is None:
        raise StartupNotFoundError

    return startup


def get_startup_list(
    db: Session,
    limit: int,
    offset: int,
    funding_stage: str | None = None,
    is_hiring: bool | None = None,
    search: str | None = None,
    country: str | None = None,
    experience_level: str | None = None,
    target_roles_only: bool = False,
    user_id: int | None = None,
) -> dict:
    if target_roles_only:
        profile = get_profile_by_user_id(db, user_id) if user_id is not None else None
        target_roles = (profile.target_roles or []) if profile is not None else []
        if not target_roles:
            return {
                "items": [],
                "total": 0,
                "limit": limit,
                "offset": offset,
            }
        open_opps = db.execute(
            select(Opportunity.startup_id, Opportunity.title).where(
                Opportunity.closed_at.is_(None),
                Opportunity.startup_id.is_not(None),
            )
        ).all()
        matching_startup_ids = {
            sid
            for sid, title in open_opps
            if sid is not None and opportunity_matches_target_roles(target_roles, title)
        }
        if not matching_startup_ids:
            return {
                "items": [],
                "total": 0,
                "limit": limit,
                "offset": offset,
            }
        all_startups, _ = list_startups(
            db,
            limit=10000,
            offset=0,
            funding_stage=funding_stage,
            is_hiring=is_hiring,
            search=search,
            country=country,
            experience_level=experience_level,
        )
        filtered = [s for s in all_startups if s.id in matching_startup_ids]
        return {
            "items": filtered[offset : offset + limit],
            "total": len(filtered),
            "limit": limit,
            "offset": offset,
        }

    items, total = list_startups(
        db,
        limit,
        offset,
        funding_stage=funding_stage,
        is_hiring=is_hiring,
        search=search,
        country=country,
        experience_level=experience_level,
    )
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }