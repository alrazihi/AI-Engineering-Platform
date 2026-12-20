# SOWFT Coder — Phase 0.2 Validation Report

**Project:** AI Engineering Platform (Sowft Coder)
**Path:** `C:\dev\AI Engineering Platform`
**Validation date:** 2026-12-19
**Investigator:** Kilo (forensic review, read-only)
**Constraint honored:** NO source code was modified, deleted, refactored, or bypassed.

---

## 1. Database Contradiction Resolution

### 1.1 Contradiction in Phase 0.1 Report

The Phase 0.1 report stated contradictory findings:
- DATABASE_URL points to PostgreSQL (`postgresql+asyncpg://postgres:postgres@localhost:5432/ai_platform`)
- PostgreSQL on localhost:5432 was reported as unreachable
- Yet user registration, login, and protected endpoints all worked
- And `/health` reported database "healthy"

### 1.2 Investigation Findings

**PostgreSQL IS running.** The earlier port check was flawed (PowerShell `Test-NetConnection` timeout was a transient issue). Verified:

- 5 `postgres` processes running on the host
- `Test-NetConnection -ComputerName 127.0.0.1 -Port 5432` returns `True`
- Direct `asyncpg` connection to PostgreSQL succeeds: `SELECT count(*) FROM users` returned **40 users**
- Backend health check `/health` returns `"database": {"status": "healthy", "message": "Database connection OK"}`

**No SQLite fallback exists.** Code inspection confirms:
- `backend/app/db/database.py:33-34`: `create_async_engine(settings.database_url, ...)` — only PostgreSQL URL, no fallback
- `backend/app/core/config.py:37-38`: `database_url` defaults to `"postgresql+asyncpg://postgres:postgres@localhost:5432/ai_platform"` — no SQLite alternative
- `backend/app/db/database.py:88-95`: `health_check()` runs `SELECT 1` against the configured engine, returns `False` on any exception

**Auth and project management use the same database.** Both use `get_db_session()` dependency (`backend/app/api/deps.py:14,102`) which yields from the same `db.session_factory` backed by the same PostgreSQL engine.

**Health endpoint checks the actual application database.** `backend/app/main.py:64`: `healthy = await db.health_check()` executes `SELECT 1` against the real PostgreSQL connection.

**No environment variable overrides.** `DATABASE_URL` env var is NOT SET; the value comes entirely from `backend/.env` via Pydantic Settings (`backend/app/core/config.py:16-21`).

**No external or previously-running database involved.** All 40 users are in the local PostgreSQL instance at `localhost:5432/database ai_platform`.

### 1.3 Resolution

**The database contradiction is resolved: PostgreSQL is running and operational.** The application connects to a real PostgreSQL database, not SQLite. All auth, organization, workspace, and project data is persisted to PostgreSQL.

---

## 2. Effective Database Backend

| Property | Value |
|---|---|
| Database type | PostgreSQL 16 |
| Driver | asyncpg 0.30.0 |
| ORM | SQLAlchemy 2.0.25 (async) |
| Connection URL | `postgresql+asyncpg://postgres:postgres@localhost:5432/ai_platform` |
| Pool class | `QueuePool` (default; `NullPool` only if `database_pool_disabled=true`) |
| Pool size | 20 |
| Max overflow | 10 |
| Pre-ping | Enabled |
| Migrations | Alembic, 6 versions (001_initial through 006_audit_action_api_request) |
| User count | 40 (verified via direct asyncpg query) |

**Source files:**
- `backend/app/db/database.py:27-51` — Engine and session factory initialization
- `backend/app/core/config.py:37-46` — Database settings
- `backend/alembic/versions/` — Migration files 001–006

---

## 3. Persistence Verification

### 3.1 Test Procedure

