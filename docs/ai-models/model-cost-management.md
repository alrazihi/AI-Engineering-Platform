# Model Cost Management (Phase 6.2)

## Overview

The Model Gateway tracks and enforces costs for every AI model interaction across
the platform. Costs are calculated from provider-specific pricing, recorded per
request, aggregated per organization/user/project, and enforced through budgets.

## Cost Tracking

### Cost Record (`cost_records` table)

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `request_id` | UUID | Reference to model_request_logs |
| `organization_id` | UUID | Owning organization |
| `user_id` | UUID | User who made request |
| `provider` | string | Model provider |
| `model` | string | Model used |
| `estimated_cost` | float | Cost estimated before request |
| `actual_cost` | float | Cost after completion |
| `input_tokens` | integer | Input tokens used |
| `output_tokens` | integer | Output tokens used |
| `currency` | string | Currency (default: USD) |
| `recorded_at` | datetime | When cost was recorded |

### Token Usage (`token_usage_records` table)

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `request_id` | UUID | Reference to model_request_logs |
| `organization_id` | UUID | Owning organization |
| `user_id` | UUID | User who made request |
| `provider` | string | Model provider |
| `model` | string | Model used |
| `input_tokens` | integer | Input tokens |
| `output_tokens` | integer | Output tokens |
| `total_tokens` | integer | Combined token count |
| `recorded_at` | datetime | When usage was recorded |

### Cost Calculation

```
input_cost   = input_tokens   * input_cost_per_1k_tokens  / 1000
output_cost  = output_tokens  * output_cost_per_1k_tokens / 1000
total_cost   = input_cost + output_cost
```

Provider pricing is stored per-model in `model_info.input_cost_per_1k_tokens`
and `model_info.output_cost_per_1k_tokens`.

### Estimated vs Actual Cost

- **Estimated cost**: Calculated before the request using estimated token counts
  from message length. Used for pre-request budget checks.
- **Actual cost**: Calculated after the response completes using actual token
  counts returned by the provider. Recorded in `cost_records`.

## Usage Budgets (`usage_budgets` table)

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Organization scope |
| `project_id` | UUID | Optional project scope |
| `user_id` | UUID | Optional user scope |
| `scope` | string | "organization", "project", or "user" |
| `period_type` | string | "daily", "weekly", "monthly", "yearly" |
| `limit_amount` | float | Cost limit for period |
| `alert_threshold` | float | Fraction of limit to alert at (0.0-1.0) |
| `reset_at` | datetime | When budget period resets |
| `created_at` | datetime | Budget creation time |

### Budget Enforcement Flow

1. Before request: Check if estimated cost would exceed remaining budget
2. If exceeded: Return `EXCEEDED` error, block request
3. After success: Record actual cost, decrement remaining budget
4. After failure: Do NOT decrement budget (failed requests not billed)

## Cost Reporting

### API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/model-gateway/metrics/summary` | Aggregated organization metrics |
| GET | `/api/v1/model-gateway/metrics/costs` | Cost breakdown by period |
| GET | `/api/v1/model-gateway/metrics/latency` | Latency percentiles |
| GET | `/api/v1/model-gateway/metrics/errors` | Error breakdown |

### Cost Metrics

| Metric | Description |
|--------|-------------|
| `total_spend` | Sum of actual costs |
| `estimated_spend` | Sum of estimated costs |
| `request_count` | Number of requests |
| `token_count` | Total input + output tokens |
| `avg_cost_per_request` | Average cost per request |
| `avg_tokens_per_request` | Average tokens per request |
| `cost_by_provider` | Breakdown by provider |
| `cost_by_model` | Breakdown by model |
| `cost_by_task_type` | Breakdown by task type |
| `cost_by_day` | Daily spend trend |

### Budget Alerts

Alerts fire when:

| Condition | Alert Severity |
|-----------|----------------|
| Spend ≥ 50% of budget | Info |
| Spend ≥ 80% of budget | Warning |
| Spend ≥ 100% of budget | Critical |
| Spend exceeds budget | Blocked (EXCEEDED) |

## Cost Optimization Recommendations

| Strategy | Savings Potential | Implementation |
|----------|------------------|----------------|
| Route simple tasks to cheaper models | 30-60% | Task-based routing policies |
| Cache repeated embeddings | 50-90% | Embedding cache layer |
| Limit max_tokens per request | 10-30% | Cost limits in routing policies |
| Use streaming only when needed | 5-15% | Disable streaming for non-interactive |
| Batch requests when possible | 10-40% | Batch API endpoints where supported |

## API: Get Cost Summary

```http
GET /api/v1/model-gateway/metrics/costs?organization_id=org-123&period=daily&from=2026-01-01&to=2026-01-31
Authorization: Bearer <token>
```

Response:

```json
{
  "total_spend": 124.50,
  "request_count": 850,
  "token_count": 450000,
  "by_provider": [
    {"provider": "openai", "spend": 89.40, "requests": 620},
    {"provider": "anthropic", "spend": 35.10, "requests": 230}
  ],
  "by_model": [
    {"model": "gpt-4o", "spend": 67.20, "requests": 410},
    {"model": "gpt-4o-mini", "spend": 22.20, "requests": 210}
  ],
  "by_day": [
    {"date": "2026-01-15", "spend": 15.30, "requests": 110}
  ]
}
```
