# System Architecture

## Overview

Sowft Coder is a self-hosted, browser-based AI engineering IDE built with a modern, decoupled architecture. The platform consists of a React/TypeScript frontend, FastAPI backend, PostgreSQL database, Redis for queuing/coordination, and isolated Docker execution environments.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Browser (Client)                            │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  React + TypeScript + Vite + Monaco Editor                    │   │
│  │  - Project Dashboard                                          │   │
│  │  - File Explorer & Editor                                     │   │
│  │  - Integrated Terminal                                        │   │
│  │  - Git Source Control                                         │   │
│  │  - AI Conversation Panel                                      │   │
│  │  - Agent Task Activity Panel                                  │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
                              │
                    HTTPS + WebSocket
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     Reverse Proxy (Nginx/Caddy)                     │
│  - TLS Termination                                                  │
│  - Rate Limiting                                                    │
│  - Static Asset Serving                                             │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      FastAPI Backend API                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │
│  │ REST API     │  │ WebSocket    │  │ Auth &       │             │
│  │ (/api/v1/*)  │  │ (/ws/*)      │  │ Authorization│             │
│  └──────────────┘  └──────────────┘  └──────────────┘             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │
│  │ Services     │  │ Models       │  │ Workers      │             │
│  │ (Business    │  │ (SQLAlchemy) │  │ (Background) │             │
│  │  Logic)      │  │              │  │              │             │
│  └──────────────┘  └──────────────┘  └──────────────┘             │
└─────────────────────────────────────────────────────────────────────┘
          │                    │                   │
          ▼                    ▼                   ▼
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
│   PostgreSQL     │ │     Redis        │ │   Docker /       │
│   (Primary DB)   │ │   (Queue +       │ │   Podman         │
│   - Users        │ │    Coordination) │ │   (Execution     │
│   - Projects     │ │   - Task Queue   │ │    Environments) │
│   - Conversations│ │   - Pub/Sub      │ │   - Isolated     │
│   - Agents       │ │   - Session      │ │     Containers   │
│   - Audit Logs   │ │     Store        │ │   - Resource     │
└──────────────────┘ └──────────────────┘ └──────────────────┘
```

## Component Responsibilities

### Frontend (React + TypeScript + Vite)

- **Monaco Editor**: Full-featured code editor with syntax highlighting, IntelliSense
- **State Management**: Zustand for auth, TanStack Query for server state
- **UI Framework**: Tailwind CSS with custom design tokens
- **WebSocket Client**: Real-time updates for agent activity, terminal output, file changes

### Backend (FastAPI)

- **Modular Router Structure**: Versioned API under `/api/v1/`
- **Authentication**: JWT + refresh tokens, Argon2id password hashing, TOTP MFA
- **Authorization**: Organization/workspace/project-level RBAC
- **Services Layer**: Business logic separated from HTTP handlers
- **WebSocket Server**: Real-time bidirectional communication
- **Background Workers**: Async task processing via Redis/RQ

### Database (PostgreSQL + SQLAlchemy 2.0)

- **Async ORM**: SQLAlchemy 2.0 with asyncpg driver
- **Migrations**: Alembic for schema versioning
- **Core Entities**: Users, Organizations, Workspaces, Projects, Repositories, Conversations, Messages, Agents, Tasks, Executions, Audit Logs

### Execution Environment (Docker/Podman)

- **Isolation**: Each project gets isolated container workspace
- **Resource Limits**: CPU, memory, disk, network, GPU controls
- **Security**: Read-only rootfs, no-new-privileges, dropped capabilities, seccomp
- **Image Management**: Configurable base images, custom Dockerfiles

### Message Queue (Redis)

- **Task Queue**: Agent task delegation and execution
- **Pub/Sub**: Real-time event broadcasting
- **Session Storage**: WebSocket connection state
- **Rate Limiting**: Token bucket state (distributed in future)

## Data Flow

### Project Creation Flow

1. User creates project via UI → POST `/api/v1/projects`
2. Backend validates workspace membership → Creates Project record
3. Returns project to UI → User can connect repository
4. Repository connection → POST `/api/v1/repositories`
5. Backend stores repository metadata → Triggers indexing job
6. Indexing worker processes repository → Stores symbols, embeddings in DB
7. UI shows indexed project ready for AI assistance

### Agent Task Execution Flow

1. User submits task via UI → POST `/api/v1/agents/tasks`
2. Orchestrator creates AgentTask, AgentPlan (pending approval)
3. User reviews/approves plan → PUT `/api/v1/agents/tasks/{id}/approve`
4. Orchestrator spawns ExecutionAgent → Creates AgentExecution record
5. ExecutionAgent runs steps via ToolExecutor
6. Each step: tool call → validation → execution → result stored
7. Real-time WebSocket events broadcast progress to UI
8. On completion: AgentExecution updated, AgentTask marked complete
9. If tests fail: DebuggerAgent investigates, proposes fix
10. Final changes presented for human approval

### Terminal Execution Flow

1. User opens terminal → POST `/api/v1/terminal/sessions`
2. Backend creates TerminalSession, starts Docker container
3. WebSocket connection established: `/ws/terminal/sessions/{id}/stream`
4. User types command → sent via WebSocket
5. TerminalService validates command against allowlist
6. Command executed in container via Docker exec
6. Output streamed back via WebSocket
7. Command audit logged to database

## Security Architecture

- **Network**: Reverse proxy terminates TLS, only exposes port 80/443
- **Database**: PostgreSQL only accessible from backend containers
- **Redis**: Only accessible from backend containers
- **Docker Socket**: Never mounted into AI-controlled containers
- **Secrets**: Encrypted at rest via Fernet (encryption_key from env)
- **Authentication**: JWT (HS256) with short expiry + refresh tokens
- **Authorization**: Every endpoint validates organization/workspace/project membership
- **Rate Limiting**: Per-IP token bucket (100 req/60s default)
- **Audit Logging**: All API requests, terminal commands, agent actions logged

## Deployment Topology

```
┌──────────────────────────────────────────────────────────────────┐
│                      Production Server                            │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐         │
│  │ Nginx    │  │ Frontend │  │ Backend  │  │ Postgres │         │
│  │ (TLS)    │  │ (Static) │  │ (API)    │  │ (DB)     │         │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐         │
│  │ Redis    │  │ MinIO    │  │ Agent    │  │ Exec     │         │
│  │ (Queue)  │  │ (S3)     │  │ Worker   │  │ Worker   │         │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘         │
└──────────────────────────────────────────────────────────────────┘
```

All internal services communicate over Docker network. Only Nginx exposes ports to the internet.