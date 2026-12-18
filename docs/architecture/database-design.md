# Database Design

## Overview

PostgreSQL database with SQLAlchemy 2.0 async ORM. All entities use UUID primary keys, timestamp columns (created_at, updated_at), and appropriate foreign key constraints with cascade deletes.

## Entity Relationship Diagram

```
┌─────────────┐       ┌────────────────────┐       ┌─────────────┐
│   users     │       │  organizations     │       │  workspaces │
├─────────────┤       ├────────────────────┤       ├─────────────┤
│ id (PK)     │◄──────│ id (PK)            │◄──────│ id (PK)     │
│ email       │       │ name               │       │ org_id (FK) │
│ username    │       │ slug (unique)      │       │ name        │
│ password_h  │       │ description        │       │ slug        │
│ full_name   │       │ avatar_url         │       │ description │
│ role        │       │ settings (JSON)    │       │ settings    │
│ is_active   │       │ billing_*          │       └──────┬──────┘
│ is_verified │       └────────┬───────────┘              │
│ mfa_enabled │                │                          │
│ mfa_secret  │                │                          │
│ prefs (JSON)│                │                          │
└──────┬──────┘                │                          │
       │                       │                          │
       │              ┌────────┴────────┐                 │
       │              │ organization_   │                 │
       │              │ members         │                 │
       │              ├─────────────────┤                 │
       │              │ org_id (FK)     │                 │
       │              │ user_id (FK)    │                 │
       │              │ role (enum)     │                 │
       │              │ invited_by/at   │                 │
       │              └─────────────────┘                 │
       │                       │                          │
       │                       │                          │
┌──────┴──────┐       ┌────────┴────────┐       ┌────────┴────────┐
│  projects   │       │  repositories   │       │  conversations  │
├─────────────┤       ├─────────────────┤       ├─────────────────┤
│ id (PK)     │       │ id (PK)         │       │ id (PK)         │
│ ws_id (FK)  │       │ project_id (FK) │       │ project_id (FK) │
│ name        │       │ name            │       │ user_id (FK)    │
│ slug        │       │ slug            │       │ title           │
│ description │       │ provider (enum) │       │ model           │
│ avatar_url  │       │ external_id     │       │ system_prompt   │
│ settings    │       │ url/clone/ssh   │       │ temperature     │
│ language    │       │ default_branch  │       │ max_tokens      │
│ framework   │       │ description     │       │ is_pinned       │
│ *_command   │       │ is_private      │       │ is_archived     │
│ is_archived │       │ creds_encrypted │       │ metadata (JSON) │
└──────┬──────┘       │ webhook_*       │       └────────┬────────┘
       │              │ sync_status     │                │
       │              │ indexed_at      │                │
       │              └─────────────────┘                │
       │                       │                         │
       │                       │                  ┌──────┴──────┐
       │                       │                  │  messages   │
       │                       │                  ├─────────────┤
       │                       │                  │ id (PK)     │
       │                       │                  │ conv_id (FK)│
       │                       │                  │ role        │
       │                       │                  │ content     │
       │                       │                  │ tool_calls  │
       │                       │                  │ tokens/cost │
       │                       │                  │ metadata    │
       │                       │                  └─────────────┘
       │                       │
┌──────┴──────┐       ┌────────┴────────┐
│ project_    │       │   agents        │
│ members     │       │ (task system)   │
├─────────────┤       ├─────────────────┤
│ project_id  │       │ agent_tasks     │
│ user_id     │       ├─────────────────┤
│ role        │       │ id (PK)         │
└─────────────┘       │ project_id (FK) │
                      │ creator_id (FK) │
                      │ title/desc      │
                      │ status (enum)   │
                      │ result/error    │
                      │ tokens/cost     │
                      └────────┬────────┘
                               │
                    ┌──────────┼──────────┐
                    ▼          ▼          ▼
             ┌────────┐ ┌─────────┐ ┌──────────┐
             │plans   │ │executions│ │steps    │
             ├────────┤ ├─────────┤ ├──────────┤
             │task_id │ │task_id  │ │task_id   │
             │version │ │plan_id  │ │exec_id   │
             │steps   │ │status   │ │step_no   │
             │approved│ │current/ │ │name/desc │
             └────────┘ │total    │ │tool/params│
                        │logs     │ │status    │
                        └─────────┘ │result    │
                                    │requires_ │
                                    │approval │
                                    └─────────┘
```

