from urllib.parse import quote_plus

from app.core.config import settings
from app.models.opportunity import Opportunity
from app.models.profile import Profile
from app.models.user import User
from app.schemas.backchannel import BackchannelResponse, BackchannelTarget


def _linkedin_search(company: str, role_keywords: str) -> str:
    query = quote_plus(f"{role_keywords} {company}")
    return f"https://www.linkedin.com/search/results/people/?keywords={query}"


def _pick_domain_keyword(title: str) -> str:
    lowered = title.lower()
    for kw, label in (
        ("mechanical", "Mechanical Engineering"),
        ("vlsi", "VLSI"),
        ("embedded", "Embedded Firmware"),
        ("robotics", "Robotics"),
        ("aerospace", "Aerospace"),
        ("civil", "Civil Engineering"),
        ("electrical", "Electrical Engineering"),
        ("data", "Data Science"),
        ("machine learning", "Machine Learning"),
        ("ai", "AI Engineering"),
        ("frontend", "Frontend Engineering"),
        ("backend", "Backend Engineering"),
    ):
        if kw in lowered:
            return label
    return "Engineering"


def build_backchannel_playbook(
    opportunity: Opportunity,
    user: User,
    profile: Profile | None,
) -> BackchannelResponse:
    company = opportunity.company_name
    domain = _pick_domain_keyword(opportunity.title)

    targets = [
        BackchannelTarget(
            role_title=f"{domain} Manager / Lead",
            why_reach_out="Direct hiring decision-maker who cares about real projects and problem-solving.",
            linkedin_search_url=_linkedin_search(company, f"Engineering Manager {domain}"),
        ),
        BackchannelTarget(
            role_title="University / Technical Recruiter",
            why_reach_out="Screens early-career & internship pipelines and can fast-track strong profiles.",
            linkedin_search_url=_linkedin_search(company, "Technical Recruiter University"),
        ),
        BackchannelTarget(
            role_title=f"{domain} Engineer (Referral)",
            why_reach_out="Engineers on the team can submit an internal referral with your project link.",
            linkedin_search_url=_linkedin_search(company, domain),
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
    top_skills_str = ", ".join(skills[:3]) if skills else domain

    if top_repo and top_repo.get("name") and top_repo.get("url"):
        proof_line = f"I built {top_repo['name']} ({top_repo['url']}) using {top_skills_str}."
    elif profile and profile.portfolio_url:
        proof_line = f"My engineering portfolio ({profile.portfolio_url}) showcases my work with {top_skills_str}."
    else:
        proof_line = f"I have hands-on project experience in {top_skills_str}."

    grad_note = (
        f" ({profile.education}, Class of {profile.graduation_year})"
        if profile and profile.education and profile.graduation_year
        else f" ({profile.education})"
        if profile and profile.education
        else ""
    )

    linkedin_dm = (
        f"Hi! I'm {user.full_name}{grad_note} and just applied for {opportunity.title} at {company}. "
        f"{proof_line} Would love to connect and share my work if your team is open to referrals."
    )[:300]

    cold_email_subject = f"{opportunity.title} at {company} — {user.full_name}"
    public_card_line = (
        f"\nProof-of-Work Card: {settings.app_base_url.rstrip('/')}/u/{profile.public_slug}"
        if profile and profile.is_public and profile.public_slug
        else ""
    )
    cold_email_body = (
        f"Hi,\n\n"
        f"I recently applied for the {opportunity.title} role at {company} and wanted to reach out directly. "
        f"I'm {user.full_name}{grad_note}. {proof_line}{public_card_line}\n\n"
        f"I'd be grateful for 5 minutes of your time or a referral if my background looks relevant.\n\n"
        f"Best,\n{user.full_name}"
    )

    return BackchannelResponse(
        opportunity_id=opportunity.id,
        company_name=company,
        targets=targets,
        linkedin_dm=linkedin_dm,
        cold_email_subject=cold_email_subject,
        cold_email_body=cold_email_body,
    )
