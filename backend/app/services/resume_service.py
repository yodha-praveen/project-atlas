from datetime import datetime, timezone
import io
import json
import logging
import os
import re

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models.profile import Profile
from app.repositories.profile_repository import get_profile_by_user_id
from app.schemas.profile import (
    InferTargetRolesResponse,
    ResumeSuggestedProfile,
    ResumeUploadResponse,
)
from app.services.ai_client import AIClient, AIProviderError, AIUnavailableError
from app.services.profile_service import ProfileNotFoundError

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 20
MAX_RESUME_CHARS = 20_000
MAX_RESUME_PROMPT_CHARS = 12_000

logger = logging.getLogger(__name__)

RESUME_PARSE_INSTRUCTIONS = """Extract structured career profile details from the candidate's resume text.
Return ONLY a single valid JSON object with these exact keys:
- "headline": string or null (concise 1-line summary under 160 chars, e.g. "B.Tech Mechanical Engineering student | CAD & FEA")
- "target_roles": list of up to 8 relevant engineering or tech job role titles
- "skills": list of up to 25 concrete technical tools, languages, frameworks, or engineering skills
- "location": string or null (city, state, or country if mentioned)
- "education": string or null (degree and branch/stream, e.g. "B.Tech in Electronics and Communication Engineering")
- "graduation_year": integer between 2000 and 2100, or null

Do not invent skills or degrees not supported by the resume."""


class InvalidResumeError(Exception):
    pass


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def extract_text_from_pdf(file_bytes: bytes) -> str:
    if not file_bytes:
        raise InvalidResumeError("Uploaded file is empty.")
    if len(file_bytes) > MAX_PDF_BYTES:
        raise InvalidResumeError("PDF file must be 5 MB or smaller.")
    if not file_bytes.lstrip().startswith(b"%PDF"):
        raise InvalidResumeError("Please upload a valid PDF file.")

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except (PdfReadError, Exception) as exc:
        raise InvalidResumeError("Could not read PDF file.") from exc

    pages: list[str] = []
    for page in reader.pages[:MAX_PDF_PAGES]:
        text = page.extract_text() or ""
        if text.strip():
            pages.append(text.strip())

    combined = "\n\n".join(pages)
    combined = re.sub(r"[ \t]+", " ", combined)
    combined = re.sub(r"\n{3,}", "\n\n", combined).strip()

    if len(combined) < 30:
        raise InvalidResumeError(
            "Could not extract readable text from this PDF. "
            "If it is a scanned image, please upload a text-based PDF."
        )

    return combined[:MAX_RESUME_CHARS]


