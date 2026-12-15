from urllib.parse import quote_plus

from app.core.config import settings
from app.models.opportunity import Opportunity
from app.models.profile import Profile
from app.models.user import User
from app.schemas.backchannel import BackchannelResponse, BackchannelTarget


def _extract_city(location: str | None) -> str:
    if not location:
        return ""
    first = location.split(",")[0].split(";")[0].strip()
    if not first or first.lower() in ("remote", "india", "united states", "hybrid"):
        return ""
    return first


def _linkedin_search(company: str, boolean_roles: str, city: str = "") -> str:
    city_clause = f' AND "{city}"' if city else ""
    query = f'"{company}" AND ({boolean_roles}){city_clause}'
    return (
        "https://www.linkedin.com/search/results/people/"
        f"?keywords={quote_plus(query)}&origin=FACETED_SEARCH"
    )


def _xray_search(company: str, boolean_roles: str, city: str = "") -> str:
    city_clause = f' "{city}"' if city else ""
    query = f'site:linkedin.com/in "{company}" ({boolean_roles}){city_clause}'
    return f"https://www.google.com/search?q={quote_plus(query)}"


def _pick_domain_keyword(title: str) -> str:
    lowered = title.lower()
    for kw, label in (
        ("mechanical", "Mechanical Engineering"),
        ("vlsi", "VLSI"),
        ("embedded", "Embedded Firmware"),
        ("firmware", "Firmware Engineering"),
        ("robotics", "Robotics"),
        ("aerospace", "Aerospace"),
        ("civil", "Civil Engineering"),
        ("electrical", "Electrical Engineering"),
        ("data", "Data Science"),
        ("machine learning", "Machine Learning"),
        ("ai", "AI Engineering"),
        ("frontend", "Frontend Engineering"),
        ("backend", "Backend Engineering"),
        ("full stack", "Full Stack Engineering"),
    ):
        if kw in lowered:
            return label
    return "Software Engineering"


def _fit_linkedin_dm(
    full_name: str,
    role_title: str,
    company: str,
    repo_name: str | None,
    skills_str: str,
) -> str:
    candidates = []
    if repo_name:
        candidates.append(
            f"Hi [Name], I'm {full_name}. I applied for {role_title} at {company} "
            f"and built {repo_name} ({skills_str}). Would love to connect and share my work!"
        )
    candidates.append(
        f"Hi [Name], I'm {full_name}. Applied for {role_title} at {company} "
        f"with hands-on work in {skills_str}. Would value connecting!"
    )
    candidates.append(
        f"Hi [Name], I'm {full_name}—applied for {role_title} at {company} ({skills_str}). Would love to connect!"
    )
    for msg in candidates:
        if len(msg) <= 300:
            return msg
    return candidates[-1][:297].rstrip() + "..."


