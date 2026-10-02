from sqlalchemy.orm import Session

from app.models.profile import Profile
from app.repositories.profile_repository import (
    create_profile,
    get_profile_by_user_id,
    update_profile,
)
from app.schemas.profile import ProfileUpdate


class ProfileNotFoundError(Exception):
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
    profile = get_profile_by_user_id(db, user_id)

    if profile is None:
        return create_profile(db, user_id, profile_data)

    return update_profile(db, profile, profile_data)