"""
Model Gateway tables for Phase 6.2: Intelligent AI Model Management.

Revision ID: 004_model_gateway
Revises: 003_task_dependencies
Create Date: 2026-12-18 21:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '004_model_gateway'
down_revision = '003_task_dependencies'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # model_info table
    op.create_table(
        'model_info',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('provider_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('model_providers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('model_id', sa.String(200), nullable=False),
        sa.Column('context_window', sa.Integer(), nullable=False),
        sa.Column('max_output_tokens', sa.Integer(), nullable=True),
        sa.Column('input_price_per_1m', sa.Float(), nullable=True),
        sa.Column('output_price_per_1m', sa.Float(), nullable=True),
        sa.Column('capabilities', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('allowed_task_types', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('is_enabled', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_approved_by_admin', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('embedding_dimensions', sa.Integer(), nullable=True),
        sa.Column('stream_support', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('tool_calling_support', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('structured_output_support', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('vision_support', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('reasoning_support', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('model_metadata', postgresql.JSONB, nullable=False, server_default='{}'),
    )
    op.create_index('ix_model_info_provider', 'model_info', ['provider_id'])
    op.create_index('ix_model_info_enabled', 'model_info', ['is_enabled'])
    op.create_unique_constraint('uq_model_info_provider_model', 'model_info', ['provider_id', 'model_id'])

    # model_routing_policies table
    op.create_table(
        'model_routing_policies',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('task_type', sa.String(50), nullable=False),
        sa.Column('primary_provider', sa.String(100), nullable=True),
        sa.Column('primary_model', sa.String(200), nullable=True),
        sa.Column('fallback_chain', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('fallback_policy', sa.String(50), nullable=False, server_default='primary_with_same_provider'),
        sa.Column('retry_policy', sa.String(50), nullable=False, server_default='exponential_backoff'),
        sa.Column('max_retries', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('max_retry_seconds', sa.Integer(), nullable=False, server_default='120'),
        sa.Column('initial_backoff_ms', sa.Integer(), nullable=False, server_default='500'),
        sa.Column('max_backoff_ms', sa.Integer(), nullable=False, server_default='30000'),
        sa.Column('cost_limit_per_request', sa.Float(), nullable=True),
        sa.Column('max_context_tokens', sa.Integer(), nullable=True),
        sa.Column('require_tool_calling', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('require_streaming', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('is_enabled', sa.Boolean(), nullable=False, server_default='true'),
    )
    op.create_index('ix_routing_policy_org', 'model_routing_policies', ['organization_id'])
    op.create_unique_constraint('uq_routing_policy_org_task', 'model_routing_policies', ['organization_id', 'task_type'])

    # model_request_logs table
    op.create_table(
        'model_request_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('request_id', sa.String(200), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='SET NULL'), nullable=True),
        sa.Column('conversation_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('conversations.id', ondelete='SET NULL'), nullable=True),
        sa.Column('agent_run_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('task_type', sa.String(100), nullable=True),
        sa.Column('operation_type', sa.String(50), nullable=False),
        sa.Column('provider', sa.String(100), nullable=False),
        sa.Column('model', sa.String(200), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, server_default='pending'),
        sa.Column('attempt_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_latency_ms', sa.Integer(), nullable=True),
        sa.Column('input_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('output_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('estimated_cost', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('actual_cost', sa.Float(), nullable=True),
        sa.Column('error_category', sa.String(50), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('fallback_occurred', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('cancelled', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('idempotency_key', sa.String(200), nullable=True),
    )
    op.create_index('ix_model_request_logs_organization_id', 'model_request_logs', ['organization_id'])
    op.create_index('ix_model_request_logs_project_id', 'model_request_logs', ['project_id'])
    op.create_index('ix_model_request_logs_conversation_id', 'model_request_logs', ['conversation_id'])
    op.create_index('ix_model_request_logs_agent_run_id', 'model_request_logs', ['agent_run_id'])
    op.create_index('ix_model_request_logs_task_id', 'model_request_logs', ['task_id'])
    op.create_index('ix_model_request_logs_request_id', 'model_request_logs', ['request_id'], unique=True)
    op.create_index('ix_model_request_logs_idempotency_key', 'model_request_logs', ['idempotency_key'])

    # model_request_attempts table
    op.create_table(
        'model_request_attempts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('request_id', sa.String(200), sa.ForeignKey('model_request_logs.request_id', ondelete='CASCADE'), nullable=False),
        sa.Column('attempt_number', sa.Integer(), nullable=False),
        sa.Column('provider', sa.String(100), nullable=False),
        sa.Column('model', sa.String(200), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, server_default='in_progress'),
        sa.Column('error_category', sa.String(50), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('latency_ms', sa.Integer(), nullable=True),
        sa.Column('input_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('output_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('estimated_cost', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('retry_delay_ms', sa.Integer(), nullable=True),
        sa.Column('provider_request_id', sa.String(200), nullable=True),
    )
    op.create_index('ix_attempt_request', 'model_request_attempts', ['request_id'])
    op.create_unique_constraint('uq_attempt_request_number', 'model_request_attempts', ['request_id', 'attempt_number'])

    # provider_health table
    op.create_table(
        'provider_health',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('provider_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('model_providers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('model', sa.String(200), nullable=True),
        sa.Column('success_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('failure_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('consecutive_failures', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('success_rate', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('avg_latency_ms', sa.Float(), nullable=True),
        sa.Column('last_error_category', sa.String(50), nullable=True),
        sa.Column('last_error_message', sa.Text(), nullable=True),
        sa.Column('last_error_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_success_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_healthy', sa.Boolean(), nullable=False, server_default='true'),
    )
    op.create_index('ix_health_provider', 'provider_health', ['provider_id'])
    op.create_index('ix_provider_health_model', 'provider_health', ['model'])
    op.create_unique_constraint('uq_health_provider_model', 'provider_health', ['provider_id', 'model'])

    # circuit_breaker_states table
    op.create_table(
        'circuit_breaker_states',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('provider_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('model_providers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('model', sa.String(200), nullable=True),
        sa.Column('state', sa.String(50), nullable=False, server_default='closed'),
        sa.Column('failure_threshold', sa.Integer(), nullable=False, server_default='5'),
        sa.Column('failure_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('recovery_timeout_seconds', sa.Integer(), nullable=False, server_default='60'),
        sa.Column('opened_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('half_open_attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('half_open_max_attempts', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('last_failure_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('probe_success_count', sa.Integer(), nullable=False, server_default='0'),
    )
    op.create_index('ix_circuit_state', 'circuit_breaker_states', ['state'])
    op.create_index('ix_circuit_breaker_states_provider_id', 'circuit_breaker_states', ['provider_id'])
    op.create_index('ix_circuit_breaker_states_model', 'circuit_breaker_states', ['model'])
    op.create_unique_constraint('uq_circuit_provider_model', 'circuit_breaker_states', ['provider_id', 'model'])

    # rate_limit_states table
    op.create_table(
        'rate_limit_states',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('provider_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('model_providers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('model', sa.String(200), nullable=True),
        sa.Column('limit_type', sa.String(50), nullable=False),
        sa.Column('limit_value', sa.Integer(), nullable=False),
        sa.Column('remaining', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('reset_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('current_concurrent', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('max_concurrent_reached', sa.Integer(), nullable=False, server_default='0'),
    )
    op.create_index('ix_rate_limit_reset', 'rate_limit_states', ['reset_at'])
    op.create_index('ix_rate_limit_states_provider_id', 'rate_limit_states', ['provider_id'])
    op.create_index('ix_rate_limit_states_model', 'rate_limit_states', ['model'])
    op.create_unique_constraint('uq_rate_limit_provider_model_type', 'rate_limit_states', ['provider_id', 'model', 'limit_type'])

    # token_usage_records table
    op.create_table(
        'token_usage_records',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('request_id', sa.String(200), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='SET NULL'), nullable=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('provider', sa.String(100), nullable=False),
        sa.Column('model', sa.String(200), nullable=False),
        sa.Column('input_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('output_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('cached_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('reasoning_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('embedding_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_estimated', sa.Boolean(), nullable=False, server_default='true'),
    )
    op.create_index('ix_token_usage_records_organization_id', 'token_usage_records', ['organization_id'])
    op.create_index('ix_token_usage_records_project_id', 'token_usage_records', ['project_id'])
    op.create_index('ix_token_usage_records_user_id', 'token_usage_records', ['user_id'])
    op.create_index('ix_token_usage_records_request_id', 'token_usage_records', ['request_id'])
    op.create_index('ix_token_usage_org_date', 'token_usage_records', ['organization_id', 'created_at'])
    op.create_index('ix_token_usage_project_date', 'token_usage_records', ['project_id', 'created_at'])

    # cost_records table
    op.create_table(
        'cost_records',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('request_id', sa.String(200), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='SET NULL'), nullable=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('provider', sa.String(100), nullable=False),
        sa.Column('model', sa.String(200), nullable=False),
        sa.Column('estimated_cost', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('actual_cost', sa.Float(), nullable=True),
        sa.Column('currency', sa.String(3), nullable=False, server_default='USD'),
    )
    op.create_index('ix_cost_records_organization_id', 'cost_records', ['organization_id'])
    op.create_index('ix_cost_records_project_id', 'cost_records', ['project_id'])
    op.create_index('ix_cost_records_user_id', 'cost_records', ['user_id'])
    op.create_index('ix_cost_records_request_id', 'cost_records', ['request_id'])
    op.create_index('ix_cost_org_date', 'cost_records', ['organization_id', 'created_at'])

    # model_fallback_events table
    op.create_table(
        'model_fallback_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('request_id', sa.String(200), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('from_provider', sa.String(100), nullable=False),
        sa.Column('from_model', sa.String(200), nullable=False),
        sa.Column('to_provider', sa.String(100), nullable=False),
        sa.Column('to_model', sa.String(200), nullable=False),
        sa.Column('reason', sa.String(255), nullable=False),
        sa.Column('attempt_number', sa.Integer(), nullable=False, server_default='1'),
    )
    op.create_index('ix_model_fallback_events_organization_id', 'model_fallback_events', ['organization_id'])
    op.create_index('ix_model_fallback_events_request_id', 'model_fallback_events', ['request_id'])
    op.create_index('ix_fallback_org_date', 'model_fallback_events', ['organization_id', 'created_at'])

    # usage_budgets table
    op.create_table(
        'usage_budgets',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('scope_type', sa.String(50), nullable=False),
        sa.Column('scope_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('budget_type', sa.String(50), nullable=False),
        sa.Column('limit_value', sa.Float(), nullable=False),
        sa.Column('used_value', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('warning_threshold', sa.Float(), nullable=False, server_default='0.8'),
        sa.Column('is_enabled', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('alert_email', sa.String(255), nullable=True),
        sa.Column('period', sa.String(50), nullable=False, server_default='monthly'),
        sa.Column('reset_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_budget_scope', 'usage_budgets', ['scope_type', 'scope_id'])
    op.create_index('ix_usage_budgets_scope_id', 'usage_budgets', ['scope_id'])
    op.create_unique_constraint('uq_budget_scope_type_period', 'usage_budgets', ['scope_type', 'scope_id', 'budget_type', 'period'])


def downgrade() -> None:
    op.drop_table('usage_budgets')
    op.drop_table('model_fallback_events')
    op.drop_table('cost_records')
    op.drop_table('token_usage_records')
    op.drop_table('rate_limit_states')
    op.drop_table('circuit_breaker_states')
    op.drop_table('provider_health')
    op.drop_table('model_request_attempts')
    op.drop_table('model_request_logs')
    op.drop_table('model_routing_policies')
    op.drop_table('model_info')
