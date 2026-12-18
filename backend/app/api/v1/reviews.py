"""
Pull request / code review API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from typing import List, Optional

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.models.models import User, Project
from app.schemas.auth import (
    ReviewRequestCreate,
    ReviewRequest,
    ReviewCommentCreate,
    ReviewComment,
)
from app.services.reviews import ReviewService

router = APIRouter(prefix="/reviews", tags=["Reviews"])


def _review_request_to_dict(rr) -> dict:
    return {
        "id": str(rr.id),
        "project_id": str(rr.project_id),
        "author_id": str(rr.author_id),
        "title": rr.title,
        "description": rr.description,
        "source_branch": rr.source_branch,
        "target_branch": rr.target_branch,
        "status": rr.status,
        "is_draft": rr.is_draft,
        "reviewers": [str(r) for r in rr.reviewers],
        "approved_by": [str(r) for r in rr.approved_by],
        "changes_requested_by": [str(r) for r in rr.changes_requested_by],
        "created_at": rr.created_at.isoformat() if rr.created_at else None,
        "base_commit": rr.base_commit,
        "head_commit": rr.head_commit,
    }


def _review_comment_to_dict(c) -> dict:
    return {
        "id": str(c.id),
        "review_request_id": str(c.review_request_id),
        "author_id": str(c.author_id),
        "content": c.content,
        "file_path": c.file_path,
        "line_number": c.line_number,
        "side": c.side,
        "is_resolved": c.is_resolved,
        "resolved_by_id": str(c.resolved_by_id) if c.resolved_by_id else None,
        "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
        "parent_id": str(c.parent_id) if c.parent_id else None,
        "suggestion": c.suggestion,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_review_request(
    request: ReviewRequestCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new review request (pull request)."""
    service = ReviewService(db)
    try:
        rr = await service.create_review_request(
            project_id=request.project_id,
            author_id=current_user.id,
            title=request.title,
            description=request.description,
            source_branch=request.source_branch,
            target_branch=request.target_branch,
            reviewers=None,
            is_draft=request.is_draft,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _review_request_to_dict(rr)


@router.get("")
async def list_review_requests(
    project_id: UUID = Query(...),
    status: Optional[str] = Query(None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List review requests for a project."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    service = ReviewService(db)
    reviews = await service.list_review_requests(project_id, status=status)
    return [_review_request_to_dict(r) for r in reviews]


@router.get("/{review_id}")
async def get_review_request(
    review_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get a review request by id."""
    service = ReviewService(db)
    rr = await service.get_review_request(review_id)
    if not rr:
        raise HTTPException(status_code=404, detail="Review request not found")
    return _review_request_to_dict(rr)


@router.post("/{review_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_comment(
    review_id: UUID,
    request: ReviewCommentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Add a comment to a review request."""
    service = ReviewService(db)
    try:
        comment = await service.add_comment(
            review_id=review_id,
            author_id=current_user.id,
            content=request.content,
            file_path=request.file_path,
            line_number=request.line_number,
            side=request.side,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _review_comment_to_dict(comment)


@router.get("/{review_id}/comments")
async def list_comments(
    review_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List comments for a review request."""
    service = ReviewService(db)
    rr = await service.get_review_request(review_id)
    if not rr:
        raise HTTPException(status_code=404, detail="Review request not found")
    comments = await service.list_comments(review_id)
    return [_review_comment_to_dict(c) for c in comments]


@router.post("/{review_id}/approve")
async def approve_review(
    review_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Approve a review request."""
    service = ReviewService(db)
    rr = await service.approve_review(review_id, current_user.id)
    if not rr:
        raise HTTPException(status_code=404, detail="Review request not found")
    return _review_request_to_dict(rr)


@router.post("/{review_id}/changes")
async def request_changes(
    review_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Request changes on a review request."""
    service = ReviewService(db)
    rr = await service.request_changes(review_id, current_user.id)
    if not rr:
        raise HTTPException(status_code=404, detail="Review request not found")
    return _review_request_to_dict(rr)


@router.post("/{review_id}/close")
async def close_review(
    review_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Close a review request."""
    service = ReviewService(db)
    rr = await service.close_review(review_id)
    if not rr:
        raise HTTPException(status_code=404, detail="Review request not found")
    return {"status": "closed"}


@router.post("/{review_id}/merge")
async def merge_review(
    review_id: UUID,
    head_commit: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Merge a review request."""
    service = ReviewService(db)
    rr = await service.merge_review(review_id, current_user.id, head_commit=head_commit)
    if not rr:
        raise HTTPException(status_code=404, detail="Review request not found")
    return _review_request_to_dict(rr)
