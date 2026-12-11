from datetime import datetime, timezone
import json
import re
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sqlalchemy.orm import Session

from app.models.profile import Profile
from app.repositories.profile_repository import get_profile_by_user_id

GITHUB_USERNAME_RE = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$")
MAX_VERIFIED_SKILLS = 30

KNOWN_REPO_SKILLS: tuple[tuple[str, str], ...] = (
    ("fastapi", "FastAPI"),
    ("django", "Django"),
    ("flask", "Flask"),
    ("react", "React"),
    ("next.js", "Next.js"),
    ("nextjs", "Next.js"),
    ("node.js", "Node.js"),
    ("nodejs", "Node.js"),
    ("express", "Express"),
    ("vite", "Vite"),
    ("tailwind", "Tailwind CSS"),
    ("postgresql", "PostgreSQL"),
    ("postgres", "PostgreSQL"),
    ("mysql", "MySQL"),
    ("mongodb", "MongoDB"),
    ("redis", "Redis"),
    ("sqlite", "SQLite"),
    ("sqlalchemy", "SQLAlchemy"),
    ("alembic", "Alembic"),
    ("docker", "Docker"),
    ("kubernetes", "Kubernetes"),
    ("aws", "AWS"),
    ("ec2", "AWS EC2"),
    ("github actions", "GitHub Actions"),
    ("ci/cd", "CI/CD"),
    ("linux", "Linux"),
    ("pytorch", "PyTorch"),
    ("tensorflow", "TensorFlow"),
    ("scikit-learn", "scikit-learn"),
    ("pandas", "Pandas"),
    ("numpy", "NumPy"),
    ("opencv", "OpenCV"),
    ("langchain", "LangChain"),
    ("gemini", "Gemini API"),
    ("openai", "OpenAI API"),
    ("graphql", "GraphQL"),
    ("rest api", "REST API"),
    ("pytest", "pytest"),
    ("vitest", "Vitest"),
    ("ros2", "ROS2"),
    ("ros", "ROS"),
    ("arduino", "Arduino"),
    ("esp32", "ESP32"),
    ("stm32", "STM32"),
    ("raspberry pi", "Raspberry Pi"),
    ("rtos", "RTOS"),
    ("verilog", "Verilog"),
    ("vhdl", "VHDL"),
    ("fpga", "FPGA"),
    ("kicad", "KiCad"),
    ("pcb", "PCB Design"),
    ("matlab", "MATLAB"),
    ("simulink", "Simulink"),
    ("solidworks", "SolidWorks"),
    ("autocad", "AutoCAD"),
    ("ansys", "ANSYS"),
    ("fea", "FEA"),
    ("cfd", "CFD"),
    ("cad", "CAD"),
)


class InvalidGitHubUsernameError(Exception):
    pass


class GitHubUserNotFoundError(Exception):
    pass


class GitHubSyncError(Exception):
    pass


def fetch_github_json(url: str) -> object:
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "KinetRole/1.0",
        },
    )
    try:
        with urlopen(request, timeout=10.0) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            raise GitHubUserNotFoundError("GitHub user not found.") from None
        raise GitHubSyncError(f"GitHub API returned HTTP {exc.code}") from None
    except (URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        raise GitHubSyncError("Could not reach GitHub API.") from exc


def get_github_fetcher() -> Callable[[str], object]:
    return fetch_github_json


def fetch_github_text(url: str) -> str:
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github.raw+json",
            "User-Agent": "KinetRole/1.0",
        },
    )
    try:
        with urlopen(request, timeout=6.0) as response:
            return response.read().decode("utf-8", errors="ignore")
    except (HTTPError, URLError, TimeoutError, OSError):
        return ""


def _add_skill(skills: list[str], seen_lower: set[str], candidate: str) -> None:
    cleaned = candidate.strip()[:40]
    if not cleaned or cleaned.lower() in seen_lower or len(skills) >= MAX_VERIFIED_SKILLS:
        return
    seen_lower.add(cleaned.lower())
    skills.append(cleaned)


def _extract_skills_from_text(text: str, skills: list[str], seen_lower: set[str]) -> None:
    lowered = text.lower()
    for pattern, canonical in KNOWN_REPO_SKILLS:
        if re.search(rf"(?<![a-z0-9]){re.escape(pattern)}(?![a-z0-9])", lowered):
            _add_skill(skills, seen_lower, canonical)


def sync_github_proof_of_work(
    db: Session,
    user_id: int,
    github_username: str,
    fetch_json: Callable[[str], object] = fetch_github_json,
    fetch_text: Callable[[str], str] | None = None,
) -> Profile:
    username = github_username.strip().lstrip("@")
    if not GITHUB_USERNAME_RE.match(username):
        raise InvalidGitHubUsernameError("Enter a valid GitHub username.")

    url = f"https://api.github.com/users/{username}/repos?sort=updated&per_page=20"
    payload = fetch_json(url)
    if not isinstance(payload, list):
        raise GitHubSyncError("Unexpected GitHub API response.")

    own_repos = [repo for repo in payload if isinstance(repo, dict) and not repo.get("fork")]
    own_repos.sort(
        key=lambda r: (int(r.get("stargazers_count") or 0), str(r.get("pushed_at") or "")),
        reverse=True,
    )

    if fetch_text is None:
        fetch_text = fetch_github_text if fetch_json is fetch_github_json else (lambda _u: "")

    verified_skills: list[str] = []
    seen_lower: set[str] = set()
    for idx, repo in enumerate(own_repos):
        lang = repo.get("language")
        if isinstance(lang, str):
            _add_skill(verified_skills, seen_lower, lang)
        for topic in repo.get("topics") or []:
            if isinstance(topic, str):
                _add_skill(verified_skills, seen_lower, topic)

        name_and_desc = f"{repo.get('name') or ''} {repo.get('description') or ''}"
        _extract_skills_from_text(name_and_desc, verified_skills, seen_lower)

        if idx < 6 and repo.get("name"):
            repo_name = str(repo["name"])
            langs_url = repo.get("languages_url") or f"https://api.github.com/repos/{username}/{repo_name}/languages"
            try:
                langs_payload = fetch_json(str(langs_url))
                if isinstance(langs_payload, dict):
                    for extra_lang in langs_payload.keys():
                        if isinstance(extra_lang, str):
                            _add_skill(verified_skills, seen_lower, extra_lang)
            except (GitHubSyncError, GitHubUserNotFoundError):
                pass

            readme_text = fetch_text(f"https://api.github.com/repos/{username}/{repo_name}/readme")
            if readme_text:
                _extract_skills_from_text(readme_text[:15_000], verified_skills, seen_lower)

    top_repos = [
        {
            "name": str(repo.get("name") or ""),
            "url": str(repo.get("html_url") or ""),
            "description": (str(repo.get("description") or "").strip()[:200] or None),
            "language": repo.get("language"),
            "stars": int(repo.get("stargazers_count") or 0),
        }
        for repo in own_repos[:6]
        if repo.get("name") and repo.get("html_url")
    ]

    summary = {
        "synced_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "repo_count": len(own_repos),
        "top_repos": top_repos,
    }

    profile = get_profile_by_user_id(db, user_id)
    if profile is None:
        profile = Profile(
            user_id=user_id,
            target_roles=[],
            skills=[],
            github_username=username,
            verified_skills=verified_skills,
            proof_of_work_summary=summary,
        )
        db.add(profile)
    else:
        profile.github_username = username
        profile.verified_skills = verified_skills
        profile.proof_of_work_summary = summary

    db.commit()
    db.refresh(profile)
    return profile
