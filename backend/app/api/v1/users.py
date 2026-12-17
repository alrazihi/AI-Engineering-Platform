"""
User routes.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.services.users import UserService
from app.schemas.auth import User, UserUpdate, UserSession, APIKey, APIKeyCreate, APIKeyResponse
from app.models.models import User as UserModel

router = APIRouter()


@router.get("/me", response_model=User)
async def get_current_user_profile(
    current_user: UserModel = Depends(get_current_user),
):
    """Get current user profile."""
    return current_user


@router.patch("/me", response_model=User)
async def update_current_user(
    request: UserUpdate,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update current user profile."""
    user_service = UserService(db)
    updated = await user_service.update_user(current_user.id, **request.model_dump(exclude_unset=True))
    return updated


@router.get("/me/sessions", response_model=list[UserSession])
async def list_sessions(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List active sessions."""
    user_service = UserService(db)
    sessions = await user_service.list_sessions(current_user.id)
    return sessions


@router.delete("/me/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Revoke a session."""
    from uuid import UUID
    user_service = UserService(db)
    success = await user_service.revoke_session(current_user.id, UUID(session_id))
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")


@router.get("/me/api-keys", response_model=list[APIKey])
async def list_api_keys(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List API keys."""
    user_service = UserService(db)
    keys = await user_service.list_api_keys(current_user.id)
    return keys


@router.post("/me/api-keys", response_model=APIKeyResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    request: APIKeyCreate,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create API key."""
    user_service = UserService(db)
    api_key, raw_key = await user_service.create_api_key(
        user_id=current_user.id,
        name=request.name,
        scopes=request.scopes,
        expires_at=request.expires_at,
    )
    return APIKeyResponse(**api_key.__dict__, key=raw_key)


@router.delete("/me/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    key_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Revoke API key."""
    from uuid import UUID
    user_service = UserService(db)
    success = await user_service.revoke_api_key(current_user.id, UUID(key_id))
    if not success:
        raise HTTPException(status_code=404, detail="API key not found")