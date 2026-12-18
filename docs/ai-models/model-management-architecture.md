# Model Management Architecture (Phase 6.2)

## Overview

The Model Management and Resilience Engine provides intelligent AI model management,
retry/failover logic, circuit breakers, rate limiting, cost budgeting, and token
accounting for all model provider interactions across the platform.

## Components

### 1. ModelGateway (`app/services/gateway/gateway.py`)

Central orchestration service that ties together all model interaction concerns:

- **Routing**: Selects optimal provider/model via task-based routing policies
- **Retry**: Applies configurable backoff strategies for transient failures
- **Circuit Breaker**: Opens circuits on repeated failures to prevent cascading failures
- **Rate Limiting**: Enforces per-provider/request concurrency and rate limits
- **Budget Enforcement**: Checks token and cost budgets before requests
- **Cost Tracking**: Records actual and estimated costs per request
- **Idempotency**: Prevents duplicate processing of the same request ID

### 2. RetryEngine (`app/services/gateway/retry.py`)

Applies configurable retry strategies:

- `NONE` - no retries
- `EXPONENTIAL_BACKOFF` - exponential backoff with jitter (default)
- `FIXED_DELAY` - fixed delay between retries

Configurable parameters: max retries, max retry seconds, initial/max backoff.

### 3. CircuitBreaker (`app/services/gateway/circuit_breaker.py`)

Per-provider/model circuit breaker with three states:

- **CLOSED**: Normal operation, requests allowed
- **OPEN**: Circuit tripped, requests rejected immediately
- **HALF_OPEN**: Probing state after recovery timeout, limited probe attempts

Transitions:
- CLOSED → OPEN: when failure count ≥ threshold
- OPEN → HALF_OPEN: after recovery timeout elapses
- HALF_OPEN → CLOSED: after success threshold reached
- HALF_OPEN → OPEN: when probe attempts exhausted without success

### 4. RateLimitCoordinator (`app/services/gateway/rate_limiter.py`)

Async rate limiting per provider/model:

- Concurrent request limits
- Per-minute counters with reset windows
- Thread-safe via asyncio locks

### 5. ContextBudgetTracker (`app/services/gateway/context_budget.py`)

Enforces token and cost budgets per scope (request, conversation, task):

- Pre-request budget check
- Post-request usage recording
- Per-scope utilization tracking

### 6. CostManager (`app/services/gateway/cost_manager.py`)

Central cost accounting:

- Per-request cost records
- Per-organization and per-user spend tracking
- Spend summaries

### 7. IdempotencyManager (`app/services/gateway/idempotency.py`)

Prevents duplicate request processing via request ID tracking with TTL.

### 8. HealthMonitor (`app/services/gateway/health_monitor.py`)

Tracks provider/model health:

- Success/failure counts and rates
- Latency tracking (rolling average)
- Last error category/message/timestamps
- Integration with circuit breaker for state management

## Database Models

All models in `app/models/models.py` under "Model Gateway Models" section:

| Table | Purpose |
|-------|---------|
| `model_info` | Model registry with capabilities and pricing |
| `model_routing_policies` | Task-based routing policies per org |
| `model_request_logs` | Persistent model request history |
| `model_request_attempts` | Individual retry attempts per request |
| `provider_health` | Provider health metrics |
| `circuit_breaker_states` | Circuit breaker state per provider/model |
| `rate_limit_states` | Rate limit state per provider/model |
| `token_usage_records` | Token accounting per request |
| `cost_records` | Cost accounting per request |
| `model_fallback_events` | Failover event records |
| `usage_budgets` | Usage budgets at org/project/user level |

Enums: `ModelCapability`, `ModelTaskType`, `RetryPolicy`, `FallbackPolicy`,
`ErrorCategory`, `RequestStatus`, `CircuitState`.

## Migration

Alembic migration `004_model_gateway.py` creates all gateway tables.
Run `alembic upgrade head` to apply.

## API Endpoints

All under `/api/v1/model-gateway/` (tagged "Model Gateway", super-admin only):

| Method | Path | Description |
|--------|------|-------------|
| POST | `/providers` | Create a model provider |
| GET | `/providers` | List providers |
| GET | `/providers/{id}` | Get provider |
| PATCH | `/providers/{id}` | Update provider |
| DELETE | `/providers/{id}` | Delete provider |
| POST | `/models` | Register a model |
| GET | `/models` | List models |
| GET | `/models/{id}` | Get model |
| PATCH | `/models/{id}` | Update model |
| DELETE | `/models/{id}` | Delete model |
| POST | `/routing-policies` | Create routing policy |
| GET | `/routing-policies` | List routing policies |
| GET | `/routing-policies/{id}` | Get routing policy |
| PATCH | `/routing-policies/{id}` | Update routing policy |
| DELETE | `/routing-policies/{id}` | Delete routing policy |
| GET | `/health/{provider}/{model}` | Get health status |
| POST | `/circuit-breaker/{provider}/{model}` | Control circuit breaker |
| GET | `/metrics/summary` | Aggregated metrics |
| GET | `/metrics/costs` | Cost breakdown |
| GET | `/metrics/latency` | Latency percentiles |
| GET | `/metrics/errors` | Error breakdown |

## Security

- All admin endpoints require `SUPER_ADMIN` role
- Provider API keys stored encrypted at rest (`api_key_encrypted`)
- Rate limiting prevents abuse
- Budget enforcement prevents over-spending
- Audit logging tracks all model gateway operations

## Usage Example

```python
from app.services.gateway import ModelGateway, GatewayRequest, GatewayRequest as GR
from app.models.models import ModelTaskType

gateway = ModelGateway(db_session)

request = GatewayRequest(
    task_type=ModelTaskType.CODE_GENERATION,
    messages=[{"role": "user", "content": "Write a Python function"}],
    provider="openai",
    model="gpt-4o",
    max_tokens=1000,
    organization_id=org_id,
    project_id=project_id,
)

response = await gateway.request(request)
if response.success:
    print(response.content)
else:
    print(f"Error: {response.error} ({response.error_category})")
```
