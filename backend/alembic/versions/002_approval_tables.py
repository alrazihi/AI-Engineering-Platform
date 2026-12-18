"""
Approval request and decision tables.

Revision ID: 002_approval_tables
Revises: 001_initial
Create Date: 2026-12-18 17:25:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '002_approval_tables'
down_revision = '001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # approval_requests table
    op.create_table(
        'approval_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('task_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('agent_tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('execution_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('agent_executions.id', ondelete='CASCADE'), nullable=True),
        sa.Column('step_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('agent_steps.id', ondelete='CASCADE'), nullable=True),
        sa.Column('requester_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('scope', sa.String(50), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, server_default='pending'),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('action', sa.String(255), nullable=False),
        sa.Column('parameters', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('required_approvers', sa.Integer, nullable=False, server_default='1'),
        sa.Column('approver_ids', postgresql.ARRAY(postgresql.UUID), nullable=False, server_default='{}'),
        sa.Column('decision_made_by', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('decision_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('decision_feedback', sa.Text, nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('approval_metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_approval_requests_task_id', 'approval_requests', ['task_id'])
    op.create_index('ix_approval_requests_execution_id', 'approval_requests', ['execution_id'])
    op.create_index('ix_approval_requests_step_id', 'approval_requests', ['step_id'])
    op.create_index('ix_approval_requests_status', 'approval_requests', ['status'])

    # approval_decisions table
    op.create_table(
        'approval_decisions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('request_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('approval_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('decider_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(50), nullable=False),
        sa.Column('feedback', sa.Text, nullable=True),
        sa.Column('approval_metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_approval_decisions_request_id', 'approval_decisions', ['request_id'])


def downgrade() -> None:
    op.drop_index('ix_approval_decisions_request_id', 'approval_decisions')
    op.drop_table('approval_decisions')

    op.drop_index('ix_approval_requests_status', 'approval_requests')
    op.drop_index('ix_approval_requests_step_id', 'approval_requests')
    op.drop_index('ix_approval_requests_execution_id', 'approval_requests')
    op.drop_index('ix_approval_requests_task_id', 'approval_requests')
    op.drop_table('approval_requests')
