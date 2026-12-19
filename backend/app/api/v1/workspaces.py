"""
Workspace routes.
"""

from datetime import timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.db.database import get_db_session
from app.api.deps import get_current_user, get_current_user_optional
from app.models.models import User, Workspace as WorkspaceModel, WorkspaceMember as WorkspaceMemberModel, Organization as OrganizationModel, OrganizationMember as OrganizationMemberModel
from app.schemas.auth import Workspace as WorkspaceSchema, WorkspaceCreate, WorkspaceUpdate, WorkspaceMember as WorkspaceMemberSchema

router = APIRouter()


@router.get("", response_model=list[WorkspaceSchema])
async def list_workspaces(
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db_session),
):
    """List workspaces user has access to."""
    from sqlalchemy import select
    if not current_user:
        return []
    result = await db.execute(
        select(WorkspaceModel)
        .join(WorkspaceMemberModel, WorkspaceModel.id == WorkspaceMemberModel.workspace_id)
        .where(WorkspaceMemberModel.user_id == current_user.id)
    )
    return list(result.scalars().all())


@router.post("", response_model=WorkspaceSchema, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    request: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new workspace."""
    from sqlalchemy import select
    # Verify the organization exists
    result = await db.execute(
        select(OrganizationModel).where(OrganizationModel.id == request.organization_id)
    )
    organization = result.scalar_one_or_none()
    if not organization:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Verify the current user has access to the organization
    result = await db.execute(
        select(OrganizationMemberModel).where(
            OrganizationMemberModel.organization_id == request.organization_id,
            OrganizationMemberModel.user_id == current_user.id,
        )
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")

    workspace = WorkspaceModel(
        organization_id=request.organization_id,
        name=request.name,
        slug=request.slug,
        description=request.description,
        settings=request.settings,
    )
    db.add(workspace)
    await db.flush()

    # Add creator as owner
    member = WorkspaceMemberModel(
        workspace_id=workspace.id,
        user_id=current_user.id,
        role="owner",
    )
    db.add(member)
    await db.flush()
    await db.refresh(workspace)
    return workspace


@router.get("/{workspace_id}", response_model=WorkspaceSchema)
async def get_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get workspace details."""
    from sqlalchemy import select
    result = await db.execute(
        select(WorkspaceModel)
        .join(WorkspaceMemberModel, WorkspaceModel.id == WorkspaceMemberModel.workspace_id)
        .where(WorkspaceModel.id == workspace_id)
        .where(WorkspaceMemberModel.user_id == current_user.id)
    )
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return workspace


@router.patch("/{workspace_id}", response_model=WorkspaceSchema)
async def update_workspace(
    workspace_id: UUID,
    request: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update workspace."""
    from sqlalchemy import select, update
    result = await db.execute(
        select(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == current_user.id)
        .where(WorkspaceMemberModel.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    await db.execute(
        update(WorkspaceModel)
        .where(WorkspaceModel.id == workspace_id)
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
        select(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == current_user.id)
        .where(WorkspaceMemberModel.role == "owner")
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Only owner can delete workspace")

    await db.execute(delete(WorkspaceModel).where(WorkspaceModel.id == workspace_id))
    await db.flush()


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberSchema])
async def list_workspace_members(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List workspace members."""
    from sqlalchemy import select
    result = await db.execute(
        select(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .join(User, WorkspaceMemberModel.user_id == User.id)
    )
    return list(result.scalars().all())


@router.post("/{workspace_id}/members", response_model=WorkspaceMemberSchema, status_code=status.HTTP_201_CREATED)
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
        select(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == current_user.id)
        .where(WorkspaceMemberModel.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    # Check if already member
    existing = await db.execute(
        select(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == user_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Already a member")

    member = WorkspaceMemberModel(
        workspace_id=workspace_id,
        user_id=user_id,
        role=role,
    )
    db.add(member)
    await db.flush()
    await db.refresh(member)
    return member


@router.patch("/{workspace_id}/members/{user_id}", response_model=WorkspaceMemberSchema)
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
        select(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == current_user.id)
        .where(WorkspaceMemberModel.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot change own role")

    await db.execute(
        update(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == user_id)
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
        select(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == current_user.id)
        .where(WorkspaceMemberModel.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot remove self")

    await db.execute(
        delete(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == user_id)
    )
    await db.flush()


async def get_workspace_member(
    workspace_id: UUID,
    user_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> WorkspaceMemberSchema:
    from sqlalchemy import select
    result = await db.execute(
        select(WorkspaceMemberModel)
        .where(WorkspaceMemberModel.workspace_id == workspace_id)
        .where(WorkspaceMemberModel.user_id == user_id)
    )
    return result.scalar_one()