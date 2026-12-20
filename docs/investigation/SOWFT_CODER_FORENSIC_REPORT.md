# SOWFT Coder — Forensic Investigation Report

**Project:** AI Engineering Platform (Sowft Coder)
**Path:** `C:\dev\AI Engineering Platform`
**Investigation date:** 2026-12-19
**Investigator:** Kilo (forensic review, read-only)
**Constraint honored:** NO source code was modified, deleted, refactored, or bypassed.

---

## Executive Summary

The Sowft Coder "AI Engineering Platform" is a **partially implemented, UI-heavy prototype** with a functioning FastAPI backend and React frontend, but significant gaps in infrastructure, production readiness, and end-to-end integration. Authentication, project management, and core API routing work. However, PostgreSQL and Redis are not running, Docker is not installed, multiple Python packages are missing, a committed API key exposes credentials, and the frontend/backend WebSocket protocol mismatch will break real-time terminal and agent features. Test coverage is superficial (heavily mocked, in-memory SQLite) and does not validate real DB/terminal/Git/LLM integration.

**Overall verdict:** Not production-ready. Functional as a local development prototype for auth + CRUD; broken or unimplemented for terminal execution, agent orchestration, model gateway, vector search, and real-time collaboration.

---

## Environment & Stack Verified

| Component | Version / Status |
|---|---|
| Python | 3.12.10 |
| Node.js | v24.14.0 |
| npm | 11.9.0 |
| Backend | FastAPI + SQLAlchemy 2.0 async + asyncpg + alembic + Redis + JWT |
| Frontend | React 18 + TypeScript + Vite + Monaco Editor + xterm.js + zustand + tailwind |
| Docker | **NOT installed** (`docker` command not found) |
| PostgreSQL | Port 5432 **not reachable** locally |
| Redis | Port 6379 **not reachable** locally |
| Backend import | OK (`import app.main` succeeds) |
| Backend server | Starts on `127.0.0.1:8003`, `/health` returns healthy |
| Frontend build | `npm run build` succeeds (7.24s, dist/ output) |
| Test suite | 73 passed, 2 skipped (heavily mocked) |

---

## Feature Audit (30 Features)

### Category 1: Authentication & Users — WORKING

| Feature | Status | Evidence |
|---|---|---|
| User registration | WORKING | `POST /api/v1/auth/register` returned 200 with user object |
| User login | WORKING | `POST /api/v1/auth/login` returned JWT access token |
| Password hashing (Argon2) | WORKING | Tests pass; `bcrypt_rounds: 12` in config |
| JWT access tokens | WORKING | Login returns `access_token` + `expires_in: 900` |
| Protected endpoints | WORKING | `GET /api/v1/users/me` returns user with Bearer token |
| Token refresh | PARTIAL | Login response has `refresh_token: null` (config says 30 days) |
| MFA setup/verify | ROUTE EXISTS | Routes defined but untested (requires TOTP) |
| OAuth providers | ROUTE EXISTS | Routes defined; no client IDs/ secrets configured |
| Email verification | ROUTE EXISTS | Routes defined; SMTP not configured |

**Issue:** `refresh_token` is `null` in login response despite `refresh_token_expire_days: 30` config. Refresh endpoint exists (`/api/v1/auth/refresh`) but cannot be tested without a refresh token.

---

### Category 2: Projects, Workspaces, Organizations — PARTIAL

| Feature | Status | Evidence |
|---|---|---|
| Project CRUD | PARTIAL | Route exists; requires `workspace_id` query param + `slug` body |
| Workspace management | ROUTE EXISTS | Routes defined; untested |
| Organization management | ROUTE EXISTS | Routes defined; untested |
| Members/roles | ROUTE EXISTS | Routes defined; untested |

**Issue:** Project creation requires `workspace_id` (query) and `slug` (body) — neither documented in the OpenAPI schema examples. No default workspace is auto-created on registration, so new users cannot create projects without first creating a workspace (untested flow).

---

### Category 3: Files & Code Editor — PARTIAL

