"""
Model Gateway error hierarchy and classification.
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum


class ErrorCategory(str, Enum):
    """Normalized error categories for retry classification."""
    TRANSIENT = "transient"
    RATE_LIMITED = "rate_limited"
    AUTH = "auth"
    QUOTA = "quota"
    BILLING = "billing"
    INVALID_REQUEST = "invalid_request"
    UNSUPPORTED_MODEL = "unsupported_model"
    CONTEXT_TOO_LONG = "context_too_long"
    CONTENT_POLICY = "content_policy"
    UNKNOWN = "unknown"


@dataclass
class GatewayError(Exception):
    """Base exception for gateway errors."""
    message: str
    category: ErrorCategory = ErrorCategory.UNKNOWN
    provider: Optional[str] = None
    model: Optional[str] = None
    retryable: bool = False
    status_code: Optional[int] = None
    provider_request_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    
    def __str__(self) -> str:
        return f"[{self.category.value}] {self.message}"


class TransientError(GatewayError):
    """Transient errors that should be retried."""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, category=ErrorCategory.TRANSIENT, retryable=True, **kwargs)


class RateLimitedError(GatewayError):
    """Rate limit exceeded - retry with backoff."""
    def __init__(self, message: str, retry_after: Optional[int] = None, **kwargs):
        super().__init__(message, category=ErrorCategory.RATE_LIMITED, retryable=True, **kwargs)
        self.retry_after = retry_after


class AuthError(GatewayError):
    """Authentication/authorization errors - not retryable without new credentials."""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, category=ErrorCategory.AUTH, retryable=False, **kwargs)


class QuotaError(GatewayError):
    """Quota exhausted - may need budget increase or different model."""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, category=ErrorCategory.QUOTA, retryable=False, **kwargs)


class BillingError(GatewayError):
    """Billing issues - not retryable."""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, category=ErrorCategory.BILLING, retryable=False, **kwargs)


class InvalidRequestError(GatewayError):
    """Invalid request parameters - not retryable."""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, category=ErrorCategory.INVALID_REQUEST, retryable=False, **kwargs)


class UnsupportedModelError(GatewayError):
    """Model not supported by provider."""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, category=ErrorCategory.UNSUPPORTED_MODEL, retryable=False, **kwargs)


class ContextTooLongError(GatewayError):
    """Context exceeds model's context window."""
    def __init__(self, message: str, max_tokens: Optional[int] = None, **kwargs):
        super().__init__(message, category=ErrorCategory.CONTEXT_TOO_LONG, retryable=False, **kwargs)
        self.max_tokens = max_tokens


class ContentPolicyError(GatewayError):
    """Content policy violation."""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, category=ErrorCategory.CONTENT_POLICY, retryable=False, **kwargs)


def classify_error(error: Exception, provider: str, model: str) -> GatewayError:
    """Classify a provider error into a GatewayError with appropriate category."""
    if isinstance(error, GatewayError):
        return error
    
    error_str = str(error).lower()
    
    # Rate limit indicators
    if any(term in error_str for term in ["rate limit", "too many requests", "429", "rate_limit"]):
        return RateLimitedError(str(error), provider=provider, model=model)
    
    # Auth indicators
    if any(term in error_str for term in ["unauthorized", "401", "invalid api key", "authentication", "forbidden", "403"]):
        return AuthError(str(error), provider=provider, model=model)
    
    # Quota indicators
    if any(term in error_str for term in ["quota", "insufficient_quota", "quota exceeded", "usage limit"]):
        return QuotaError(str(error), provider=provider, model=model)
    
    # Billing indicators
    if any(term in error_str for term in ["billing", "payment", "subscription", "insufficient funds", "account balance"]):
        return BillingError(str(error), provider=provider, model=model)
    
    # Context too long
    if any(term in error_str for term in ["context length", "max tokens", "context too long", "too many tokens", "token limit"]):
        return ContextTooLongError(str(error), provider=provider, model=model)
    
    # Unsupported model
    if any(term in error_str for term in ["model not found", "unsupported model", "invalid model", "does not exist"]):
        return UnsupportedModelError(str(error), provider=provider, model=model)
    
    # Content policy
    if any(term in error_str for term in ["content policy", "safety", "moderation", "inappropriate", "violation"]):
        return ContentPolicyError(str(error), provider=provider, model=model)
    
    # Invalid request
    if any(term in error_str for term in ["invalid request", "bad request", "400", "malformed"]):
        return InvalidRequestError(str(error), provider=provider, model=model)
    
    # Network/transient errors
    if any(term in error_str for term in ["timeout", "connection", "network", "dns", "temporary", "503", "504", "502"]):
        return TransientError(str(error), provider=provider, model=model)
    
    # Default to transient for unknown errors (safe to retry)
    return TransientError(f"Unknown error: {error}", provider=provider, model=model)