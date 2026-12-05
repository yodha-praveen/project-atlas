from datetime import date
import re

from app.models.opportunity import Opportunity
from app.models.profile import Profile
from app.schemas.eligibility import (
    EligibilityCheck,
    EligibilityResponse,
    EligibilityStatus,
)
from app.utils.location_filter import location_matches_country

US_RESTRICTION_PATTERNS = (
    r"\bu\.?s\.?\s+citizen",
    r"\bunited states citizen",
    r"\bsecurity clearance",
    r"\bts/sci",
    r"\bitar\b",
    r"\bexport control",
    r"\bwithout sponsorship",
    r"\bno visa sponsorship",
    r"\bnot sponsor",
    r"\bwill not sponsor",
    r"\bunable to sponsor",
)

GRAD_YEAR_PATTERN = re.compile(
    r"(?:class of|graduat\w*|batch(?:\s+of)?|intern(?:ship)?|new\s+grad)[^0-9]{0,25}\b(202[4-9]|2030)\b",
    re.IGNORECASE,
)

SENIOR_PATTERN = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|director|vp|manager|5\+\s*years|7\+\s*years|10\+\s*years)\b",
    re.IGNORECASE,
)


def _infer_country_name(location: str | None) -> str | None:
    if not location:
        return None
    for candidate in ("India", "United States", "United Kingdom", "Germany", "Canada", "Singapore"):
        if location_matches_country(location, candidate):
            return candidate
    return None


def check_opportunity_eligibility(
    opportunity: Opportunity,
    profile: Profile | None,
    today: date | None = None,
) -> EligibilityResponse:
    today = today or date.today()
    checks: list[EligibilityCheck] = []
    combined_text = f"{opportunity.title or ''}\n{opportunity.description or ''}"

    # 1. Posting open & freshness check
    if opportunity.closed_at is not None:
        checks.append(
            EligibilityCheck(
                label="Posting status",
                status="fail",
                detail="This posting is marked as closed.",
            )
        )
    elif opportunity.posted_date is not None:
        age_days = (today - opportunity.posted_date).days
        if age_days <= 2:
            checks.append(
                EligibilityCheck(
                    label="Freshness",
                    status="pass",
                    detail="Posted within the last 48 hours—high-signal early application window.",
                )
            )
        elif age_days > 45:
            checks.append(
                EligibilityCheck(
                    label="Freshness",
                    status="caution",
                    detail=f"Posted {age_days} days ago; verify the role is still actively interviewing.",
                )
            )
        else:
            checks.append(
                EligibilityCheck(
                    label="Freshness",
                    status="pass",
                    detail=f"Posted {age_days} day(s) ago.",
                )
            )

    # 2. Work authorization / citizenship / clearance check
    restricted = any(
        re.search(pattern, combined_text, re.IGNORECASE)
        for pattern in US_RESTRICTION_PATTERNS
    )
    user_country = _infer_country_name(profile.location) if profile else None
    job_country = _infer_country_name(opportunity.location)

    if restricted:
        if user_country and user_country != "United States":
            checks.append(
                EligibilityCheck(
                    label="Work authorization",
                    status="fail",
                    detail="Mentions US citizenship, security clearance, or no visa sponsorship.",
                )
            )
        else:
            checks.append(
                EligibilityCheck(
                    label="Work authorization",
                    status="caution",
                    detail="Mentions US citizenship, clearance, or sponsorship restrictions—verify eligibility.",
                )
            )
    elif profile and user_country and job_country and user_country != job_country:
        if opportunity.work_mode in ("onsite", "hybrid"):
            checks.append(
                EligibilityCheck(
                    label="Location / Relocation",
                    status="caution",
                    detail=f"{opportunity.work_mode.title()} role in {job_country}, while your profile is in {user_country}.",
                )
            )
        elif opportunity.work_mode == "remote":
            checks.append(
                EligibilityCheck(
                    label="Location / Remote",
                    status="caution",
                    detail=f"Listed as remote ({opportunity.location}); confirm cross-country remote eligibility.",
                )
            )
    elif profile and profile.location:
        checks.append(
            EligibilityCheck(
                label="Location",
                status="pass",
                detail=f"Compatible with your profile location ({profile.location}).",
            )
        )

    # 3. Graduation year & seniority check
    mentioned_years = {int(m) for m in GRAD_YEAR_PATTERN.findall(combined_text)}
    if profile and profile.graduation_year:
        grad_year = profile.graduation_year
        if mentioned_years and grad_year not in mentioned_years:
            years_str = ", ".join(str(y) for y in sorted(mentioned_years))
            checks.append(
                EligibilityCheck(
                    label="Graduation year",
                    status="caution",
                    detail=f"Posting mentions {years_str}, while your profile graduation year is {grad_year}.",
                )
            )
        elif mentioned_years and grad_year in mentioned_years:
            checks.append(
                EligibilityCheck(
                    label="Graduation year",
                    status="pass",
                    detail=f"Matches your graduation year ({grad_year}).",
                )
            )
        elif opportunity.opportunity_type == "internship" and grad_year < today.year:
            checks.append(
                EligibilityCheck(
                    label="Internship eligibility",
                    status="caution",
                    detail=f"Internship role, while your graduation year ({grad_year}) is already past.",
                )
            )
        elif SENIOR_PATTERN.search(opportunity.title or "") and grad_year >= today.year:
            checks.append(
                EligibilityCheck(
                    label="Experience level",
                    status="fail",
                    detail="Senior/experienced role while you are a current student or upcoming graduate.",
                )
            )
    elif SENIOR_PATTERN.search(opportunity.title or ""):
        checks.append(
            EligibilityCheck(
                label="Experience level",
                status="caution",
                detail="Title indicates a senior or experienced role.",
            )
        )

    if not checks:
        checks.append(
            EligibilityCheck(
                label="Baseline check",
                status="pass",
                detail="No citizenship, clearance, or graduation-year blockers detected.",
            )
        )

    statuses = {c.status for c in checks}
    overall: EligibilityStatus
    if "fail" in statuses:
        overall = "unlikely"
    elif "caution" in statuses:
        overall = "caution"
    else:
        overall = "eligible"

    return EligibilityResponse(
        opportunity_id=opportunity.id,
        status=overall,
        checks=checks,
    )
