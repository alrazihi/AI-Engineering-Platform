"""
Admin API endpoints for Model Gateway control center.
"""

from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.api.deps import get_current_user
from app.db.database import get_db_session
from app.models.models import (
    ModelProvider, ModelInfo, ModelRoutingPolicyModel,
    ProviderType, ModelTaskType, FallbackPolicy, RetryPolicy,
    User, UserRole,
)
from app.services.gateway import ModelGateway, CircuitBreaker, CircuitState


router = APIRouter(prefix="/model-gateway", tags=["model-gateway-admin"])


# ------------------------------------------------------------------
# Request/Response Models
# ------------------------------------------------------------------

class ProviderCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    provider_type: ProviderType
    api_base_url: Optional[str] = None
    api_key_encrypted: str
    models: List[str] = Field(default_factory=list)
    default_model: Optional[str] = None
    is_enabled: bool = True
    priority: int = 0
    rate_limit_rpm: Optional[int] = None
    rate_limit_tpm: Optional[int] = None
    monthly_budget: Optional[float] = None


class ProviderUpdate(BaseModel):
    name: Optional[str] = None
    api_base_url: Optional[str] = None
    api_key_encrypted: Optional[str] = None
    models: Optional[List[str]] = None
    default_model: Optional[str] = None
    is_enabled: Optional[bool] = None
    priority: Optional[int] = None
    rate_limit_rpm: Optional[int] = None
    rate_limit_tpm: Optional[int] = None
    monthly_budget: Optional[float] = None


class ProviderResponse(BaseModel):
    id: UUID
    name: str
    provider_type: ProviderType
    api_base_url: Optional[str]
    models: List[str]
    default_model: Optional[str]
    is_enabled: bool
    priority: int
    rate_limit_rpm: Optional[int]
    rate_limit_tpm: Optional[int]
    monthly_budget: Optional[float]
    current_month_spend: float
    last_used_at: Optional[str] = None

    class Config:
        from_attributes = True


class ModelInfoCreate(BaseModel):
    provider_id: UUID
    model_id: str = Field(..., min_length=1, max_length=200)
    context_window: int = Field(..., gt=0)
    max_output_tokens: Optional[int] = None
    input_price_per_1m: Optional[float] = None
    output_price_per_1m: Optional[float] = None
    capabilities: List[str] = Field(default_factory=list)
    allowed_task_types: List[str] = Field(default_factory=list)
    is_enabled: bool = True
    is_approved_by_admin: bool = False
    embedding_dimensions: Optional[int] = None
    stream_support: bool = False
    tool_calling_support: bool = False
    structured_output_support: bool = False
    vision_support: bool = False
    reasoning_support: bool = False
    priority: int = 0
    model_metadata: Dict[str, Any] = Field(default_factory=dict)


class ModelInfoUpdate(BaseModel):
    context_window: Optional[int] = None
    max_output_tokens: Optional[int] = None
    input_price_per_1m: Optional[float] = None
    output_price_per_1m: Optional[float] = None
    capabilities: Optional[List[str]] = None
    allowed_task_types: Optional[List[str]] = None
    is_enabled: Optional[bool] = None
    is_approved_by_admin: Optional[bool] = None
    embedding_dimensions: Optional[int] = None
    stream_support: Optional[bool] = None
    tool_calling_support: Optional[bool] = None
    structured_output_support: Optional[bool] = None
    vision_support: Optional[bool] = None
    reasoning_support: Optional[bool] = None
    priority: Optional[int] = None
    model_metadata: Optional[Dict[str, Any]] = None


class ModelInfoResponse(BaseModel):
    id: UUID
    provider_id: UUID
    model_id: str
    context_window: int
    max_output_tokens: Optional[int]
    input_price_per_1m: Optional[float]
    output_price_per_1m: Optional[float]
    capabilities: List[str]
    allowed_task_types: List[str]
    is_enabled: bool
    is_approved_by_admin: bool
    embedding_dimensions: Optional[int]
    stream_support: bool
    tool_calling_support: bool
    structured_output_support: bool
    vision_support: bool
    reasoning_support: bool
    priority: int
    model_metadata: Dict[str, Any]

    class Config:
        from_attributes = True


