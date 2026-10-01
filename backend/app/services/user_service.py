from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.repositories.user_repository import create_user, get_user_by_email
from app.schemas.user import UserCreate

class UserAlreadyExistsError(Exception):
    pass

def create_new_user(db: Session, user_data: UserCreate):
    existing_user = get_user_by_email(db, user_data.email)

    if existing_user:
        raise UserAlreadyExistsError

    password_hash = hash_password(user_data.password)
    
    return create_user(
        db,
        user_data, password_hash,)