1. Started backend on `127.0.0.1:8003`
2. Registered disposable user: `persist-test@example.com` / `persist_test`
3. Recorded user ID: `2542abfc-c484-4c95-8c51-0a0ad0d52f1a`
4. Created organization: `b1e9bf5d-ecaf-4b7a-912b-2d79d17fd506`
5. Created workspace: `9483cf39-e7d6-44ba-b901-5e942f059f8e`
6. Created project: `d8993482-7c51-4d0b-bc35-68c4eb716143`
7. **Stopped backend completely**
8. **Restarted backend**
9. Logged in with same credentials — **success**
10. Verified `/users/me` returns same user ID, same `created_at`, updated `last_login_at` — **success**
11. Verified organizations list returns the created org — **success**
12. Verified workspaces list returns the created workspace — **success**
13. Verified projects list returns the created project — **success**

### 3.2 Results

| Entity | ID | Persists After Restart | Verified Via |
|---|---|---|---|
| User | `2542abfc-c484-4c95-8c51-0a0ad0d52f1a` | YES | `GET /api/v1/users/me` |
| Organization | `b1e9bf5d-ecaf-4b7a-912b-2d79d17fd506` | YES | `GET /api/v1/organizations` |
| Workspace | `9483cf39-e7d6-44ba-b901-5e942f059f8e` | YES | `GET /api/v1/workspaces` |
| Project | `d8993482-7c51-4d0b-bc35-68c4eb716143` | YES | `GET /api/v1/projects?workspace_id=...` |

### 3.3 Conclusion

**PostgreSQL persistence is fully operational.** Data created before a backend restart is fully recoverable after restart. Auth, organizations, workspaces, and projects all use the same PostgreSQL database and survive restarts.

---

## 4. Credential Exposure Assessment

### 4.1 Git Tracking Status

| File | Tracked by Git | Reason |
|---|---|---|
| `backend/.env` | **NO** | Gitignored at `.gitignore:87`: `.env backend/.env` |
| `backend/.env.example` | YES | Committed in initial commit `4e00c4b` |
| `frontend/.env` | NO | Gitignored |
| `frontend/.env.example` | NO | Not found in repository |

### 4.2 OpenRouter Key Exposure

- `git log --all -p -S "sk-or-v1"` — **NO results**. The key is not in any Git commit.
- `git log --all -- backend/.env` — **NO results**. `.env` was never committed.
- Source code search for `sk-or-v1` or `OPENROUTER_API_KEY` value — **NO results** in any `.py` file. Only the config field definition exists: `openrouter_api_key: Optional[str] = None` (`backend/app/core/config.py:132`).
- No `logs/` directory exists on the host.
- `.env.example` does **NOT** contain `OPENROUTER_API_KEY` at all. All AI provider keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, etc.) are empty in the example.

### 4.3 Exposure Level

**LOW.** The OpenRouter API key exists only in the local, gitignored `backend/.env` file. It is not in version control, not in source code, not in Git history, and not in logs.

### 4.4 Recommendation

Although exposure risk is low, the key `sk-or-v1-...` exists on disk in plaintext. **Recommend revocation and rotation.** Do not perform rotation without authorization. Add `OPENROUTER_API_KEY` to `.env.example` as a placeholder (without the real value) so developers know it is expected.

---

## 5. Model API Verification

### 5.1 Effective Provider Configuration

| Provider | Class | Status | API Key Source |
|---|---|---|---|
| OpenAI | `OpenAIProvider` (`backend/app/services/assistant.py:122`) | Code present | `ModelProvider.api_key_encrypted` from DB |
| Anthropic | `AnthropicProvider` (`backend/app/services/assistant.py:250`) | Code present | `ModelProvider.api_key_encrypted` from DB |
| OpenRouter | `OpenRouterProvider` (`backend/app/services/assistant.py:393`) | Code present | `ModelProvider.api_key_encrypted` from DB |

**ProviderFactory** (`backend/app/services/assistant.py:414`): registers `openai`, `anthropic`, `openrouter`.

### 5.2 How Model Gateway Loads Providers

The ModelGateway does **NOT** read API keys from `.env` or environment variables. Instead (`backend/app/services/gateway/gateway.py:145-183`):

1. Queries `ModelProvider` table from PostgreSQL (by name, `is_enabled == True`)
2. Retrieves `api_key_encrypted` from the provider record
3. Decrypts using `decrypt_secret()` from `backend/app/services/secrets.py`
4. Creates provider instance via `ProviderFactory.create(provider_type, api_key=..., base_url=...)`

