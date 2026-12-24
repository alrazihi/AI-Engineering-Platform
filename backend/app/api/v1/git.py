"""
Git and source control API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID

from app.db.database import get_db_session
from app.api.deps import get_current_user, _verify_project_access
from app.models.models import User, Project
from app.schemas.auth import GitCommitRequest, GitPushRequest, GitPullRequest
from app.services.git import GitService

router = APIRouter(tags=["Git"])


@router.get("/projects/{project_id}/status")
async def get_git_status(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get Git status."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    return await service.get_status(project_id)


@router.get("/projects/{project_id}/diff")
async def get_git_diff(
    project_id: UUID,
    staged: bool = Query(False),
    file: str = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get Git diff."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    return await service.get_diff(project_id, staged=staged, file_path=file)


@router.post("/projects/{project_id}/commit")
async def create_commit(
    project_id: UUID,
    request: GitCommitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a commit."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    result = await service.commit(
        project_id=project_id,
        message=request.message,
        files=request.files,
        amend=request.amend,
        signoff=request.signoff,
    )
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/projects/{project_id}/push")
async def push_commits(
    project_id: UUID,
    request: GitPushRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Push commits."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    result = await service.push(
        project_id=project_id,
        remote=request.remote,
        branch=request.branch,
        force=request.force,
        tags=request.tags,
    )
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/projects/{project_id}/pull")
async def pull_changes(
    project_id: UUID,
    request: GitPullRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Pull changes."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    result = await service.pull(
        project_id=project_id,
        remote=request.remote,
        branch=request.branch,
        rebase=request.rebase,
    )
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.get("/projects/{project_id}/branches")
async def list_branches(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List Git branches."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    return await service.list_branches(project_id)


@router.get("/projects/{project_id}/commits")
async def list_commits(
    project_id: UUID,
    branch: str = Query(None),
    path: str = Query(None),
    limit: int = Query(50, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List commits."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    return await service.list_commits(project_id, branch=branch, path=path, limit=limit)


@router.post("/projects/{project_id}/stage")
async def stage_files(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Stage files."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    result = await service.stage_files(project_id, request.get("files", []))
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/projects/{project_id}/unstage")
async def unstage_files(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Unstage files."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    result = await service.unstage_files(project_id, request.get("files", []))
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/projects/{project_id}/checkout")
async def checkout_branch(
    project_id: UUID,
    branch: str = Query(...),
    create_new: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Checkout a branch."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    result = await service.checkout_branch(project_id, branch, create_new=create_new)
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/projects/{project_id}/revert")
async def revert_commit(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Revert a commit."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    service = GitService(db)
    result = await service.revert_commit(project_id, request.get("sha"))
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result