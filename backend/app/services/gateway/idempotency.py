"""
Idempotency manager for model requests.
Prevents duplicate processing of the same request across retries and concurrent calls.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any
import time


@dataclass
class IdempotencyRecord:
    """Record for tracking idempotent requests."""
    request_id: str
    status: str  # pending, completed, failed
    result: Optional[Any] = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


class IdempotencyManager:
    """
    Idempotency manager that tracks request IDs to prevent duplicate
    processing of the same request across retries.
    """
    
    def __init__(self, ttl_seconds: int = 3600):
        self.ttl_seconds = ttl_seconds
        self._records: Dict[str, IdempotencyRecord] = {}
    
    def has_record(self, request_id: str) -> bool:
        """Check if a request_id has been seen before."""
        if request_id not in self._records:
            return False
        
        record = self._records[request_id]
        # Check TTL
        if time.time() - record.created_at > self.ttl_seconds:
            del self._records[request_id]
            return False
        
        return True
    
    def create_record(self, request_id: str) -> IdempotencyRecord:
        """Create a new idempotency record for a request."""
        record = IdempotencyRecord(request_id=request_id, status="pending")
        self._records[request_id] = record
        return record
    
    def get_record(self, request_id: str) -> Optional[IdempotencyRecord]:
        """Get existing idempotency record."""
        return self._records.get(request_id)
    
    def complete_record(
        self,
        request_id: str,
        result: Any = None,
        error: Optional[str] = None,
    ) -> IdempotencyRecord:
        """Complete an idempotency record with result or error."""
        record = self._records.get(request_id)
        if record:
            record.status = "completed" if not error else "failed"
            record.result = result
            record.error = error
            record.updated_at = time.time()
        return record
    
    def cleanup_expired(self) -> int:
        """Remove expired records, return count removed."""
        now = time.time()
        expired_keys = [
            key for key, record in self._records.items()
            if now - record.created_at > self.ttl_seconds
        ]
        for key in expired_keys:
            del self._records[key]
        return len(expired_keys)