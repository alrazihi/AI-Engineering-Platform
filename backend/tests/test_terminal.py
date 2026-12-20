"""
Unit tests for terminal and execution services.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.services.terminal import (
    ConnectionManager,
    TerminalService,
    PermissionResult,
    check_command_permission,
)
from app.services.reviews import ReviewService
from app.core.config import settings


def _exec_result(value):
    """Create a mock result whose scalar_one_or_none returns value."""
    m = MagicMock()
    m.scalar_one_or_none.return_value = value
    return m


class TestConnectionManager:
    """Tests for WebSocket ConnectionManager."""

    def test_connect_and_disconnect(self):
        manager = ConnectionManager()
        ws1 = MagicMock()
        ws2 = MagicMock()

        manager.connect("session-1", ws1)
        assert ws1 in manager.get_connections("session-1")
        assert manager.get_connections("session-2") == []

        manager.connect("session-1", ws2)
        assert len(manager.get_connections("session-1")) == 2

        manager.disconnect("session-1", ws1)
        assert ws1 not in manager.get_connections("session-1")
        assert ws2 in manager.get_connections("session-1")

        manager.disconnect("session-1", ws2)
        assert manager.get_connections("session-1") == []


class TestTerminalService:
    """Tests for TerminalService."""

    @pytest.fixture
    def mock_session(self):
        session = MagicMock()
        session.id = uuid4()
        session.environment_id = uuid4()
        session.user_id = uuid4()
        return session

    @pytest.fixture
    def mock_env(self):
        env = MagicMock()
        env.id = uuid4()
        env.container_id = "fake-container-id"  # docker unavailable -> subprocess path
        env.working_directory = "/workspace"
        env.environment_variables = {}
        return env

    def _mock_db(self, session, env):
        db = AsyncMock()
        db.execute.side_effect = [_exec_result(session), _exec_result(env)]
        return db

    @pytest.mark.asyncio
    async def test_execute_command_rejected(self, mock_session, mock_env):
        db = self._mock_db(mock_session, mock_env)
        service = TerminalService(db)

        with patch(
            "app.services.terminal.check_command_permission",
            return_value=(PermissionResult.DENIED, "Blocked pattern: rm -rf"),
        ):
            cmd = await service.execute_command(
                session_id=mock_session.id, command="rm -rf /", timeout=10
            )

        assert cmd.exit_code == 127
        assert "Blocked pattern" in (cmd.error_output or "")

    @pytest.mark.asyncio
    async def test_execute_command_allowed_docker(self, mock_session, mock_env):
        db = self._mock_db(mock_session, mock_env)
        service = TerminalService(db)

        with patch.object(
            settings, "execution_backend", "docker"
        ), patch(
            "app.services.terminal.docker_manager.is_available",
            return_value=True,
        ), patch(
            "app.services.terminal.docker_manager.exec_command",
            return_value=(0, "hello world", ""),
        ), patch(
            "app.services.terminal.check_command_permission",
            return_value=(PermissionResult.ALLOWED, None),
        ):
            cmd = await service.execute_command(
                session_id=mock_session.id, command="echo hello", timeout=10
            )

        assert cmd.exit_code == 0
        assert cmd.output == "hello world"
        assert cmd.error_output == ""


class TestReviewService:
    """Tests for ReviewService (pull request / code review)."""

    @pytest.mark.asyncio
    async def test_create_review_request(self):
        project_id = uuid4()
        author_id = uuid4()
        db = AsyncMock()

        project = MagicMock()
        author = MagicMock()

        db.execute.side_effect = [_exec_result(project), _exec_result(author)]

        service = ReviewService(db)
        rr = await service.create_review_request(
            project_id=project_id,
            author_id=author_id,
            title="Add feature",
            source_branch="feature",
            target_branch="main",
        )

        assert rr.title == "Add feature"
        assert rr.status == "open"
        assert rr.project_id == project_id

    @pytest.mark.asyncio
    async def test_list_review_requests(self):
        review_id = uuid4()
        rr = MagicMock()
        rr.id = review_id

        db = AsyncMock()
        result = MagicMock()
        result.scalars.return_value.all.return_value = [rr]
        db.execute.return_value = result

        service = ReviewService(db)
        reviews = await service.list_review_requests(uuid4())
        assert len(reviews) == 1
        assert reviews[0].id == review_id

    @pytest.mark.asyncio
    async def test_approve_and_merge(self):
        review_id = uuid4()
        user_id = uuid4()
        rr = MagicMock()
        rr.status = "open"
        rr.approved_by = []

        db = AsyncMock()
        db.execute.return_value = _exec_result(rr)

        service = ReviewService(db)
        updated = await service.approve_review(review_id, user_id)
        assert user_id in rr.approved_by

        rr2 = MagicMock()
        rr2.status = "merged"
        db.execute.return_value = _exec_result(rr2)

        merged = await service.merge_review(review_id, user_id)
        assert merged.status == "merged"


class TestCommandPermissionSecurity:
    """Security tests for command permission checking."""

    def test_allowed_simple_command(self):
        result, reason = check_command_permission("echo hello")
        assert result == PermissionResult.ALLOWED

    def test_denied_rm_rf(self):
        result, reason = check_command_permission("rm -rf /")
        assert result == PermissionResult.DENIED

    def test_denied_shell_metachar_semicolon(self):
        result, reason = check_command_permission("ls; cat /etc/shadow")
        assert result == PermissionResult.DENIED
        assert "shell operator" in reason

    def test_denied_shell_metachar_pipe(self):
        result, reason = check_command_permission("ls | sh")
        assert result == PermissionResult.DENIED

    def test_denied_shell_metachar_redirect(self):
        result, reason = check_command_permission("echo x > /etc/passwd")
        assert result == PermissionResult.DENIED

    def test_denied_shell_metachar_background(self):
        result, reason = check_command_permission("ls && rm -rf /")
        assert result == PermissionResult.DENIED

    def test_denied_shell_substitution(self):
        result, reason = check_command_permission("echo $(whoami)")
        assert result == PermissionResult.DENIED

    def test_denied_python_inline(self):
        result, reason = check_command_permission('python -c "import os"')
        assert result == PermissionResult.DENIED

    def test_denied_unknown_command(self):
        result, reason = check_command_permission("curl http://evil.com")
        assert result == PermissionResult.DENIED

    def test_denied_empty(self):
        result, reason = check_command_permission("")
        assert result == PermissionResult.DENIED


class TestSecretEncryption:
    """Tests for secret encryption."""

    def test_encrypt_decrypt_roundtrip(self):
        from app.services.secrets import encrypt_secret, decrypt_secret
        s = "super-secret-value"
        enc = encrypt_secret(s)
        assert enc != s
        dec = decrypt_secret(enc)
        assert dec == s

    def test_encrypted_value_is_not_plaintext(self):
        from app.services.secrets import encrypt_secret
        enc = encrypt_secret("mypassword123")
        assert "mypassword123" not in enc


class TestRateLimitMiddleware:
    """Tests for rate limiting middleware."""

    @pytest.mark.asyncio
    async def test_rate_limiter_allows_within_limit(self):
        from app.middleware.rate_limit import RateLimiter
        limiter = RateLimiter(rate=100, window_seconds=60)
        assert await limiter.allow("1.2.3.4") is True

    @pytest.mark.asyncio
    async def test_rate_limiter_blocks_excess(self):
        from app.middleware.rate_limit import RateLimiter
        limiter = RateLimiter(rate=1, window_seconds=60, block_duration_seconds=60)
        assert await limiter.allow("1.2.3.4") is True
        assert await limiter.allow("1.2.3.4") is False
        assert await limiter.allow("1.2.3.4") is False
