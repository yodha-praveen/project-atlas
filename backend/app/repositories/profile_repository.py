from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile import Profile
from app.schemas.profile import ProfileUpdate


def get_profile_by_user_id(db: Session, user_id: int) -> Profile | None:
    statement = select(Profile).where(Profile.user_id == user_id)
    return db.scalar(statement)


def create_profile(
    db: Session,
    user_id: int,
    profile_data: ProfileUpdate,
) -> Profile:
    profile = Profile(user_id=user_id, **profile_data.model_dump())

    db.add(profile)
    db.commit()
    db.refresh(profile)

    return profile


def update_profile(
    db: Session,
    profile: Profile,
    profile_data: ProfileUpdate,
) -> Profile:
    for field, value in profile_data.model_dump().items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)

    return profile