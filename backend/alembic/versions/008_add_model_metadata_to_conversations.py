"""Add model_metadata columns to conversations and messages tables.

Revision ID: 008_model_meta
Revises: 007_local_provider
Create Date: 2026-12-25 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '008_model_meta'
down_revision = '007_local_provider'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add conversation_model_metadata column to conversations table
    op.add_column('conversations', sa.Column(
        'conversation_model_metadata', sa.JSON(), nullable=False,
        server_default='{}'
    ))

    # Add message_model_metadata column to messages table
    op.add_column('messages', sa.Column(
        'message_model_metadata', sa.JSON(), nullable=False,
        server_default='{}'
    ))


def downgrade() -> None:
    op.drop_column('messages', 'message_model_metadata')
    op.drop_column('conversations', 'conversation_model_metadata')