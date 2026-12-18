"""
Model Gateway package for Phase 6.2: Intelligent AI Model Management.
"""

from app.services.gateway.errors import (
    ErrorCategory,
    GatewayError,
    classify_error,
    TransientError,
    RateLimitedError,
    AuthError,
    QuotaError,
    BillingError,
    InvalidRequestError,
    UnsupportedModelError,
    ContextTooLongError,
    ContentPolicyError,
)
from app.models.models import RequestStatus
from app.services.gateway.retry import (
    RetryEngine,
    RetryConfig,
    RetryResult,
    RetryPolicy,
)
from app.services.gateway.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitState,
)
from app.services.gateway.rate_limiter import (
    RateLimitCoordinator,
    RateLimitConfig,
    RateLimitState,
)
from app.services.gateway.router import (
    ModelRouter,
    RoutingDecision,
)
from app.services.gateway.context_budget import (
    ContextBudgetTracker,
    BudgetConfig,
    BudgetState,
)
from app.services.gateway.cost_manager import (
    CostManager,
    CostManagerConfig,
    CostRecord,
)
from app.services.gateway.idempotency import (
    IdempotencyManager,
    IdempotencyRecord,
)
from app.services.gateway.health_monitor import (
    HealthMonitor,
    HealthRecord,
)
from app.services.gateway.gateway import (
    ModelGateway,
    GatewayRequest,
    GatewayResponse,
)

__all__ = [
    "GatewayError",
    "classify_error",
    "TransientError",
    "RateLimitedError",
    "AuthError",
    "QuotaError",
    "BillingError",
    "InvalidRequestError",
    "UnsupportedModelError",
    "ContextTooLongError",
    "ContentPolicyError",
    "RequestStatus",
    "RetryEngine",
    "RetryConfig",
    "RetryResult",
    "RetryPolicy",
    "CircuitBreaker",
    "CircuitBreakerConfig",
    "CircuitState",
    "RateLimitCoordinator",
    "RateLimitConfig",
    "RateLimitState",
    "ModelRouter",
    "RoutingDecision",
    "ContextBudgetTracker",
    "BudgetConfig",
    "BudgetState",
    "CostManager",
    "CostManagerConfig",
    "CostRecord",
    "IdempotencyManager",
    "IdempotencyRecord",
    "HealthMonitor",
    "HealthRecord",
    "ModelGateway",
    "GatewayRequest",
    "GatewayResponse",
]
