"""Add local value to repository_provider enum.

Revision ID: 007_add_local_to_repository_provider
Revises: 006_audit_action_api_request
Create Date: 2026-12-24 00:00:00.000000
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = '007_add_local_to_repository_provider'
down_revision = '006_audit_action_api_request'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE repository_provider ADD VALUE 'local'")


def downgrade() -> None:
    op.execute("ALTER TYPE repository_provider DROP VALUE 'local'")
