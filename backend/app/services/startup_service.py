import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.models.startup import Startup
from app.repositories.profile_repository import get_profile_by_user_id
from app.repositories.startup_repository import (
    get_startup_by_id,
    list_startups,
)
from app.schemas.startup import (
    OrbitStartupNode,
    SkillUnlockOption,
    StartupOrbitResponse,
    StartupReadinessResponse,
    UnlockedStartupPreview,
)
from app.services.matching_service import (
    opportunity_matches_target_roles,
    score_opportunity,
)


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


def classify_startup_sector(focus_area: str | None, name: str = "") -> str:
    text = f"{focus_area or ''} {name}".lower()
    if any(k in text for k in ("space", "satellite", "aerospace", "rocket", "launch", "drone", "uav", "semiconductor", "risc-v", "vlsi")):
        return "Space & DeepTech"
    if any(k in text for k in ("ev", "electric", "battery", "robot", "mechatronic", "automotive", "air taxi", "hardware")):
        return "EV & Robotics"
    if any(k in text for k in ("ai", "llm", "voice", "ml", "conversational", "intelligence", "neural")):
        return "AI & LLMs"
    if any(k in text for k in ("fintech", "payment", "bank", "wealth", "credit", "insur", "trading", "broking", "upi")):
        return "Fintech"
    if any(k in text for k in ("saas", "api", "devtools", "cloud", "data", "security", "test", "graphql", "low-code", "crm", "hr")):
        return "SaaS & DevTools"
    return "Consumer & Logistics"


def get_startup_orbit(db: Session, user_id: int) -> StartupOrbitResponse:
    profile = get_profile_by_user_id(db, user_id)
    target_roles = (profile.target_roles or []) if profile is not None else []
    profile_skills = [
        *(profile.skills or [] if profile else []),
        *(getattr(profile, "verified_skills", None) or [] if profile else []),
    ]
    skills_lower = [s.strip().lower() for s in profile_skills if s and s.strip()]

    all_startups, total_startups = list_startups(db, limit=1000, offset=0)
    open_opps = list(
        db.scalars(
            select(Opportunity).where(
                Opportunity.closed_at.is_(None),
                Opportunity.startup_id.is_not(None),
            )
        ).all()
    )
    opps_by_startup: dict[int, list[Opportunity]] = {}
    for opp in open_opps:
        if opp.startup_id is not None:
            opps_by_startup.setdefault(opp.startup_id, []).append(opp)

    inner_nodes: list[OrbitStartupNode] = []
    middle_nodes: list[OrbitStartupNode] = []
    outer_nodes: list[OrbitStartupNode] = []

    for startup in all_startups:
        linked = opps_by_startup.get(startup.id, [])
        best_score = 0
        matched_role_title: str | None = None
        matched_skills: list[str] = []
        has_role_match = False

        if profile is not None and linked:
            for opp in linked:
                res = score_opportunity(profile, opp)
                if res.matched_roles:
                    has_role_match = True
                if res.score > best_score or (res.matched_roles and not matched_role_title):
                    best_score = max(best_score, res.score)
                    if res.matched_roles or matched_role_title is None:
                        matched_role_title = opp.title
                    if res.matched_skills:
                        matched_skills = res.matched_skills[:4]
        elif skills_lower or target_roles:
            focus_text = f"{startup.focus_area or ''} {startup.name}".lower()
            focus_hits = [s for s in profile_skills if s.strip().lower() in focus_text]
            if focus_hits:
                best_score = min(55, 25 + len(focus_hits) * 10)
                matched_skills = focus_hits[:4]

        if has_role_match or best_score >= 60:
            ring = "inner"
        elif best_score >= 25 or (linked and startup.is_hiring):
            ring = "middle"
        else:
            ring = "outer"

        node = OrbitStartupNode(
            id=startup.id,
            name=startup.name,
            focus_area=startup.focus_area,
            sector=classify_startup_sector(startup.focus_area, startup.name),
            funding_stage=startup.funding_stage,
            location=startup.location,
            website=startup.website,
            careers_url=startup.careers_url,
            is_hiring=startup.is_hiring,
            open_roles_count=len(linked),
            best_match_score=best_score,
            matched_role_title=matched_role_title,
            matched_skills=matched_skills,
            ring=ring,
        )
        if ring == "inner":
            inner_nodes.append(node)
        elif ring == "middle":
            middle_nodes.append(node)
        else:
            outer_nodes.append(node)

    inner_nodes.sort(key=lambda n: (-n.best_match_score, -n.open_roles_count, n.id))
    middle_nodes.sort(key=lambda n: (-n.best_match_score, -n.open_roles_count, n.id))
    outer_nodes.sort(key=lambda n: (-int(n.is_hiring), -n.open_roles_count, n.id))

    selected = inner_nodes[:14] + middle_nodes[:14] + outer_nodes[:14]
    return StartupOrbitResponse(
        total_startups=total_startups,
        inner_count=len(inner_nodes),
        middle_count=len(middle_nodes),
        outer_count=len(outer_nodes),
        target_roles_count=len(target_roles),
        skills_count=len(skills_lower),
        nodes=selected,
    )


