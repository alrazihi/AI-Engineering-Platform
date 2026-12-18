"""
Main Model Gateway service - entry point for all model requests.
Integrates routing, retry, circuit breaker, rate limiting, cost tracking, and health monitoring.
"""

import uuid
import time
from dataclasses import dataclass, field
from typing import Any, Optional, Dict, List, AsyncGenerator, Union
from app.services.gateway.errors import (
    GatewayError,
    classify_error,
    ErrorCategory,
)
from app.models.models import (
    ModelTaskType, RetryPolicy, FallbackPolicy, ErrorCategory,
    RequestStatus, CircuitState, ModelProvider, ModelInfo,
)
from app.services.gateway.retry import RetryEngine, RetryConfig
from app.services.gateway.circuit_breaker import CircuitBreaker, CircuitBreakerConfig
from app.services.gateway.rate_limiter import RateLimitCoordinator, RateLimitConfig
from app.services.gateway.router import ModelRouter, RoutingDecision
from app.services.gateway.context_budget import ContextBudgetTracker, BudgetConfig, BudgetState
from app.services.gateway.cost_manager import CostManager, CostManagerConfig
from app.services.gateway.idempotency import IdempotencyManager
from app.services.gateway.health_monitor import HealthMonitor
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

# Forward references for type hints
if False:
    from app.services.assistant import ChatCompletionRequest, ChatMessage


@dataclass
class GatewayRequest:
    """Request to the model gateway."""
    task_type: ModelTaskType
    messages: List[Dict[str, Any]]
    model: Optional[str] = None
    provider: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Union[str, Dict]] = None
    stream: bool = False
    operation_type: str = "chat_completion"
    organization_id: Optional[str] = None
    project_id: Optional[str] = None
    conversation_id: Optional[str] = None
    user_id: Optional[str] = None
    agent_run_id: Optional[str] = None
    task_id: Optional[str] = None
    idempotency_key: Optional[str] = None
    context_tokens_estimate: int = 0
    cost_limit: Optional[float] = None
    fallback_chain: Optional[List[tuple]] = None
    retry_policy: Optional[RetryPolicy] = None
    fallback_policy: Optional[FallbackPolicy] = None
    max_retries: int = 3
    require_tool_calling: bool = False
    require_streaming: bool = False
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class GatewayResponse:
    """Response from the model gateway."""
    success: bool
    request_id: str
    provider: str
    model: str
    content: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    usage: Dict[str, int] = field(default_factory=dict)
    estimated_cost: float = 0.0
    actual_cost: Optional[float] = None
    error: Optional[str] = None
    error_category: Optional[str] = None
    latency_ms: Optional[int] = None
    attempts: int = 1
    fallback_occurred: bool = False
    status: str = "completed"
    metadata: Dict[str, Any] = field(default_factory=dict)


