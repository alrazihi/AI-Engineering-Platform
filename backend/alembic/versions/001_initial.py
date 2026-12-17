"""
Initial migration - Create all tables.

Revision ID: 001_initial
Revises: 
Create Date: 2026-12-17
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum types
    user_role = sa.Enum('user', 'admin', 'super_admin', name='user_role')
    user_role.create(op.get_bind(), checkfirst=True)

    org_role = sa.Enum('owner', 'admin', 'member', 'viewer', name='organization_role')
    org_role.create(op.get_bind(), checkfirst=True)

    workspace_role = sa.Enum('owner', 'admin', 'member', 'viewer', name='workspace_role')
    workspace_role.create(op.get_bind(), checkfirst=True)

    project_role = sa.Enum('owner', 'admin', 'developer', 'viewer', name='project_role')
    project_role.create(op.get_bind(), checkfirst=True)

    repo_provider = sa.Enum('github', 'gitlab', 'bitbucket', 'azure_devops', 'generic', name='repository_provider')
    repo_provider.create(op.get_bind(), checkfirst=True)

    repo_sync_status = sa.Enum('pending', 'cloning', 'indexing', 'ready', 'error', 'outdated', name='repository_sync_status')
    repo_sync_status.create(op.get_bind(), checkfirst=True)

    agent_task_status = sa.Enum('pending', 'planning', 'running', 'waiting_approval', 'completed', 'failed', 'cancelled', name='agent_task_status')
    agent_task_status.create(op.get_bind(), checkfirst=True)

    agent_step_status = sa.Enum('pending', 'running', 'waiting_approval', 'completed', 'failed', 'skipped', name='agent_step_status')
    agent_step_status.create(op.get_bind(), checkfirst=True)

    tool_call_status = sa.Enum('pending', 'executing', 'completed', 'failed', 'rejected', name='tool_call_status')
    tool_call_status.create(op.get_bind(), checkfirst=True)

    conversation_role = sa.Enum('system', 'user', 'assistant', 'tool', name='conversation_role')
    conversation_role.create(op.get_bind(), checkfirst=True)

    provider_type = sa.Enum('openai', 'anthropic', 'google', 'cohere', 'mistral', 'local', 'custom', name='provider_type')
    provider_type.create(op.get_bind(), checkfirst=True)

    audit_action = sa.Enum(
        'login', 'logout', 'register', 'password_reset', 'mfa_enabled', 'mfa_disabled',
        'org_create', 'org_update', 'org_delete', 'org_member_invite', 'org_member_remove', 'org_member_role_change',
        'workspace_create', 'workspace_update', 'workspace_delete',
        'project_create', 'project_update', 'project_delete', 'project_member_add', 'project_member_remove', 'project_member_role_change',
        'repo_connect', 'repo_disconnect', 'repo_sync',
        'agent_task_create', 'agent_task_start', 'agent_task_complete', 'agent_task_fail', 'agent_tool_approve', 'agent_tool_reject',
        'git_commit', 'git_push', 'git_pull', 'git_merge', 'pr_create', 'pr_merge', 'pr_close',
        'provider_add', 'provider_update', 'provider_delete',
        'settings_change',
        name='audit_action'
    )
    audit_action.create(op.get_bind(), checkfirst=True)

    # Users table
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('email', sa.String(255), nullable=False, unique=True),
        sa.Column('username', sa.String(100), nullable=False, unique=True),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(255), nullable=True),
        sa.Column('avatar_url', sa.String(500), nullable=True),
        sa.Column('bio', sa.Text, nullable=True),
        sa.Column('role', user_role, nullable=False, server_default='user'),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('is_verified', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('email_verified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('mfa_enabled', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('mfa_secret', sa.String(255), nullable=True),
        sa.Column('preferences', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_users_email', 'users', ['email'])
    op.create_index('ix_users_username', 'users', ['username'])

    # User Sessions
    op.create_table(
        'user_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('refresh_token_hash', sa.String(255), nullable=False, unique=True),
        sa.Column('user_agent', sa.String(500), nullable=True),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_user_sessions_user_id', 'user_sessions', ['user_id'])
    op.create_index('ix_user_sessions_expires_at', 'user_sessions', ['expires_at'])
    op.create_index('ix_user_sessions_user_expires', 'user_sessions', ['user_id', 'expires_at'])

    # API Keys
    op.create_table(
        'api_keys',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('key_hash', sa.String(255), nullable=False, unique=True),
        sa.Column('key_prefix', sa.String(20), nullable=False),
        sa.Column('scopes', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_api_keys_user_id', 'api_keys', ['user_id'])

    # Organizations
    op.create_table(
        'organizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('slug', sa.String(100), nullable=False, unique=True),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('avatar_url', sa.String(500), nullable=True),
        sa.Column('settings', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('billing_email', sa.String(255), nullable=True),
        sa.Column('billing_plan', sa.String(50), nullable=False, server_default='free'),
        sa.Column('billing_status', sa.String(50), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_organizations_slug', 'organizations', ['slug'])

    # Organization Members
    op.create_table(
        'organization_members',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', org_role, nullable=False, server_default='member'),
        sa.Column('invited_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('invited_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('joined_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_org_members_org_id', 'organization_members', ['organization_id'])
    op.create_index('ix_org_members_user_id', 'organization_members', ['user_id'])
    op.create_unique_constraint('uq_org_member', 'organization_members', ['organization_id', 'user_id'])

    # Workspaces
    op.create_table(
        'workspaces',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('slug', sa.String(100), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('settings', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_workspaces_org_id', 'workspaces', ['organization_id'])
    op.create_index('ix_workspaces_slug', 'workspaces', ['slug'])
    op.create_unique_constraint('uq_workspace_slug', 'workspaces', ['organization_id', 'slug'])

    # Workspace Members
    op.create_table(
        'workspace_members',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', workspace_role, nullable=False, server_default='member'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_workspace_members_workspace_id', 'workspace_members', ['workspace_id'])
    op.create_index('ix_workspace_members_user_id', 'workspace_members', ['user_id'])
    op.create_unique_constraint('uq_workspace_member', 'workspace_members', ['workspace_id', 'user_id'])

    # Projects
    op.create_table(
        'projects',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('slug', sa.String(100), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('avatar_url', sa.String(500), nullable=True),
        sa.Column('settings', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('default_branch', sa.String(100), nullable=False, server_default='main'),
        sa.Column('language', sa.String(50), nullable=True),
        sa.Column('framework', sa.String(100), nullable=True),
        sa.Column('build_command', sa.String(500), nullable=True),
        sa.Column('test_command', sa.String(500), nullable=True),
        sa.Column('dev_command', sa.String(500), nullable=True),
        sa.Column('install_command', sa.String(500), nullable=True),
        sa.Column('is_archived', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_projects_workspace_id', 'projects', ['workspace_id'])
    op.create_index('ix_projects_slug', 'projects', ['slug'])
    op.create_unique_constraint('uq_project_slug', 'projects', ['workspace_id', 'slug'])

    # Project Members
    op.create_table(
        'project_members',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', project_role, nullable=False, server_default='developer'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_project_members_project_id', 'project_members', ['project_id'])
    op.create_index('ix_project_members_user_id', 'project_members', ['user_id'])
    op.create_unique_constraint('uq_project_member', 'project_members', ['project_id', 'user_id'])

    # Repositories
    op.create_table(
        'repositories',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider', repo_provider, nullable=False),
        sa.Column('external_id', sa.String(255), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(500), nullable=False),
        sa.Column('url', sa.String(500), nullable=False),
        sa.Column('clone_url', sa.String(500), nullable=False),
        sa.Column('ssh_url', sa.String(500), nullable=True),
        sa.Column('default_branch', sa.String(100), nullable=False, server_default='main'),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('is_private', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('credentials_encrypted', postgresql.BYTEA, nullable=True),
        sa.Column('webhook_secret', sa.String(255), nullable=True),
        sa.Column('webhook_id', sa.String(100), nullable=True),
        sa.Column('sync_status', repo_sync_status, nullable=False, server_default='pending'),
        sa.Column('sync_error', sa.Text, nullable=True),
        sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('indexed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('commit_count', sa.Integer, nullable=False, server_default='0'),
        sa.Column('file_count', sa.Integer, nullable=False, server_default='0'),
        sa.Column('size_bytes', sa.Integer, nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_repositories_project_id', 'repositories', ['project_id'])
    op.create_unique_constraint('uq_repo_external', 'repositories', ['project_id', 'provider', 'external_id'])

    # Indexed Files
    op.create_table(
        'indexed_files',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('path', sa.String(1000), nullable=False),
        sa.Column('language', sa.String(50), nullable=True),
        sa.Column('size_bytes', sa.Integer, nullable=False, server_default='0'),
        sa.Column('lines_count', sa.Integer, nullable=False, server_default='0'),
        sa.Column('content_hash', sa.String(64), nullable=False),
        sa.Column('encoding', sa.String(20), nullable=False, server_default='utf-8'),
        sa.Column('is_binary', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('is_generated', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('last_indexed_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_indexed_files_repo_id', 'indexed_files', ['repository_id'])
    op.create_index('ix_indexed_files_content_hash', 'indexed_files', ['content_hash'])
    op.create_index('ix_indexed_files_repo_hash', 'indexed_files', ['repository_id', 'content_hash'])
    op.create_unique_constraint('uq_indexed_file_path', 'indexed_files', ['repository_id', 'path'])

    # Code Symbols
    op.create_table(
        'code_symbols',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('indexed_files.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('qualified_name', sa.String(500), nullable=False),
        sa.Column('kind', sa.String(50), nullable=False),
        sa.Column('signature', sa.Text, nullable=True),
        sa.Column('docstring', sa.Text, nullable=True),
        sa.Column('start_line', sa.Integer, nullable=False),
        sa.Column('end_line', sa.Integer, nullable=False),
        sa.Column('start_column', sa.Integer, nullable=False, server_default='0'),
        sa.Column('end_column', sa.Integer, nullable=False, server_default='0'),
        sa.Column('is_exported', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('is_async', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('is_generator', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('decorators', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('type_parameters', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('parameters', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('return_type', sa.String(500), nullable=True),
        sa.Column('complexity', sa.Integer, nullable=True),
        sa.Column('metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_code_symbols_repo_id', 'code_symbols', ['repository_id'])
    op.create_index('ix_code_symbols_file_id', 'code_symbols', ['file_id'])
    op.create_index('ix_code_symbols_name', 'code_symbols', ['name'])
    op.create_index('ix_code_symbols_qualified_name', 'code_symbols', ['qualified_name'])
    op.create_index('ix_code_symbols_kind', 'code_symbols', ['kind'])
    op.create_index('ix_code_symbols_repo_kind', 'code_symbols', ['repository_id', 'kind'])

    # Symbol References
    op.create_table(
        'symbol_references',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('symbol_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('code_symbols.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('indexed_files.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reference_kind', sa.String(50), nullable=False),
        sa.Column('line', sa.Integer, nullable=False),
        sa.Column('column', sa.Integer, nullable=False, server_default='0'),
        sa.Column('context', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_symbol_refs_symbol_id', 'symbol_references', ['symbol_id'])
    op.create_index('ix_symbol_refs_file_id', 'symbol_references', ['file_id'])

    # File Embeddings
    op.create_table(
        'file_embeddings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('indexed_files.id', ondelete='CASCADE'), nullable=False),
        sa.Column('chunk_index', sa.Integer, nullable=False, server_default='0'),
        sa.Column('chunk_text', sa.Text, nullable=False),
        sa.Column('start_line', sa.Integer, nullable=False),
        sa.Column('end_line', sa.Integer, nullable=False),
        sa.Column('embedding', postgresql.JSONB, nullable=False),
        sa.Column('model', sa.String(100), nullable=False),
        sa.Column('dimensions', sa.Integer, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_file_embeddings_repo_id', 'file_embeddings', ['repository_id'])
    op.create_index('ix_file_embeddings_file_id', 'file_embeddings', ['file_id'])
    op.create_index('ix_file_embeddings_repo_model', 'file_embeddings', ['repository_id', 'model'])
    op.create_unique_constraint('uq_file_embedding_chunk', 'file_embeddings', ['file_id', 'chunk_index'])

    # Agent Tasks
    op.create_table(
        'agent_tasks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('creator_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('description', sa.Text, nullable=False),
        sa.Column('task_type', sa.String(100), nullable=False, server_default='general'),
        sa.Column('status', agent_task_status, nullable=False, server_default='pending'),
        sa.Column('priority', sa.Integer, nullable=False, server_default='0'),
        sa.Column('context', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('result', postgresql.JSONB, nullable=True),
        sa.Column('error', sa.Text, nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('total_tokens', sa.Integer, nullable=False, server_default='0'),
        sa.Column('total_cost', sa.Float, nullable=False, server_default='0.0'),
        sa.Column('metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_agent_tasks_project_id', 'agent_tasks', ['project_id'])
    op.create_index('ix_agent_tasks_creator_id', 'agent_tasks', ['creator_id'])
    op.create_index('ix_agent_tasks_status', 'agent_tasks', ['status'])

    # Agent Plans
    op.create_table(
        'agent_plans',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
        sa.Column('description', sa.Text, nullable=False),
        sa.Column('steps', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('approved_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_agent_plans_task_id', 'agent_plans', ['task_id'])

    # Agent Executions
    op.create_table(
        'agent_executions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('plan_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_plans.id', ondelete='SET NULL'), nullable=True),
        sa.Column('status', agent_task_status, nullable=False, server_default='pending'),
        sa.Column('current_step', sa.Integer, nullable=False, server_default='0'),
        sa.Column('total_steps', sa.Integer, nullable=False, server_default='0'),
        sa.Column('logs', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('error', sa.Text, nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('tokens_used', sa.Integer, nullable=False, server_default='0'),
        sa.Column('cost', sa.Float, nullable=False, server_default='0.0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_agent_executions_task_id', 'agent_executions', ['task_id'])
    op.create_index('ix_agent_executions_plan_id', 'agent_executions', ['plan_id'])

    # Agent Steps
    op.create_table(
        'agent_steps',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('execution_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_executions.id', ondelete='SET NULL'), nullable=True),
        sa.Column('step_number', sa.Integer, nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text, nullable=False),
        sa.Column('tool', sa.String(100), nullable=True),
        sa.Column('parameters', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('status', agent_step_status, nullable=False, server_default='pending'),
        sa.Column('result', postgresql.JSONB, nullable=True),
        sa.Column('error', sa.Text, nullable=True),
        sa.Column('requires_approval', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('approved_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('tokens_used', sa.Integer, nullable=False, server_default='0'),
        sa.Column('cost', sa.Float, nullable=False, server_default='0.0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_agent_steps_task_id', 'agent_steps', ['task_id'])
    op.create_index('ix_agent_steps_execution_id', 'agent_steps', ['execution_id'])
    op.create_unique_constraint('uq_agent_step_number', 'agent_steps', ['task_id', 'step_number'])

    # Agent Tool Calls
    op.create_table(
        'agent_tool_calls',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('execution_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_executions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('step_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_steps.id', ondelete='CASCADE'), nullable=True),
        sa.Column('tool_name', sa.String(100), nullable=False),
        sa.Column('parameters', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('status', tool_call_status, nullable=False, server_default='pending'),
        sa.Column('result', postgresql.JSONB, nullable=True),
        sa.Column('error', sa.Text, nullable=True),
        sa.Column('requires_approval', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('approved_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('duration_ms', sa.Integer, nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_tool_calls_execution_id', 'agent_tool_calls', ['execution_id'])
    op.create_index('ix_tool_calls_step_id', 'agent_tool_calls', ['step_id'])

    # Conversations
    op.create_table(
        'conversations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='SET NULL'), nullable=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('model', sa.String(100), nullable=False),
        sa.Column('system_prompt', sa.Text, nullable=True),
        sa.Column('temperature', sa.Float, nullable=False, server_default='0.7'),
        sa.Column('max_tokens', sa.Integer, nullable=True),
        sa.Column('is_pinned', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('is_archived', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_conversations_project_id', 'conversations', ['project_id'])
    op.create_index('ix_conversations_user_id', 'conversations', ['user_id'])

    # Messages
    op.create_table(
        'messages',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('conversation_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('conversations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', conversation_role, nullable=False),
        sa.Column('content', sa.Text, nullable=False),
        sa.Column('tool_calls', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('tool_call_id', sa.String(100), nullable=True),
        sa.Column('model', sa.String(100), nullable=True),
        sa.Column('tokens_input', sa.Integer, nullable=False, server_default='0'),
        sa.Column('tokens_output', sa.Integer, nullable=False, server_default='0'),
        sa.Column('cost', sa.Float, nullable=False, server_default='0.0'),
        sa.Column('metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_messages_conversation_id', 'messages', ['conversation_id'])
    op.create_index('ix_messages_conv_created', 'messages', ['conversation_id', 'created_at'])

    # Memory Entries
    op.create_table(
        'memory_entries',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('author_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('content', sa.Text, nullable=False),
        sa.Column('content_format', sa.String(20), nullable=False, server_default='markdown'),
        sa.Column('tags', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('entry_type', sa.String(50), nullable=False, server_default='note'),
        sa.Column('is_published', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
        sa.Column('parent_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('memory_entries.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_memory_entries_project_id', 'memory_entries', ['project_id'])
    op.create_index('ix_memory_entries_author_id', 'memory_entries', ['author_id'])
    op.create_index('ix_memory_entries_parent_id', 'memory_entries', ['parent_id'])

    # Memory Embeddings
    op.create_table(
        'memory_embeddings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('entry_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('memory_entries.id', ondelete='CASCADE'), nullable=False),
        sa.Column('chunk_index', sa.Integer, nullable=False, server_default='0'),
        sa.Column('chunk_text', sa.Text, nullable=False),
        sa.Column('embedding', postgresql.JSONB, nullable=False),
        sa.Column('model', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_memory_embeddings_entry_id', 'memory_embeddings', ['entry_id'])
    op.create_unique_constraint('uq_memory_embedding_chunk', 'memory_embeddings', ['entry_id', 'chunk_index'])

    # Review Requests
    op.create_table(
        'review_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('author_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('source_branch', sa.String(255), nullable=False),
        sa.Column('target_branch', sa.String(255), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, server_default='open'),
        sa.Column('is_draft', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('reviewers', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('approved_by', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('changes_requested_by', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('merged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('merged_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('base_commit', sa.String(64), nullable=True),
        sa.Column('head_commit', sa.String(64), nullable=True),
        sa.Column('metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_review_requests_project_id', 'review_requests', ['project_id'])
    op.create_index('ix_review_requests_author_id', 'review_requests', ['author_id'])

    # Review Comments
    op.create_table(
        'review_comments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('review_request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('review_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('author_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_path', sa.String(1000), nullable=True),
        sa.Column('line_number', sa.Integer, nullable=True),
        sa.Column('side', sa.String(10), nullable=True),
        sa.Column('content', sa.Text, nullable=False),
        sa.Column('is_resolved', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('resolved_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('parent_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('review_comments.id', ondelete='SET NULL'), nullable=True),
        sa.Column('suggestion', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_review_comments_request_id', 'review_comments', ['review_request_id'])
    op.create_index('ix_review_comments_author_id', 'review_comments', ['author_id'])
    op.create_index('ix_review_comments_parent_id', 'review_comments', ['parent_id'])

    # Model Providers
    op.create_table(
        'model_providers',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('provider_type', provider_type, nullable=False),
        sa.Column('api_base_url', sa.String(500), nullable=True),
        sa.Column('api_key_encrypted', postgresql.BYTEA, nullable=False),
        sa.Column('models', postgresql.JSONB, nullable=False, server_default='[]'),
        sa.Column('default_model', sa.String(100), nullable=True),
        sa.Column('is_enabled', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('priority', sa.Integer, nullable=False, server_default='0'),
        sa.Column('rate_limit_rpm', sa.Integer, nullable=True),
        sa.Column('rate_limit_tpm', sa.Integer, nullable=True),
        sa.Column('monthly_budget', sa.Float, nullable=True),
        sa.Column('current_month_spend', sa.Float, nullable=False, server_default='0.0'),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_model_providers_org_id', 'model_providers', ['organization_id'])
    op.create_unique_constraint('uq_provider_name', 'model_providers', ['organization_id', 'name'])

    # Audit Logs
    op.create_table(
        'audit_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='SET NULL'), nullable=True),
        sa.Column('action', audit_action, nullable=False),
        sa.Column('resource_type', sa.String(100), nullable=True),
        sa.Column('resource_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('details', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('user_agent', sa.String(500), nullable=True),
        sa.Column('success', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('error_message', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_audit_logs_user_id', 'audit_logs', ['user_id'])
    op.create_index('ix_audit_logs_org_id', 'audit_logs', ['organization_id'])
    op.create_index('ix_audit_logs_action', 'audit_logs', ['action'])
    op.create_index('ix_audit_logs_org_action_time', 'audit_logs', ['organization_id', 'action', 'created_at'])
    op.create_index('ix_audit_logs_user_action_time', 'audit_logs', ['user_id', 'action', 'created_at'])

    # Usage Metrics
    op.create_table(
        'usage_metrics',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='SET NULL'), nullable=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('provider_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('model_providers.id', ondelete='SET NULL'), nullable=True),
        sa.Column('metric_type', sa.String(50), nullable=False),
        sa.Column('metric_name', sa.String(100), nullable=False),
        sa.Column('value', sa.Float, nullable=False, server_default='0.0'),
        sa.Column('unit', sa.String(20), nullable=False, server_default='count'),
        sa.Column('metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_usage_metrics_org_id', 'usage_metrics', ['organization_id'])
    op.create_index('ix_usage_metrics_project_id', 'usage_metrics', ['project_id'])
    op.create_index('ix_usage_metrics_user_id', 'usage_metrics', ['user_id'])
    op.create_index('ix_usage_metrics_provider_id', 'usage_metrics', ['provider_id'])
    op.create_index('ix_usage_metrics_type', 'usage_metrics', ['metric_type'])
    op.create_index('ix_usage_metrics_org_type_time', 'usage_metrics', ['organization_id', 'metric_type', 'recorded_at'])
    op.create_index('ix_usage_metrics_project_type_time', 'usage_metrics', ['project_id', 'metric_type', 'recorded_at'])

    # Execution Environments
    op.create_table(
        'execution_environments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('image', sa.String(500), nullable=False),
        sa.Column('dockerfile', sa.Text, nullable=True),
        sa.Column('environment_variables', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('working_directory', sa.String(500), nullable=False, server_default='/workspace'),
        sa.Column('cpu_limit', sa.Float, nullable=False, server_default='2.0'),
        sa.Column('memory_limit_mb', sa.Integer, nullable=False, server_default='4096'),
        sa.Column('disk_limit_mb', sa.Integer, nullable=False, server_default='10240'),
        sa.Column('network_enabled', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('gpu_enabled', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('timeout_seconds', sa.Integer, nullable=False, server_default='300'),
        sa.Column('is_default', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('status', sa.String(50), nullable=False, server_default='stopped'),
        sa.Column('container_id', sa.String(64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_execution_envs_project_id', 'execution_environments', ['project_id'])
    op.create_unique_constraint('uq_env_name', 'execution_environments', ['project_id', 'name'])

    # Terminal Sessions
    op.create_table(
        'terminal_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('environment_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('execution_environments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('shell', sa.String(50), nullable=False, server_default='bash'),
        sa.Column('cols', sa.Integer, nullable=False, server_default='80'),
        sa.Column('rows', sa.Integer, nullable=False, server_default='24'),
        sa.Column('status', sa.String(50), nullable=False, server_default='active'),
        sa.Column('pid', sa.Integer, nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_terminal_sessions_env_id', 'terminal_sessions', ['environment_id'])
    op.create_index('ix_terminal_sessions_user_id', 'terminal_sessions', ['user_id'])

    # Terminal Commands
    op.create_table(
        'terminal_commands',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('terminal_sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('command', sa.Text, nullable=False),
        sa.Column('exit_code', sa.Integer, nullable=True),
        sa.Column('output', sa.Text, nullable=True),
        sa.Column('error_output', sa.Text, nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('duration_ms', sa.Integer, nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_terminal_commands_session_id', 'terminal_commands', ['session_id'])
    op.create_index('ix_terminal_commands_session_time', 'terminal_commands', ['session_id', 'started_at'])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('terminal_commands')
    op.drop_table('terminal_sessions')
    op.drop_table('execution_environments')
    op.drop_table('usage_metrics')
    op.drop_table('audit_logs')
    op.drop_table('model_providers')
    op.drop_table('review_comments')
    op.drop_table('review_requests')
    op.drop_table('memory_embeddings')
    op.drop_table('memory_entries')
    op.drop_table('messages')
    op.drop_table('conversations')
    op.drop_table('agent_tool_calls')
    op.drop_table('agent_steps')
    op.drop_table('agent_executions')
    op.drop_table('agent_plans')
    op.drop_table('agent_tasks')
    op.drop_table('file_embeddings')
    op.drop_table('symbol_references')
    op.drop_table('code_symbols')
    op.drop_table('indexed_files')
    op.drop_table('repositories')
    op.drop_table('project_members')
    op.drop_table('projects')
    op.drop_table('workspace_members')
    op.drop_table('workspaces')
    op.drop_table('organization_members')
    op.drop_table('organizations')
    op.drop_table('api_keys')
    op.drop_table('user_sessions')
    op.drop_table('users')

    # Drop enum types
    sa.Enum(name='audit_action').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='provider_type').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='conversation_role').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='tool_call_status').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='agent_step_status').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='agent_task_status').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='repository_sync_status').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='repository_provider').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='project_role').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='workspace_role').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='organization_role').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='user_role').drop(op.get_bind(), checkfirst=True)