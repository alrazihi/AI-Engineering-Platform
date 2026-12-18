"""
Cost manager - handles cost accounting per request, organization, user, and budget tracking.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any

from app.services.gateway.errors import GatewayError, ErrorCategory
from app.services.gateway.context_budget import BudgetConfig, BudgetState


@dataclass
class CostRecord:
    """Immutable cost record for a completed request."""
    request_id: str
    organization_id: str
    project_id: Optional[str]
    user_id: Optional[str]
    provider: str
    model: str
    estimated_cost: float
    actual_cost: float
    currency: str = "USD"
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    embedded_tokens: int = 0
    timestamp: float = field(default_factory=lambda: __import__("time").time())


@dataclass
class CostManagerConfig:
    """Configuration for cost management."""
    currency: str = "USD"
    track_per_request: bool = True
    track_per_org: bool = True
    track_per_user: bool = True
    automatic_budget_enforcement: bool = True


class CostManager:
    """
    Central cost management for all model requests.
    Tracks costs per request, organization, and user.
    Enforces budget limits and generates cost records.
    """
    
    def __init__(self, config: Optional[CostManagerConfig] = None):
        self.config = config or CostManagerConfig()
        self._records: Dict[str, CostRecord] = {}  # request_id -> record
        self._org_spend: Dict[str, float] = {}  # org_id -> total spend
        self._user_spend: Dict[str, float] = {}  # user_id -> total spend
    
    def record_request_cost(
        self,
        request_id: str,
        organization_id: str,
        project_id: Optional[str],
        user_id: Optional[str],
        provider: str,
        model: str,
        estimated_cost: float,
        actual_cost: float,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cached_tokens: int = 0,
        reasoning_tokens: int = 0,
        embedded_tokens: int = 0,
    ) -> CostRecord:
        """Record cost for a completed model request."""
        record = CostRecord(
            request_id=request_id,
            organization_id=organization_id,
            project_id=project_id,
            user_id=user_id,
            provider=provider,
            model=model,
            estimated_cost=estimated_cost,
            actual_cost=actual_cost,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cached_tokens=cached_tokens,
            reasoning_tokens=reasoning_tokens,
            embedded_tokens=embedded_tokens,
        )
        
        self._records[request_id] = record
        
        # Update organization spend
        org_key = organization_id
        self._org_spend[org_key] = self._org_spend.get(org_key, 0.0) + actual_cost
        
        # Update user spend
        if user_id:
            user_key = user_id
            self._user_spend[user_key] = self._user_spend.get(user_key, 0.0) + actual_cost
        
        return record
    
    def get_record(self, request_id: str) -> Optional[CostRecord]:
        """Get cost record for a request."""
        return self._records.get(request_id)
    
    def get_org_spend(self, organization_id: str) -> float:
        """Get total spend for an organization."""
        return self._org_spend.get(organization_id, 0.0)
    
    def get_user_spend(self, user_id: str) -> float:
        """Get total spend for a user."""
        return self._user_spend.get(user_id, 0.0)
    
    def get_all_records(self) -> Dict[str, CostRecord]:
        """Get all cost records."""
        return self._records.copy()
    
    def get_spend_summary(self) -> Dict[str, Any]:
        """Get spend summary across all orgs and users."""
        total_orgs = sum(1 for _ in self._org_spend)
        total_users = sum(1 for _ in self._user_spend)
        total_spend = sum(self._org_spend.values())
        
        return {
            "total_records": len(self._records),
            "total_organizations": total_orgs,
            "total_users": total_users,
            "total_spend": total_spend,
            "org_spend": dict(self._org_spend),
            "user_spend": dict(self._user_spend),
        }
    
    def reset_org_spend(self, organization_id: str) -> None:
        """Reset organization spend (e.g., for new budget period)."""
        if organization_id in self._org_spend:
            del self._org_spend[organization_id]
    
    def reset_user_spend(self, user_id: str) -> None:
        """Reset user spend (e.g., for new budget period)."""
        if user_id in self._user_spend:
            del self._user_spend[user_id]