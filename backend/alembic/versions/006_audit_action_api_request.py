"""Add api_request value to audit_action enum.

Revision ID: 006_audit_action_api_request
Revises: 005_audit_logs_updated_at
Create Date: 2026-12-19 07:58:00.000000
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '006_audit_action_api_request'
down_revision = '005_audit_logs_updated_at'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add api_request value to the native PostgreSQL audit_action enum
    op.execute("ALTER TYPE audit_action ADD VALUE 'api_request'")
    # The audit_logs.updated_at column was already added in 005_audit_logs_updated_at


def downgrade() -> None:
    op.execute("ALTER TYPE audit_action DROP VALUE 'api_request'")