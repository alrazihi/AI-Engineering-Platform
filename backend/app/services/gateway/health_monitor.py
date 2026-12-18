"""
Provider health monitor - tracks provider/model health metrics and updates circuit breakers.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Optional, Dict, Any

from app.services.gateway.errors import GatewayError, ErrorCategory
from app.services.gateway.circuit_breaker import CircuitBreaker, CircuitBreakerConfig, CircuitState


@dataclass
class HealthRecord:
    """Health record for a provider/model combination."""
    provider: str
    model: Optional[str]
    success_count: int = 0
    failure_count: int = 0
    consecutive_failures: int = 0
    success_rate: float = 1.0
    avg_latency_ms: Optional[float] = None
    last_error_category: Optional[str] = None
    last_error_message: Optional[str] = None
    last_error_at: Optional[float] = None
    last_success_at: Optional[float] = None
    avg_latency_samples: list = field(default_factory=list)


class HealthMonitor:
    """
    Health monitor that tracks provider/model success/failure metrics,
    updates circuit breaker states, and determines provider health status.
    """
    
    def __init__(self, circuit_breaker: CircuitBreaker, config: Optional[CircuitBreakerConfig] = None):
        self.circuit_breaker = circuit_breaker
        self.config = config or CircuitBreakerConfig()
        self._health_records: Dict[tuple, HealthRecord] = {}
        self._lock = asyncio.Lock()
    
    def _get_record_key(self, provider: str, model: Optional[str]) -> tuple:
        return (provider, model) if model else (provider, None)
    
    def _get_or_create_record(self, provider: str, model: Optional[str]) -> HealthRecord:
        key = self._get_record_key(provider, model)
        if key not in self._health_records:
            self._health_records[key] = HealthRecord(provider=provider, model=model)
        return self._health_records[key]
    
    async def record_success(self, provider: str, model: Optional[str], latency_ms: Optional[float] = None) -> None:
        """Record a successful request to the provider."""
        async with self._lock:
            record = self._get_or_create_record(provider, model)
            record.success_count += 1
            record.consecutive_failures = 0
            
            if latency_ms is not None:
                record.avg_latency_samples.append(latency_ms)
                # Keep only last 50 samples
                if len(record.avg_latency_samples) > 50:
                    record.avg_latency_samples = record.avg_latency_samples[-50:]
                # Calculate average
                if record.avg_latency_samples:
                    record.avg_latency_ms = sum(record.avg_latency_samples) / len(record.avg_latency_samples)
            
            # Update success rate
            total = record.success_count + record.failure_count
            if total > 0:
                record.success_rate = record.success_count / total
            
            # Update circuit breaker
            await self.circuit_breaker.record_success((provider, model))
            
            # Mark last success time
            record.last_success_at = time.time()
    
    async def record_failure(
        self,
        provider: str,
        model: Optional[str],
        error: GatewayError,
        latency_ms: Optional[float] = None,
    ) -> None:
        """Record a failed request to the provider."""
        async with self._lock:
            record = self._get_or_create_record(provider, model)
            record.failure_count += 1
            record.consecutive_failures += 1
            
            # Track error info
            record.last_error_category = error.category.value
            record.last_error_message = error.message
            record.last_error_at = time.time()
            
            if latency_ms is not None:
                record.avg_latency_samples.append(latency_ms)
                if len(record.avg_latency_samples) > 50:
                    record.avg_latency_samples = record.avg_latency_samples[-50:]
                if record.avg_latency_samples:
                    record.avg_latency_ms = sum(record.avg_latency_samples) / len(record.avg_latency_samples)
            
            # Update success rate
            total = record.success_count + record.failure_count
            if total > 0:
                record.success_rate = record.success_count / total
            
            # Update circuit breaker
            await self.circuit_breaker.record_failure((provider, model))
    
    def get_health_record(self, provider: str, model: Optional[str]) -> Optional[HealthRecord]:
        """Get health record for provider/model."""
        return self._health_records.get(self._get_record_key(provider, model))
    
    def is_healthy(self, provider: str, model: Optional[str]) -> bool:
        """Check if provider/model is considered healthy."""
        record = self._health_records.get(self._get_record_key(provider, model))
        if not record:
            # No record yet, consider healthy
            return True
        
        # Consider unhealthy if consecutive failures exceed threshold
        # or success rate is very low
        if record.consecutive_failures >= self.config.failure_threshold:
            return False
        
        if record.success_rate < 0.5:
            return False
        
        return True
    
    def get_stats(self, provider: str, model: Optional[str]) -> Optional[Dict[str, Any]]:
        """Get health stats for provider/model."""
        record = self._health_records.get(self._get_record_key(provider, model))
        if not record:
            return None
        
        total = record.success_count + record.failure_count
        return {
            "provider": provider,
            "model": model.value if hasattr(model, 'value') else str(model) if model else None,
            "success_count": record.success_count,
            "failure_count": record.failure_count,
            "consecutive_failures": record.consecutive_failures,
            "success_rate": round(record.success_rate, 3),
            "avg_latency_ms": round(record.avg_latency_ms, 2) if record.avg_latency_ms else None,
            "total_requests": total,
        }