This means **no model API call can succeed unless a provider and model are first registered in the database** through the admin API (`POST /api/v1/admin/organizations/{org_id}/providers`).

### 5.3 Live Model API Test

**Not performed.** Reason: requires database records for `ModelProvider` and `ModelInfo` to exist first. The `.env` OpenRouter key alone is insufficient — the gateway loads keys from encrypted DB fields, not from environment variables.

### 5.4 Streaming Support

- Provider level: `OpenAIProvider.chat_completion_stream()` and `AnthropicProvider.chat_completion_stream()` both support SSE streaming (`backend/app/services/assistant.py:180-214, 342-377`)
- Gateway level: `ModelGateway.stream_request()` (`backend/app/services/gateway/gateway.py:456-462`) is a **non-streaming passthrough** — calls `self.request()` and yields the single response. True streaming is not implemented at the gateway level.

### 5.5 Invalid Credential / Error Handling

Error classification exists in `backend/app/services/gateway/errors.py`. Circuit breaker, retry, and rate limiting are implemented. No live test performed (requires DB provider registration).

---

## 6. WebSocket Protocol Diagnosis

### 6.1 Protocol Match

**Both frontend and backend use raw WebSocket. There is NO protocol mismatch.**

| Component | Protocol | File |
|---|---|---|
| Frontend TerminalPanel | `new WebSocket(wsUrl)` | `frontend/src/components/TerminalPanel.tsx:164` |
| Backend terminal route | `@router.websocket(...)` | `backend/app/api/v1/terminal.py:272` |
| Backend WebSocket class | FastAPI `WebSocket` | `backend/app/api/v1/terminal.py:8` |

`socket.io-client` is listed in `frontend/package.json:31` (`"socket.io-client": "^4.7.5"`) but is **NOT imported anywhere** in the frontend source code (`Select-String -Pattern "socket.io"` on `frontend/src/**/*` returned no matches).

### 6.2 Actual Defect: Double URL Prefix

**There is a URL path mismatch, not a protocol mismatch.**

- `frontend/.env:2`: `VITE_WS_URL=ws://localhost:8003/api/v1`
- `frontend/src/components/TerminalPanel.tsx:163`:
  ```
  const wsUrl = `${import.meta.env.VITE_WS_URL || 'ws://localhost:8000'}/api/v1/terminal/sessions/${session.id}/stream?token=${token}`
  ```
- Resulting URL: `ws://localhost:8003/api/v1/api/v1/terminal/sessions/{session_id}/stream?token={token}`
- **Double `/api/v1/` prefix.**

- Backend route (`backend/app/api/v1/terminal.py:272`): `@router.websocket("/sessions/{session_id}/stream")` registered with router prefix `/terminal` under `api_router` with prefix `/api/v1` → full path: `/api/v1/terminal/sessions/{session_id}/stream`

**The frontend attempts to connect to `/api/v1/api/v1/terminal/...` which does not exist on the backend.** The WebSocket connection will fail with a 404.

### 6.3 Authentication Flow

1. Frontend stores `access_token` in `localStorage` (`frontend/src/store/authStore.ts`)
2. TerminalPanel retrieves token: `localStorage.getItem('access_token')` (`TerminalPanel.tsx:162`)
3. Passes token as query parameter: `?token=${token}` (`TerminalPanel.tsx:163`)
4. Backend WebSocket handler (`terminal.py:288-312`) decodes JWT from query param, looks up user in DB
5. If authenticated: `websocket.accept()` (`terminal.py:350`), adds to `connection_manager`
6. Client sends JSON messages `{type: "command", command: "...", timeout: 30}` (`terminal.py:372`)
7. Backend executes via `TerminalService.stream_command_output()` and broadcasts output via `connection_manager.broadcast()` (`terminal.py:384`)

### 6.4 Affected Files

- `frontend/.env:2` — `VITE_WS_URL` includes `/api/v1` suffix (should be `ws://localhost:8003`)
- `frontend/src/components/TerminalPanel.tsx:163` — Appends `/api/v1/` after `VITE_WS_URL`
- `backend/app/api/v1/terminal.py:272` — WebSocket route definition

