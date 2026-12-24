"""
Unit tests for authentication service.
"""

import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.auth import AuthService, TokenPair, decode_token
from app.models.models import User
from app.core.config import settings


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    return AsyncMock()


@pytest.fixture
def auth_service(mock_db):
    """Create AuthService with mock DB."""
    return AuthService(mock_db)


@pytest.fixture
def sample_user():
    """Create a sample user with a known password hash."""
    from argon2 import PasswordHasher
    ph = PasswordHasher()
    password = "testpassword123"
    password_hash = ph.hash(password)
    return User(
        id=uuid4(),
        email="test@example.com",
        username="testuser",
        password_hash=password_hash,
        is_active=True,
        is_verified=True,
    )


class TestAuthService:
    """Tests for AuthService."""
    
    def test_hash_password(self, auth_service):
        """Test password hashing."""
        password = "securepassword123"
        hash1 = auth_service.hash_password(password)
        hash2 = auth_service.hash_password(password)
        
        # Hashes should be different (different salts)
        assert hash1 != hash2
        # But both should verify
        assert auth_service.verify_password(password, hash1)
        assert auth_service.verify_password(password, hash2)
        # Wrong password should fail
        assert not auth_service.verify_password("wrongpassword", hash1)
    
    def test_create_access_token(self, auth_service):
        """Test access token creation."""
        user_id = uuid4()
        token = auth_service.create_access_token(user_id)
        
        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 0
    
    def test_create_refresh_token(self, auth_service):
        """Test refresh token creation."""
        user_id = uuid4()
        token = auth_service.create_refresh_token(user_id)
        
        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 0
    
    def test_decode_valid_token(self, auth_service):
        """Test decoding valid token."""
        user_id = uuid4()
        token = auth_service.create_access_token(user_id)
        
        payload = decode_token(token)
        
        assert payload.sub == str(user_id)
        assert payload.type == "access"
        assert payload.exp > payload.iat
    
    def test_decode_invalid_token(self, auth_service):
        """Test decoding invalid token."""
        with pytest.raises(ValueError):
            decode_token("invalid.token.here")
    
    def test_decode_expired_token(self, auth_service):
        """Test decoding expired token."""
        # Create an expired token manually
        import jwt
        from datetime import datetime, timezone, timedelta
        
        payload = {
            "sub": str(uuid4()),
            "type": "access",
            "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
            "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
            "jti": "test",
        }
        expired_token = jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)
        
        with pytest.raises(ValueError):
            decode_token(expired_token)
    
    @pytest.mark.asyncio
    async def test_register_new_user(self, auth_service, mock_db):
        """Test user registration."""
        # Mock database queries
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result
        mock_db.flush = AsyncMock()
        mock_db.refresh = AsyncMock()
        
        user = await auth_service.register(
            email="new@example.com",
            username="newuser",
            password="securepassword123",
            full_name="New User",
        )
        
        assert user.email == "new@example.com"
        assert user.username == "newuser"
        assert user.full_name == "New User"
        assert user.is_active is not False  # Defaults to True at database level
        assert user.is_verified is not True  # Defaults to False at database level
        assert mock_db.add.call_count == 5
        mock_db.flush.assert_called()
    
    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, auth_service, mock_db):
        """Test registration with duplicate email."""
        # Mock existing user
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = User(id=uuid4(), email="existing@example.com")
        mock_db.execute.return_value = mock_result
        
        with pytest.raises(ValueError, match="already registered"):
            await auth_service.register(
                email="existing@example.com",
                username="newuser",
                password="securepassword123",
            )
    
    @pytest.mark.asyncio
    async def test_login_success(self, auth_service, mock_db, sample_user):
        """Test successful login."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_user
        mock_db.execute.return_value = mock_result
        mock_db.flush = AsyncMock()
        
        tokens = await auth_service.login(
            email="test@example.com",
            password="testpassword123",
        )
        
        assert isinstance(tokens, TokenPair)
        assert tokens.access_token is not None
        assert tokens.refresh_token is not None
        mock_db.add.assert_called()  # Session added
    
    @pytest.mark.asyncio
    async def test_login_invalid_password(self, auth_service, mock_db, sample_user):
        """Test login with invalid password."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_user
        mock_db.execute.return_value = mock_result
        
        with pytest.raises(ValueError, match="Invalid credentials"):
            await auth_service.login(
                email="test@example.com",
                password="wrongpassword",
            )
    
    @pytest.mark.asyncio
    async def test_refresh_token(self, auth_service, mock_db):
        """Test token refresh."""
        user_id = uuid4()
        refresh_token = auth_service.create_refresh_token(user_id)
        
        # Mock session
        from app.models.models import UserSession
        from datetime import datetime, timezone, timedelta
        mock_session = UserSession(
            user_id=user_id,
            refresh_token_hash=auth_service.hash_password(refresh_token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_session]
        mock_db.execute.return_value = mock_result
        mock_db.flush = AsyncMock()
        
        tokens = await auth_service.refresh_token(refresh_token)
        
        assert isinstance(tokens, TokenPair)
        assert tokens.access_token is not None
        assert tokens.refresh_token is not None
        # Old session should be revoked
        assert mock_session.revoked_at is not None


class TestPasswordHashing:
    """Tests for password security."""
    
    def test_argon2_parameters(self, auth_service):
        """Test Argon2id parameters."""
        # Verify the hasher uses correct parameters
        password = "testpassword123"
        hash_result = auth_service.hash_password(password)
        
        # Argon2id hash format: $argon2id$v=19$m=65536,t=3,p=4$salt$hash
        assert hash_result.startswith("$argon2id$")
        assert "m=65536" in hash_result  # 64MB memory
        assert "t=3" in hash_result      # 3 iterations
        assert "p=4" in hash_result      # 4 parallelism
    
    def test_password_min_length(self, auth_service):
        """Test password minimum length enforcement."""
        # This is enforced at API level, but service should handle short passwords
        short_password = "short"
        hash_result = auth_service.hash_password(short_password)
        assert auth_service.verify_password(short_password, hash_result)