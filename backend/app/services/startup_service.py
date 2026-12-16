import re

from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.models.opportunity import Opportunity
from app.models.startup import Startup
from app.repositories.profile_repository import get_profile_by_user_id
from app.repositories.startup_repository import (
    get_startup_by_id,
    list_startups,
)
from app.schemas.startup import (
    EngineeringFrontierResponse,
    EngineeringFrontierTrack,
    FrontierRoleSample,
    FrontierStartupItem,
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


def _load_all_startups_lite(db: Session) -> list[Startup]:
    return list(
        db.scalars(
            select(Startup)
            .options(
                load_only(
                    Startup.id,
                    Startup.name,
                    Startup.focus_area,
                    Startup.funding_stage,
                    Startup.location,
                    Startup.website,
                    Startup.careers_url,
                    Startup.is_hiring,
                    Startup.description,
                )
            )
            .order_by(Startup.id)
        ).all()
    )


def _load_open_startup_opportunities(db: Session) -> tuple[dict[int, list[Opportunity]], int]:
    open_opps = list(
        db.scalars(
            select(Opportunity)
            .options(
                load_only(
                    Opportunity.id,
                    Opportunity.startup_id,
                    Opportunity.title,
                    Opportunity.opportunity_type,
                    Opportunity.description,
                    Opportunity.location,
                    Opportunity.work_mode,
                )
            )
            .where(
                Opportunity.closed_at.is_(None),
                Opportunity.startup_id.is_not(None),
            )
        ).all()
    )
    opps_by_startup: dict[int, list[Opportunity]] = {}
    for opp in open_opps:
        if opp.startup_id is not None:
            opps_by_startup.setdefault(opp.startup_id, []).append(opp)
    return opps_by_startup, len(open_opps)


def get_startup_orbit(db: Session, user_id: int) -> StartupOrbitResponse:
    profile = get_profile_by_user_id(db, user_id)
    target_roles = (profile.target_roles or []) if profile is not None else []
    profile_skills = [
        *(profile.skills or [] if profile else []),
        *(getattr(profile, "verified_skills", None) or [] if profile else []),
    ]
    skills_lower = [s.strip().lower() for s in profile_skills if s and s.strip()]

    all_startups = _load_all_startups_lite(db)
    total_startups = len(all_startups)
    opps_by_startup, _ = _load_open_startup_opportunities(db)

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
    "Node.js",
    "Java",
    "Next.js",
    "SQL",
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

    all_startups = _load_all_startups_lite(db)
    total_startups = len(all_startups)
    opps_by_startup, _ = _load_open_startup_opportunities(db)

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


FRONTIER_TAGLINES: dict[str, str] = {
    "SDE & Software": "Backend APIs, full-stack web apps, distributed systems, and core software engineering.",
    "AI & LLMs": "Agentic workflows, low-latency inference, voice AI, and applied ML systems.",
    "EV & Robotics": "Embedded firmware, powertrains, autonomous navigation, and warehouse robotics.",
    "Space & DeepTech": "Orbital launch, satellite payloads, UAV avionics, and semiconductor engineering.",
    "Fintech": "High-throughput payment rails, UPI infrastructure, credit engines, and wealth tech.",
    "SaaS & DevTools": "Developer APIs, cloud security, observability, and distributed infrastructure.",
    "Consumer & Logistics": "Real-time fulfillment, commerce scale, mobility networks, and hyperlocal ops.",
}

SDE_ROLE_KEYWORDS = (
    "sde",
    "swe",
    "software engineer",
    "software developer",
    "software development engineer",
    "backend",
    "full stack",
    "fullstack",
    "frontend",
    "platform engineer",
    "mobile engineer",
    "android",
    "ios",
)
SDE_FOCUS_KEYWORDS = (
    "saas",
    "api",
    "cloud",
    "devtools",
    "software",
    "backend",
    "full stack",
    "fullstack",
    "platform",
    "fintech",
    "web",
    "mobile",
)


def _is_sde_startup(startup: Startup, linked: list[Opportunity]) -> bool:
    if any(any(k in opp.title.lower() for k in SDE_ROLE_KEYWORDS) for opp in linked):
        return True
    focus_text = f"{startup.focus_area or ''} {startup.description or ''}".lower()
    return any(k in focus_text for k in SDE_FOCUS_KEYWORDS)


def get_engineering_frontiers(db: Session, user_id: int) -> EngineeringFrontierResponse:
    profile = get_profile_by_user_id(db, user_id)
    user_skills_lower = {
        s.strip().lower()
        for s in (
            *(profile.skills or [] if profile else []),
            *(getattr(profile, "verified_skills", None) or [] if profile else []),
        )
        if s and s.strip()
    }

    all_startups = _load_all_startups_lite(db)
    total_startups = len(all_startups)
    opps_by_startup, total_open_roles = _load_open_startup_opportunities(db)

    sector_buckets: dict[str, list[Startup]] = {sector: [] for sector in FRONTIER_TAGLINES}
    for startup in all_startups:
        sector = classify_startup_sector(startup.focus_area, startup.name)
        sector_buckets.setdefault(sector, []).append(startup)
        if _is_sde_startup(startup, opps_by_startup.get(startup.id, [])):
            sector_buckets["SDE & Software"].append(startup)

    tracks: list[EngineeringFrontierTrack] = []
    for sector, startups_in_sector in sector_buckets.items():
        if not startups_in_sector:
            continue

        hiring_count = 0
        open_roles_count = 0
        fresher_roles_count = 0
        skill_hits: dict[str, int] = {}
        role_candidates: list[tuple[int, FrontierRoleSample]] = []
        startup_items: list[FrontierStartupItem] = []

        for startup in startups_in_sector:
            if startup.is_hiring:
                hiring_count += 1
            linked = opps_by_startup.get(startup.id, [])
            open_roles_count += len(linked)

            best_score = 0
            sector_corpus = (
                f"{startup.name} {startup.focus_area or ''} {startup.description or ''}"
            ).lower()
            for opp in linked:
                opp_title_lower = opp.title.lower()
                is_fresher = (
                    opp.opportunity_type == "internship"
                    or any(
                        k in opp_title_lower
                        for k in ("intern", "fresher", "junior", "graduate", "trainee", "entry")
                    )
                )
                if is_fresher:
                    fresher_roles_count += 1

                opp_score = 0
                if profile is not None:
                    res = score_opportunity(profile, opp)
                    opp_score = res.score
                    best_score = max(best_score, opp_score)

                role_candidates.append(
                    (
                        opp_score,
                        FrontierRoleSample(
                            opportunity_id=opp.id,
                            title=opp.title,
                            startup_id=startup.id,
                            startup_name=startup.name,
                            opportunity_type=opp.opportunity_type,
                            experience_level="fresher" if is_fresher else "experienced",
                        ),
                    )
                )
                sector_corpus += f" {opp.title} {(opp.description or '')[:800]}".lower()

            for skill in HIGH_ROI_SKILLS:
                if _skill_in_text(skill, sector_corpus):
                    skill_hits[skill] = skill_hits.get(skill, 0) + 1

            startup_items.append(
                FrontierStartupItem(
                    id=startup.id,
                    name=startup.name,
                    focus_area=startup.focus_area,
                    funding_stage=startup.funding_stage,
                    location=startup.location,
                    website=startup.website,
                    careers_url=startup.careers_url,
                    is_hiring=startup.is_hiring,
                    open_roles_count=len(linked),
                    best_match_score=best_score,
                )
            )

        top_skills = [
            skill
            for skill, _ in sorted(
                skill_hits.items(), key=lambda kv: (-kv[1], kv[0])
            )[:5]
        ]
        if top_skills and user_skills_lower:
            overlap = sum(1 for sk in top_skills if sk.lower() in user_skills_lower)
            skill_fit = round((overlap / len(top_skills)) * 70)
        else:
            skill_fit = 0
        max_startup_fit = max((item.best_match_score for item in startup_items), default=0)
        your_fit_percent = min(100, max(skill_fit, max_startup_fit))

        role_candidates.sort(key=lambda pair: (-pair[0], pair[1].opportunity_id))
        sample_roles = [sample for _, sample in role_candidates[:4]]

        startup_items.sort(
            key=lambda item: (
                -item.best_match_score,
                -item.open_roles_count,
                -int(item.is_hiring),
                item.id,
            )
        )

        tracks.append(
            EngineeringFrontierTrack(
                sector=sector,
                tagline=FRONTIER_TAGLINES.get(sector, "High-growth engineering teams."),
                startup_count=len(startups_in_sector),
                hiring_startups_count=hiring_count,
                open_roles_count=open_roles_count,
                fresher_roles_count=fresher_roles_count,
                your_fit_percent=your_fit_percent,
                top_skills=top_skills,
                sample_roles=sample_roles,
                featured_startups=startup_items[:6],
            )
        )

    tracks.sort(key=lambda t: (-t.open_roles_count, -t.hiring_startups_count, -t.startup_count))
    return EngineeringFrontierResponse(
        total_startups=total_startups,
        total_open_roles=total_open_roles,
        tracks=tracks,
    )