### 6.5 Smallest Compatible Fix

Change `VITE_WS_URL` in `frontend/.env` from `ws://localhost:8003/api/v1` to `ws://localhost:8003`, so the constructed URL becomes `ws://localhost:8003/api/v1/terminal/sessions/{id}/stream` matching the backend route.

---

## 7. Missing Dependency Assessment

### 7.1 Requirements vs Installed Comparison

| Package | Required Version | Installed Version | Status |
|---|---|---|---|
| fastapi | 0.115.0 | 0.115.6 | OK (drift) |
| uvicorn | 0.30.6 | 0.34.0 | OK (drift) |
| pydantic | 2.9.2 | 2.13.5 | OK (drift) |
| pydantic-extra-types | 2.6.0 | — | **MISSING** |
| sqlalchemy | 2.0.32 | 2.0.25 | OK (drift) |
| asyncpg | 0.29.0 | 0.30.0 | OK (drift) |
| alembic | 1.13.1 | 1.13.1 | OK |
| psycopg2-binary | 2.9.9 | 2.9.12 | OK (drift) |
| python-jose | 3.3.0 | 3.3.0 | OK |
| passlib | 1.7.4 | 1.7.4 | OK |
| argon2-cffi | 23.1.0 | 25.1.0 | OK (drift) |
| pyotp | 2.9.0 | 2.12.5 | OK (drift) |
| redis | 5.0.7 | — | **MISSING** |
| httpx | 0.27.2 | 0.28.1 | OK (drift) |
| email-validator | 2.1.0.post1 | 2.3.0 | OK (drift) |
| typer | 0.12.5 | 0.27.1 | OK (drift) |
| python-dotenv | 1.0.1 | 1.0.1 | OK |
| tree-sitter | 0.21.3 | 0.27.0 | OK (drift) |
| tree-sitter-languages | 0.4.0 | 1.10.2 | OK (drift) |
| sentence-transformers | 2.7.0 | 6.3.0 | OK (drift) |
| torch | 2.4.1 | 2.13.0 | OK (drift) |
| transformers | 4.41.2 | 5.15.1 | OK (drift) |
| accelerate | 0.32.1 | — | **MISSING** |
| pgvector | 0.2.5 | — | **MISSING** |
| qdrant-client | 1.9.1 | — | **MISSING** |
| gitpython | 3.1.43 | 3.2.1 | OK (drift) |
| dulwich | 0.21.6 | — | **MISSING** |
| aiofiles | 23.2.1 | 25.1.0 | OK (drift) |
| xxhash | 3.4.1 | 4.1.0 | OK (drift) |
| pyyaml | 6.0.1 | 6.0.3 | OK (drift) |
| pytest | 8.3.2 | 8.3.4 | OK (drift) |
| pytest-asyncio | 0.23.7 | 0.24.0 | OK (drift) |
| pytest-cov | 4.1.0 | — | **MISSING** |
| ruff | 0.5.6 | 0.16.6 | OK (drift) |
| black | 24.4.2 | — | **MISSING** |
| mypy | 1.10.0 | 2.3.1 | OK (drift) |
| prometheus-client | 0.19.0 | — | **MISSING** |
| structlog | 24.1.0 | 26.1.0 | OK (drift) |
| docker | 7.1.0 | — | **MISSING** |
| websockets | 13.1 | 16.1.1 | OK (drift) |
| python-multipart | 0.0.9 | 0.0.18 | OK (drift) |
| itsdangerous | 2.2.0 | 2.2.0 | OK |

### 7.2 Missing Packages and Feature Impact

| Package | Feature Impact | Production or Optional |
|---|---|---|
| `redis` | Redis caching, session store, rate limiting coordination | **Production** |
| `pgvector` | Vector similarity search in PostgreSQL | **Production** |
| `docker` | Docker sandboxed command execution | **Production** |
| `dulwich` | Alternative Git library (GitPython is installed) | Optional |
| `pydantic-extra-types` | Extended Pydantic types | Optional |
| `accelerate` | Hugging Face Accelerate for model inference | Optional |
| `qdrant-client` | Qdrant vector database client | Optional (pgvector is primary) |
| `prometheus-client` | Prometheus metrics exposition | Production (monitoring) |