| Feature | Status | Evidence |
|---|---|---|
| File tree | ROUTE EXISTS | `GET /api/v1/projects/{project_id}/files/tree` |
| File content read/write | ROUTE EXISTS | Routes for content, create, delete, rename, mkdir, search |
| Monaco Editor | UI ONLY | Frontend component present; no backend integration tested |
| File upload | MISSING PACKAGE | `python-multipart` not installed; `UploadFile` may fail |

---

### Category 4: Git Integration — UNVERIFIED

| Feature | Status | Evidence |
|---|---|---|
| Git status/diff/commit | ROUTE EXISTS | 12 Git routes defined under `/api/v1/git/git/...` |
| GitPython library | INSTALLED | Listed in requirements |
| `dulwich` | MISSING | Not installed (alternative Git library) |
| Real Git operations | UNTESTED | Requires a local Git repo + workspace |

---

### Category 5: Terminal & Execution Environments — BROKEN

| Feature | Status | Evidence |
|---|---|---|
| Terminal WebSocket | ROUTE EXISTS | Raw FastAPI WebSocket (not socket.io) |
| Docker execution | BROKEN | Docker not installed; `docker` Python package missing |
| Execution environments | ROUTE EXISTS | Routes defined; requires Docker |
| Command permission security | TESTED | Unit tests pass (blocks `rm -rf`, `;`, `|`, `>`, `&&`, `$()`, `python -c`, etc.) |
| `docker` Python package | MISSING | Not in installed packages |

**Critical:** Terminal service requires Docker (`docker_host: unix:///var/run/docker.sock`). Docker is not installed on this machine. The `docker` Python package is also missing. Terminal execution cannot work in this environment.

---

### Category 6: AI Assistant & Chat — PARTIAL

| Feature | Status | Evidence |
|---|---|---|
| Chat endpoint | ROUTE EXISTS | `POST /api/v1/assistant/assistant/projects/{project_id}/chat` |
| Conversation history | ROUTE EXISTS | Routes for conversations/messages |
| LLM provider calls | UNTESTED | Requires OpenRouter API call (key committed in `.env`) |
| Streaming | UNTESTED | WebSocket-based; protocol mismatch (see below) |

---

### Category 7: Agent Orchestration — TESTED (unit level only)

| Feature | Status | Evidence |
|---|---|---|
| Agent task creation | TESTED | Unit tests pass (mocked DB) |
| Planning agent | TESTED | Unit tests pass |
| Execution agent | TESTED | Unit tests pass |
| Tool registry/executor | TESTED | Unit tests pass |
| Step approval workflow | ROUTE EXISTS | Routes for plan approval, step approval |
| Real LLM execution | UNTESTED | Requires model gateway + provider API keys |

**Issue:** All agent tests use `AsyncMock`/`MagicMock` with in-memory SQLite. No real LLM call or tool execution is validated.

---

### Category 8: Model Gateway — PARTIAL

| Feature | Status | Evidence |
|---|---|---|
| Provider/router/circuit-breaker | CODE EXISTS | `gateway/`, `router.py`, `retry.py`, `circuit_breaker.py` |
| OpenRouter API key | COMMITTED | `sk-or-v1-...` in `backend/.env` (security risk) |
| OpenAI/Anthropic keys | EMPTY | Not configured |
| Provider health checks | ROUTE EXISTS | `/api/v1/model-gateway/health/{provider}/{model}` |
| Real LLM routing | UNTESTED | Requires outbound network + valid API key |

**Security:** OpenRouter API key is committed to the repository in `backend/.env`. This key should be revoked and removed from version control.

---

### Category 9: Indexing & Vector Search — PARTIAL

| Feature | Status | Evidence |
|---|---|---|
| File parsing (Python/JS/binary) | TESTED | Unit tests pass |
| Code chunking | TESTED | Unit tests pass |
| Symbol extraction | TESTED | Unit tests pass |
| Cosine similarity | TESTED | Unit tests pass |
| Embedding generation | SKIPPED | 2 tests skipped — requires `sentence-transformers`/`torch` |
| Vector DB (pgvector/Qdrant) | MISSING | `pgvector`, `qdrant-client` not installed |
| `vector_db_type: pgvector` | CONFIGURED | But pgvector extension not available |