class RoutingPolicyCreate(BaseModel):
    organization_id: UUID
    task_type: ModelTaskType
    primary_provider: Optional[str] = None
    primary_model: Optional[str] = None
    fallback_chain: List[Dict[str, str]] = Field(default_factory=list)
    fallback_policy: FallbackPolicy = FallbackPolicy.PRIMARY_WITH_SAME_PROVIDER
    retry_policy: RetryPolicy = RetryPolicy.EXPONENTIAL_BACKOFF
    max_retries: int = 3
    max_retry_seconds: int = 120
    initial_backoff_ms: int = 500
    max_backoff_ms: int = 30000
    cost_limit_per_request: Optional[float] = None
    max_context_tokens: Optional[int] = None
    require_tool_calling: bool = False
    require_streaming: bool = False
    is_enabled: bool = True


class RoutingPolicyUpdate(BaseModel):
    primary_provider: Optional[str] = None
    primary_model: Optional[str] = None
    fallback_chain: Optional[List[Dict[str, str]]] = None
    fallback_policy: Optional[FallbackPolicy] = None
    retry_policy: Optional[RetryPolicy] = None
    max_retries: Optional[int] = None
    max_retry_seconds: Optional[int] = None
    initial_backoff_ms: Optional[int] = None
    max_backoff_ms: Optional[int] = None
    cost_limit_per_request: Optional[float] = None
    max_context_tokens: Optional[int] = None
    require_tool_calling: Optional[bool] = None
    require_streaming: Optional[bool] = None
    is_enabled: Optional[bool] = None


class RoutingPolicyResponse(BaseModel):
    id: UUID
    organization_id: UUID
    task_type: ModelTaskType
    primary_provider: Optional[str]
    primary_model: Optional[str]
    fallback_chain: List[Dict[str, str]]
    fallback_policy: FallbackPolicy
    retry_policy: RetryPolicy
    max_retries: int
    max_retry_seconds: int
    initial_backoff_ms: int
    max_backoff_ms: int
    cost_limit_per_request: Optional[float]
    max_context_tokens: Optional[int]
    require_tool_calling: bool
    require_streaming: bool
    is_enabled: bool

    class Config:
        from_attributes = True


class HealthStatusResponse(BaseModel):
    provider: str
    model: Optional[str]
    is_healthy: bool
    success_count: int
    failure_count: int
    consecutive_failures: int
    success_rate: float
    avg_latency_ms: Optional[float]
    last_error_category: Optional[str]
    last_error_message: Optional[str]
    last_error_at: Optional[str]
    last_success_at: Optional[str]
    circuit_state: str
    circuit_failure_count: int
    circuit_recovery_timeout_seconds: int


class CircuitBreakerControl(BaseModel):
    action: str  # "reset", "force_open", "force_closed"


# ------------------------------------------------------------------
# Dependency: Require SUPER_ADMIN role
# ------------------------------------------------------------------

async def require_super_admin(current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin role required",
        )
    return current_user


# ------------------------------------------------------------------
# Provider Endpoints
# ------------------------------------------------------------------