## Core Tables

### users
- **id**: UUID (PK)
- **email**: VARCHAR(255), unique, indexed
- **username**: VARCHAR(100), unique, indexed, regex `^[a-zA-Z0-9_-]+$`
- **password_hash**: VARCHAR(255) — Argon2id hash
- **full_name**: VARCHAR(255), nullable
- **role**: user_role enum (user, admin, super_admin)
- **is_active**: BOOLEAN, default true
- **is_verified**: BOOLEAN, default false
- **mfa_enabled**: BOOLEAN, default false
- **mfa_secret_encrypted**: BYTEA — Fernet-encrypted TOTP secret
- **preferences**: JSON, default {}
- **created_at/updated_at**: TIMESTAMP WITH TIME ZONE
- **last_login_at/email_verified_at**: nullable timestamps

### organizations
- **id**: UUID (PK)
- **name**: VARCHAR(255), not null
- **slug**: VARCHAR(100), unique, indexed
- **description**: TEXT, nullable
- **avatar_url**: VARCHAR(500), nullable
- **settings**: JSON, default {}
- **billing_email/plan/status**: billing fields
- **created_at/updated_at**: timestamps

### organization_members
- **id**: UUID (PK)
- **organization_id**: UUID (FK → organizations, CASCADE)
- **user_id**: UUID (FK → users, CASCADE)
- **role**: organization_role enum (owner, admin, member)
- **invited_by_id**: UUID (FK → users, SET NULL)
- **invited_at/joined_at**: timestamps
- **Unique**: (organization_id, user_id)

### workspaces
- **id**: UUID (PK)
- **organization_id**: UUID (FK → organizations, CASCADE)
- **name**: VARCHAR(255), not null
- **slug**: VARCHAR(100), indexed
- **description**: TEXT, nullable
- **settings**: JSON, default {}
- **Unique**: (organization_id, slug)

### workspace_members
- **id**: UUID (PK)
- **workspace_id**: UUID (FK → workspaces, CASCADE)
- **user_id**: UUID (FK → users, CASCADE)
- **role**: workspace_role enum (owner, admin, member)
- **Unique**: (workspace_id, user_id)

### projects
- **id**: UUID (PK)
- **workspace_id**: UUID (FK → workspaces, CASCADE)
- **name**: VARCHAR(255), not null
- **slug**: VARCHAR(100), indexed
- **description**: TEXT, nullable
- **avatar_url**: VARCHAR(500), nullable
- **settings**: JSON, default {}
- **language/framework**: VARCHAR(50/100), nullable
- **build/test/dev/install_command**: VARCHAR(500), nullable
- **default_branch**: VARCHAR(100), default 'main'
- **is_archived**: BOOLEAN, default false
- **created_at/updated_at**: timestamps

### project_members
- **id**: UUID (PK)
- **project_id**: UUID (FK → projects, CASCADE)
- **user_id**: UUID (FK → users, CASCADE)
- **role**: project_role enum (owner, admin, member, viewer)
- **Unique**: (project_id, user_id)

### repositories
- **id**: UUID (PK)
- **project_id**: UUID (FK → projects, CASCADE)
- **name**: VARCHAR(255), not null
- **slug**: VARCHAR(100), indexed
- **provider**: repository_provider enum (github, gitlab, bitbucket, local)
- **external_id**: VARCHAR(255), nullable
- **url/clone_url/ssh_url**: VARCHAR(500), nullable
- **full_name**: VARCHAR(500), nullable
- **default_branch**: VARCHAR(100), default 'main'
- **description**: TEXT, nullable
- **is_private**: BOOLEAN, default false
- **credentials_encrypted**: BYTEA — Fernet-encrypted OAuth tokens
- **webhook_secret/webhook_id**: VARCHAR, nullable
- **sync_status**: repository_sync_status enum (pending, syncing, completed, failed)
- **sync_error**: TEXT, nullable
- **last_synced_at/indexed_at**: timestamps
- **commit_count/file_count/size_bytes**: integers