---

### Category 10: Code Reviews — TESTED (unit level only)

| Feature | Status | Evidence |
|---|---|---|
| Review requests | TESTED | Unit tests pass (mocked DB) |
| Review comments/approve/merge | ROUTE EXISTS | Routes defined |

---

### Category 11: Admin & Monitoring — ROUTE EXISTS

| Feature | Status | Evidence |
|---|---|---|
| Admin provider management | ROUTE EXISTS | Routes under `/api/v1/admin/...` |
| System status | ROUTE EXISTS | `/api/v1/admin/system/status` |
| Prometheus metrics | MISSING | `prometheus-client` not installed |
| Structured logging | MISSING | `structlog` not installed |
| Sentry | NOT CONFIGURED | `sentry_dsn` is None |

---

### Category 12: Real-Time (WebSocket) — BROKEN (protocol mismatch)

| Component | Protocol | Status |
|---|---|---|
| Frontend terminal (`TerminalPanel.tsx`) | Raw `WebSocket` | May work with backend raw WS |
| Frontend services (`api.ts`) | `socket.io-client` | **MISMATCH** — backend uses raw FastAPI `WebSocket`, not Socket.IO |
| Backend terminal WS | Raw FastAPI `WebSocket` | Not Socket.IO compatible |

**Critical:** `frontend/src/services/api.ts` imports and configures `socket.io-client`, but the backend terminal/agent WebSocket endpoints use raw FastAPI `WebSocket`, not Socket.IO. Any frontend code attempting to connect via `socket.io-client` to terminal/agent WS endpoints will fail.

---

## Critical Failures

1. **Infrastructure not running:** PostgreSQL (5432) and Redis (6379) are not running locally. `docker-compose.yml` exists but Docker is not installed. The backend `/health` endpoint reported "healthy" despite this — needs verification of how DB connections succeed without PostgreSQL running.

2. **Committed secret:** `backend/.env` contains a live OpenRouter API key (`[REDACTED]`). **This key must be revoked immediately and removed from version control.**

3. **No SECRET_KEY / ENCRYPTION_KEY:** `.env` does not set these. Pydantic auto-generates them via `secrets.token_urlsafe(32)` on each startup, meaning all JWT tokens and encrypted data are invalidated on every restart.

4. **Missing Python packages:** `docker`, `pgvector`, `qdrant-client`, `dulwich`, `aiofiles`, `email-validator`, `typer`, `prometheus-client`, `structlog`, `itsdangerous`, `python-multipart`. Terminal execution, vector search, file uploads, metrics, and logging are affected.

5. **WebSocket protocol mismatch:** Frontend uses `socket.io-client`; backend uses raw FastAPI `WebSocket`. Terminal and agent real-time features will not connect.

6. **Tests are not integration tests:** 73 tests pass but use in-memory SQLite (`sqlite+aiosqlite:///:memory:`) and `AsyncMock`/`MagicMock`. They do not validate PostgreSQL, Redis, Docker, Git, OpenRouter, or WebSocket integration.

7. **Hardcoded health timestamp:** `/health` returns `"2026-12-17T12:00:00Z"` instead of `datetime.utcnow()`.

8. **refresh_token null:** Login returns `refresh_token: null` despite 30-day refresh config.

---

## AI / Agent Assessment

The agent system (PlanningAgent, ExecutionAgent, AgentOrchestrator, ToolRegistry, ToolExecutor) is **well-structured in code** but **unvalidated at runtime**:

- Unit tests pass with mocked database and no LLM calls
- Tool registry supports read_file, write_file, list_directory, grep, run_command, etc.
- Command permission security blocks dangerous commands (`rm -rf`, shell metacharacters, Python inline, unknown commands)
- Step approval workflow exists (plan approval, step approval)
- **No real LLM integration is tested** — requires model gateway + provider API keys
- **No Docker sandbox** — `run_command` tool cannot execute in containers