@router.post("/providers", response_model=ProviderResponse, dependencies=[Depends(require_super_admin)])
async def create_provider(
    payload: ProviderCreate,
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new model provider."""
    provider = ModelProvider(**payload.model_dump())
    db.add(provider)
    await db.flush()
    return provider


@router.get("/providers", response_model=List[ProviderResponse], dependencies=[Depends(require_super_admin)])
async def list_providers(
    organization_id: Optional[UUID] = None,
    is_enabled: Optional[bool] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """List all model providers."""
    stmt = select(ModelProvider)
    if organization_id:
        stmt = stmt.where(ModelProvider.organization_id == organization_id)
    if is_enabled is not None:
        stmt = stmt.where(ModelProvider.is_enabled == is_enabled)
    stmt = stmt.order_by(ModelProvider.priority.desc(), ModelProvider.created_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/providers/{provider_id}", response_model=ProviderResponse, dependencies=[Depends(require_super_admin)])
async def get_provider(
    provider_id: UUID,
    db: AsyncSession = Depends(get_db_session),
):
    """Get a provider by ID."""
    provider = await db.get(ModelProvider, provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider


@router.patch("/providers/{provider_id}", response_model=ProviderResponse, dependencies=[Depends(require_super_admin)])
async def update_provider(
    provider_id: UUID,
    payload: ProviderUpdate,
    db: AsyncSession = Depends(get_db_session),
):
    """Update a provider."""
    provider = await db.get(ModelProvider, provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(provider, field, value)
    
    await db.flush()
    return provider


@router.delete("/providers/{provider_id}", dependencies=[Depends(require_super_admin)])
async def delete_provider(
    provider_id: UUID,
    db: AsyncSession = Depends(get_db_session),
):
    """Delete a provider."""
    provider = await db.get(ModelProvider, provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    
    await db.delete(provider)
    return {"message": "Provider deleted"}


# ------------------------------------------------------------------
# Model Info Endpoints
# ------------------------------------------------------------------

@router.post("/models", response_model=ModelInfoResponse, dependencies=[Depends(require_super_admin)])
async def create_model_info(
    payload: ModelInfoCreate,
    db: AsyncSession = Depends(get_db_session),
):
    """Register a new model with capabilities and pricing."""
    model = ModelInfo(**payload.model_dump())
    db.add(model)
    await db.flush()
    return model


@router.get("/models", response_model=List[ModelInfoResponse], dependencies=[Depends(require_super_admin)])
async def list_models(
    provider_id: Optional[UUID] = None,
    is_enabled: Optional[bool] = None,
    is_approved_by_admin: Optional[bool] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """List all registered models."""
    stmt = select(ModelInfo)
    if provider_id:
        stmt = stmt.where(ModelInfo.provider_id == provider_id)
    if is_enabled is not None:
        stmt = stmt.where(ModelInfo.is_enabled == is_enabled)
    if is_approved_by_admin is not None:
        stmt = stmt.where(ModelInfo.is_approved_by_admin == is_approved_by_admin)
    stmt = stmt.order_by(ModelInfo.priority.desc(), ModelInfo.created_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/models/{model_id}", response_model=ModelInfoResponse, dependencies=[Depends(require_super_admin)])
async def get_model_info(
    model_id: UUID,
    db: AsyncSession = Depends(get_db_session),
):
    """Get model info by ID."""
    model = await db.get(ModelInfo, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


@router.patch("/models/{model_id}", response_model=ModelInfoResponse, dependencies=[Depends(require_super_admin)])
async def update_model_info(
    model_id: UUID,
    payload: ModelInfoUpdate,
    db: AsyncSession = Depends(get_db_session),
):
    """Update model info."""
    model = await db.get(ModelInfo, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(model, field, value)
    
    await db.flush()
    return model


@router.delete("/models/{model_id}", dependencies=[Depends(require_super_admin)])
async def delete_model_info(
    model_id: UUID,
    db: AsyncSession = Depends(get_db_session),
):
    """Delete a model info entry."""
    model = await db.get(ModelInfo, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    await db.delete(model)
    return {"message": "Model deleted"}


# ------------------------------------------------------------------
# Routing Policy Endpoints
# ------------------------------------------------------------------

@router.post("/routing-policies", response_model=RoutingPolicyResponse, dependencies=[Depends(require_super_admin)])
async def create_routing_policy(
    payload: RoutingPolicyCreate,
    db: AsyncSession = Depends(get_db_session),
):
    """Create a routing policy for a task type."""
    # Convert fallback_chain to JSON-serializable format
    data = payload.model_dump()
    policy = ModelRoutingPolicyModel(**data)
    db.add(policy)
    await db.flush()
    return policy


@router.get("/routing-policies", response_model=List[RoutingPolicyResponse], dependencies=[Depends(require_super_admin)])
async def list_routing_policies(
    organization_id: Optional[UUID] = None,
    task_type: Optional[ModelTaskType] = None,
    is_enabled: Optional[bool] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """List routing policies."""
    stmt = select(ModelRoutingPolicyModel)
    if organization_id:
        stmt = stmt.where(ModelRoutingPolicyModel.organization_id == organization_id)
    if task_type:
        stmt = stmt.where(ModelRoutingPolicyModel.task_type == task_type)
    if is_enabled is not None:
        stmt = stmt.where(ModelRoutingPolicyModel.is_enabled == is_enabled)
    stmt = stmt.order_by(ModelRoutingPolicyModel.created_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/routing-policies/{policy_id}", response_model=RoutingPolicyResponse, dependencies=[Depends(require_super_admin)])
async def get_routing_policy(
    policy_id: UUID,
    db: AsyncSession = Depends(get_db_session),
):
    """Get routing policy by ID."""
    policy = await db.get(ModelRoutingPolicyModel, policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Routing policy not found")
    return policy


@router.patch("/routing-policies/{policy_id}", response_model=RoutingPolicyResponse, dependencies=[Depends(require_super_admin)])
async def update_routing_policy(
    policy_id: UUID,
    payload: RoutingPolicyUpdate,
    db: AsyncSession = Depends(get_db_session),
):
    """Update a routing policy."""
    policy = await db.get(ModelRoutingPolicyModel, policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Routing policy not found")
    
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(policy, field, value)
    
    await db.flush()
    return policy


@router.delete("/routing-policies/{policy_id}", dependencies=[Depends(require_super_admin)])
async def delete_routing_policy(
    policy_id: UUID,
    db: AsyncSession = Depends(get_db_session),
):
    """Delete a routing policy."""
    policy = await db.get(ModelRoutingPolicyModel, policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Routing policy not found")
    
    await db.delete(policy)
    return {"message": "Routing policy deleted"}


# ------------------------------------------------------------------
# Health & Monitoring Endpoints
# ------------------------------------------------------------------

@router.get("/health/{provider}/{model}", response_model=HealthStatusResponse, dependencies=[Depends(require_super_admin)])
async def get_health_status(
    provider: str,
    model: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """Get health status for a provider/model."""
    # This would query provider_health table and circuit_breaker_states
    # For now return a basic response
    return HealthStatusResponse(
        provider=provider,
        model=model,
        is_healthy=True,
        success_count=0,
        failure_count=0,
        consecutive_failures=0,
        success_rate=1.0,
        avg_latency_ms=None,
        last_error_category=None,
        last_error_message=None,
        last_error_at=None,
        last_success_at=None,
        circuit_state="closed",
        circuit_failure_count=0,
        circuit_recovery_timeout_seconds=60,
    )


@router.post("/circuit-breaker/{provider}/{model}", dependencies=[Depends(require_super_admin)])
async def control_circuit_breaker(
    provider: str,
    model: Optional[str] = None,
    payload: CircuitBreakerControl = None,
):
    """Control circuit breaker state (reset, force open, force closed)."""
    if not payload:
        raise HTTPException(status_code=400, detail="Action required")
    
    # This would interact with the circuit breaker registry
    # For now just acknowledge
    return {
        "message": f"Circuit breaker {payload.action} for {provider}/{model}",
        "action": payload.action,
        "provider": provider,
        "model": model,
    }


# ------------------------------------------------------------------
# Metrics & Analytics Endpoints
# ------------------------------------------------------------------

@router.get("/metrics/summary", dependencies=[Depends(require_super_admin)])
async def get_metrics_summary(
    organization_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """Get aggregated metrics for the model gateway."""
    # This would query model_request_logs, cost_records, etc.
    return {
        "total_requests": 0,
        "successful_requests": 0,
        "failed_requests": 0,
        "total_tokens": 0,
        "total_cost": 0.0,
        "fallback_count": 0,
        "circuit_breaker_triggers": 0,
        "rate_limit_hits": 0,
    }


@router.get("/metrics/costs", dependencies=[Depends(require_super_admin)])
async def get_cost_metrics(
    organization_id: Optional[UUID] = None,
    project_id: Optional[UUID] = None,
    user_id: Optional[UUID] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """Get cost breakdown by provider, model, project."""
    return {
        "by_provider": [],
        "by_model": [],
        "by_project": [],
        "by_user": [],
        "daily_totals": [],
    }


@router.get("/metrics/latency", dependencies=[Depends(require_super_admin)])
async def get_latency_metrics(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """Get latency percentiles (p50, p95, p99)."""
    return {
        "p50_ms": 0,
        "p95_ms": 0,
        "p99_ms": 0,
        "samples": 0,
    }


@router.get("/metrics/errors", dependencies=[Depends(require_super_admin)])
async def get_error_metrics(
    organization_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """Get error breakdown by category."""
    return {
        "by_category": [],
        "retry_rate": 0.0,
        "fallback_rate": 0.0,
    }
