"""
Rate limiter coordinator per provider/model with async support.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Optional, Dict, Any

from app.services.gateway.errors import GatewayError, ErrorCategory


@dataclass
class RateLimitConfig:
    """Rate limit configuration."""
    limit_type: str  # e.g., "rpm", "tpm", "requests_per_minute"
    limit_value: int  # e.g., 60 requests per minute
    limit_by: str = "provider_model"  # how to limit: provider_model, org_user, global


@dataclass
class RateLimitState:
    """Current rate limit state for a provider/model."""
    current_concurrent: int = 0
    max_concurrent_reached: int = 0
    remaining: int = 0
    reset_at: float = field(default_factory=lambda: time.time() + 60)


class RateLimitCoordinator:
    """
    Rate limit coordination per (provider_id, model) key.
    Manages concurrent request limits and per-minute counters.
    """
    
    def __init__(self, default_config: Optional[RateLimitConfig] = None):
        self._configs: Dict[tuple, RateLimitConfig] = {}
        self._states: Dict[tuple, RateLimitState] = {}
        self._locks: Dict[tuple, asyncio.Lock] = {}
        self._default_config = default_config
    
    def _get_lock(self, key: tuple) -> asyncio.Lock:
        if key not in self._locks:
            self._locks[key] = asyncio.Lock()
        return self._locks[key]
    
    def _get_or_create_state(self, key: tuple) -> RateLimitState:
        if key not in self._states:
            self._states[key] = RateLimitState()
        return self._states[key]
    
    def _get_or_create_config(self, key: tuple, config: Optional[RateLimitConfig]) -> RateLimitConfig:
        if key not in self._configs:
            if config:
                self._configs[key] = config
            elif self._default_config:
                self._configs[key] = self._default_config
            else:
                self._configs[key] = RateLimitConfig(limit_type="rpm", limit_value=60, limit_by="provider_model")
        return self._configs[key]
    
    async def can_proceed(self, key: tuple, config: Optional[RateLimitConfig] = None) -> bool:
        """
        Check if a request can proceed within rate limits.
        Thread-safe with asyncio lock.
        """
        cfg = self._get_or_create_config(key, config)
        lock = self._get_lock(key)
        
        async with lock:
            state = self._get_or_create_state(key)
            limit_config = self._get_or_create_config(key, config)
            
            # Check concurrent request limit
            if state.current_concurrent >= limit_config.limit_value:
                state.max_concurrent_reached = max(state.max_concurrent_reached, state.current_concurrent)
                return False
            
            # Update state
            state.current_concurrent += 1
            state.remaining -= 1
            
            # Reset if past reset time
            if time.time() >= state.reset_at:
                state.reset_at = time.time() + 60
                state.remaining = limit_config.limit_value - 1
                state.current_concurrent = 1
            
            return True
    
    async def release(self, key: tuple, n: int = 1, config: Optional[RateLimitConfig] = None) -> None:
        """Release a previously acquired rate limit slot."""
        cfg = self._get_or_create_config(key, config)
        lock = self._get_lock(key)
        
        async with lock:
            state = self._get_or_create_state(key)
            state.current_concurrent = max(0, state.current_concurrent - n)
            state.remaining = min(
                state.remaining + n, 
                cfg.limit_value
            )
    
    async def record_error(self, key: tuple) -> None:
        """Record a rate limit error - decrement remaining."""
        cfg = self._get_or_create_config(key)
        lock = self._get_lock(key)
        
        async with lock:
            state = self._get_or_create_state(key)
            state.remaining = max(0, state.remaining - 1)
    
    async def peek_reset_time(self, key: tuple) -> float:
        """Get the reset time for rate limits."""
        cfg = self._get_or_create_config(key)
        lock = self._get_lock(key)
        
        async with lock:
            state = self._get_or_create_state(key)
            return state.reset_at