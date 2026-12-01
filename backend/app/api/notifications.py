from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.notification import (
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
)
from app.services.notification_service import (
    UnsubscribeTokenNotFoundError,
    get_or_create_preferences,
    unsubscribe_by_token,
    update_preferences,
)

router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
)


@router.get("/preferences", response_model=NotificationPreferenceResponse)
def read_my_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_or_create_preferences(db, current_user.id)


@router.put("/preferences", response_model=NotificationPreferenceResponse)
def update_my_notification_preferences(
    data: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return update_preferences(db, current_user.id, data)


@router.get("/unsubscribe")
def unsubscribe(
    token: str = Query(min_length=1),
    db: Session = Depends(get_db),
):
    try:
        unsubscribe_by_token(db, token)
    except UnsubscribeTokenNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid unsubscribe token",
        )
    return {"detail": "You have been unsubscribed from Project Atlas digests."}
