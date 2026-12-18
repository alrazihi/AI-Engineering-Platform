# Retry and Failover Policy (Phase 6.2)

## Overview

This policy governs how the Model Gateway handles transient failures, cascading
failures, and provider unavailability to ensure robust AI model interactions.

## Retry Strategy

### Configuration Options

| Parameter | Default | Description |
|-----------|---------|-------------|
| `max_retries` | 3 | Maximum number of retry attempts |
| `retry_policy` | `EXPONENTIAL_BACKOFF` | One of: `NONE`, `EXPONENTIAL_BACKOFF`, `FIXED_DELAY` |
| `max_retry_seconds` | 60 | Absolute ceiling for retry window |
| `initial_backoff_seconds` | 1 | First retry delay (seconds) |
| `max_backoff_seconds` | 30 | Maximum backoff delay (seconds) |
| `jitter` | `True` | Add randomized variance to backoff |

### Retry Policies

#### EXPONENTIAL_BACKOFF (default)

```python
delay = initial_backoff * (2 ** attempt_number) + random_jitter
```

- Attempt 0: 1s ± jitter
- Attempt 1: 2s ± jitter
- Attempt 2: 4s ± jitter (capped at max_backoff)
- ... continues up to max_retries

#### FIXED_DELAY

- Every retry attempt: `initial_backoff_seconds` ± jitter

### When to Retry

- **TRANSIENT** errors: connection timeouts, 5xx responses, throttling
- **Idempotent** operations (safe to retry)

### When NOT to Retry

- **AUTH** errors: invalid credentials should not be retried
- **INVALID_REQUEST** errors: client errors, bad parameters, unsupported models
- **CONTENT_POLICY** errors: likely permanent
- **QUOTA** errors: often permanent unless quota is replenished
- **BILLING** errors: payment issues, not retryable

## Failover (Fallback Chain)

### Configuration

Each task type can have a configured fallback chain:

```yaml
fallback_chain:
  - [provider: "openai", model: "gpt-4o"]
  - [provider: "anthropic", model: "claude-3-5-sonnet"]
  - [provider: "google", model: "gemini-1.5-flash"]
```

### Failover Logic

1. Primary provider/model requested first
2. On failure (circuit open, rate limit, cost limit, or configured error category):
   - Attempt next in fallback chain
3. If all fallbacks exhausted, return error

### Conditions Triggering Failover

| Condition | Priority |
|-----------|----------|
| Circuit breaker OPEN | Highest |
| Rate limit exceeded | High |
| Cost limit exceeded | Medium-High |
| Transient error + retry exhausted | Medium |
| Unsupported model | Medium-Low |
| Content policy violation | Low |

## Circuit Breaker Behavior

### States

| State | Behavior |
|-------|----------|
| **CLOSED** | Normal operation; requests pass through |
| **OPEN** | All requests rejected immediately; returns error without provider call |
| **HALF_OPEN** | Limited probe requests allowed; success transitions to CLOSED, failure stays OPEN |

### Thresholds

- **failure_threshold**: 2 consecutive failures before opening
- **recovery_timeout**: 30s before transitioning to HALF_OPEN
- **success_threshold**: 1 success in HALF_OPEN to close circuit

### Monitoring

Circuit metrics tracked per provider/model:
- State transitions
- Failure count
- Success count in HALF_OPEN
- Last transition timestamps

## Rate Limiting Behavior

### Limits Applied Per Provider/Model

| Scope | Default Limit | Enforced |
|-------|--------------|----------|
| **Concurrent requests** | 5 per provider/model | Active concurrent count |
| **Per minute (rpm)** | 60 per provider/model | 60-second rolling window |

### Exceeded Response

When a rate limit is exceeded, the gateway returns:

```json
{
  "error": "Rate limit exceeded for provider/model",
  "error_category": "RATE_LIMITED",
  "retry_after": <seconds until window resets>
}
```

The caller should respect `Retry-After` header when present.

## Cost Enforcement

### Pre-Request Checks

Before any model request, the gateway verifies:

1. **Budget available**: Organization/project has remaining budget
2. **Estimated cost**: Based on model pricing × estimated tokens
3. **Remaining balance**: Budget remaining ≥ estimated cost

If budget insufficient, request is rejected with `EXCEEDED` error category.

### Post-Request Recording

After successful response:
- Actual token usage recorded
- Actual cost calculated from provider pricing
- Budget decremented by actual cost
- Cost record persisted for reporting

### Spend Summaries

Available per organization, per user, per project, with date range filters.

## Error Classification Priorities

Error categories are evaluated in priority order during classification:

1. **CRITICAL** - System errors, should never be seen by users
2. **AUTH** - Authentication/authorization failures
3. **RATE_LIMITED** - Rate limit exceeded
4. **QUOTA** - Usage quota exceeded
5. **BILLING** - Billing/payment issues
6. **INVALID_REQUEST** - Invalid parameters/request
7. **UNSUPPORTED_MODEL** - Model not available for task
8. **CONTEXT_TOO_LONG** - Token context exceeded
9. **CONTENT_POLICY** - Content policy violation
10. **TRANSIENT** - Temporary failures (lowest priority for retry)
11. **EXCEEDED** - Budget exceeded

This priority ensures that permanent errors are clearly categorized and retry logic
doesn't mask them.

## Monitoring & Alerting

Key metrics to monitor:

| Metric | Alert Condition |
|--------|-----------------|
| `circuit_breaker.open_count` | Sudden spike |
| `circuit_breaker.close_count` | Expected recovery |
| `rate_limit.exceeded_count` | Abuse detection |
| `cost_daily_total` | Budget alerts |
| `error.category_distribution` | Error pattern changes |
| `provider_health.success_rate` | Below threshold |

## Best Practices

1. **Always set a fallback chain** for critical tasks
2. **Configure appropriate retry policies** per task criticality
3. **Monitor circuit breaker transitions** for provider health
4. **Set per-organization budgets** to prevent cost overruns
5. **Use idempotency keys** for all non-streaming operations
6. **Respect Retry-After headers** from rate limit responses
7. **Log error categories** for pattern analysis
8. **Never retry AUTH errors**
9. **Set cost limits** for exploratory requests
10. **Use task-based routing** to match models to task types

## Failure Scenarios & Recovery

| Scenario | Initial Response | Recovery |
|----------|-----------------|----------|
| Provider 5xx error | Retry with exponential backoff | Circuit breaker eventually opens |
| Provider timeout | Retry with increasing delays | May trigger failover to next in chain |
| All providers failed | Exhaust fallback chain | Return aggregated error with guidance |
| Rate limit exceeded | Immediate error + Retry-After | Wait and retry after window resets |
| Budget exceeded | Immediate error | Reduce usage or increase budget |
| Circuit open | Requests rejected immediately | After timeout, transition to HALF_OPEN and probe |
