"""
Add task dependency column to agent_tasks.

Revision ID: 003_task_dependencies
Revises: 002_approval_tables
Create Date: 2026-12-18 19:30:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '003_task_dependencies'
down_revision = '002_approval_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'agent_tasks',
        sa.Column(
            'depends_on_task_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('agent_tasks.id', ondelete='CASCADE'),
            nullable=True,
        ),
    )
    op.create_index('ix_agent_tasks_depends_on_task_id', 'agent_tasks', ['depends_on_task_id'])


def downgrade() -> None:
    op.drop_index('ix_agent_tasks_depends_on_task_id', 'agent_tasks')
    op.drop_column('agent_tasks', 'depends_on_task_id')