The agent code appears to be a solid scaffold but cannot perform actual coding tasks without:
1. A working model gateway connected to an LLM provider
2. Docker for command execution sandboxing
3. Real integration tests (not mocked)

---

## Database Persistence

- **Configured:** `postgresql+asyncpg://postgres:postgres@localhost:5432/ai_platform`
- **Alembic migrations:** 6 migrations (001_initial through 006_audit_action_api_request) present
- **Live server:** Registration and login succeeded, returning persistent IDs and timestamps → data IS being stored somewhere
- **PostgreSQL not running:** Port 5432 unreachable → unclear how live server persists data; may be using a fallback or the connection test was misleading
- **Tests use:** In-memory SQLite, NOT PostgreSQL — tests do not validate migration compatibility or real DB behavior
- **`database_pool_disabled: false`** but uses `NullPool` when disabled — connection pooling config present

**Finding:** Cannot confirm production DB persistence works because PostgreSQL is not running and tests don't use it.

---

## Security Assessment

| Issue | Severity | Details |
|---|---|---|
| Committed OpenRouter API key | CRITICAL | `backend/.env` contains live key; must be revoked and removed |
| No SECRET_KEY/ENCRYPTION_KEY | HIGH | Auto-generated per restart invalidates all sessions/encryption |
| Password min length: 12 | GOOD | Config enforces `PASSWORD_MIN_LENGTH=12` |
| Argon2 hashing | GOOD | `bcrypt_rounds: 12` (config field name, actual algorithm Argon2 per tests) |
| Command permission security | GOOD | Blocks `rm -rf`, `;`, `|`, `>`, `&&`, `$()`, `python -c`, unknown commands |
| Rate limiting | CONFIGURED | 100 requests / 60s window; middleware exists |
| CORS | CONFIGURED | `localhost:3000`, `localhost:5173` allowed |
| JWT | WORKING | HS256, 15-min access, 30-day refresh (refresh token null in practice) |
| MFA | ROUTE EXISTS | TOTP routes present; untested |
| Email verification | ROUTE EXISTS | SMTP not configured |
| Audit logging | MIDDLEWARE EXISTS | `AuditLoggingMiddleware` registered |
| Secrets encryption | CONFIGURED | `encryption_key` field present; `ENCRYPTION_KEY` not in `.env` |

---

## Test Results

```
73 passed, 2 skipped, 12 warnings in 5.25s
```

**Test files:**
- `test_auth.py` — password hashing, JWT, login/register/refresh (mocked DB)
- `test_agents.py` — tool registry, planning, execution, orchestrator, models (mocked DB)
- `test_indexing.py` — file parsing, chunking, symbols, embeddings (skipped), similarity, jobs (mocked DB)
- `test_terminal.py` — connection manager, terminal service, review service, command security, secret encryption, rate limiting (mocked DB)

**Limitations:**
- In-memory SQLite, not PostgreSQL
- `AsyncMock`/`MagicMock` for all DB operations — 12 `RuntimeWarning`s about coroutines never awaited
- No tests for: HTTP endpoints, WebSocket, Docker, Git, OpenRouter, file upload, email, MFA
- Embedding tests skipped (requires `sentence-transformers`)

---

## Browser / Frontend Workflow Results

- `npm run build` — **SUCCESS** (7.24s, production bundle in `dist/`)
- TypeScript compilation — **SUCCESS** (`tsc` passed as part of build)
- No runtime browser testing performed (no Playwright/server running for frontend)
- Frontend `.env` points to `localhost:8003` (matches backend PORT)
- Frontend `api.ts` uses axios with auth/refresh interceptors
- `authStore.ts` uses Zustand with `localStorage` persistence

---

## Root Causes