def build_backchannel_playbook(
    opportunity: Opportunity,
    user: User,
    profile: Profile | None,
) -> BackchannelResponse:
    company = opportunity.company_name
    domain = _pick_domain_keyword(opportunity.title)
    city = _extract_city(opportunity.location)

    manager_terms = f'"Engineering Manager" OR "Tech Lead" OR "Head of Engineering" OR "{domain} Lead"'
    recruiter_terms = '"Technical Recruiter" OR "Talent Acquisition" OR "Campus Recruiter" OR "University Recruiting"'
    peer_terms = f'"{domain}" AND ("Engineer" OR "Developer" OR "Senior")'

    targets = [
        BackchannelTarget(
            role_title=f"{domain} Hiring Manager / Lead",
            why_reach_out=(
                "Direct technical decision-maker who evaluates GitHub projects, "
                "domain depth, and engineering problem-solving."
            ),
            linkedin_search_url=_linkedin_search(company, manager_terms, city),
            xray_search_url=_xray_search(company, manager_terms, city),
        ),
        BackchannelTarget(
            role_title="Technical / University Recruiter",
            why_reach_out=(
                "Owns early-career, internship, and engineering pipelines and can "
                "fast-track strong applications for review."
            ),
            linkedin_search_url=_linkedin_search(company, recruiter_terms),
            xray_search_url=_xray_search(company, recruiter_terms),
        ),
        BackchannelTarget(
            role_title=f"{domain} Engineer (Team Referral)",
            why_reach_out=(
                "Current team engineers can submit an internal referral link with "
                "your Proof-of-Work card attached."
            ),
            linkedin_search_url=_linkedin_search(company, peer_terms, city),
            xray_search_url=_xray_search(company, peer_terms, city),
        ),
    ]

    top_repo = None
    if profile and isinstance(profile.proof_of_work_summary, dict):
        repos = profile.proof_of_work_summary.get("top_repos") or []
        if repos and isinstance(repos[0], dict):
            top_repo = repos[0]

    skills = [
        *(profile.skills if profile and profile.skills else []),
        *(profile.verified_skills if profile and profile.verified_skills else []),
    ]
    deduped_skills = list(dict.fromkeys(s.strip() for s in skills if s and s.strip()))
    top_skills_str = ", ".join(deduped_skills[:4]) if deduped_skills else domain

    repo_name = top_repo.get("name") if top_repo else None
    repo_url = top_repo.get("url") if top_repo else None
    repo_desc = (top_repo.get("description") or "").strip() if top_repo else ""

    if repo_name and repo_url:
        desc_clause = f" ({repo_desc})" if repo_desc else ""
        proof_line = (
            f"Specifically, I built {repo_name}{desc_clause} using {top_skills_str}: {repo_url}"
        )
    elif profile and profile.portfolio_url:
        proof_line = (
            f"My engineering portfolio highlights my hands-on work in {top_skills_str}: "
            f"{profile.portfolio_url}"
        )
    else:
        proof_line = (
            f"I have built hands-on engineering projects using {top_skills_str}."
        )

    grad_note = (
        f" ({profile.education}, Class of {profile.graduation_year})"
        if profile and profile.education and profile.graduation_year
        else f" ({profile.education})"
        if profile and profile.education
        else ""
    )

    linkedin_dm = _fit_linkedin_dm(
        user.full_name,
        opportunity.title,
        company,
        repo_name,
        ", ".join(deduped_skills[:3]) if deduped_skills else domain,
    )

    cold_email_subject = f"Application & Referral Inquiry: {opportunity.title} at {company} — {user.full_name}"
    links_lines = []
    if profile and profile.is_public and profile.public_slug:
        links_lines.append(
            f"- Verified Proof-of-Work Card: {settings.app_base_url.rstrip('/')}/u/{profile.public_slug}"
        )
    if profile and profile.github_username:
        links_lines.append(f"- GitHub: https://github.com/{profile.github_username}")
    if profile and profile.portfolio_url:
        links_lines.append(f"- Portfolio: {profile.portfolio_url}")
    links_block = ("\n" + "\n".join(links_lines)) if links_lines else ""

    cold_email_body = (
        f"Hi [Hiring Manager / Recruiter Name],\n\n"
        f"I recently applied for the {opportunity.title} position at {company} and wanted to "
        f"reach out directly because {company}'s work in {domain} aligns closely with my background.\n\n"
        f"I am {user.full_name}{grad_note}, focused on {top_skills_str}. "
        f"{proof_line}{links_block}\n\n"
        f"If my background aligns with what your team is looking for, I would be grateful for a brief "
        f"10-minute conversation or consideration for an internal referral. Thank you for your time!\n\n"
        f"Best regards,\n"
        f"{user.full_name}\n"
        f"{user.email}"
    )

    return BackchannelResponse(
        opportunity_id=opportunity.id,
        company_name=company,
        targets=targets,
        linkedin_dm=linkedin_dm,
        cold_email_subject=cold_email_subject,
        cold_email_body=cold_email_body,
    )
