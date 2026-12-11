from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile import Profile
from app.models.user import User
from app.repositories.profile_repository import (
    create_profile,
    get_profile_by_user_id,
    update_profile,
)
from app.schemas.profile import ProfileUpdate, PublicProfileResponse


class ProfileNotFoundError(Exception):
    pass


class DuplicatePublicSlugError(Exception):
    pass


def get_user_profile(db: Session, user_id: int) -> Profile:
    profile = get_profile_by_user_id(db, user_id)

    if profile is None:
        raise ProfileNotFoundError

    return profile


def save_user_profile(
    db: Session,
    user_id: int,
    profile_data: ProfileUpdate,
) -> Profile:
    if profile_data.public_slug:
        conflict = db.scalar(
            select(Profile).where(
                Profile.public_slug == profile_data.public_slug,
                Profile.user_id != user_id,
            )
        )
        if conflict is not None:
            raise DuplicatePublicSlugError("That public handle is already taken.")

    profile = get_profile_by_user_id(db, user_id)

    if profile is None:
        return create_profile(db, user_id, profile_data)

    return update_profile(db, profile, profile_data)


def get_public_profile_by_slug(db: Session, slug: str) -> PublicProfileResponse:
    cleaned = slug.strip().lower()
    row = db.execute(
        select(Profile, User)
        .join(User, User.id == Profile.user_id)
        .where(Profile.public_slug == cleaned, Profile.is_public.is_(True))
    ).first()
    if row is None:
        raise ProfileNotFoundError

    profile, user = row
    return PublicProfileResponse(
        full_name=user.full_name,
        headline=profile.headline,
        education=profile.education,
        graduation_year=profile.graduation_year,
        location=profile.location,
        target_roles=profile.target_roles or [],
        skills=profile.skills or [],
        verified_skills=profile.verified_skills or [],
        github_username=profile.github_username,
        portfolio_url=profile.portfolio_url,
        proof_of_work_summary=profile.proof_of_work_summary,
        public_slug=profile.public_slug or cleaned,
    )