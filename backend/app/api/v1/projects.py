"""
Project routes.
"""

from datetime import timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.models.models import User, Project, ProjectMember, WorkspaceMember
from app.schemas.auth import Project as ProjectSchema, ProjectCreate, ProjectUpdate, ProjectMember as ProjectMemberSchema, ProjectMemberAdd, ProjectMemberUpdate

router = APIRouter()


SAMPLE_PROJECT_NAME = "Apple Watch"
SAMPLE_PROJECT_SLUG = "apple-watch"
SAMPLE_PROJECT_DESCRIPTION = "Sample Apple Watch project"


@router.get("", response_model=list[ProjectSchema])
async def list_projects(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List projects in workspace."""
    from sqlalchemy import select
    # Check workspace access
    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="No access to workspace")

    result = await db.execute(
        select(Project)
        .where(Project.workspace_id == workspace_id)
        .where(Project.is_archived == False)
        .order_by(Project.updated_at.desc())
    )
    return list(result.scalars().all())


@router.post("", response_model=ProjectSchema, status_code=status.HTTP_201_CREATED)
async def create_project(
    workspace_id: UUID,
    request: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new project."""
    from sqlalchemy import select
    # Check workspace access and role
    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(WorkspaceMember.role.in_(["owner", "admin", "member"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="No permission to create projects")

    # Check slug availability
    existing = await db.execute(
        select(Project).where(Project.workspace_id == workspace_id).where(Project.slug == request.slug)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Slug already taken in this workspace")

    project = Project(
        workspace_id=workspace_id,
        name=request.name,
        slug=request.slug,
        description=request.description,
        language=request.language,
        framework=request.framework,
    )
    db.add(project)
    await db.flush()

    # Add creator as owner
    member = ProjectMember(
        project_id=project.id,
        user_id=current_user.id,
        role="owner",
    )
    db.add(member)
    await db.flush()
    await db.refresh(project)
    return project


@router.post("/sample", response_model=ProjectSchema, status_code=status.HTTP_201_CREATED)
async def create_sample_project(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create the sample project 'Apple Watch'."""
    from sqlalchemy import select
    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(WorkspaceMember.role.in_(["owner", "admin", "member"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No permission to create projects")

    existing = await db.execute(
        select(Project).where(Project.workspace_id == workspace_id).where(Project.slug == SAMPLE_PROJECT_SLUG)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sample project already exists in this workspace")

    project = Project(
        workspace_id=workspace_id,
        name=SAMPLE_PROJECT_NAME,
        slug=SAMPLE_PROJECT_SLUG,
        description=SAMPLE_PROJECT_DESCRIPTION,
    )
    db.add(project)
    await db.flush()

    member = ProjectMember(
        project_id=project.id,
        user_id=current_user.id,
        role="owner",
    )
    db.add(member)
    await db.flush()
    await db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectSchema)
async def get_project(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get project details."""
    from sqlalchemy import select
    result = await db.execute(
        select(Project)
        .join(ProjectMember, Project.id == ProjectMember.project_id)
        .where(Project.id == project_id)
        .where(ProjectMember.user_id == current_user.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectSchema)
async def update_project(
    project_id: UUID,
    request: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update project."""
    from sqlalchemy import select, update
    result = await db.execute(
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == current_user.id)
        .where(ProjectMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    await db.execute(
        update(Project)
        .where(Project.id == project_id)
        .values(**request.model_dump(exclude_unset=True))
    )
    await db.flush()
    return await get_project(project_id, current_user, db)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Delete project."""
    from sqlalchemy import select, delete
    result = await db.execute(
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == current_user.id)
        .where(ProjectMember.role == "owner")
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Only owner can delete project")

    await db.execute(delete(Project).where(Project.id == project_id))
    await db.flush()


@router.get("/{project_id}/members", response_model=list[ProjectMemberSchema])
async def list_project_members(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List project members."""
    from sqlalchemy import select
    result = await db.execute(
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .join(User, ProjectMember.user_id == User.id)
    )
    return list(result.scalars().all())


@router.post("/{project_id}/members", response_model=ProjectMemberSchema, status_code=status.HTTP_201_CREATED)
async def add_project_member(
    project_id: UUID,
    request: ProjectMemberAdd,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Add project member."""
    from sqlalchemy import select, update
    result = await db.execute(
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == current_user.id)
        .where(ProjectMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    # Check if already member
    existing = await db.execute(
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == request.user_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Already a member")

    member = ProjectMember(
        project_id=project_id,
        user_id=request.user_id,
        role=request.role,
    )
    db.add(member)
    await db.flush()
    await db.refresh(member)
    return member


@router.patch("/{project_id}/members/{user_id}", response_model=ProjectMemberSchema)
async def update_project_member(
    project_id: UUID,
    user_id: UUID,
    request: ProjectMemberUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update project member role."""
    from sqlalchemy import select, update
    result = await db.execute(
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == current_user.id)
        .where(ProjectMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot change own role")

    await db.execute(
        update(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == user_id)
        .values(role=request.role)
    )
    await db.flush()
    return await get_project_member(project_id, user_id, current_user, db)


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_project_member(
    project_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Remove project member."""
    from sqlalchemy import select, delete
    result = await db.execute(
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == current_user.id)
        .where(ProjectMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot remove self")

    await db.execute(
        delete(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == user_id)
    )
    await db.flush()


async def get_project_member(
    project_id: UUID,
    user_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> ProjectMemberSchema:
    from sqlalchemy import select
    result = await db.execute(
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .where(ProjectMember.user_id == user_id)
    )
    return result.scalar_one()