def _clean_str_list(value: object, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in value:
        if not isinstance(item, str):
            continue
        text = item.strip()[:80]
        if text and text.lower() not in seen:
            seen.add(text.lower())
            cleaned.append(text)
            if len(cleaned) >= limit:
                break
    return cleaned


KNOWN_RESUME_SKILLS: tuple[str, ...] = (
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "C++",
    "C",
    "C#",
    "Go",
    "Rust",
    "SQL",
    "React",
    "Next.js",
    "Angular",
    "Vue",
    "HTML",
    "CSS",
    "Tailwind CSS",
    "Node.js",
    "Express",
    "FastAPI",
    "Django",
    "Flask",
    "Spring Boot",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "GraphQL",
    "Kafka",
    "Docker",
    "Kubernetes",
    "Terraform",
    "AWS",
    "GCP",
    "Azure",
    "Linux",
    "Git",
    "PyTorch",
    "TensorFlow",
    "Scikit-Learn",
    "Pandas",
    "NumPy",
    "LLM",
    "LangChain",
    "RAG",
    "NLP",
    "OpenCV",
    "Spark",
    "Airflow",
    "Snowflake",
    "dbt",
    "Flutter",
    "React Native",
    "Swift",
    "Kotlin",
    "Android",
    "iOS",
    "Selenium",
    "Playwright",
    "Cypress",
    "Pytest",
    "Embedded C",
    "RTOS",
    "STM32",
    "ESP32",
    "Arduino",
    "CAN",
    "Verilog",
    "SystemVerilog",
    "FPGA",
    "VLSI",
    "ROS2",
    "ROS",
    "SolidWorks",
    "AutoCAD",
    "CATIA",
    "ANSYS",
    "MATLAB",
    "Simulink",
    "Cybersecurity",
)

SKILL_ROLE_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("python", "java", "c++", "go", "rust", "c#", "typescript", "javascript"),
        ("Software Engineer", "Software Development Engineer (SDE)"),
    ),
    (
        ("fastapi", "django", "flask", "spring boot", "node.js", "express", "postgresql", "mysql", "mongodb", "redis", "kafka", "graphql"),
        ("Backend Engineer", "Software Engineer"),
    ),
    (
        ("react", "next.js", "angular", "vue", "html", "css", "tailwind css", "tailwind"),
        ("Frontend Engineer",),
    ),
    (
        ("docker", "kubernetes", "terraform", "aws", "gcp", "azure", "linux", "ci/cd"),
        ("DevOps Engineer", "Cloud Engineer", "Platform Engineer"),
    ),
    (
        ("pytorch", "tensorflow", "scikit-learn", "llm", "langchain", "rag", "nlp", "opencv"),
        ("AI Engineer", "ML Engineer"),
    ),
    (
        ("pandas", "numpy", "sql", "scikit-learn", "tableau", "power bi"),
        ("Data Analyst", "Data Scientist"),
    ),
    (
        ("spark", "airflow", "snowflake", "dbt", "etl", "bigquery", "hadoop"),
        ("Data Engineer",),
    ),
    (
        ("flutter", "react native", "swift", "kotlin", "android", "ios"),
        ("Mobile App Developer",),
    ),
    (
        ("selenium", "playwright", "cypress", "pytest"),
        ("QA / Test Engineer",),
    ),
    (
        ("embedded c", "rtos", "stm32", "esp32", "arduino", "can", "firmware", "microcontroller"),
        ("Embedded Systems Engineer", "Firmware Engineer", "IoT Engineer"),
    ),
    (
        ("verilog", "systemverilog", "fpga", "vlsi", "rtl", "uvm", "asic"),
        ("VLSI Design Engineer", "RTL Design Engineer", "Verification Engineer"),
    ),
    (
        ("ros2", "ros", "robotics", "mechatronics"),
        ("Robotics Engineer",),
    ),
    (
        ("solidworks", "autocad", "catia", "ansys", "fea", "cfd"),
        ("Mechanical Engineer", "CAD Engineer"),
    ),
    (
        ("cybersecurity", "owasp", "penetration testing", "network security"),
        ("Security Engineer",),
    ),
)


def _skill_present(skill: str, text_lower: str) -> bool:
    pattern = rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])"
    return re.search(pattern, text_lower) is not None


def extract_skills_from_resume_text(resume_text: str) -> list[str]:
    text_lower = (resume_text or "").lower()
    if not text_lower.strip():
        return []
    found = [skill for skill in KNOWN_RESUME_SKILLS if _skill_present(skill, text_lower)]
    return _clean_str_list(found, 25)


def infer_target_roles_from_skills(
    skills: list[str],
    resume_text: str | None = None,
    limit: int = 12,
) -> list[str]:
    combined_skills = list(skills)
    if resume_text:
        combined_skills.extend(extract_skills_from_resume_text(resume_text))
    skills_lower = {s.strip().lower() for s in combined_skills if s and s.strip()}
    if not skills_lower:
        return []

    inferred: list[str] = []
    has_frontend = any(
        s in skills_lower for s in ("react", "next.js", "angular", "vue", "html", "css", "tailwind css", "tailwind")
    )
    has_backend = any(
        s in skills_lower
        for s in ("fastapi", "django", "flask", "spring boot", "node.js", "express", "postgresql", "mysql", "mongodb", "redis", "graphql")
    )

    for triggers, roles in SKILL_ROLE_RULES:
        if any(t in skills_lower for t in triggers):
            inferred.extend(roles)

    if has_frontend and has_backend:
        inferred.append("Full Stack Engineer")

    return _clean_str_list(inferred, limit)


