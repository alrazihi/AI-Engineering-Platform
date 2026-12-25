"""
Authentication routes.
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from app.middleware.rate_limit import RateLimiter

from app.core.config import settings
from app.db.database import get_db_session
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    TokenResponse,
    RefreshRequest,
    PasswordResetRequest,
    PasswordResetConfirm,
    EmailVerificationRequest,
    MFASetupResponse,
    MFAVerifyRequest,
    OAuth2AuthorizeResponse,
    User as UserSchema,
)
from app.services.auth import AuthService
from app.services.users import UserService
from app.api.deps import get_current_user, get_refresh_token
from app.models.models import User

router = APIRouter()

# Strict rate limiter for login attempts: 5 per minute per IP
login_rate_limiter = RateLimiter(rate=5, window_seconds=60, block_duration_seconds=900)


@router.post("/register", response_model=UserSchema, status_code=status.HTTP_201_CREATED)
async def register(
    request_body: RegisterRequest,
    db: AsyncSession = Depends(get_db_session),
):
    """Register a new user."""
    auth_service = AuthService(db)
    try:
        user = await auth_service.register(
            email=request_body.email,
            username=request_body.username,
            password=request_body.password,
            full_name=request_body.full_name,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    response: Response,
    request_body: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
):
    """Login with email and password."""
    # Strict rate limiting for login
    client_ip = request.client.host if request.client else "unknown"
    if not await login_rate_limiter.allow(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later.",
            headers={"Retry-After": "900"},
        )

    auth_service = AuthService(db)
    tokens = await auth_service.login(
        email=request_body.email,
        password=request_body.password,
        remember_me=request_body.remember_me,
        mfa_code=request_body.mfa_code,
    )
    
    # Set refresh token cookie
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        secure=not settings.debug,
        samesite="strict",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
    )
    
    return TokenResponse(
        access_token=tokens.access_token,
        token_type="Bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        refresh_token=tokens.refresh_token,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    refresh_token: str = Depends(get_refresh_token),
    db: AsyncSession = Depends(get_db_session),
):
    """Logout and revoke refresh token."""
    auth_service = AuthService(db)
    await auth_service.revoke_refresh_token(refresh_token)
    
    # Clear refresh token cookie
    response.delete_cookie(key="refresh_token", httponly=True, secure=not settings.debug, samesite="strict")


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    response: Response,
    request: RefreshRequest,
    db: AsyncSession = Depends(get_db_session),
):
    """Refresh access token."""
    auth_service = AuthService(db)
    try:
        tokens = await auth_service.refresh_token(request.refresh_token)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    
    # Set new refresh token cookie
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        secure=not settings.debug,
        samesite="strict",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
    )
    
    return TokenResponse(
        access_token=tokens.access_token,
        token_type="Bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        refresh_token=tokens.refresh_token,
    )


@router.post("/password/reset", status_code=status.HTTP_202_ACCEPTED)
async def password_reset_request(
    request: PasswordResetRequest,
    db: AsyncSession = Depends(get_db_session),
):
    """Request password reset email."""
    auth_service = AuthService(db)
    await auth_service.request_password_reset(request.email)
    return {"message": "If the email exists, a reset link has been sent"}


@router.post("/password/reset/confirm", status_code=status.HTTP_200_OK)
async def password_reset_confirm(
    request: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db_session),
):
    """Confirm password reset with token."""
    auth_service = AuthService(db)
    await auth_service.confirm_password_reset(request.token, request.password)
    return {"message": "Password has been reset"}


@router.post("/email/verify", status_code=status.HTTP_200_OK)
async def verify_email(
    request: EmailVerificationRequest,
    db: AsyncSession = Depends(get_db_session),
):
    """Verify email address."""
    auth_service = AuthService(db)
    await auth_service.verify_email(request.token)
    return {"message": "Email verified successfully"}


@router.post("/mfa/setup", response_model=MFASetupResponse)
async def setup_mfa(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Setup MFA for current user."""
    auth_service = AuthService(db)
    setup = await auth_service.setup_mfa(current_user.id)
    return setup


@router.post("/mfa/verify", status_code=status.HTTP_200_OK)
async def verify_mfa(
    request: MFAVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Verify MFA code and enable MFA."""
    auth_service = AuthService(db)
    await auth_service.verify_and_enable_mfa(current_user.id, request.code)
    return {"message": "MFA enabled successfully"}


@router.post("/mfa/disable", status_code=status.HTTP_200_OK)
async def disable_mfa(
    request: MFAVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Disable MFA for current user."""
    auth_service = AuthService(db)
    await auth_service.disable_mfa(current_user.id, request.code)
    return {"message": "MFA disabled successfully"}


@router.get("/oauth/{provider}/authorize", response_model=OAuth2AuthorizeResponse)
async def oauth_authorize(
    provider: str,
    db: AsyncSession = Depends(get_db_session),
):
    """Get OAuth2 authorization URL."""
    auth_service = AuthService(db)
    url, state = await auth_service.get_oauth_authorize_url(provider)
    return OAuth2AuthorizeResponse(url=url, state=state)


@router.get("/oauth/{provider}/callback", response_model=TokenResponse)
async def oauth_callback(
    response: Response,
    provider: str,
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db_session),
):
    """OAuth2 callback handler."""
    auth_service = AuthService(db)
    tokens = await auth_service.handle_oauth_callback(provider, code, state)
    
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        secure=not settings.debug,
        samesite="strict",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
    )
    
    return TokenResponse(
        access_token=tokens.access_token,
        token_type="Bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        refresh_token=tokens.refresh_token,
    )