**Runtime-critical missing:** `redis`, `pgvector`, `docker`. Without these, Redis caching, vector search, and Docker terminal execution cannot function.

### 7.3 Import Failure Verification

Direct import test confirms:
- `docker`: MISSING — `TerminalService` and execution environments require Docker
- `pgvector`: MISSING — Vector search indexing will fail
- `qdrant-client`: MISSING — Qdrant fallback unavailable
- `dulwich`: MISSING — Alternative Git operations unavailable
- `prometheus-client`: MISSING — No metrics endpoint

All other packages from requirements.txt are installed (with version drift).

---

## 8. Operational Feature Verification

Each feature was tested by executing an actual operation against the running backend, not merely confirming a route exists.

### 8.1 Features Verified as OPERATIONAL

| Feature | Operation Performed | Result | Evidence |
|---|---|---|---|
| User registration | `POST /api/v1/auth/register` | PASS | Returned user object with ID |
| User login | `POST /api/v1/auth/login` | PASS | Returned JWT access token |
| Protected endpoint | `GET /api/v1/users/me` | PASS | Returned user data with Bearer token |
| Database persistence | Register → restart → login → verify | PASS | Same user ID across restart |
| Organization creation | `POST /api/v1/organizations` | PASS | Returned org with UUID |
| Workspace creation | `POST /api/v1/workspaces` | PASS | Returned workspace with UUID |
| Project creation | `POST /api/v1/projects?workspace_id=...` | PASS | Returned project with UUID |
| Project listing | `GET /api/v1/projects?workspace_id=...` | PASS | Returned created project |

### 8.2 Features NOT Operational (Route Exists but Cannot Execute)

| Feature | Blocker | File |
|---|---|---|
| Terminal execution | Docker not installed; `docker` Python package missing; `docker_host: unix:///var/run/docker.sock` | `backend/app/services/terminal.py`, `backend/app/core/config.py:113` |
| Vector search | `pgvector` not installed; no PostgreSQL pgvector extension | `backend/app/core/config.py:109-110` |
| Model gateway API call | Requires `ModelProvider` + `ModelInfo` DB records first; no live provider configured | `backend/app/services/gateway/gateway.py:145-183` |
| File tree read | Requires a repository directory on disk at `/workspace/projects` | `backend/app/api/v1/files.py:54-56` |
| Git operations | Requires a local Git repository | `backend/app/api/v1/git.py` |
| Agent execution | Requires model gateway + provider API keys; no Docker sandbox | `backend/app/services/agents.py` |
| Real-time terminal WS | Double `/api/v1/` URL prefix prevents connection | `frontend/src/components/TerminalPanel.tsx:163` |
| Prometheus metrics | `prometheus-client` not installed | `backend/app/core/config.py:157-160` |

### 8.3 Features Unit-Tested Only (No Real Integration)

| Feature | Test Coverage | Limitation |
|---|---|---|
| Agent orchestrator | `tests/test_agents.py` | Mocked DB, no LLM calls |
| Tool registry/executor | `tests/test_agents.py` | Mocked, no actual subprocess |
| Command security | `tests/test_terminal.py` | Tests permission logic, not actual execution |
| Indexing (parsing/chunking) | `tests/test_indexing.py` | Mocked DB, no vector DB |
| Embedding generation | `tests/test_indexing.py` | **2 tests skipped** — requires `sentence-transformers`/`torch` |
| Secret encryption | `tests/test_terminal.py` | Tests encryption, not key management |
| Rate limiting | `tests/test_terminal.py` | In-memory rate limiter |

### 8.4 WebSocket Terminal

Cannot be tested end-to-end due to the double URL prefix defect (`frontend/src/components/TerminalPanel.tsx:163`). The backend WebSocket route exists and accepts token-based auth, but the frontend cannot connect to the correct path.

---

## 9. Critical Blockers

