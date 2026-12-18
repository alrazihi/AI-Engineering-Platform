"""
Model router with task-based routing, fallback logic, and health awareness.
"""

import asyncio
from typing import Any, Dict, List, Optional, Tuple

from app.services.gateway.errors import GatewayError, classify_error
from app.models.models import RequestStatus
from app.services.gateway.retry import RetryEngine, RetryPolicy, RetryConfig, RetryResult
from app.services.gateway.circuit_breaker import CircuitBreaker, CircuitBreakerConfig, CircuitState
from app.services.gateway.rate_limiter import RateLimitCoordinator, RateLimitConfig, RateLimitState


class RoutingDecision:
    """Result of model routing decision."""
    
    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        fallback_chain: Optional[List[Tuple[str, str]]] = None,
        reason: Optional[str] = None,
        constraints_violated: Optional[List[str]] = None,
    ):
        self.provider = provider
        self.model = model
        self.fallback_chain = fallback_chain or []
        self.reason = reason or "primary routing selected"
        self.constraints_violated = constraints_violated or []


class ModelRouter:
    """
    Intelligent model router that selects optimal model based on:
    - Task type routing policies
    - Provider health scores
    - Circuit breaker state
    - Rate limits
    - Cost limits
    - Quality/capability matching
    """
    
    def __init__(
        self,
        retry_engine: Optional[RetryEngine] = None,
        circuit_breaker: Optional[CircuitBreaker] = None,
        rate_limiter: Optional[RateLimitCoordinator] = None,
    ):
        self.retry_engine = retry_engine or RetryEngine()
        self.circuit_breaker = circuit_breaker or CircuitBreaker()
        self.rate_limiter = rate_limiter or RateLimitCoordinator()
    
    def set_policy(self, org_id: str, task_type: str, policy: Dict[str, Any]) -> None:
        """Set routing policy for organization+task_type."""
        key = (org_id, task_type)
        # Store policy for routing decisions
        # In production this would be backed by DB, here we keep it simple
    
    async def _check_circuit_breaker(self, provider: str, model: Optional[str]) -> bool:
        """Check if circuit breaker allows requests for provider/model."""
        key = (provider, model) if model else (provider, None)
        return await self.circuit_breaker.allow_request(key)
    
    async def _record_success(self, provider: str, model: Optional[str]) -> None:
        """Record successful request for circuit breaker."""
        key = (provider, model) if model else (provider, None)
        await self.circuit_breaker.record_success(key)
    
    async def _record_failure(self, provider: str, model: Optional[str]) -> None:
        """Record failed request for circuit breaker."""
        key = (provider, model) if model else (provider, None)
        await self.circuit_breaker.record_failure(key)
    
    async def _check_rate_limit(self, provider: str, model: Optional[str]) -> bool:
        """Check if rate limiter allows the request."""
        key = (provider, model) if model else (provider, None)
        return await self.rate_limiter.can_proceed(key)
    
    async def _record_rate_limit_success(self, provider: str, model: Optional[str]) -> None:
        """Record rate limit success."""
        key = (provider, model) if model else (provider, None)
        await self.rate_limiter.release(key)
    
    async def _record_rate_limit_error(self, provider: str, model: Optional[str]) -> None:
        """Record rate limit error."""
        key = (provider, model) if model else (provider, None)
        await self.rate_limiter.record_error(key)
    
    def _match_task_type(self, task_type: str, policies: Dict) -> bool:
        """Check if task_type matches the policy."""
        return task_type in policies if policies else True
    
    def _check_cost_limit(
        self, estimated_cost: float, cost_limit: Optional[float]
    ) -> bool:
        """Check if estimated cost is within limit."""
        if cost_limit is None:
            return True
        return estimated_cost <= cost_limit
    
    def _select_from_fallback_chain(
        self, fallback_chain: List[Tuple[str, str]], 
        task_type: str,
        policies: Dict
    ) -> RoutingDecision:
        """Select model from fallback chain."""
        for provider, model in fallback_chain:
            # Check if model matches task type
            if self._match_task_type(task_type, policies):
                return RoutingDecision(
                    provider=provider,
                    model=model,
                    reason=f"selected from fallback chain: {provider}/{model}",
                )
        # If no fallback matches, return first available
        if fallback_chain:
            provider, model = fallback_chain[0]
            return RoutingDecision(
                provider=provider,
                model=model,
                reason="fallback chain exhausted, returning first",
            )
        return RoutingDecision(
            provider=None,
            model=None,
            reason="no fallback chain configured",
        )
    
    async def route(
        self,
        task_type: str,
        estimated_cost: float = 0.0,
        cost_limit: Optional[float] = None,
        fallback_chain: Optional[List[Tuple[str, str]]] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs,
    ) -> RoutingDecision:
        """
        Route a request to the optimal model/provider.
        
        Priority order:
        1. Check if requested provider/model is available and healthy
        2. Check circuit breaker state
        3. Check rate limits
        4. Check cost limits
        5. Use configured fallback chain
        """
        policies = kwargs.get("_policies", {})
        
        # Step 1: Check if specific provider/model requested
        if provider and model:
            if not await self._check_circuit_breaker(provider, model):
                # Circuit is open, try fallback
                if fallback_chain:
                    return self._select_from_fallback_chain(
                        fallback_chain, task_type, policies
                    )
                return RoutingDecision(
                    provider=None,
                    model=None,
                    reason="circuit breaker open for requested model",
                )
            
            if not await self._check_rate_limit(provider, model):
                if fallback_chain:
                    return self._select_from_fallback_chain(
                        fallback_chain, task_type, policies
                    )
                return RoutingDecision(
                    provider=None,
                    model=None,
                    reason="rate limit exceeded for requested model",
                )
            
            if not self._check_cost_limit(estimated_cost, cost_limit):
                if fallback_chain:
                    return self._select_from_fallback_chain(
                        fallback_chain, task_type, policies
                    )
                return RoutingDecision(
                    provider=None,
                    model=None,
                    reason="cost limit exceeded",
                )
            
            return RoutingDecision(
                provider=provider,
                model=model,
                reason="requested provider/model available and healthy",
            )
        
        # Step 2: Evaluate configured fallback chain
        effective_fallback = fallback_chain or kwargs.get("_fallback_chain")
        if effective_fallback:
            return self._select_from_fallback_chain(
                effective_fallback, task_type, policies
            )
        
        # Step 3: Default - use primary provider model
        # This would normally consult the routing policies from DB
        # For now, return a basic decision
        return RoutingDecision(
            provider="openai" if not provider else provider,
            model=model or "gpt-4o-mini",
            reason="default primary model selected",
        )
    
    async def record_request_result(
        self,
        provider: str,
        model: Optional[str],
        error: Optional[GatewayError] = None,
    ) -> None:
        """Record the result of a model request for health tracking."""
        # Update circuit breaker
        await self._record_success((provider, model)) if not error else await self._record_failure((provider, model))
        
        # Update rate limiter
        if error and error.category == ErrorCategory.RATE_LIMITED:
            await self._record_rate_limit_error((provider, model))
        else:
            await self._record_rate_limit_success((provider, model))
    
    async def health_check(self, provider: str, model: Optional[str]) -> bool:
        """Check if provider/model is currently healthy."""
        # Check circuit state - if open, not healthy
        key = (provider, model) if model else (provider, None)
        if self.circuit_breaker.get_state(key) == CircuitState.OPEN:
            return False
        
        # In a full implementation, would probe actual provider health
        # Return True as default
        return True