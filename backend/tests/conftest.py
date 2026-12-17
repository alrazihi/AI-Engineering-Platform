"""
Pytest configuration and fixtures.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.pool import StaticPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.models.models import Base, User, Project, Organization, Workspace
from app.core.config import settings
from app.db.database import db


# Use in-memory SQLite for tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def test_engine():
    """Create a test database engine."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    await engine.dispose()


@pytest.fixture(scope="function")
async def test_db(test_engine):
    """Create a test database session."""
    async_session = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    async with async_session() as session:
        yield session
        await session.rollback()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    return AsyncMock()


@pytest.fixture
def sample_user():
    """Create a sample user."""
    return User(
        id=uuid4(),
        email="test@example.com",
        username="testuser",
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$salt$hash",
        full_name="Test User",
        is_active=True,
        is_verified=True,
        role="user",
    )


@pytest.fixture
def sample_organization():
    """Create a sample organization."""
    return Organization(
        id=uuid4(),
        name="Test Org",
        slug="test-org",
        billing_plan="free",
        billing_status="active",
    )


@pytest.fixture
def sample_workspace(sample_organization):
    """Create a sample workspace."""
    return Workspace(
        id=uuid4(),
        organization_id=sample_organization.id,
        name="Test Workspace",
        slug="test-workspace",
    )


@pytest.fixture
def sample_project(sample_workspace):
    """Create a sample project."""
    return Project(
        id=uuid4(),
        workspace_id=sample_workspace.id,
        name="Test Project",
        slug="test-project",
        default_branch="main",
    )


@pytest.fixture
def mock_settings(monkeypatch):
    """Mock settings for testing."""
    monkeypatch.setattr(settings, "secret_key", "test-secret-key")
    monkeypatch.setattr(settings, "algorithm", "HS256")
    monkeypatch.setattr(settings, "access_token_expire_minutes", 15)
    monkeypatch.setattr(settings, "refresh_token_expire_days", 30)
    monkeypatch.setattr(settings, "projects_root", "/tmp/test-projects")


# Async test helper
def async_test(coro):
    """Decorator to run async tests."""
    def wrapper(*args, **kwargs):
        return asyncio.run(coro(*args, **kwargs))
    return wrapper


# Mock factories
class MockFactory:
    """Factory for creating mock objects."""
    
    @staticmethod
    def create_user(**kwargs):
        defaults = {
            "id": uuid4(),
            "email": "test@example.com",
            "username": "testuser",
            "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$salt$hash",
            "is_active": True,
            "is_verified": True,
            "role": "user",
        }
        defaults.update(kwargs)
        return User(**defaults)
    
    @staticmethod
    def create_organization(**kwargs):
        defaults = {
            "id": uuid4(),
            "name": "Test Org",
            "slug": "test-org",
            "billing_plan": "free",
            "billing_status": "active",
        }
        defaults.update(kwargs)
        return Organization(**defaults)
    
    @staticmethod
    def create_project(**kwargs):
        defaults = {
            "id": uuid4(),
            "name": "Test Project",
            "slug": "test-project",
            "default_branch": "main",
        }
        defaults.update(kwargs)
        return Project(**defaults)


@pytest.fixture
def mock_factory():
    return MockFactory()