### conversations
- **id**: UUID (PK)
- **project_id**: UUID (FK → projects, CASCADE)
- **user_id**: UUID (FK → users, CASCADE)
- **title**: VARCHAR(500), nullable
- **model**: VARCHAR(100), nullable
- **system_prompt**: TEXT, nullable
- **temperature**: FLOAT, nullable
- **max_tokens**: INTEGER, nullable
- **is_pinned**: BOOLEAN, default false
- **is_archived**: BOOLEAN, default false
- **conversation_metadata**: JSON, default {}
- **created_at/updated_at**: timestamps

### messages
- **id**: UUID (PK)
- **conversation_id**: UUID (FK → conversations, CASCADE)
- **role**: conversation_role enum (user, assistant, system, tool)
- **content**: TEXT
- **tool_calls**: JSON, nullable
- **tool_call_id**: VARCHAR(100), nullable
- **model**: VARCHAR(100), nullable
- **tokens_input/output**: INTEGER
- **cost**: FLOAT
- **message_metadata**: JSON, default {}
- **created_at/updated_at**: timestamps

### Agent System Tables

#### agent_tasks
- **id**: UUID (PK)
- **project_id**: UUID (FK → projects, CASCADE)
- **creator_id**: UUID (FK → users, CASCADE)
- **title/description**: VARCHAR/TEXT
- **task_type**: VARCHAR (general, feature, bugfix, refactor, test, security, docs)
- **priority**: INTEGER, default 0
- **status**: agent_task_status enum (pending, planning, approved, executing, completed, failed, cancelled)
- **result/error**: JSON/TEXT
- **total_tokens/total_cost**: INTEGER/FLOAT
- **metadata**: JSON, default {}
- **started_at/completed_at**: nullable timestamps

#### agent_plans
- **id**: UUID (PK)
- **task_id**: UUID (FK → agent_tasks, CASCADE)
- **description**: TEXT
- **steps**: JSON (array of step definitions)
- **version**: INTEGER
- **is_active**: BOOLEAN
- **approved_by_id**: UUID (FK → users)
- **approved_at**: timestamp
- **created_at**: timestamp

#### agent_executions
- **id**: UUID (PK)
- **task_id**: UUID (FK → agent_tasks, CASCADE)
- **plan_id**: UUID (FK → agent_plans, nullable)
- **status**: agent_step_status enum (pending, running, completed, failed, cancelled)
- **current_step/total_steps**: INTEGER
- **logs**: JSON (array of log entries)
- **error**: TEXT
- **tokens_used/cost**: INTEGER/FLOAT
- **started_at/completed_at**: nullable timestamps

#### agent_steps
- **id**: UUID (PK)
- **task_id**: UUID (FK → agent_tasks, CASCADE)
- **execution_id**: UUID (FK → agent_executions, nullable)
- **step_number**: INTEGER
- **name/description**: VARCHAR/TEXT
- **tool**: VARCHAR, nullable
- **parameters**: JSON, default {}
- **status**: agent_step_status enum
- **result/error**: JSON/TEXT
- **requires_approval**: BOOLEAN
- **approved_by_id/approved_at**: nullable
- **started_at/completed_at**: nullable timestamps
- **tokens_used/cost**: INTEGER/FLOAT

#### agent_tool_calls
- **id**: UUID (PK)
- **step_id**: UUID (FK → agent_steps, CASCADE)
- **tool_name**: VARCHAR
- **parameters**: JSON
- **result**: JSON, nullable
- **status**: tool_call_status enum (pending, executing, completed, failed, approved, rejected)
- **error**: TEXT
- **duration_ms**: INTEGER
- **started_at/completed_at**: timestamps

### Execution Environment Tables

#### execution_environments
- **id**: UUID (PK)
- **project_id**: UUID (FK → projects, CASCADE)
- **name/image/dockerfile**: VARCHAR/TEXT
- **environment_variables**: JSON
- **working_directory**: VARCHAR, default '/workspace'
- **cpu_limit/memory_limit_mb/disk_limit_mb**: FLOAT/INTEGER
- **network_enabled/gpu_enabled**: BOOLEAN
- **timeout_seconds**: INTEGER, default 300
- **status**: VARCHAR (building, ready, stopped, error)
- **container_id**: VARCHAR, nullable
- **is_default**: BOOLEAN

#### terminal_sessions
- **id**: UUID (PK)
- **environment_id**: UUID (FK → execution_environments, CASCADE)
- **user_id**: UUID (FK → users, CASCADE)
- **name**: VARCHAR
- **shell**: VARCHAR, default 'bash'
- **cols/rows**: INTEGER
- **status**: VARCHAR (active, closed, error)
- **pid**: INTEGER, nullable
- **started_at/ended_at**: timestamps

