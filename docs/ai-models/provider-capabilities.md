# Provider Capabilities (Phase 6.2)

## Overview

This document describes how AI model providers are registered, discovered, and
matched to task types within the Model Gateway. Each provider and model is
defined with capabilities, pricing, and routing metadata so that the gateway can
select the optimal model for any given task.

## Model Capabilities

Defined as `ModelCapability` enum values:

| Capability | Description |
|------------|-------------|
| `TEXT_GENERATION` | General text completion/generation |
| `CHAT_COMPLETION` | Multi-turn chat conversations |
| `CODE_GENERATION` | Code writing and completion |
| `EMBEDDING` | Vector embeddings for search/RAG |
| `SUMMARIZATION` | Text summarization |
| `TRANSLATION` | Language translation |
| `IMAGE_GENERATION` | Image creation from prompts |
| `FUNCTION_CALLING` | Structured tool/function calling |
| `VISION` | Image understanding / multimodal input |
| `AUDIO` | Audio input/output |
| `STREAMING` | Real-time streaming responses |
| `JSON_MODE` | Guaranteed JSON-structured output |

## Model Task Types

Defined as `ModelTaskType` enum values:

| Task Type | Typical Use Case |
|-----------|-----------------|
| `CODE_GENERATION` | Writing code, boilerplate |
| `CODE_EXPLANATION` | Explaining existing code |
| `CODE_REVIEW` | Reviewing code for issues |
| `CHAT_COMPLETION` | Conversational AI |
| `EMBEDDING` | Search indexing / RAG |
| `SUMMARIZATION` | Summarizing documents |
| `TRANSLATION` | Language translation |
| `CREATIVE_WRITING` | Stories, marketing copy |
| `FUNCTION_CALLING` | Tool invocation |
| `JSON_EXTRACTION` | Structured data extraction |
| `IMAGE_ANALYSIS` | Image understanding |
| `IMAGE_GENERATION` | Image creation |
| `AUDIO_TRANSCRIPTION` | Speech-to-text |
| `AUDIO_GENERATION` | Text-to-speech |
| `DATA_ANALYSIS` | Analyzing datasets |

## Model Registry

Each model is registered in the `model_info` table:

| Field | Type | Description |
|-------|------|-------------|
| `provider` | string | Provider name (e.g. "openai") |
| `model_id` | string | Provider-specific model identifier |
| `display_name` | string | Human-readable name |
| `capabilities` | JSON[] | Supported capabilities |
| `task_types` | JSON[] | Supported task types |
| `max_tokens` | integer | Max context tokens |
| `input_cost_per_1k_tokens` | float | Input price per 1k tokens |
| `output_cost_per_1k_tokens` | float | Output price per 1k tokens |
| `is_active` | boolean | Whether model is available |
| `rating` | float | Quality rating |
| `metadata` | JSON | Additional provider-specific data |

Example provider registration via admin API:

```http
POST /api/v1/model-gateway/providers
Content-Type: application/json
Authorization: Bearer <super-admin-token>

{
  "provider_name": "openai",
  "base_url": "https://api.openai.com/v1",
  "api_key_encrypted": "<encrypted>",
  "default_model": "gpt-4o",
  "models": [
    {
      "model_id": "gpt-4o",
      "display_name": "GPT-4o",
      "capabilities": ["CHAT_COMPLETION", "CODE_GENERATION", "FUNCTION_CALLING", "JSON_MODE", "VISION"],
      "task_types": ["CHAT_COMPLETION", "CODE_GENERATION", "CODE_REVIEW", "JSON_EXTRACTION"],
      "max_tokens": 128000,
      "input_cost_per_1k_tokens": 0.005,
      "output_cost_per_1k_tokens": 0.015,
      "is_active": true
    },
    ...
  ]
}
```

## Routing Policies

Defined per organization + task type in `model_routing_policies`:

| Field | Type | Description |
|-------|------|-------------|
| `organization_id` | UUID | Organization scope |
| `task_type` | ModelTaskType | Task type this policy applies to |
| `primary_provider` | string | Default provider |
| `primary_model` | string | Default model |
| `fallback_chain` | JSON[] | Ordered list of [provider, model] fallbacks |
| `retry_policy` | RetryPolicy | Retry configuration |
| `cost_limit` | float | Max cost per request |
| `timeout_seconds` | integer | Request timeout |

Example:

```json
{
  "organization_id": "org-123",
  "task_type": "CODE_GENERATION",
  "primary_provider": "openai",
  "primary_model": "gpt-4o",
  "fallback_chain": [
    ["anthropic", "claude-3-5-sonnet"],
    ["google", "gemini-1.5-flash"]
  ],
  "retry_policy": "EXPONENTIAL_BACKOFF",
  "cost_limit": 0.10,
  "timeout_seconds": 60
}
```

## Provider Matching Algorithm

The gateway selects a model using this priority order:

1. **Explicit request**: User-provided provider/model takes priority if available
2. **Circuit breaker**: Skip providers with OPEN circuit breakers
3. **Rate limit**: Skip providers at their concurrent/request limit
4. **Cost limit**: Skip providers where estimated cost exceeds limit
5. **Routing policy**: Use organization's configured primary provider/model
6. **Fallback chain**: Iterate through fallback chain applying checks 2-4
7. **Error**: Return `NO_MODEL_AVAILABLE` if no candidate passes all checks

## Registering a New Provider

Steps to onboard a new model provider:

1. **Create provider record** via admin API `/api/v1/model-gateway/providers`
2. **Register models** via `/api/v1/model-gateway/models` with capabilities/pricing
3. **Configure routing policies** via `/api/v1/model-gateway/routing-policies` per task type
4. **Test health** via `/api/v1/model-gateway/health/{provider}/{model}`
5. **Verify circuit breaker** initializes in CLOSED state

## Provider-Specific Notes

### OpenAI
- Models: gpt-4o, gpt-4o-mini, gpt-3.5-turbo, text-embedding-3-small, text-embedding-3-large
- Capabilities: CHAT_COMPLETION, CODE_GENERATION, FUNCTION_CALLING, JSON_MODE, VISION, EMBEDDING, STREAMING

### Anthropic
- Models: claude-3-5-sonnet, claude-3-haiku, claude-3-opus
- Capabilities: CHAT_COMPLETION, CODE_GENERATION, SUMMARIZATION, TRANSLATION, FUNCTION_CALLING

### Google (Gemini)
- Models: gemini-1.5-pro, gemini-1.5-flash
- Capabilities: CHAT_COMPLETION, CODE_GENERATION, VISION, FUNCTION_CALLING

### Azure OpenAI
- Same model families as OpenAI via Azure endpoint
- Requires additional deployment_name configuration
