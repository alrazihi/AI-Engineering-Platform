"""
Admin settings and model provider configuration routes.

Organization-scoped provider management is restricted to org owners/admins.
System-wide endpoints are restricted to super admins.
"""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func

from app.db.database import get_db_session
from app.api.deps import get_current_user, get_current_superuser
from app.models.models import (
    User,
    Organization,
    OrganizationMember,
    OrganizationRole,
    ModelProvider,
    ProviderType,
    AuditLog,
    AuditAction,
)
from app.schemas.auth import (
    ModelProvider as ModelProviderSchema,
    ModelProviderCreate,
    ModelProviderUpdate,
    ProviderType as SchemaProviderType,
)
from app.services.secrets import encrypt_secret
from app.services.terminal import log_audit

router = APIRouter()


async def require_org_admin(
    organization_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> OrganizationMember:
    """Verify the current user is an owner or admin of the organization."""
    result = await db.execute(
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.user_id == current_user.id)
        .where(OrganizationMember.role.in_([OrganizationRole.OWNER, OrganizationRole.ADMIN]))
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    return member


def _mask_key(key: Optional[str]) -> Optional[str]:
    if not key:
        return None
    return f"{key[:4]}...{key[-4:]}" if len(key) > 8 else "****"


@router.get(
    "/organizations/{organization_id}/providers",
    response_model=List[ModelProviderSchema],
    tags=["Admin"],
)
async def list_providers(
    organization_id: UUID,
    _member: OrganizationMember = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db_session),
):
    """List model providers configured for an organization."""
    # Verify organization exists
    org = await db.execute(select(Organization).where(Organization.id == organization_id))
    if not org.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Organization not found")

    result = await db.execute(
        select(ModelProvider)
        .where(ModelProvider.organization_id == organization_id)
        .order_by(ModelProvider.priority.desc(), ModelProvider.created_at)
    )
    providers = list(result.scalars().all())
    return [
        ModelProviderSchema(
            id=p.id,
            organization_id=p.organization_id,
            name=p.name,
            provider_type=p.provider_type.value,
            api_base_url=p.api_base_url,
            models=p.models or [],
            default_model=p.default_model,
            is_enabled=p.is_enabled,
            priority=p.priority,
            rate_limit_rpm=p.rate_limit_rpm,
            rate_limit_tpm=p.rate_limit_tpm,
            monthly_budget=p.monthly_budget,
            api_key_masked=_mask_key(p.api_key_encrypted.decode("utf-8") if isinstance(p.api_key_encrypted, bytes) else p.api_key_encrypted) if p.api_key_encrypted else None,
            has_api_key=bool(p.api_key_encrypted),
            current_month_spend=p.current_month_spend,
            last_used_at=p.last_used_at,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
        for p in providers
    ]


@router.post(
    "/organizations/{organization_id}/providers",
    response_model=ModelProviderSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin"],
)
async def create_provider(
    organization_id: UUID,
    request: ModelProviderCreate,
    _member: OrganizationMember = Depends(require_org_admin),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a model provider for an organization (API key is encrypted at rest)."""
    org = await db.execute(select(Organization).where(Organization.id == organization_id))
    if not org.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Organization not found")

    existing = await db.execute(
        select(ModelProvider).where(
            ModelProvider.organization_id == organization_id,
            ModelProvider.name == request.name,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Provider name already exists")

    encrypted = encrypt_secret(request.api_key)
    provider = ModelProvider(
        organization_id=organization_id,
        name=request.name,
        provider_type=request.provider_type.value,
        api_base_url=request.api_base_url,
        api_key_encrypted=encrypted.encode("utf-8"),
        models=request.models or [],
        default_model=request.default_model,
        is_enabled=request.is_enabled,
        priority=request.priority,
        rate_limit_rpm=request.rate_limit_rpm,
        rate_limit_tpm=request.rate_limit_tpm,
        monthly_budget=request.monthly_budget,
    )
    db.add(provider)
    await db.flush()
    await db.refresh(provider)

    await log_audit(
        db,
        action=AuditAction.PROVIDER_ADD,
        user_id=current_user.id,
        resource_type="model_provider",
        resource_id=provider.id,
        details={"name": provider.name, "provider_type": provider.provider_type.value, "organization_id": str(organization_id)},
    )
    await db.flush()

    return ModelProviderSchema(
        id=provider.id,
        organization_id=provider.organization_id,
        name=provider.name,
        provider_type=provider.provider_type.value,
        api_base_url=provider.api_base_url,
        models=provider.models or [],
        default_model=provider.default_model,
        is_enabled=provider.is_enabled,
        priority=provider.priority,
        rate_limit_rpm=provider.rate_limit_rpm,
        rate_limit_tpm=provider.rate_limit_tpm,
        monthly_budget=provider.monthly_budget,
        api_key_masked=_mask_key(request.api_key),
        has_api_key=True,
        current_month_spend=provider.current_month_spend,
        last_used_at=provider.last_used_at,
        created_at=provider.created_at,
        updated_at=provider.updated_at,
    )


@router.patch(
    "/organizations/{organization_id}/providers/{provider_id}",
    response_model=ModelProviderSchema,
    tags=["Admin"],
)
async def update_provider(
    organization_id: UUID,
    provider_id: UUID,
    request: ModelProviderUpdate,
    _member: OrganizationMember = Depends(require_org_admin),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update a model provider."""
    result = await db.execute(
        select(ModelProvider).where(
            ModelProvider.id == provider_id,
            ModelProvider.organization_id == organization_id,
        )
    )
    provider = result.scalar_one_or_none()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    update_data = request.model_dump(exclude_unset=True)
    if "provider_type" in update_data and update_data["provider_type"] is not None:
        update_data["provider_type"] = update_data["provider_type"].value

    if "api_key" in update_data and update_data["api_key"] is not None:
        encrypted = encrypt_secret(update_data.pop("api_key"))
        provider.api_key_encrypted = encrypted.encode("utf-8")

    for field, value in update_data.items():
        setattr(provider, field, value)

    await db.flush()
    await db.refresh(provider)

    await log_audit(
        db,
        action=AuditAction.PROVIDER_UPDATE,
        user_id=current_user.id,
        resource_type="model_provider",
        resource_id=provider.id,
        details={"name": provider.name, "updated_fields": list(update_data.keys()), "organization_id": str(organization_id)},
    )
    await db.flush()

    return ModelProviderSchema(
        id=provider.id,
        organization_id=provider.organization_id,
        name=provider.name,
        provider_type=provider.provider_type.value,
        api_base_url=provider.api_base_url,
        models=provider.models or [],
        default_model=provider.default_model,
        is_enabled=provider.is_enabled,
        priority=provider.priority,
        rate_limit_rpm=provider.rate_limit_rpm,
        rate_limit_tpm=provider.rate_limit_tpm,
        monthly_budget=provider.monthly_budget,
        api_key_masked=_mask_key(provider.api_key_encrypted.decode("utf-8") if isinstance(provider.api_key_encrypted, bytes) else provider.api_key_encrypted) if provider.api_key_encrypted else None,
        has_api_key=bool(provider.api_key_encrypted),
        current_month_spend=provider.current_month_spend,
        last_used_at=provider.last_used_at,
        created_at=provider.created_at,
        updated_at=provider.updated_at,
    )


@router.delete(
    "/organizations/{organization_id}/providers/{provider_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Admin"],
)
async def delete_provider(
    organization_id: UUID,
    provider_id: UUID,
    _member: OrganizationMember = Depends(require_org_admin),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Delete a model provider."""
    result = await db.execute(
        select(ModelProvider).where(
            ModelProvider.id == provider_id,
            ModelProvider.organization_id == organization_id,
        )
    )
    provider = result.scalar_one_or_none()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    await db.execute(delete(ModelProvider).where(ModelProvider.id == provider_id))
    await db.flush()

    await log_audit(
        db,
        action=AuditAction.PROVIDER_DELETE,
        user_id=current_user.id,
        resource_type="model_provider",
        resource_id=provider_id,
        details={"name": provider.name, "organization_id": str(organization_id)},
    )
    await db.flush()


@router.get(
    "/organizations/{organization_id}/settings",
    response_model=dict,
    tags=["Admin"],
)
async def get_settings(
    organization_id: UUID,
    _member: OrganizationMember = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db_session),
):
    """Get organization settings."""
    org = await db.execute(select(Organization).where(Organization.id == organization_id))
    org = org.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org.settings or {}


@router.patch(
    "/organizations/{organization_id}/settings",
    response_model=dict,
    tags=["Admin"],
)
async def update_settings(
    organization_id: UUID,
    request: dict,
    _member: OrganizationMember = Depends(require_org_admin),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update organization settings (free-form JSON config)."""
    org = await db.execute(select(Organization).where(Organization.id == organization_id))
    org = org.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    merged = {**(org.settings or {}), **request}
    await db.execute(
        update(Organization).where(Organization.id == organization_id).values(settings=merged)
    )
    await db.flush()

    await log_audit(
        db,
        action=AuditAction.SETTINGS_CHANGE,
        user_id=current_user.id,
        resource_type="organization",
        resource_id=organization_id,
        details={"updated_keys": list(request.keys()), "organization_id": str(organization_id)},
    )
    await db.flush()
    return merged


# ---------------------------------------------------------------------------
# System-wide admin endpoints (super admin only)
# ---------------------------------------------------------------------------


@router.get("/system/providers", response_model=List[ModelProviderSchema], tags=["Admin"])
async def list_all_providers(
    current_user: User = Depends(get_current_superuser),
    db: AsyncSession = Depends(get_db_session),
):
    """List all model providers across all organizations (super admin)."""
    result = await db.execute(select(ModelProvider).order_by(ModelProvider.organization_id, ModelProvider.priority.desc()))
    providers = list(result.scalars().all())
    return [
        ModelProviderSchema(
            id=p.id,
            organization_id=p.organization_id,
            name=p.name,
            provider_type=p.provider_type.value,
            api_base_url=p.api_base_url,
            models=p.models or [],
            default_model=p.default_model,
            is_enabled=p.is_enabled,
            priority=p.priority,
            rate_limit_rpm=p.rate_limit_rpm,
            rate_limit_tpm=p.rate_limit_tpm,
            monthly_budget=p.monthly_budget,
            api_key_masked=_mask_key(p.api_key_encrypted.decode("utf-8") if isinstance(p.api_key_encrypted, bytes) else p.api_key_encrypted) if p.api_key_encrypted else None,
            has_api_key=bool(p.api_key_encrypted),
            current_month_spend=p.current_month_spend,
            last_used_at=p.last_used_at,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
        for p in providers
    ]


@router.get("/system/status", response_model=dict, tags=["Admin"])
async def system_status(
    current_user: User = Depends(get_current_superuser),
    db: AsyncSession = Depends(get_db_session),
):
    """Return high-level system status (super admin)."""
    org_count = (await db.execute(select(func.count(Organization.id)))).scalar_one()
    provider_count = (await db.execute(select(func.count(ModelProvider.id)))).scalar_one()
    enabled_provider_count = (
        await db.execute(select(func.count(ModelProvider.id)).where(ModelProvider.is_enabled == True))  # noqa: E712
    ).scalar_one()
    return {
        "organizations": org_count,
        "providers": provider_count,
        "enabled_providers": enabled_provider_count,
        "providers_configured": provider_count > 0,
    }
