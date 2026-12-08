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
            "User-Agent": "VedhaPath/1.0",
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


def sync_github_proof_of_work(
    db: Session,
    user_id: int,
    github_username: str,
    fetch_json: Callable[[str], object] = fetch_github_json,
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

    verified_skills: list[str] = []
    seen_lower: set[str] = set()
    for repo in own_repos:
        lang = repo.get("language")
        if isinstance(lang, str) and lang.strip() and lang.strip().lower() not in seen_lower:
            seen_lower.add(lang.strip().lower())
            verified_skills.append(lang.strip())
        for topic in repo.get("topics") or []:
            if isinstance(topic, str) and topic.strip() and topic.strip().lower() not in seen_lower:
                seen_lower.add(topic.strip().lower())
                verified_skills.append(topic.strip()[:40])
            if len(verified_skills) >= 20:
                break
        if len(verified_skills) >= 20:
            break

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