#### terminal_commands
- **id**: UUID (PK)
- **session_id**: UUID (FK → terminal_sessions, CASCADE)
- **command**: TEXT
- **exit_code**: INTEGER, nullable
- **output/error_output**: TEXT, nullable
- **started_at/completed_at**: timestamps
- **duration_ms**: INTEGER

### Supporting Tables

#### model_providers
- **id**: UUID (PK)
- **organization_id**: UUID (FK → organizations, CASCADE)
- **name**: VARCHAR
- **provider_type**: provider_type enum (openai, anthropic, google, ollama, custom)
- **api_key_encrypted**: BYTEA — Fernet-encrypted
- **base_url**: VARCHAR, nullable
- **default_model/models**: VARCHAR/JSON
- **is_enabled**: BOOLEAN
- **priority**: INTEGER

#### audit_logs
- **id**: UUID (PK)
- **organization_id**: UUID (FK → organizations, CASCADE)
- **user_id**: UUID (FK → users, SET NULL)
- **action**: audit_action enum (API_REQUEST, LOGIN, LOGOUT, CREATE, UPDATE, DELETE, EXECUTE_COMMAND, AGENT_TASK_START, AGENT_TASK_COMPLETE, AGENT_TOOL_CALL, FILE_READ, FILE_WRITE, GIT_OPERATION, etc.)
- **resource_type/resource_id**: VARCHAR/UUID
- **details**: JSON
- **ip_address**: VARCHAR(45)
- **user_agent**: TEXT
- **created_at**: timestamp

#### usage_metrics
- **id**: UUID (PK)
- **organization_id**: UUID (FK → organizations, CASCADE)
- **metric_name**: VARCHAR
- **metric_value**: FLOAT
- **labels**: JSON
- **recorded_at**: timestamp

#### project_memories
- **id**: UUID (PK)
- **project_id**: UUID (FK → projects, CASCADE)
- **key**: VARCHAR
- **value**: TEXT
- **memory_type**: VARCHAR (fact, decision, pattern, preference)
- **created_at/updated_at**: timestamps

## Indexing Strategy

- **Primary Keys**: All tables have UUID PK with implicit index
- **Foreign Keys**: All FK columns indexed explicitly
- **Unique Constraints**: Email, username, slugs, membership pairs
- **Query Patterns**: 
  - Organization/workspace/project membership lookups (composite indexes)
  - Conversation/message by project/user (composite indexes)
  - Agent task by project/status/creator (composite indexes)
  - Audit logs by org/action/date (composite indexes)
- **Full-Text Search**: Not implemented (future: pg_trgm or dedicated search index)

## Enum Types (12 total)

1. `user_role`: user, admin, super_admin
2. `organization_role`: owner, admin, member
3. `workspace_role`: owner, admin, member
4. `project_role`: owner, admin, member, viewer
5. `repository_provider`: github, gitlab, bitbucket, local
6. `repository_sync_status`: pending, syncing, completed, failed
7. `agent_task_status`: pending, planning, approved, executing, completed, failed, cancelled
8. `agent_step_status`: pending, running, completed, failed, cancelled
9. `tool_call_status`: pending, executing, completed, failed, approved, rejected
10. `conversation_role`: user, assistant, system, tool
11. `provider_type`: openai, anthropic, google, ollama, custom
12. `audit_action`: (20+ values covering all system actions)

## Migration Management

- **Tool**: Alembic with async support
- **Initial Migration**: `001_initial.py` (772 lines, creates all tables + enums)
- **Naming**: Descriptive migration messages
- **Downgrade**: Supported for all migrations (drops tables in reverse order)

## Security Considerations

- **Passwords**: Never stored plaintext — Argon2id with time_cost=3, memory_cost=65536, parallelism=4
- **API Keys/Secrets**: Encrypted at rest via Fernet (AES-128-GCM via cryptography library)
- **MFA Secrets**: Encrypted at rest (added in Phase 6)
- **Row-Level Security**: Enforced at application layer via membership checks
- **Audit Trail**: All mutations logged with user, action, resource, timestamp
- **Soft Deletes**: Not used — CASCADE deletes with audit log retention