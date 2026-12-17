"""
Pull request / code review service.

Provides CRUD and lifecycle operations for review requests (PRs) and
review comments, backed by the ReviewRequest/ReviewComment models.
"""

from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.models import ReviewRequest, ReviewComment, Project, User


class ReviewService:
    """Service for managing pull request / code review lifecycle."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_review_request(
        self,
        project_id: UUID,
        author_id: UUID,
        title: str,
        description: Optional[str] = None,
        source_branch: str = "main",
        target_branch: str = "main",
        reviewers: Optional[List[UUID]] = None,
        is_draft: bool = False,
    ) -> ReviewRequest:
        """Create a new review request."""
        project = await self.db.execute(select(Project).where(Project.id == project_id))
        project = project.scalar_one_or_none()
        if not project:
            raise ValueError("Project not found")

        author = await self.db.execute(select(User).where(User.id == author_id))
        author = author.scalar_one_or_none()
        if not author:
            raise ValueError("Author not found")

        rr = ReviewRequest(
            project_id=project_id,
            author_id=author_id,
            title=title,
            description=description,
            source_branch=source_branch,
            target_branch=target_branch,
            reviewers=list(reviewers or []),
            is_draft=is_draft,
            status="draft" if is_draft else "open",
        )
        self.db.add(rr)
        await self.db.flush()
        return rr

    async def list_review_requests(
        self,
        project_id: UUID,
        status: Optional[str] = None,
    ) -> List[ReviewRequest]:
        """List review requests for a project, optionally filtered by status."""
        stmt = select(ReviewRequest).where(ReviewRequest.project_id == project_id)
        if status:
            stmt = stmt.where(ReviewRequest.status == status)
        stmt = stmt.order_by(ReviewRequest.created_at.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_review_request(self, review_id: UUID) -> Optional[ReviewRequest]:
        """Get a single review request by id."""
        result = await self.db.execute(
            select(ReviewRequest).where(ReviewRequest.id == review_id)
        )
        return result.scalar_one_or_none()

    async def add_comment(
        self,
        review_id: UUID,
        author_id: UUID,
        content: str,
        file_path: Optional[str] = None,
        line_number: Optional[int] = None,
        side: Optional[str] = None,
        parent_id: Optional[UUID] = None,
        suggestion: Optional[str] = None,
    ) -> ReviewComment:
        """Add a comment to a review request."""
        rr = await self.get_review_request(review_id)
        if not rr:
            raise ValueError("Review request not found")

        comment = ReviewComment(
            review_request_id=review_id,
            author_id=author_id,
            content=content,
            file_path=file_path,
            line_number=line_number,
            side=side,
            parent_id=parent_id,
            suggestion=suggestion,
        )
        self.db.add(comment)
        await self.db.flush()
        return comment

    async def list_comments(self, review_id: UUID) -> List[ReviewComment]:
        """List comments for a review request."""
        result = await self.db.execute(
            select(ReviewComment)
            .where(ReviewComment.review_request_id == review_id)
            .order_by(ReviewComment.created_at.asc())
        )
        return list(result.scalars().all())

    async def _mutate_status(self, review_id: UUID, status: str) -> Optional[ReviewRequest]:
        rr = await self.get_review_request(review_id)
        if not rr:
            return None
        rr.status = status
        await self.db.flush()
        return rr

    async def close_review(self, review_id: UUID) -> Optional[ReviewRequest]:
        return await self._mutate_status(review_id, "closed")

    async def merge_review(
        self,
        review_id: UUID,
        merged_by_id: UUID,
        head_commit: Optional[str] = None,
    ) -> Optional[ReviewRequest]:
        rr = await self.get_review_request(review_id)
        if not rr:
            return None
        rr.status = "merged"
        rr.merged_at = datetime.now(timezone.utc)
        rr.merged_by_id = merged_by_id
        if head_commit:
            rr.head_commit = head_commit
        await self.db.flush()
        return rr

    async def approve_review(self, review_id: UUID, user_id: UUID) -> Optional[ReviewRequest]:
        rr = await self.get_review_request(review_id)
        if not rr:
            return None
        if user_id not in rr.approved_by:
            rr.approved_by = list(rr.approved_by) + [user_id]
            await self.db.flush()
        return rr

    async def request_changes(self, review_id: UUID, user_id: UUID) -> Optional[ReviewRequest]:
        rr = await self.get_review_request(review_id)
        if not rr:
            return None
        if user_id not in rr.changes_requested_by:
            rr.changes_requested_by = list(rr.changes_requested_by) + [user_id]
            await self.db.flush()
        return rr

    async def resolve_comment(
        self, comment_id: UUID, resolved_by_id: UUID
    ) -> Optional[ReviewComment]:
        result = await self.db.execute(
            select(ReviewComment).where(ReviewComment.id == comment_id)
        )
        comment = result.scalar_one_or_none()
        if not comment:
            return None
        comment.is_resolved = True
        comment.resolved_by_id = resolved_by_id
        comment.resolved_at = datetime.now(timezone.utc)
        await self.db.flush()
        return comment