def parse_profile_from_resume(
    resume_text: str,
    client: AIClient,
) -> ResumeSuggestedProfile:
    raw = client.generate(RESUME_PARSE_INSTRUCTIONS, resume_text[:MAX_RESUME_PROMPT_CHARS])
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("AI response contained no JSON object.")

    data = json.loads(raw[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("AI response JSON was not an object.")

    grad_year = data.get("graduation_year")
    if isinstance(grad_year, str) and grad_year.strip().isdigit():
        grad_year = int(grad_year.strip())
    if not isinstance(grad_year, int) or not (2000 <= grad_year <= 2100):
        grad_year = None

    headline = data.get("headline")
    headline = headline.strip()[:255] if isinstance(headline, str) and headline.strip() else None

    location = data.get("location")
    location = location.strip()[:255] if isinstance(location, str) and location.strip() else None

    education = data.get("education")
    education = education.strip()[:255] if isinstance(education, str) and education.strip() else None

    return ResumeSuggestedProfile(
        headline=headline,
        target_roles=_clean_str_list(data.get("target_roles"), 8),
        skills=_clean_str_list(data.get("skills"), 25),
        location=location,
        education=education,
        graduation_year=grad_year,
    )


def upload_user_resume(
    db: Session,
    user_id: int,
    filename: str | None,
    file_bytes: bytes,
    client: AIClient,
) -> ResumeUploadResponse:
    resume_text = extract_text_from_pdf(file_bytes)
    safe_name = os.path.basename((filename or "resume.pdf").strip())[:255] or "resume.pdf"
    now = utc_now()

    profile = get_profile_by_user_id(db, user_id)
    if profile is None:
        profile = Profile(
            user_id=user_id,
            target_roles=[],
            skills=[],
            resume_text=resume_text,
            resume_filename=safe_name,
            resume_updated_at=now,
        )
        db.add(profile)
    else:
        profile.resume_text = resume_text
        profile.resume_filename = safe_name
        profile.resume_updated_at = now

    db.commit()
    db.refresh(profile)

    suggested: ResumeSuggestedProfile | None = None
    ai_warning: str | None = None
    fallback_skills = extract_skills_from_resume_text(resume_text)
    try:
        suggested = parse_profile_from_resume(resume_text, client)
        merged_skills = _clean_str_list([*suggested.skills, *fallback_skills], 25)
        inferred_roles = infer_target_roles_from_skills(merged_skills, resume_text)
        suggested.skills = merged_skills
        suggested.target_roles = _clean_str_list(
            [*suggested.target_roles, *inferred_roles], 12
        )
    except AIUnavailableError:
        ai_warning = "Resume saved. AI is not configured, so skills and target roles were auto-detected from your resume."
    except (AIProviderError, ValueError, json.JSONDecodeError, ValidationError) as exc:
        logger.warning("Resume auto-fill failed: %s: %s", type(exc).__name__, exc)
        ai_warning = "Resume saved. AI was busy, so skills and target roles were auto-detected from your resume."

    if suggested is None and fallback_skills:
        inferred_roles = infer_target_roles_from_skills(fallback_skills, resume_text)
        suggested = ResumeSuggestedProfile(
            target_roles=inferred_roles,
            skills=fallback_skills,
        )

    return ResumeUploadResponse(
        resume_filename=safe_name,
        resume_updated_at=now,
        extracted_chars=len(resume_text),
        suggested_profile=suggested,
        ai_warning=ai_warning,
    )


def infer_profile_target_roles_from_resume(
    db: Session,
    user_id: int,
    extra_skills: list[str] | None = None,
) -> InferTargetRolesResponse:
    profile = get_profile_by_user_id(db, user_id)
    if profile is None:
        raise ProfileNotFoundError

    resume_skills = (
        extract_skills_from_resume_text(profile.resume_text)
        if profile.resume_text
        else []
    )
    combined_skills = _clean_str_list(
        [
            *(extra_skills or []),
            *(profile.skills or []),
            *(getattr(profile, "verified_skills", None) or []),
            *resume_skills,
        ],
        30,
    )
    inferred_roles = infer_target_roles_from_skills(
        combined_skills, profile.resume_text
    )
    return InferTargetRolesResponse(
        target_roles=inferred_roles,
        detected_skills=combined_skills,
    )


def delete_user_resume(db: Session, user_id: int) -> Profile:
    profile = get_profile_by_user_id(db, user_id)
    if profile is None:
        raise ProfileNotFoundError

    profile.resume_text = None
    profile.resume_filename = None
    profile.resume_updated_at = None
    db.commit()
    db.refresh(profile)
    return profile
