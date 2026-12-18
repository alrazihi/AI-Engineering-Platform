"""
Context budget tracker - enforces token budget per conversation/task.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any


@dataclass
class BudgetConfig:
    """Configuration for context budgets."""
    max_tokens_per_request: int = 100000
    max_tokens_per_conversation: int = 500000
    max_tokens_per_task: int = 1000000
    max_cost_per_request: float = 10.0
    max_cost_per_conversation: float = 50.0
    max_cost_per_task: float = 100.0


@dataclass
class BudgetState:
    """Current budget state for a scope."""
    tokens_used: int = 0
    cost_used: float = 0.0
    requests_made: int = 0


class ContextBudgetTracker:
    """
    Tracks token and cost budgets per scope (conversation, task, project).
    Enforces limits before requests are made.
    """
    
    def __init__(self, config: Optional[BudgetConfig] = None):
        self.config = config or BudgetConfig()
        self._states: Dict[str, BudgetState] = {}
    
    def _get_key(self, scope_type: str, scope_id: str) -> str:
        return f"{scope_type}:{scope_id}"
    
    def _get_or_create_state(self, scope_type: str, scope_id: str) -> BudgetState:
        key = self._get_key(scope_type, scope_id)
        if key not in self._states:
            self._states[key] = BudgetState()
        return self._states[key]
    
    def check_budget(
        self,
        scope_type: str,
        scope_id: str,
        estimated_tokens: int = 0,
        estimated_cost: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Check if request fits within budget.
        
        Returns dict with:
        - allowed: bool
        - reason: str if not allowed
        - remaining_tokens: int
        - remaining_cost: float
        """
        state = self._get_or_create_state(scope_type, scope_id)
        
        # Determine limits based on scope type
        if scope_type == "request":
            max_tokens = self.config.max_tokens_per_request
            max_cost = self.config.max_cost_per_request
        elif scope_type == "conversation":
            max_tokens = self.config.max_tokens_per_conversation
            max_cost = self.config.max_cost_per_conversation
        elif scope_type == "task":
            max_tokens = self.config.max_tokens_per_task
            max_cost = self.config.max_cost_per_task
        else:
            # Default limits
            max_tokens = self.config.max_tokens_per_request
            max_cost = self.config.max_cost_per_request
        
        remaining_tokens = max_tokens - state.tokens_used - estimated_tokens
        remaining_cost = max_cost - state.cost_used - estimated_cost
        
        if remaining_tokens < 0:
            return {
                "allowed": False,
                "reason": f"Token budget exceeded: {state.tokens_used + estimated_tokens}/{max_tokens}",
                "remaining_tokens": 0,
                "remaining_cost": remaining_cost,
            }
        
        if remaining_cost < 0:
            return {
                "allowed": False,
                "reason": f"Cost budget exceeded: ${state.cost_used + estimated_cost:.4f}/${max_cost:.2f}",
                "remaining_tokens": remaining_tokens,
                "remaining_cost": 0,
            }
        
        return {
            "allowed": True,
            "reason": "Budget OK",
            "remaining_tokens": remaining_tokens,
            "remaining_cost": remaining_cost,
        }
    
    def record_usage(
        self,
        scope_type: str,
        scope_id: str,
        tokens: int,
        cost: float,
    ) -> None:
        """Record actual usage after a request completes."""
        state = self._get_or_create_state(scope_type, scope_id)
        state.tokens_used += tokens
        state.cost_used += cost
        state.requests_made += 1
    
    def get_state(self, scope_type: str, scope_id: str) -> BudgetState:
        """Get current budget state."""
        return self._get_or_create_state(scope_type, scope_id)
    
    def reset(self, scope_type: str, scope_id: str) -> None:
        """Reset budget for a scope."""
        key = self._get_key(scope_type, scope_id)
        if key in self._states:
            del self._states[key]
    
    def get_usage_summary(self, scope_type: str, scope_id: str) -> Dict[str, Any]:
        """Get usage summary for a scope."""
        state = self._get_or_create_state(scope_type, scope_id)
        
        if scope_type == "request":
            max_tokens = self.config.max_tokens_per_request
            max_cost = self.config.max_cost_per_request
        elif scope_type == "conversation":
            max_tokens = self.config.max_tokens_per_conversation
            max_cost = self.config.max_cost_per_conversation
        elif scope_type == "task":
            max_tokens = self.config.max_tokens_per_task
            max_cost = self.config.max_cost_per_task
        else:
            max_tokens = self.config.max_tokens_per_request
            max_cost = self.config.max_cost_per_request
        
        return {
            "scope_type": scope_type,
            "scope_id": scope_id,
            "tokens_used": state.tokens_used,
            "cost_used": state.cost_used,
            "requests_made": state.requests_made,
            "max_tokens": max_tokens,
            "max_cost": max_cost,
            "remaining_tokens": max_tokens - state.tokens_used,
            "remaining_cost": max_cost - state.cost_used,
            "token_utilization": state.tokens_used / max_tokens if max_tokens > 0 else 0,
            "cost_utilization": state.cost_used / max_cost if max_cost > 0 else 0,
        }