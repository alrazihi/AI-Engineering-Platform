"""
Repository routes.
"""

from datetime import timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, update
from uuid import UUID

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.models.models import User, Project, Repository, Workspace, WorkspaceMember
from app.schemas.auth import Repository as RepositorySchema, RepositoryCreate, RepositoryUpdate

router = APIRouter()


def _check_workspace_access(
    project_workspace_id: UUID,
    current_user_id: UUID,
) -> bool:
    """Workspace access checks happen at the service layer; here we just validate project."""
    return True


@router.get("", response_model=list[RepositorySchema])
async def list_repositories(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List repositories accessible to the user."""
    result = await db.execute(
        select(Repository)
        .join(Project, Project.id == Repository.project_id)
        .join(Workspace, Workspace.id == Project.workspace_id)
        .join(
            WorkspaceMember,
            WorkspaceMember.workspace_id == Workspace.id,
        )
        .where(WorkspaceMember.user_id == current_user.id)
    )
    return list(result.scalars().all())


@router.post("", response_model=RepositorySchema, status_code=status.HTTP_201_CREATED)
async def create_repository(
    request: RepositoryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new repository connection."""
    # Verify project access via workspace membership
    result = await db.execute(
        select(Project)
        .join(Workspace, Workspace.id == Project.workspace_id)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(Project.id == request.project_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=403, detail="No access to this project")

    # Check name availability within project
    existing = await db.execute(
        select(Repository).where(
            Repository.project_id == request.project_id,
            Repository.name == request.name,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Repository name already taken in this project")

    external_id = request.external_id or f"{request.provider}:{request.name}"
    url = request.url or request.clone_url
    clone_url = request.clone_url or request.url
    full_name = request.full_name or request.name
    if not url or not clone_url:
        raise HTTPException(status_code=422, detail="Repository url or clone_url is required")

    repo = Repository(
        project_id=request.project_id,
        name=request.name,
        provider=request.provider,
        external_id=external_id,
        url=url,
        full_name=full_name,
        clone_url=clone_url,
        ssh_url=request.ssh_url,
        default_branch=request.default_branch,
        description=request.description,
        is_private=request.is_private,
    )
    db.add(repo)
    await db.flush()
    await db.refresh(repo)
    return repo


@router.get("/{repository_id}", response_model=RepositorySchema)
async def get_repository(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get repository details."""
    result = await db.execute(
        select(Repository).where(Repository.id == repository_id)
    )
    repo = result.scalar_one_or_none()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Check access via project/workspace membership
    result = await db.execute(
        select(WorkspaceMember)
        .join(Workspace, Workspace.id == WorkspaceMember.workspace_id)
        .join(Project, Project.workspace_id == Workspace.id)
        .where(Project.id == repo.project_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="No access to this repository")

    return repo


@router.patch("/{repository_id}", response_model=RepositorySchema)
async def update_repository(
    repository_id: UUID,
    request: RepositoryUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update repository metadata."""
    result = await db.execute(select(Repository).where(Repository.id == repository_id))
    repo = result.scalar_one_or_none()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Check access via project/workspace membership
    result = await db.execute(
        select(WorkspaceMember)
        .join(Workspace, Workspace.id == WorkspaceMember.workspace_id)
        .join(Project, Project.workspace_id == Workspace.id)
        .where(Project.id == repo.project_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="No access to update this repository")

    update_data = request.model_dump(exclude_unset=True)
    await db.execute(
        update(Repository).where(Repository.id == repository_id).values(**update_data)
    )
    await db.flush()
    await db.refresh(repo)
    return repo


@router.delete("/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_repository(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Delete a repository connection."""
    result = await db.execute(select(Repository).where(Repository.id == repository_id))
    repo = result.scalar_one_or_none()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Check access via project/workspace membership
    result = await db.execute(
        select(WorkspaceMember)
        .join(Workspace, Workspace.id == WorkspaceMember.workspace_id)
        .join(Project, Project.workspace_id == Workspace.id)
        .where(Project.id == repo.project_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="No access to delete this repository")

    await db.execute(delete(Repository).where(Repository.id == repository_id))
    await db.flush()