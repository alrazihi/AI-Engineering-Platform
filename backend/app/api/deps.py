"""
API dependencies.
"""

from typing import Optional
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.db.database import get_db_session
from app.models.models import User, UserSession
from app.services.auth import decode_token, TokenPayload


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db_session),
) -> User:
    """Get current authenticated user from JWT token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not token:
        raise credentials_exception
    
    try:
        payload = decode_token(token)
        if payload.type != "access":
            raise credentials_exception
    except Exception:
        raise credentials_exception
    
    user_id = payload.sub
    if not user_id:
        raise credentials_exception
    
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user or not user.is_active:
        raise credentials_exception
    
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current active user."""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


async def get_current_superuser(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current superuser."""
    if current_user.role != "super_admin":
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return current_user


async def get_refresh_token(
    request: Request,
    authorization: Optional[str] = Header(None),
) -> str:
    """Get refresh token from cookie or Authorization header."""
    # Try cookie first
    refresh_token = request.cookies.get("refresh_token")
    
    # Fallback to Authorization header (for API clients)
    if not refresh_token and authorization and authorization.startswith("Bearer "):
        refresh_token = authorization[7:]
    
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not provided",
        )
    
    return refresh_token


class PaginationParams:
    """Pagination parameters."""
    def __init__(
        self,
        cursor: Optional[str] = None,
        limit: int = 50,
    ):
        self.cursor = cursor
        self.limit = min(max(limit, 1), 100)


def get_pagination_params(
    cursor: Optional[str] = None,
    limit: int = 50,
) -> PaginationParams:
    """Get pagination parameters."""
    return PaginationParams(cursor=cursor, limit=limit)