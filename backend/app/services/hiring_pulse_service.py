from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.schemas.hiring_pulse import PostingPulseResponse, PulseStatus


def compute_posting_pulse(
    db: Session,
    opportunity: Opportunity,
    today: date | None = None,
) -> PostingPulseResponse:
    today = today or date.today()
    cutoff_30d_date = today - timedelta(days=30)
    cutoff_30d_dt = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)

    company_open_roles = (
        db.scalar(
            select(func.count(Opportunity.id)).where(
                Opportunity.company_name == opportunity.company_name,
                Opportunity.closed_at.is_(None),
            )
        )
        or 0
    )
    company_recent_30d = (
        db.scalar(
            select(func.count(Opportunity.id)).where(
                Opportunity.company_name == opportunity.company_name,
                Opportunity.posted_date.is_not(None),
                Opportunity.posted_date >= cutoff_30d_date,
            )
        )
        or 0
    )
    company_closed_30d = (
        db.scalar(
            select(func.count(Opportunity.id)).where(
                Opportunity.company_name == opportunity.company_name,
                Opportunity.closed_at.is_not(None),
                Opportunity.closed_at >= cutoff_30d_dt,
            )
        )
        or 0
    )

    age_days = (
        (today - opportunity.posted_date).days
        if opportunity.posted_date is not None
        else None
    )

    status: PulseStatus
    label: str
    detail: str

    if opportunity.closed_at is not None:
        status = "closed"
        label = "Closed"
        detail = "This posting has already closed."
    elif age_days is not None and age_days > 60 and company_closed_30d == 0:
        status = "ghost_risk"
        label = f"Ghost Risk ({age_days}d)"
        detail = (
            f"Open for {age_days} days with 0 closed roles in the last 30 days—verify before spending heavy effort."
        )
    elif age_days is not None and age_days > 30:
        status = "aging"
        label = f"Aging ({age_days}d)"
        detail = (
            f"Posted {age_days} days ago. {opportunity.company_name} has {company_recent_30d} new and {company_closed_30d} closed roles in 30d."
        )
    elif (age_days is not None and age_days <= 14) or company_closed_30d > 0 or company_recent_30d >= 3:
        status = "active_hiring"
        label = "Active Hiring"
        detail = (
            f"{opportunity.company_name} has {company_open_roles} open role(s), {company_recent_30d} posted and {company_closed_30d} closed in the last 30d."
        )
    else:
        status = "steady"
        label = "Steady"
        detail = f"{opportunity.company_name} currently has {company_open_roles} open role(s)."

    return PostingPulseResponse(
        opportunity_id=opportunity.id,
        status=status,
        label=label,
        detail=detail,
        age_days=age_days,
        company_open_roles=company_open_roles,
        company_recent_30d=company_recent_30d,
        company_closed_30d=company_closed_30d,
    )
