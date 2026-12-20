from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.notification import (
    NotificationFeedResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationTestResponse,
)
from app.services.notification_sender import (
    NotificationDeliveryError,
    NotificationSender,
    StdlibNotificationSender,
)
from app.services.notification_service import (
    UnsubscribeTokenNotFoundError,
    get_notification_feed,
    get_or_create_preferences,
    send_test_notification,
    unsubscribe_by_token,
    update_preferences,
)

def get_notification_sender() -> NotificationSender:
    return StdlibNotificationSender()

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


@router.get("/feed", response_model=NotificationFeedResponse)
def read_my_notification_feed(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_notification_feed(db, current_user)


@router.post("/test", response_model=NotificationTestResponse)
def send_my_test_notification(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    sender: NotificationSender = Depends(get_notification_sender),
):
    try:
        return send_test_notification(db, current_user, sender)
    except NotificationDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )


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
    return {"detail": "You have been unsubscribed from KinetRole digests."}
