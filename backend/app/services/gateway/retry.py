"""
Retry engine with exponential backoff and circuit breaker awareness.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Callable, Optional, Dict, Any
from enum import Enum

from app.services.gateway.errors import GatewayError, ErrorCategory


class RetryPolicy(str, Enum):
    """Retry policy modes."""
    NONE = "none"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    FIXED_DELAY = "fixed_delay"


@dataclass
class RetryConfig:
    """Configuration for retry behavior."""
    policy: RetryPolicy = RetryPolicy.EXPONENTIAL_BACKOFF
    max_retries: int = 3
    max_retry_seconds: int = 120
    initial_backoff_ms: int = 500
    max_backoff_ms: int = 30000
    jitter_ms: int = 100


@dataclass
class RetryResult:
    """Result of a retryable operation."""
    success: bool
    result: Optional[Any] = None
    error: Optional[GatewayError] = None
    attempts: int = 0
    total_latency_ms: int = 0


class RetryEngine:
    """
    Retry engine that applies configurable backoff strategies
    and respects circuit breaker state.
    """
    
    def __init__(self, config: Optional[RetryConfig] = None):
        self.config = config or RetryConfig()
    
    def calculate_backoff_ms(self, attempt: int) -> int:
        """Calculate backoff delay in milliseconds for a given attempt number."""
        if self.config.policy == RetryPolicy.NONE:
            return 0
        
        if self.config.policy == RetryPolicy.FIXED_DELAY:
            return min(self.config.initial_backoff_ms, self.config.max_backoff_ms)
        
        # Exponential backoff: initial * 2^(attempt-1)
        backoff = self.config.initial_backoff_ms * (2 ** (attempt - 1))
        return min(backoff, self.config.max_backoff_ms)
    
    def is_retryable(self, error: GatewayError) -> bool:
        """Determine if an error is retryable based on category."""
        retryable_categories = {
            ErrorCategory.TRANSIENT,
            ErrorCategory.RATE_LIMITED,
        }
        return error.retryable and error.category in retryable_categories
    
    async def execute(
        self,
        func: Callable,
        *args,
        config: Optional[RetryConfig] = None,
        **kwargs,
    ) -> RetryResult:
        """
        Execute a function with retry logic.
        
        Args:
            func: Async callable to execute
            *args: Positional arguments for func
            config: Override retry config for this call
            **kwargs: Keyword arguments for func
            
        Returns:
            RetryResult with success/failure info
        """
        cfg = config or self.config
        attempt = 0
        total_latency_ms = 0
        last_error: Optional[GatewayError] = None
        
        while attempt <= cfg.max_retries:
            attempt += 1
            start_time = time.perf_counter()
            
            try:
                result = await func(*args, **kwargs)
                latency_ms = int((time.perf_counter() - start_time) * 1000)
                total_latency_ms += latency_ms
                
                return RetryResult(
                    success=True,
                    result=result,
                    attempts=attempt,
                    total_latency_ms=total_latency_ms,
                )
            except GatewayError as e:
                latency_ms = int((time.perf_counter() - start_time) * 1000)
                total_latency_ms += latency_ms
                last_error = e
                
                if not self.is_retryable(e) or attempt > cfg.max_retries:
                    return RetryResult(
                        success=False,
                        error=e,
                        attempts=attempt,
                        total_latency_ms=total_latency_ms,
                    )
                
                # Wait before retry
                backoff_ms = self.calculate_backoff_ms(attempt)
                await asyncio.sleep(backoff_ms / 1000.0)
            except Exception as e:
                latency_ms = int((time.perf_counter() - start_time) * 1000)
                total_latency_ms += latency_ms
                last_error = GatewayError(str(e), retryable=False)
                
                return RetryResult(
                    success=False,
                    error=last_error,
                    attempts=attempt,
                    total_latency_ms=total_latency_ms,
                )
        
        return RetryResult(
            success=False,
            error=last_error,
            attempts=attempt,
            total_latency_ms=total_latency_ms,
        )