HIGH_ROI_SKILLS = (
    "Python",
    "TypeScript",
    "React",
    "FastAPI",
    "Docker",
    "Kubernetes",
    "PostgreSQL",
    "AWS",
    "Redis",
    "PyTorch",
    "LLM",
    "Go",
    "Rust",
    "C++",
    "Embedded C",
    "RTOS",
    "ROS2",
    "Verilog",
    "System Design",
    "Kafka",
    "GraphQL",
    "SolidWorks",
    "ANSYS",
)


def _skill_in_text(skill: str, text_lower: str) -> bool:
    escaped = re.escape(skill.lower())
    return bool(re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", text_lower))


def get_startup_readiness(db: Session, user_id: int) -> StartupReadinessResponse:
    profile = get_profile_by_user_id(db, user_id)
    profile_skills = [
        *(profile.skills or [] if profile else []),
        *(getattr(profile, "verified_skills", None) or [] if profile else []),
    ]
    user_skills_lower = {s.strip().lower() for s in profile_skills if s and s.strip()}

    all_startups, total_startups = list_startups(db, limit=1000, offset=0)
    open_opps = list(
        db.scalars(
            select(Opportunity).where(
                Opportunity.closed_at.is_(None),
                Opportunity.startup_id.is_not(None),
            )
        ).all()
    )
    opps_by_startup: dict[int, list[Opportunity]] = {}
    for opp in open_opps:
        if opp.startup_id is not None:
            opps_by_startup.setdefault(opp.startup_id, []).append(opp)

    unlocked_ids: set[int] = set()
    startup_corpus: dict[int, str] = {}
    startup_by_id: dict[int, Startup] = {}

    for startup in all_startups:
        startup_by_id[startup.id] = startup
        linked = opps_by_startup.get(startup.id, [])
        parts = [startup.name, startup.focus_area or ""]
        is_unlocked = False

        for opp in linked:
            parts.append(opp.title)
            parts.append((opp.description or "")[:1500])
            if profile is not None:
                res = score_opportunity(profile, opp)
                if res.matched_roles or res.score >= 25:
                    is_unlocked = True

        corpus = " ".join(parts).lower()
        startup_corpus[startup.id] = corpus
        if not is_unlocked and user_skills_lower:
            if any(_skill_in_text(sk, corpus) for sk in user_skills_lower):
                is_unlocked = True

        if is_unlocked:
            unlocked_ids.add(startup.id)

    suggestions: list[SkillUnlockOption] = []
    for skill in HIGH_ROI_SKILLS:
        if skill.lower() in user_skills_lower:
            continue
        newly_unlocked: list[int] = []
        matching_roles = 0
        for startup in all_startups:
            corpus = startup_corpus[startup.id]
            if not _skill_in_text(skill, corpus):
                continue
            for opp in opps_by_startup.get(startup.id, []):
                opp_text = f"{opp.title} {(opp.description or '')[:1500]}".lower()
                if _skill_in_text(skill, opp_text):
                    matching_roles += 1
            if startup.id not in unlocked_ids:
                newly_unlocked.append(startup.id)

        if not newly_unlocked:
            continue

        previews = [
            UnlockedStartupPreview(
                id=sid,
                name=startup_by_id[sid].name,
                sector=classify_startup_sector(
                    startup_by_id[sid].focus_area, startup_by_id[sid].name
                ),
                focus_area=startup_by_id[sid].focus_area,
                open_roles_count=len(opps_by_startup.get(sid, [])),
            )
            for sid in newly_unlocked[:6]
        ]
        suggestions.append(
            SkillUnlockOption(
                skill=skill,
                newly_unlocked_count=len(newly_unlocked),
                matching_roles_count=matching_roles,
                newly_unlocked_startup_ids=newly_unlocked,
                sample_startups=previews,
            )
        )

    suggestions.sort(
        key=lambda opt: (-opt.newly_unlocked_count, -opt.matching_roles_count, opt.skill)
    )

    readiness_pct = (
        round((len(unlocked_ids) / total_startups) * 100) if total_startups > 0 else 0
    )
    return StartupReadinessResponse(
        total_startups=total_startups,
        unlocked_now=len(unlocked_ids),
        readiness_percent=readiness_pct,
        suggestions=suggestions[:6],
    )