class ModelGateway:
    """
    Main Model Gateway service that orchestrates all model interactions.

    Features:
    - Task-based model routing with configurable policies
    - Automatic retry with exponential backoff
    - Circuit breaker pattern per provider/model
    - Rate limiting per provider/model
    - Cost tracking and budget enforcement
    - Idempotency for safe retries
    - Health monitoring and fallback selection
    """

    def __init__(
        self,
        db: AsyncSession,
        config: Optional[Dict[str, Any]] = None,
    ):
        self.db = db
        self.config = config or {}

        retry_cfg = config or {}
        retry_config = RetryConfig(
            policy=RetryPolicy(retry_cfg.get("retry_policy", "exponential_backoff")),
            max_retries=retry_cfg.get("max_retries", 3),
            max_retry_seconds=retry_cfg.get("max_retry_seconds", 120),
            initial_backoff_ms=retry_cfg.get("initial_backoff_ms", 500),
            max_backoff_ms=retry_cfg.get("max_backoff_ms", 30000),
        )

        circuit_config = CircuitBreakerConfig(
            failure_threshold=retry_cfg.get("circuit_failure_threshold", 5),
            recovery_timeout_seconds=retry_cfg.get("circuit_recovery_timeout", 60),
            half_open_max_attempts=retry_cfg.get("circuit_half_open_max", 3),
        )

        self.retry_engine = RetryEngine(retry_config)
        self.circuit_breaker = CircuitBreaker(circuit_config)
        self.rate_limiter = RateLimitCoordinator()
        self.router = ModelRouter(self.retry_engine, self.circuit_breaker, self.rate_limiter)
        self.context_budget = ContextBudgetTracker(BudgetConfig(
            max_tokens_per_request=retry_cfg.get("max_tokens_per_request", 100000),
            max_tokens_per_conversation=retry_cfg.get("max_tokens_per_conversation", 500000),
            max_tokens_per_task=retry_cfg.get("max_tokens_per_task", 1000000),
            max_cost_per_request=retry_cfg.get("max_cost_per_request", 10.0),
            max_cost_per_conversation=retry_cfg.get("max_cost_per_conversation", 50.0),
            max_cost_per_task=retry_cfg.get("max_cost_per_task", 100.0),
        ))
        self.cost_manager = CostManager(CostManagerConfig())
        self.idempotency = IdempotencyManager(ttl_seconds=retry_cfg.get("idempotency_ttl", 3600))
        self.health_monitor = HealthMonitor(self.circuit_breaker, circuit_config)

        self._active_requests: Dict[str, GatewayRequest] = {}

    def _generate_request_id(self) -> str:
        return f"req_{uuid.uuid4().hex[:16]}"

    async def _get_provider_instance(self, provider_name: str, model: str):
        """Get provider instance from database, or build from config/env."""
        provider_query = select(ModelProvider).where(
            ModelProvider.name == provider_name,
            ModelProvider.is_enabled == True,
        )
        result = await self.db.execute(provider_query)
        provider = result.scalar_one_or_none()
        if not provider:
            raise GatewayError(
                f"Provider {provider_name} not found or disabled",
                category=ErrorCategory.INVALID_REQUEST,
            )

        # Get model info for capabilities and pricing
        model_info_query = select(ModelInfo).where(
            ModelInfo.provider_id == provider.id,
            ModelInfo.model_id == model,
            ModelInfo.is_enabled == True,
        )
        model_result = await self.db.execute(model_info_query)
        model_info = model_result.scalar_one_or_none()

        from app.services.assistant import ProviderFactory

        api_key_raw = provider.api_key_encrypted
        if isinstance(api_key_raw, bytes):
            api_key = api_key_raw.decode()
        elif api_key_raw is None:
            api_key = ""
        else:
            api_key = str(api_key_raw)

        provider_instance = ProviderFactory.create(
            provider.provider_type.value,
            api_key=api_key,
            base_url=provider.api_base_url,
        )
        return provider_instance, model_info

    def _estimate_cost(self, request: GatewayRequest, model_info: Optional[ModelInfo]) -> float:
        """Estimate cost for a request based on token counts and model pricing."""
        input_tokens_estimate = max(request.context_tokens_estimate + 1000, 1)
        output_tokens_estimate = max(request.max_tokens or 4096, 1)

        input_price = model_info.input_price_per_1m if model_info else None
        output_price = model_info.output_price_per_1m if model_info else None

        input_cost = (input_tokens_estimate * (input_price or 0.0001)) / 1_000_000
        output_cost = (output_tokens_estimate * (output_price or 0.0001)) / 1_000_000
        return input_cost + output_cost

    async def request(self, request: GatewayRequest) -> GatewayResponse:
        """
        Execute a model request with full resilience pipeline:
        routing -> idempotency -> budget check -> rate limit -> circuit breaker -> provider -> fallback
        """
        request_id = request.idempotency_key or self._generate_request_id()
        request.idempotency_key = request_id

        # Check idempotency
        if self.idempotency.has_record(request_id):
            record = self.idempotency.get_record(request_id)
            if record is not None and record.status == "completed":
                return record.result

        # Create idempotency record
        self.idempotency.create_record(request_id)

        # Get routing decision (would load policies from DB)
        routing_decision = await self.router.route(
            task_type=request.task_type.value,
            estimated_cost=0.0,
            cost_limit=request.cost_limit,
            fallback_chain=request.fallback_chain,
            provider=request.provider,
            model=request.model,
            _policies={},
        )

        if not routing_decision.provider or not routing_decision.model:
            raise GatewayError(
                routing_decision.reason or "No available provider/model",
                category=ErrorCategory.UNSUPPORTED_MODEL,
            )

        # Check budget
        estimated_cost = self._estimate_cost(request, None)
        budget_check = self.context_budget.check_budget(
            scope_type="request",
            scope_id=request_id,
            estimated_tokens=request.context_tokens_estimate + (request.max_tokens or 4096),
            estimated_cost=estimated_cost,
        )

        if not budget_check["allowed"]:
            raise GatewayError(
                f"Budget check failed: {budget_check['reason']}",
                category=ErrorCategory.QUOTA,
            )

        return await self._execute_with_fallback(
            request=request,
            routing_decision=routing_decision,
            request_id=request_id,
        )

    async def _execute_with_fallback(
        self,
        request: GatewayRequest,
        routing_decision: RoutingDecision,
        request_id: str,
    ) -> GatewayResponse:
        """Execute request with fallback chain."""
        provider = routing_decision.provider
        model = routing_decision.model
        fallback_chain = list(routing_decision.fallback_chain or [])
        attempt = 0

        while True:
            attempt += 1

            # Check circuit breaker
            if not self.circuit_breaker.allow_request((provider, model)):
                if fallback_chain:
                    provider, model = fallback_chain.pop(0)
                    continue
                return GatewayResponse(
                    success=False,
                    request_id=request_id,
                    provider=provider,
                    model=model,
                    error="Circuit breaker open for all providers",
                    error_category=ErrorCategory.TRANSIENT.value,
                    status="failed",
                    fallback_occurred=True,
                )

            # Check rate limit
            if not await self.rate_limiter.can_proceed((provider, model)):
                if fallback_chain:
                    provider, model = fallback_chain.pop(0)
                    continue
                return GatewayResponse(
                    success=False,
                    request_id=request_id,
                    provider=provider,
                    model=model,
                    error="Rate limit exceeded for all providers",
                    error_category=ErrorCategory.RATE_LIMITED.value,
                    status="failed",
                    fallback_occurred=True,
                )

            try:
                # Get provider instance
                provider_instance, model_info = await self._get_provider_instance(provider, model)

                # Execute request via retry engine
                result = await self.retry_engine.execute(
                    self._execute_provider_call,
                    provider_instance,
                    request,
                )
                if not result.success:
                    error = result.error
                    if isinstance(error, GatewayError):
                        # Record failure
                        await self.health_monitor.record_failure(provider, model, error)
                        if fallback_chain:
                            provider, model = fallback_chain.pop(0)
                            continue
                        response = GatewayResponse(
                            success=False,
                            request_id=request_id,
                            provider=provider,
                            model=model,
                            error=error.message,
                            error_category=error.category.value if hasattr(error.category, "value") else str(error.category),
                            status="failed",
                            attempts=result.attempts,
                            fallback_occurred=len(fallback_chain) > 0,
                        )
                        self.idempotency.complete_record(request_id, error=error.message)
                        return response
                    else:
                        raise GatewayError(str(error))

                # Success
                response = result.result
                response.request_id = request_id
                response.provider = provider
                response.model = model
                response.attempts = result.attempts
                response.actual_cost = response.estimated_cost

                # Update budget
                self.context_budget.record_usage(
                    scope_type="request",
                    scope_id=request_id,
                    tokens=response.usage.get("total_tokens", 0),
                    cost=response.actual_cost or 0.0,
                )

                # Record cost
                self.cost_manager.record_request_cost(
                    request_id=request_id,
                    organization_id=request.organization_id or "unknown",
                    project_id=request.project_id,
                    user_id=request.user_id,
                    provider=provider,
                    model=model,
                    estimated_cost=response.estimated_cost,
                    actual_cost=response.actual_cost or 0.0,
                    input_tokens=response.usage.get("prompt_tokens", 0),
                    output_tokens=response.usage.get("completion_tokens", 0),
                )

                # Record success for health tracking
                await self.health_monitor.record_success(provider, model, response.latency_ms)
                await self.rate_limiter.release((provider, model))

                # Complete idempotency record
                self.idempotency.complete_record(request_id, result=response)

                return response

            except GatewayError as e:
                # Record failure
                await self.health_monitor.record_failure(provider, model, e)
                await self.rate_limiter.record_error((provider, model))

                if fallback_chain:
                    provider, model = fallback_chain.pop(0)
                    continue

                response = GatewayResponse(
                    success=False,
                    request_id=request_id,
                    provider=provider,
                    model=model,
                    error=e.message,
                    error_category=e.category.value if hasattr(e.category, "value") else str(e.category),
                    status="failed",
                    attempts=1,
                    fallback_occurred=False,
                )
                self.idempotency.complete_record(request_id, error=e.message)
                return response

    async def _execute_provider_call(self, provider_instance, request: GatewayRequest) -> GatewayResponse:
        """Execute a single provider call and build a response."""
        # Lazy import to avoid circular dependency with app.services.assistant
        from app.services.assistant import ChatCompletionRequest, ChatMessage
        
        start_time = time.perf_counter()

        try:
            if request.stream:
                raise GatewayError(
                    "Streaming requests should use stream_request method",
                    category=ErrorCategory.INVALID_REQUEST,
                )

            # Build provider-specific request
            messages = [
                ChatMessage(
                    role=m.get("role", "user"),
                    content=m.get("content"),
                    tool_calls=m.get("tool_calls", []) or [],
                    tool_call_id=m.get("tool_call_id"),
                )
                for m in request.messages
            ]

            provider_request = ChatCompletionRequest(
                messages=messages,
                model=request.model,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                tools=request.tools or [],
                tool_choice=request.tool_choice,
                stream=False,
            )

            response = await provider_instance.chat_completion(provider_request)

            latency_ms = int((time.perf_counter() - start_time) * 1000)

            return GatewayResponse(
                success=True,
                request_id=request.idempotency_key or self._generate_request_id(),
                provider="",
                model=request.model,
                content=response.message.content,
                tool_calls=response.message.tool_calls,
                usage={
                    "prompt_tokens": response.usage.get("prompt_tokens", 0),
                    "completion_tokens": response.usage.get("completion_tokens", 0),
                    "total_tokens": sum(
                        response.usage.get(k, 0) for k in ("prompt_tokens", "completion_tokens")
                    ),
                },
                estimated_cost=response.cost,
                actual_cost=response.cost,
                latency_ms=latency_ms,
            )
        except Exception as e:
            latency_ms = int((time.perf_counter() - start_time) * 1000)
            raise classify_error(e, "unknown", request.model)

    async def stream_request(
        self,
        request: GatewayRequest,
    ) -> AsyncGenerator[GatewayResponse, None]:
        """Execute a streaming model request (currently non-streaming passthrough)."""
        response = await self.request(request)
        yield response

    # ------------------------------------------------------------------
    # Monitoring / stats helpers
    # ------------------------------------------------------------------

    def get_health_stats(self, provider: str, model: Optional[str]) -> Optional[Dict[str, Any]]:
        return self.health_monitor.get_stats(provider, model)

    def get_circuit_state(self, provider: str, model: Optional[str]) -> CircuitState:
        key = (provider, model) if model else (provider, None)
        return self.circuit_breaker.get_state(key)

    def get_rate_limit_state(self, provider: str, model: Optional[str]):
        key = (provider, model) if model else (provider, None)
        return self.rate_limiter._states.get(key)

    def get_budget_state(self, scope_type: str, scope_id: str) -> BudgetState:
        return self.context_budget.get_state(scope_type, scope_id)

    def get_cost_summary(self) -> Dict[str, Any]:
        return self.cost_manager.get_spend_summary()
