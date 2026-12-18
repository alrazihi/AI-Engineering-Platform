"""
Circuit breaker implementation.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, Tuple
from enum import Enum

from app.services.gateway.errors import GatewayError


class CircuitState(str, Enum):
    """Circuit breaker states."""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration."""
    failure_threshold: int = 5
    recovery_timeout_seconds: int = 60
    half_open_max_attempts: int = 3
    success_threshold: int = 1


class CircuitBreaker:
    """
    Circuit breaker pattern implementation.
    Tracks failures per (provider, model) key.
    """
    
    def __init__(self, config: Optional[CircuitBreakerConfig] = None):
        self.config = config or CircuitBreakerConfig()
        # key: (provider_id or provider name, model or None) -> state
        self._states: Dict[tuple, Dict[str, Any]] = {}
        self._locks: Dict[tuple, asyncio.Lock] = {}
    
    def _get_lock(self, key: tuple) -> asyncio.Lock:
        if key not in self._locks:
            self._locks[key] = asyncio.Lock()
        return self._locks[key]
    
    def get_state(self, key: tuple) -> CircuitState:
        """Get current circuit state for the key."""
        state = self._states.get(key)
        if not state:
            return CircuitState.CLOSED
        
        if state["state"] == CircuitState.OPEN:
            # Check if recovery timeout has passed
            elapsed = (time.time() - state["opened_at"]) if state["opened_at"] else 0
            if elapsed >= self.config.recovery_timeout_seconds:
                state["state"] = CircuitState.HALF_OPEN
                state["half_open_attempts"] = 0
                state["probe_success_count"] = 0
                return CircuitState.HALF_OPEN
        return state["state"]
    
    def _get_or_create_state(self, key: tuple) -> Dict[str, Any]:
        if key not in self._states:
            self._states[key] = {
                "state": CircuitState.CLOSED,
                "failure_count": 0,
                "opened_at": None,
                "half_open_attempts": 0,
                "probe_success_count": 0,
            }
        return self._states[key]
    
    def is_open(self, key: tuple) -> bool:
        """Check if circuit is open for the key."""
        return self.get_state(key) == CircuitState.OPEN
    
    async def record_success(self, key: tuple) -> None:
        """Record a successful request on the key."""
        async with self._get_lock(key):
            state = self._get_or_create_state(key)
            if state["state"] == CircuitState.OPEN:
                # Reset circuit if probe succeeded
                state["state"] = CircuitState.CLOSED
            elif state["state"] == CircuitState.HALF_OPEN:
                state["probe_success_count"] += 1
                if state["probe_success_count"] >= self.config.success_threshold:
                    state["state"] = CircuitState.CLOSED
                    state["failure_count"] = 0
            else:
                # Only reset consecutive failure count on success in closed state
                state["failure_count"] = 0
    
    async def record_failure(self, key: tuple) -> None:
        """Record a failure on the key."""
        async with self._get_lock(key):
            state = self._get_or_create_state(key)
            state["failure_count"] += 1
            
            if state["state"] == CircuitState.CLOSED:
                if state["failure_count"] >= self.config.failure_threshold:
                    state["state"] = CircuitState.OPEN
                    state["opened_at"] = time.time()
                    state["half_open_attempts"] = 0
                    state["probe_success_count"] = 0
            elif state["state"] == CircuitState.HALF_OPEN:
                # Probe failed - increment half_open_attempts
                state["half_open_attempts"] += 1
                if state["half_open_attempts"] >= self.config.half_open_max_attempts:
                    # Too many failed probes, reopen circuit
                    state["state"] = CircuitState.OPEN
                    state["opened_at"] = time.time()
                    state["half_open_attempts"] = 0
    
    async def allow_request(self, key: tuple) -> bool:
        """
        Check if a request is allowed based on circuit state.
        In half-open state, allows at most half_open_max_attempts.
        """
        async with self._get_lock(key):
            state = self._get_or_create_state(key)
            
            current = self.get_state(key)
            
            if current == CircuitState.OPEN:
                # Check if we should transition to half-open
                elapsed = (time.time() - state["opened_at"]) if state["opened_at"] else 0
                if elapsed >= self.config.recovery_timeout_seconds:
                    state["state"] = CircuitState.HALF_OPEN
                    state["half_open_attempts"] = 0
                    state["probe_success_count"] = 0
                    current = CircuitState.HALF_OPEN
            
            if current == CircuitState.OPEN:
                return False
            
            if current == CircuitState.HALF_OPEN:
                # Allow a limited number of probe attempts
                if state["half_open_attempts"] >= self.config.half_open_max_attempts:
                    return False
                state["half_open_attempts"] += 1
                return True
            
            return True


# Singleton instances keyed by circuit config
_circuit_breakers: Dict[tuple, CircuitBreaker] = {}


def get_circuit_breaker(key: tuple, config: Optional[CircuitBreakerConfig] = None) -> CircuitBreaker:
    """Get or create a circuit breaker for a key."""
    cache_key = (key, config)
    if cache_key not in _circuit_breakers:
        _circuit_breakers[cache_key] = CircuitBreaker(config)
    return _circuit_breakers[cache_key]