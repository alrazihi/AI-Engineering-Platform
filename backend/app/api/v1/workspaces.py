"""
Workspace routes.
"""

from datetime import timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.models.models import User, Workspace, WorkspaceMember, OrganizationMember
from app.schemas.auth import Workspace, WorkspaceCreate, WorkspaceUpdate, WorkspaceMember

router = APIRouter()


@router.get("", response_model=list[Workspace])
async def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List workspaces user has access to."""
    from sqlalchemy import select
    result = await db.execute(
        select(Workspace)
        .join(WorkspaceMember, Workspace.id == WorkspaceMember.workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    return list(result.scalars().all())


@router.post("", response_model=Workspace, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    request: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new workspace."""
    from sqlalchemy import select
    # Check user has access to organization
    # In real implementation, organization_id would be in request
    raise HTTPException(status_code=501, detail="Organization context required")


@router.get("/{workspace_id}", response_model=Workspace)
async def get_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get workspace details."""
    from sqlalchemy import select
    result = await db.execute(
        select(Workspace)
        .join(WorkspaceMember, Workspace.id == WorkspaceMember.workspace_id)
        .where(Workspace.id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return workspace


@router.patch("/{workspace_id}", response_model=Workspace)
async def update_workspace(
    workspace_id: UUID,
    request: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update workspace."""
    from sqlalchemy import select, update
    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(WorkspaceMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    await db.execute(
        update(Workspace)
        .where(Workspace.id == workspace_id)
        .values(**request.model_dump(exclude_unset=True))
    )
    await db.flush()
    return await get_workspace(workspace_id, current_user, db)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Delete workspace."""
    from sqlalchemy import select, delete
    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(WorkspaceMember.role == "owner")
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Only owner can delete workspace")

    await db.execute(delete(Workspace).where(Workspace.id == workspace_id))
    await db.flush()


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMember])
async def list_workspace_members(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List workspace members."""
    from sqlalchemy import select
    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .join(User, WorkspaceMember.user_id == User.id)
    )
    return list(result.scalars().all())


@router.post("/{workspace_id}/members", response_model=WorkspaceMember, status_code=status.HTTP_201_CREATED)
async def add_workspace_member(
    workspace_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Add workspace member."""
    from sqlalchemy import select, update
    user_id = UUID(request["user_id"])
    role = request["role"]

    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(WorkspaceMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    # Check if already member
    existing = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == user_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Already a member")

    member = WorkspaceMember(
        workspace_id=workspace_id,
        user_id=user_id,
        role=role,
    )
    db.add(member)
    await db.flush()
    await db.refresh(member)
    return member


@router.patch("/{workspace_id}/members/{user_id}", response_model=WorkspaceMember)
async def update_workspace_member(
    workspace_id: UUID,
    user_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update workspace member role."""
    from sqlalchemy import select, update
    role = request["role"]

    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(WorkspaceMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot change own role")

    await db.execute(
        update(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == user_id)
        .values(role=role)
    )
    await db.flush()
    return await get_workspace_member(workspace_id, user_id, current_user, db)


@router.delete("/{workspace_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_workspace_member(
    workspace_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Remove workspace member."""
    from sqlalchemy import select, delete
    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
        .where(WorkspaceMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot remove self")

    await db.execute(
        delete(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == user_id)
    )
    await db.flush()


async def get_workspace_member(
    workspace_id: UUID,
    user_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> WorkspaceMember:
    from sqlalchemy import select
    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == user_id)
    )
    return result.scalar_one()