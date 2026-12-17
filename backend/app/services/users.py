"""
User service.
"""

from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models.models import User, UserSession, APIKey


class UserService:
    """User service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user(self, user_id: UUID) -> User | None:
        """Get user by ID."""
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> User | None:
        """Get user by email."""
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_user_by_username(self, username: str) -> User | None:
        """Get user by username."""
        result = await self.db.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()

    async def update_user(self, user_id: UUID, **kwargs) -> User:
        """Update user."""
        await self.db.execute(update(User).where(User.id == user_id).values(**kwargs))
        await self.db.flush()
        return await self.get_user(user_id)

    async def update_password(self, user_id: UUID, new_password: str) -> None:
        """Update user password."""
        hashed = hash_password(new_password)
        await self.db.execute(
            update(User).where(User.id == user_id).values(password_hash=hashed)
        )
        await self.db.flush()

    async def list_sessions(self, user_id: UUID) -> list[UserSession]:
        """List active sessions for user."""
        result = await self.db.execute(
            select(UserSession)
            .where(UserSession.user_id == user_id)
            .where(UserSession.revoked_at.is_(None))
            .where(UserSession.expires_at > datetime.now(timezone.utc))
            .order_by(UserSession.created_at.desc())
        )
        return list(result.scalars().all())

    async def revoke_session(self, user_id: UUID, session_id: UUID) -> bool:
        """Revoke a session."""
        result = await self.db.execute(
            update(UserSession)
            .where(UserSession.id == session_id)
            .where(UserSession.user_id == user_id)
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await self.db.flush()
        return result.rowcount > 0

    async def list_api_keys(self, user_id: UUID) -> list[APIKey]:
        """List API keys for user."""
        result = await self.db.execute(
            select(APIKey)
            .where(APIKey.user_id == user_id)
            .where(APIKey.revoked_at.is_(None))
            .order_by(APIKey.created_at.desc())
        )
        return list(result.scalars().all())

    async def create_api_key(
        self,
        user_id: UUID,
        name: str,
        scopes: list[str],
        expires_at: datetime | None = None,
    ) -> tuple[APIKey, str]:
        """Create API key. Returns (key_object, raw_key)."""
        import secrets
        raw_key = f"aip_{secrets.token_urlsafe(32)}"
        key_prefix = raw_key[:12]
        key_hash = hash_password(raw_key)

        api_key = APIKey(
            user_id=user_id,
            name=name,
            key_hash=key_hash,
            key_prefix=key_prefix,
            scopes=scopes,
            expires_at=expires_at,
        )
        self.db.add(api_key)
        await self.db.flush()
        await self.db.refresh(api_key)
        return api_key, raw_key

    async def revoke_api_key(self, user_id: UUID, key_id: UUID) -> bool:
        """Revoke API key."""
        result = await self.db.execute(
            update(APIKey)
            .where(APIKey.id == key_id)
            .where(APIKey.user_id == user_id)
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await self.db.flush()
        return result.rowcount > 0

    async def verify_api_key(self, raw_key: str) -> APIKey | None:
        """Verify API key and return it if valid."""
        from argon2 import PasswordHasher
        hasher = PasswordHasher(
            time_cost=3,
            memory_cost=65536,
            parallelism=4,
            hash_len=32,
            salt_len=16,
        )
        
        key_prefix = raw_key[:12]
        result = await self.db.execute(
            select(APIKey)
            .where(APIKey.key_prefix == key_prefix)
            .where(APIKey.revoked_at.is_(None))
        )
        api_keys = result.scalars().all()

        for api_key in api_keys:
            try:
                hasher.verify(api_key.key_hash, raw_key)
                if api_key.expires_at and api_key.expires_at < datetime.now(timezone.utc):
                    return None
                # Update last used
                api_key.last_used_at = datetime.now(timezone.utc)
                await self.db.flush()
                return api_key
            except Exception:
                continue
        return None