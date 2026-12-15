from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.rate_limit import rate_limit_auth
from app.database.connection import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse, UserUpdate
from app.services.account_token_service import (
    get_notification_sender,
    send_verification_email,
)
from app.services.notification_sender import NotificationSender
from app.services.user_service import (
    UserAlreadyExistsError,
    create_new_user,
)


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


@router.post(
    "/",
    response_model=UserResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    sender: NotificationSender = Depends(get_notification_sender),
):
    try:
        user = create_new_user(db, user_data)
    except UserAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    send_verification_email(db, user, sender)
    return user

@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    ):
    return current_user


@router.patch("/me", response_model=UserResponse)
def update_my_user(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.full_name = user_data.full_name
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return current_user