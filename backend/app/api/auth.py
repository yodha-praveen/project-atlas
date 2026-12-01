from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import ValidationError

from app.core.rate_limit import rate_limit_auth
from app.database.connection import get_db
from app.schemas.user import RefreshTokenRequest, TokenResponse, UserLogin
from app.services.auth_service import (
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    authenticate_user,
    issue_token_pair,
    logout_refresh_token,
    rotate_refresh_token,
)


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