1. **No infrastructure provisioning:** Docker not installed; `docker-compose.yml` cannot be used. PostgreSQL/Redis/MinIO not running.
2. **Missing dependencies:** 11 Python packages not installed; frontend build works but runtime WS client mismatch.
3. **Committed credentials:** API key in `.env` tracked by Git.
4. **No runtime configuration for SECRET_KEY/ENCRYPTION_KEY:** Causes session invalidation on restart.
5. **Superficial testing:** Mocked unit tests create false confidence; no integration or E2E tests.
6. **Protocol mismatch:** `socket.io-client` on frontend vs raw `WebSocket` on backend.

---

## Priority Action Items

### P0 — Immediate (Security)
1. Revoke the committed OpenRouter API key (`[REDACTED]`)
2. Remove `backend/.env` from Git (add to `.gitignore`, use `.env.example` template)
3. Set `SECRET_KEY` and `ENCRYPTION_KEY` in `.env` with stable random values

### P1 — Infrastructure
1. Install Docker or provide PostgreSQL + Redis locally
2. Run `docker-compose up` or equivalent to provision services
3. Verify backend connects to real PostgreSQL (not SQLite fallback)

### P2 — Code fixes
1. Fix WebSocket protocol mismatch (choose Socket.IO or raw WebSocket consistently)
2. Install missing Python packages (`docker`, `pgvector`, `qdrant-client`, `python-multipart`, etc.)
3. Fix `refresh_token` null in login response
4. Fix hardcoded health-check timestamp

### P3 — Testing
1. Add integration tests using real PostgreSQL (not in-memory SQLite)
2. Add WebSocket/terminal E2E tests
3. Add model gateway tests with mocked HTTP provider
4. Remove `AsyncMock` warnings (await coroutines properly)

### P4 — Production readiness
1. Configure Prometheus metrics (`prometheus-client`)
2. Configure structured logging (`structlog`)
3. Configure Sentry (`sentry_dsn`)
4. Set up SMTP for email verification
5. Configure OAuth provider credentials

---

## Production Readiness

**NOT PRODUCTION READY.**

| Area | Status |
|---|---|
| Authentication | Partially (refresh token broken) |
| Database | Unverified (PostgreSQL not running) |
| Caching | Not available (Redis not running) |
| File storage | Not available (MinIO not running) |
| Terminal execution | Broken (no Docker) |
| Vector search | Broken (no pgvector/Qdrant) |
| Model gateway | Unverified (no live LLM call tested) |
| Real-time WS | Broken (protocol mismatch) |
| Security | Critical (committed key, no stable secret keys) |
| Testing | Superficial (mocked, in-memory) |
| Monitoring | Not configured (no Prometheus, Sentry, structlog) |

---

## Files Referenced

- `backend/app/main.py` — FastAPI app, health check (line 62)
- `backend/app/core/config.py` — Pydantic settings (all config)
- `backend/app/db/database.py` — Async engine, session, health_check (line 88)
- `backend/app/api/v1/__init__.py` — All 100+ route registrations
- `backend/app/models/models.py` — SQLAlchemy 2.0 models
- `backend/app/services/gateway/` — Model gateway (gateway, router, retry, circuit_breaker)
- `backend/app/services/assistant.py`, `agents.py`, `indexing.py`, `terminal.py`, `events.py`, `auth.py`, `git.py`, `reviews.py`
- `backend/alembic/versions/` — migrations 001–006
- `backend/tests/` — conftest.py, test_auth.py, test_agents.py, test_indexing.py, test_terminal.py
- `backend/.env` — Contains committed OpenRouter key; DATABASE_URL, REDIS_URL
- `backend/.env.example` — Template (not compared)
- `frontend/src/services/api.ts` — axios + socket.io-client
- `frontend/src/store/authStore.ts` — Zustand auth with localStorage
- `frontend/src/components/TerminalPanel.tsx` — Raw WebSocket terminal
- `frontend/src/pages/LoginPage.tsx`, `ProjectPage.tsx`, `AIAssistant.tsx`
- `docker-compose.yml` — postgres:16, redis:7, minio, backend
- `frontend/package.json` — React 18 + Vite + TypeScript
- `requirements.txt` — Python dependencies

---

**End of report.** No source code was modified during this investigation.