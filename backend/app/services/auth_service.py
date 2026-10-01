from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.repositories.user_repository import get_user_by_email
from app.schemas.user import UserLogin


class InvalidCredentialsError(Exception):
    pass


def authenticate_user(
    db: Session,
    login_data: UserLogin,
):
    user = get_user_by_email(db, login_data.email)

    if not user:
        raise InvalidCredentialsError

    if not verify_password(login_data.password, user.password_hash):
        raise InvalidCredentialsError

    return user