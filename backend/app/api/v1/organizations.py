"""
Organization routes.
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.models.models import User, Organization as OrganizationModel, OrganizationMember
from app.schemas.auth import Organization, OrganizationCreate, OrganizationUpdate, OrganizationMember as OrganizationMemberSchema, OrganizationMemberInvite, OrganizationMemberUpdate

router = APIRouter()


@router.get("", response_model=list[Organization])
async def list_organizations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List organizations user is a member of."""
    from sqlalchemy import select
    result = await db.execute(
        select(OrganizationModel)
        .join(OrganizationMember, OrganizationModel.id == OrganizationMember.organization_id)
        .where(OrganizationMember.user_id == current_user.id)
    )
    return list(result.scalars().all())


@router.post("", response_model=Organization, status_code=status.HTTP_201_CREATED)
async def create_organization(
    request: OrganizationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new organization."""
    from sqlalchemy import select
    # Check slug availability
    existing = await db.execute(select(OrganizationModel).where(OrganizationModel.slug == request.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Slug already taken")

    org = OrganizationModel(
        name=request.name,
        slug=request.slug,
        description=request.description,
        billing_email=request.billing_email,
    )
    db.add(org)
    await db.flush()

    # Add creator as owner
    member = OrganizationMember(
        organization_id=org.id,
        user_id=current_user.id,
        role="owner",
        joined_at=datetime.now(timezone.utc),
    )
    db.add(member)
    await db.flush()
    await db.refresh(org)
    return org


@router.get("/{organization_id}", response_model=Organization)
async def get_organization(
    organization_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get organization details."""
    from sqlalchemy import select
    result = await db.execute(
        select(OrganizationModel)
        .join(OrganizationMember, OrganizationModel.id == OrganizationMember.organization_id)
        .where(OrganizationModel.id == organization_id)
        .where(OrganizationMember.user_id == current_user.id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.patch("/{organization_id}", response_model=Organization)
async def update_organization(
    organization_id: UUID,
    request: OrganizationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update organization."""
    from sqlalchemy import select, update
    # Check membership and role
    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == current_user.id)
        .where(OrganizationMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    await db.execute(
        update(OrganizationModel)
        .where(OrganizationModel.id == organization_id)
        .values(**request.model_dump(exclude_unset=True))
    )
    await db.flush()
    return await get_organization(organization_id, current_user, db)


@router.delete("/{organization_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_organization(
    organization_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Delete organization."""
    from sqlalchemy import select, delete
    # Check ownership
    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == current_user.id)
        .where(OrganizationMember.role == "owner")
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Only owner can delete organization")

    await db.execute(delete(OrganizationModel).where(OrganizationModel.id == organization_id))
    await db.flush()


@router.get("/{organization_id}/members", response_model=list[OrganizationMemberSchema])
async def list_members(
    organization_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List organization members."""
    from sqlalchemy import select
    # Check membership
    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == current_user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not a member")

    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .join(User, OrganizationMember.user_id == User.id)
    )
    return list(result.scalars().all())


@router.post("/{organization_id}/members", response_model=OrganizationMemberSchema, status_code=status.HTTP_201_CREATED)
async def invite_member(
    organization_id: UUID,
    request: OrganizationMemberInvite,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Invite member to organization."""
    from sqlalchemy import select, update
    # Check admin/owner
    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == current_user.id)
        .where(OrganizationMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    # Check if already member
    result = await db.execute(
        select(User).where(User.email == request.email)
    )
    user = result.scalar_one_or_none()
    if user:
        existing = await db.execute(
            select(OrganizationMember)
            .where(OrganizationMember.organization_id == organization_id)
            .where(OrganizationMember.user_id == user.id)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Already a member")

    # In production, send invitation email
    # For now, create pending membership
    member = OrganizationMember(
        organization_id=organization_id,
        user_id=user.id if user else None,  # Would be created when user accepts
        role=request.role,
        invited_by_id=current_user.id,
    )
    db.add(member)
    await db.flush()
    await db.refresh(member)
    return member


@router.patch("/{organization_id}/members/{user_id}", response_model=OrganizationMemberSchema)
async def update_member(
    organization_id: UUID,
    user_id: UUID,
    request: OrganizationMemberUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update member role."""
    from sqlalchemy import select, update
    # Check owner
    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == current_user.id)
        .where(OrganizationMember.role == "owner")
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Only owner can change roles")

    # Can't change own role
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot change own role")

    await db.execute(
        update(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == user_id)
        .values(role=request.role)
    )
    await db.flush()
    return await get_member(organization_id, user_id, current_user, db)


@router.delete("/{organization_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    organization_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Remove member from organization."""
    from sqlalchemy import select, delete
    # Check admin/owner
    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == current_user.id)
        .where(OrganizationMember.role.in_(["owner", "admin"]))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized")

    # Can't remove self
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot remove self")

    await db.execute(
        delete(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == user_id)
    )
    await db.flush()


async def get_member(
    organization_id: UUID,
    user_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> OrganizationMemberSchema:
    from sqlalchemy import select
    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == user_id)
    )
    return result.scalar_one()