"""
Authentication service.
"""

import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
from uuid import UUID

import pyotp
from argon2 import PasswordHasher
from jose import jwt, JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.core.config import settings
from app.models.models import (
    User,
    UserSession,
    Organization,
    OrganizationMember,
    Workspace,
    WorkspaceMember,
)
from app.schemas.auth import MFASetupResponse
from app.services.secrets import encrypt_secret, decrypt_secret


class TokenPayload:
    """Decoded JWT token payload."""
    def __init__(self, sub: str, type: str, exp: int, iat: int, jti: str):
        self.sub = sub
        self.type = type
        self.exp = exp
        self.iat = iat
        self.jti = jti


class TokenPair:
    """Access and refresh token pair."""
    def __init__(self, access_token: str, refresh_token: str):
        self.access_token = access_token
        self.refresh_token = refresh_token


class AuthService:
    """Authentication service."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.hasher = PasswordHasher(
            time_cost=3,
            memory_cost=65536,  # 64 MB
            parallelism=4,
            hash_len=32,
            salt_len=16,
        )

    def hash_password(self, password: str) -> str:
        """Hash password using Argon2id."""
        return self.hasher.hash(password)

    def verify_password(self, password: str, password_hash: str) -> bool:
        """Verify password against hash."""
        try:
            self.hasher.verify(password_hash, password)
            return True
        except Exception:
            return False

    def create_access_token(self, user_id: UUID, jti: Optional[str] = None) -> str:
        """Create JWT access token."""
        now = datetime.now(timezone.utc)
        exp = now + timedelta(minutes=settings.access_token_expire_minutes)
        payload = {
            "sub": str(user_id),
            "type": "access",
            "exp": int(exp.timestamp()),
            "iat": int(now.timestamp()),
            "jti": jti or secrets.token_urlsafe(16),
        }
        return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)

    def create_refresh_token(self, user_id: UUID, jti: Optional[str] = None) -> str:
        """Create JWT refresh token."""
        now = datetime.now(timezone.utc)
        exp = now + timedelta(days=settings.refresh_token_expire_days)
        payload = {
            "sub": str(user_id),
            "type": "refresh",
            "exp": int(exp.timestamp()),
            "iat": int(now.timestamp()),
            "jti": jti or secrets.token_urlsafe(16),
        }
        return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)

    def decode_token(self, token: str) -> TokenPayload:
        """Decode and validate JWT token."""
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
            return TokenPayload(
                sub=payload["sub"],
                type=payload["type"],
                exp=payload["exp"],
                iat=payload["iat"],
                jti=payload["jti"],
            )
        except JWTError as e:
            raise ValueError(f"Invalid token: {e}")

    async def register(
        self,
        email: str,
        username: str,
        password: str,
        full_name: Optional[str] = None,
    ) -> User:
        """Register a new user."""
        # Check if email or username exists
        existing = await self.db.execute(
            select(User).where((User.email == email) | (User.username == username))
        )
        if existing.scalar_one_or_none():
            raise ValueError("Email or username already registered")

        # Create user
        user = User(
            email=email,
            username=username,
            password_hash=self.hash_password(password),
            full_name=full_name,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)

        # Auto-provision a default organization + workspace so new users
        # can create projects immediately (the UI requires a workspace).
        org = Organization(
            name=f"{username}'s Organization",
            slug=f"{username}-org",
            description="Default personal organization",
        )
        self.db.add(org)
        await self.db.flush()

        self.db.add(
            OrganizationMember(
                organization_id=org.id,
                user_id=user.id,
                role="owner",
                joined_at=datetime.now(timezone.utc),
            )
        )
        await self.db.flush()

        workspace = Workspace(
            organization_id=org.id,
            name="General",
            slug="general",
            description="Default workspace",
        )
        self.db.add(workspace)
        await self.db.flush()

        self.db.add(
            WorkspaceMember(
                workspace_id=workspace.id,
                user_id=user.id,
                role="owner",
            )
        )
        await self.db.flush()

        return user

    async def login(
        self,
        email: str,
        password: str,
        remember_me: bool = False,
        mfa_code: Optional[str] = None,
    ) -> TokenPair:
        """Authenticate user and create tokens."""
        # Get user
        result = await self.db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user or not user.is_active:
            raise ValueError("Invalid credentials")

        # Verify password
        if not self.verify_password(password, user.password_hash):
            raise ValueError("Invalid credentials")

        # Check MFA
        if user.mfa_enabled:
            if not mfa_code:
                raise ValueError("MFA code required")
            if not self.verify_mfa_code(user.mfa_secret, mfa_code):
                raise ValueError("Invalid MFA code")

        # Update last login
        user.last_login_at = datetime.now(timezone.utc)
        await self.db.flush()

        # Create tokens
        access_jti = secrets.token_urlsafe(16)
        refresh_jti = secrets.token_urlsafe(16)
        access_token = self.create_access_token(user.id, access_jti)
        refresh_token = self.create_refresh_token(user.id, refresh_jti)

        # Store refresh token
        session = UserSession(
            user_id=user.id,
            refresh_token_hash=self.hash_password(refresh_token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
        )
        self.db.add(session)
        await self.db.flush()

        return TokenPair(access_token, refresh_token)

    async def refresh_token(self, refresh_token: str) -> TokenPair:
        """Refresh access token using refresh token."""
        # Decode refresh token to get user_id and jti
        try:
            payload = self.decode_token(refresh_token)
            if payload.type != "refresh":
                raise ValueError("Invalid token type")
        except ValueError:
            raise ValueError("Invalid refresh token")

        # Find session
        result = await self.db.execute(
            select(UserSession).where(UserSession.user_id == UUID(payload.sub))
        )
        sessions = result.scalars().all()

        # Find matching session (verify hash)
        valid_session = None
        for session in sessions:
            if self.verify_password(refresh_token, session.refresh_token_hash):
                valid_session = session
                break

        if not valid_session:
            raise ValueError("Invalid or expired refresh token")

        # Token reuse detected: a revoked token was replayed.
        # Revoke ALL sessions for this user to contain the compromise.
        if valid_session.revoked_at:
            for s in sessions:
                if not s.revoked_at:
                    s.revoked_at = datetime.now(timezone.utc)
            await self.db.flush()
            raise ValueError("Refresh token reuse detected - all sessions revoked")

        if valid_session.expires_at < datetime.now(timezone.utc):
            raise ValueError("Invalid or expired refresh token")

        # Normal rotation: revoke old session
        valid_session.revoked_at = datetime.now(timezone.utc)

        # Create new tokens
        access_jti = secrets.token_urlsafe(16)
        new_refresh_jti = secrets.token_urlsafe(16)
        access_token = self.create_access_token(UUID(payload.sub), access_jti)
        new_refresh_token = self.create_refresh_token(UUID(payload.sub), new_refresh_jti)

        # Store new refresh token
        new_session = UserSession(
            user_id=UUID(payload.sub),
            refresh_token_hash=self.hash_password(new_refresh_token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
        )
        self.db.add(new_session)
        await self.db.flush()

        return TokenPair(access_token, new_refresh_token)

    async def revoke_refresh_token(self, refresh_token: str) -> None:
        """Revoke a refresh token."""
        try:
            payload = self.decode_token(refresh_token)
            if payload.type != "refresh":
                return
        except ValueError:
            return

        await self.db.execute(
            update(UserSession)
            .where(UserSession.user_id == UUID(payload.sub))
            .where(UserSession.refresh_token_hash == self.hash_password(refresh_token))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await self.db.flush()

    async def request_password_reset(self, email: str) -> None:
        """Request password reset (send email)."""
        # In production, send email with reset token
        # For now, just log
        pass

    async def confirm_password_reset(self, token: str, password: str) -> None:
        """Confirm password reset with token."""
        # In production, validate token and update password
        pass

    async def verify_email(self, token: str) -> None:
        """Verify email with token."""
        # In production, validate token and update user
        pass

    async def setup_mfa(self, user_id: UUID) -> MFASetupResponse:
        """Setup MFA for user."""
        secret = pyotp.random_base32()
        totp = pyotp.TOTP(secret)
        qr_code = totp.provisioning_uri(f"user_{user_id}@ai-platform.local", issuer_name="AI Engineering Platform")

        # Generate recovery codes
        recovery_codes = [secrets.token_urlsafe(10) for _ in range(10)]

        # Store secret (encrypted at rest)
        encrypted_secret = encrypt_secret(secret)
        await self.db.execute(
            update(User)
            .where(User.id == user_id)
            .values(mfa_secret=encrypted_secret)
        )
        await self.db.flush()

        return MFASetupResponse(
            secret=secret,
            qr_code=qr_code,
            recovery_codes=recovery_codes,
        )

    def verify_mfa_code(self, encrypted_secret: str, code: str) -> bool:
        """Verify MFA code against an encrypted secret."""
        try:
            secret = decrypt_secret(encrypted_secret)
        except Exception:
            return False
        totp = pyotp.TOTP(secret)
        return totp.verify(code, valid_window=1)

    async def verify_and_enable_mfa(self, user_id: UUID, code: str) -> None:
        """Verify MFA code and enable MFA."""
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or not user.mfa_secret:
            raise ValueError("MFA not set up")

        if not self.verify_mfa_code(user.mfa_secret, code):
            raise ValueError("Invalid MFA code")

        user.mfa_enabled = True
        await self.db.flush()

    async def disable_mfa(self, user_id: UUID, code: str) -> None:
        """Disable MFA for user."""
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or not user.mfa_enabled:
            raise ValueError("MFA not enabled")

        if not self.verify_mfa_code(user.mfa_secret, code):
            raise ValueError("Invalid MFA code")

        user.mfa_enabled = False
        user.mfa_secret = None
        await self.db.flush()

    async def get_oauth_authorize_url(self, provider: str) -> Tuple[str, str]:
        """Get OAuth2 authorization URL."""
        # In production, implement OAuth2 flows for GitHub, GitLab, Google
        state = secrets.token_urlsafe(32)
        return f"https://{provider}.com/oauth/authorize?state={state}", state

    async def handle_oauth_callback(self, provider: str, code: str, state: str) -> TokenPair:
        """Handle OAuth2 callback."""
        # In production, exchange code for token, get user info, create/link account
        raise NotImplementedError("OAuth2 not implemented yet")


def decode_token(token: str) -> TokenPayload:
    """Decode JWT token."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        return TokenPayload(
            sub=payload["sub"],
            type=payload["type"],
            exp=payload["exp"],
            iat=payload["iat"],
            jti=payload["jti"],
        )
    except JWTError as e:
        raise ValueError(f"Invalid token: {e}")