### P0 — Security

1. **OpenRouter API key on disk in plaintext** (`backend/.env`). Not in Git, but present on the local filesystem. Recommend revocation and rotation.
2. **No SECRET_KEY / ENCRYPTION_KEY in `.env`** — Pydantic auto-generates via `secrets.token_urlsafe(32)` on every startup (`backend/app/core/config.py:56-59, 95-98`), invalidating all JWT sessions and encrypted data on each restart.

### P1 — Infrastructure

3. **Missing Python packages:** `redis`, `pgvector`, `docker`, `dulwich`, `prometheus-client`. These are required for Redis caching, vector search, Docker terminal execution, Git operations, and metrics.
4. **Docker not installed on host** — Terminal execution and Docker sandboxing cannot function.
5. **PostgreSQL pgvector extension not installed** — Vector search will fail even if `pgvector` Python package is installed.

### P2 — Code Defects

6. **WebSocket double URL prefix** — `frontend/.env:2` sets `VITE_WS_URL=ws://localhost:8003/api/v1` and `TerminalPanel.tsx:163` appends another `/api/v1/`, producing `ws://localhost:8003/api/v1/api/v1/terminal/...`. Fix: change `VITE_WS_URL` to `ws://localhost:8003`.
7. **`refresh_token` is null in login response** — Despite `refresh_token_expire_days: 30` config, login returns `refresh_token: null` (`backend/app/api/v1/auth.py:53`). Refresh token flow is non-functional.
8. **Hardcoded health timestamp** — `/health` returns `"2026-12-17T12:00:00Z"` instead of current time (`backend/app/main.py:69`).
9. **Version drift** — Many installed packages differ from `requirements.txt` versions (e.g., pydantic 2.13.5 vs required 2.9.2, torch 2.13.0 vs 2.4.1).

---

## 10. Exact Recommended Implementation Order

### Phase 1: Security (P0)

1. Revoke and rotate the OpenRouter API key in `backend/.env`
2. Add `SECRET_KEY` and `ENCRYPTION_KEY` to `backend/.env` with stable random values
3. Add `OPENROUTER_API_KEY` placeholder to `backend/.env.example`

### Phase 2: Infrastructure (P1)

4. Install missing Python packages: `redis`, `pgvector`, `docker`, `prometheus-client` (review compatibility before installing latest)
5. Install Docker Desktop/Engine on the host
6. Install PostgreSQL pgvector extension
7. Verify `docker-compose.yml` services (postgres:16, redis:7, minio) can be started

### Phase 3: Code Fixes (P2)

8. Fix WebSocket URL: change `VITE_WS_URL` in `frontend/.env` from `ws://localhost:8003/api/v1` to `ws://localhost:8003`
9. Fix `refresh_token` null in login response (`backend/app/api/v1/auth.py`)
10. Fix hardcoded health-check timestamp (`backend/app/main.py:69`)
11. Align installed package versions with `requirements.txt` or update requirements to match installed

### Phase 4: Testing (P3)

12. Add integration tests using real PostgreSQL (not in-memory SQLite)
13. Add WebSocket terminal E2E test
14. Add model gateway test with DB-registered provider
15. Fix 12 `RuntimeWarning`s about unawaited coroutines in tests

### Phase 5: Production Readiness (P4)

16. Configure SMTP for email verification
17. Configure OAuth provider credentials (GitHub, GitLab, Google)
18. Configure Sentry DSN
19. Configure structured logging with `structlog`
20. Expose Prometheus metrics endpoint

---

## Summary

**PostgreSQL is operational and persistence is fully verified** — all data survives backend restarts. **Authentication, organizations, workspaces, and projects are operational.** The OpenRouter key is NOT exposed in Git. **However,** the application is not production-ready: critical packages are missing (`redis`, `pgvector`, `docker`), Docker is not installed, the WebSocket URL has a double-prefix bug, refresh tokens are null, and no SECRET_KEY/ENCRYPTION_KEY is configured. Terminal execution, model gateway, vector search, and real-time features cannot function without infrastructure and code fixes.

No source code was modified during this investigation.