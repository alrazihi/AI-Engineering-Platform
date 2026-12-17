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
    ExecutionResult,
)
from app.services.reviews import ReviewService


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
    async def test_execute_command_allowed_subprocess(self, mock_session, mock_env):
        db = self._mock_db(mock_session, mock_env)
        service = TerminalService(db)

        result = ExecutionResult(
            exit_code=0,
            stdout="hello world",
            stderr="",
            duration_ms=42,
        )

        with patch(
            "app.services.terminal.check_command_permission",
            return_value=(PermissionResult.ALLOWED, None),
        ), patch(
            "app.services.terminal.execute_command_secure",
            return_value=result,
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
