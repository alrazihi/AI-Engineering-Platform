"""Add updated_at to audit_logs and api_request to AuditAction enum.

Revision ID: 005_audit_logs_updated_at
Revises: 004_model_gateway
Create Date: 2026-12-19 07:54:00.000000
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '005_audit_logs_updated_at'
down_revision = '004_model_gateway'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add updated_at column to audit_logs table
    op.add_column('audit_logs', sa.Column(
        'updated_at', sa.DateTime(timezone=True),
        server_default=sa.text('now()'), nullable=False
    ))

    # AuditAction enum already supports api_request via Python enum;
    # the column is native_enum=False VARCHAR so no DB enum migration needed.


def downgrade() -> None:
    op.drop_column('audit_logs', 'updated_at')