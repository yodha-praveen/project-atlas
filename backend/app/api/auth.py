from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import ValidationError

from app.api.dependencies import get_current_user
from app.core.rate_limit import rate_limit_auth
from app.database.connection import get_db
from app.models.user import User
from app.schemas.user import (
    ForgotPasswordRequest,
    MessageResponse,
    RefreshTokenRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserLogin,
    VerifyEmailRequest,
)
from app.services.account_token_service import (
    InvalidActionTokenError,
    get_notification_sender,
    request_password_reset,
    reset_password_with_token,
    send_verification_email,
    verify_email_with_token,
)
from app.services.auth_service import (
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    UnverifiedEmailError,
    authenticate_user,
    issue_token_pair,
    logout_refresh_token,
    rotate_refresh_token,
)
from app.services.notification_sender import NotificationSender


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def login(
    login_data: UserLogin,
    db: Session = Depends(get_db),
):
    try:
        user = authenticate_user(db, login_data)
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    except UnverifiedEmailError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email before logging in.",
        )

    return issue_token_pair(db, user.id)

@router.post(
    "/token",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def login_with_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password",
    )

    try:
        login_data = UserLogin(
            email=form_data.username,
            password=form_data.password,
        )
        user = authenticate_user(db, login_data)
    except (ValidationError, InvalidCredentialsError):
        raise invalid_credentials

    return issue_token_pair(db, user.id)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def refresh_tokens(
    body: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    try:
        return rotate_refresh_token(db, body.refresh_token)
    except InvalidRefreshTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    body: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    logout_refresh_token(db, body.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def forgot_password(
    body: ForgotPasswordRequest,
    db: Session = Depends(get_db),
    sender: NotificationSender = Depends(get_notification_sender),
):
    request_password_reset(db, body.email, sender)
    return MessageResponse(
        detail="If an account exists for that email, a password reset link has been sent."
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def reset_password(
    body: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    try:
        reset_password_with_token(db, body.token, body.new_password)
    except InvalidActionTokenError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )
    return MessageResponse(detail="Password has been reset. You can now sign in.")


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def verify_email(
    body: VerifyEmailRequest,
    db: Session = Depends(get_db),
):
    try:
        verify_email_with_token(db, body.token)
    except InvalidActionTokenError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token.",
        )
    return MessageResponse(detail="Email verified successfully.")


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def resend_verification(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    sender: NotificationSender = Depends(get_notification_sender),
):
    if current_user.is_verified:
        return MessageResponse(detail="Your email is already verified.")
    send_verification_email(db, current_user, sender)
    return MessageResponse(detail="Verification email sent.")