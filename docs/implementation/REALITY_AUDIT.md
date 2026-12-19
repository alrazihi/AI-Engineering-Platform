# Reality Audit — AI Software Engineering Platform

**Source:** `backend/` and `frontend/` source code at `C:\dev\AI Engineering Platform`
**Date:** 2026-12-19
**Classification scale:** REAL | PARTIAL | MOCKED | UI ONLY | BROKEN | MISSING

---

## Audit summary table

| # | Audit area | Status | Evidence / file(s) | Notes |
|---|------------|--------|-------------------|-------|
| 1 | User registration/login | REAL | `backend/app/api/v1/auth.py`, `backend/app/services/auth.py`, `frontend/src/store/authStore.ts`, `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/RegisterPage.tsx` | JWT access/refresh, argon2 hashing, token refresh interceptor. `.env` SECRET_KEY/ENCRYPTION_KEY dev placeholders removed (Wave 2); config auto-generates via `default_factory` if unset, must be set via env var in production. OPENAI_API_KEY/ANTHROPIC_API_KEY test-key placeholders removed (empty disables providers, fail-closed). |
| 2 | Project CRUD | REAL | `backend/app/api/v1/projects.py`, `backend/app/services/users.py` | Full CRUD against Postgres models |
| 3 | Repository management | PARTIAL | `backend/app/api/v1/repositories.py`, `backend/app/services/git.py` | Git operations real via gitpython; remote clone/pull not wired to actual remotes |
| 4 | Git integration (status/diff/commit/push/pull) | PARTIAL | `backend/app/services/git.py` | status/diff/commit/list are real gitpython calls; push/pull call remote but may fail without auth; no webhook handling |
| 5 | Code indexing (tree-sitter + embeddings) | PARTIAL | `backend/app/services/indexing.py` | Indexing models exist; embedding generation calls real providers but no vector DB/pgvector — semantic search is ILIKE fallback |
| 6 | Semantic code search | PARTIAL | `backend/app/services/indexing.py` (`semantic_search`) | Falls back to `ILIKE` text search; no vector similarity |
| 7 | AI chat / assistant | REAL | `backend/app/services/assistant.py` | Real OpenAI, Anthropic, and OpenRouter (OpenAI-compatible) provider implementations, streaming, tool use, cost tracking. OPENROUTER_API_KEY configured in `.env`. |
| 8 | Model gateway (routing, circuit breaker, retry, rate limit, cost, idempotency) | REAL | `backend/app/services/gateway/*.py` | All submodules implemented; needs live provider keys to exercise end-to-end |
| 9 | Autonomous agents (planning/execution) | PARTIAL | `backend/app/services/agents.py` | PlanningAgent creates plans via LLM; ExecutionAgent runs tool steps with approvals, retries, checkpoints; tool handlers are real filesystem/git/subprocess calls but no sandboxed container execution by default |
| 10 | Tool use / agent tool registry | REAL | `backend/app/services/agents.py` (ToolRegistry, ToolExecutor) | read/write/edit/list/search/execute/git tools implemented; requires approval for write/execute/commit |
| 11 | Approval workflow | REAL | `backend/app/api/v1/reviews.py`, `ApprovalRequest`/`ApprovalDecision` models | Pending/approve/reject endpoints exist; agent ExecutionAgent waits on approval events |
| 12 | Terminal (Docker sandbox + WebSocket) | PARTIAL | `backend/app/services/terminal.py`, `frontend/src/components/TerminalPanel.tsx` | DockerManager with secure container config; `execute_command_secure` and `stream_command_output` now use `shell=False` via `shlex.split` (Wave 2). Host-subprocess fallback removed — `TerminalService.execute_command`/`stream_command_output` require Docker and raise `RuntimeError` when unavailable (Wave 2). Command allowlisting/blocking real. WebSocket connection manager present; frontend terminal WebSocket wiring unverified. |
| 13 | File editor (Monaco) | UI ONLY | `frontend/src/components/MonacoEditor.tsx` | Editor UI real; backend file CRUD endpoints exist (`files.py`) but sync between editor and disk/db not fully exercised |
| 14 | File tree / navigation | UI ONLY | `frontend/src/components/MonacoEditor.tsx` | Renders tree but backend provides no recursive file listing endpoint for arbitrary project repos |
| 15 | File read/write via API | PARTIAL | `backend/app/api/v1/files.py` | Endpoints exist; agent write_file/edit_file write to disk directly, not via API |
| 16 | Code review / PR review | PARTIAL | `backend/app/api/v1/reviews.py`, `backend/app/services/reviews.py` | ApprovalRequest model + endpoints exist; no actual diff analysis or review comment generation |
| 17 | Organizations / workspaces | REAL | `backend/app/api/v1/organizations.py`, `backend/app/api/v1/workspaces.py` | CRUD endpoints and models exist |
| 18 | Users / profile management | REAL | `backend/app/api/v1/users.py`, `backend/app/services/users.py` | CRUD + password change + deactivation |
| 19 | Audit logging | REAL | `backend/app/services/terminal.py` (`log_audit`), `AuditLog` model, `006_audit_action_api_request.py` | AuditLog entries written on terminal commands/sessions; middleware/API-request audit not confirmed |
| 20 | Secrets management / encryption | PARTIAL | `backend/app/services/secrets.py` | Encryption utilities exist; `ENCRYPTION_KEY` is dev placeholder in `.env`; provider API keys stored encrypted but key rotation not implemented |
| 21 | WebSocket / real-time events | PARTIAL | `backend/app/services/events.py` (`AgentEventBus`), `frontend/src/components/TerminalPanel.tsx` | EventBus emits to DB + in-memory WebSocket manager; frontend WebSocket client exists in terminal panel; assistant streaming is HTTP, not WS |
| 22 | Database (PostgreSQL + SQLAlchemy async + Alembic) | REAL | `backend/app/db/database.py`, `backend/app/models/models.py`, `backend/alembic/versions/` | Async engine, 6 migrations, full ORM schema; tests use in-memory SQLite instead of Postgres |
| 23 | Redis (caching / pub-sub) | MISSING | `docker-compose.yml` includes Redis; `backend/app/core/config.py` has `redis_url` | No code found that actually uses Redis for caching or pub-sub |
| 24 | Minio / object storage | MISSING | `docker-compose.yml` includes Minio; config has `minio_*` settings | No code found that uploads/downloads objects to Minio |
| 25 | Docker container sandboxing | PARTIAL | `backend/app/services/terminal.py` (`DockerManager`) | Docker SDK integration with security opts; falls back to host `subprocess.Popen` when Docker unavailable — not truly isolated by default |
| 26 | Frontend auth state | REAL | `frontend/src/store/authStore.ts`, `frontend/src/services/api.ts` | Zustand persist in localStorage, axios interceptor with refresh-token rotation |
| 27 | Frontend protected routes | REAL | `frontend/src/components/ProtectedRoute.tsx`, `frontend/src/App.tsx` | Route guards present |
| 28 | Frontend API client | REAL | `frontend/src/services/api.ts` | Axios instance, auth header injection, 401 refresh retry |
| 29 | Frontend project / repo pages | UI ONLY | `frontend/src/pages/ProjectsListPage.tsx`, `frontend/src/pages/ProjectPage.tsx`, `frontend/src/pages/RepositoriesPage.tsx` | UI shells render; data loading and mutations not fully wired to backend endpoints |
| 30 | Frontend AI assistant chat | UI ONLY | `frontend/src/components/AIAssistant.tsx` | Chat UI present; backend assistant streaming endpoint exists but frontend WS/stream integration unverified |

---

## Detailed findings by category

### Authentication (REAL)
- `backend/app/services/auth.py`: argon2 password hashing, JWT access + refresh tokens, `verify_password`, `create_access_token`, `create_refresh_token`.
- `backend/app/api/v1/auth.py`: `/register`, `/login`, `/refresh`, `/logout`, `/me`.
- `frontend/src/store/authStore.ts`: Zustand store with `persist` middleware (localStorage), login/register/logout, token refresh.
- `frontend/src/services/api.ts`: Axios client with `Authorization: Bearer <access>` interceptor and 401→refresh-token retry logic.
- **Gap:** `SECRET_KEY` and `ENCRYPTION_KEY` are dev placeholders in `.env`; OPENAI_API_KEY/ANTHROPIC_API_KEY are `test-key-*` placeholders.

### Projects / Organizations / Workspaces / Users (REAL)
- Full CRUD endpoints under `backend/app/api/v1/{projects,organizations,workspaces,users}.py`.
- SQLAlchemy 2.0 ORM models in `backend/app/models/models.py` (User, Organization, Workspace, Project, Repository, etc.).
- Alembic migrations `001_initial` through `006_audit_action_api_request`.

### Repository & Git (PARTIAL)
- `backend/app/services/git.py` uses `gitpython` (`Repo`) for status, diff, commit, push, pull, branches, log, stage/unstage, checkout, revert — real git operations on local repo paths under `settings.projects_root`.
- Remote push/pull require configured remote auth; not tested.
- No repository cloning from URL endpoint; no webhook handling.

### Code Indexing & Search (PARTIAL)
- `backend/app/services/indexing.py`: `IndexingService` with `index_file`, `search_symbols`, `semantic_search`, `DependencyAnalyzer`.
- Models: `IndexedFile`, `CodeSymbol`, `MemoryEntry`.
- **Gap:** `semantic_search` falls back to `ILIKE %query%` on `chunk_text` — no pgvector or vector DB, so no true semantic similarity. Embeddings can be generated via providers but never stored/searched as vectors.

### AI Assistant & Model Gateway (REAL)
- `backend/app/services/assistant.py`: `OpenAIProvider` and `AnthropicProvider` implement chat completion (non-stream + SSE streaming), embeddings, token counting, cost calculation.
- `ContextRetriever` gathers files/symbols/memory for context with citation instructions.
- `AssistantService.chat` saves user/assistant messages to `Conversation`/`Message` tables.
- `backend/app/services/gateway/`: `gateway.py` (routing), `circuit_breaker.py`, `retry.py`, `rate_limiter.py`, `router.py`, `cost_manager.py`, `context_budget.py`, `errors.py`, `health_monitor.py`, `idempotency.py` — all implemented.
- **Gap:** Requires live provider API keys; `.env` has `test-key-*` placeholders, so no real LLM calls succeed in dev without keys.

### Autonomous Agents (PARTIAL)
- `backend/app/services/agents.py`: `ToolRegistry` (10 tools: read_file, write_file, edit_file, list_files, search_code, execute_command, run_tests, git_status, git_diff, git_commit, analyze_dependencies), `ToolExecutor` (real filesystem + subprocess + gitpython handlers), `PlanningAgent` (LLM-generated plans), `ExecutionAgent` (step execution with retries, approvals, checkpoints), `AgentOrchestrator` (dependency-aware scheduling, concurrency semaphore).
- Tool handlers write directly to disk under `settings.projects_root` / isolated workspace paths; path-traversal protection present.
- **Gap:** `execute_command_secure` falls back to host `subprocess.Popen` when Docker unavailable — not container-isolated by default. Command allowlist blocks `rm -rf`, `python -c`, pipes, etc. No persistent per-agent container.

### Approval Workflow (REAL)
- Models: `ApprovalRequest`, `ApprovalDecision`, `ApprovalStatus`, `ApprovalScope`.
- `ExecutionAgent` creates `ApprovalRequest` and awaits `asyncio.Event` for steps with `requires_approval=True`.
- `backend/app/api/v1/reviews.py`: approve/reject endpoints.
- **Gap:** No UI for reviewing/approving agent tool calls observed in frontend audit.

### Terminal (PARTIAL)
- `backend/app/services/terminal.py`: `DockerManager` (read-only rootfs, `no-new-privileges`, `cap_drop ALL`, network disable option), `execute_command_secure` (allowlist/blocklist, timeout, terminate), `TerminalService` (sessions, commands, audit logging), `ConnectionManager` (WebSocket broadcast per session).
- Frontend: `TerminalPanel.tsx` (xterm.js) with WebSocket client.
- **Gap:** Docker not guaranteed available; falls back to host subprocess. Frontend terminal WebSocket endpoint wiring to backend not confirmed.

### File Editor (UI ONLY)
- `frontend/src/components/MonacoEditor.tsx`: Monaco editor, file tabs, file tree UI.
- `backend/app/api/v1/files.py`: file endpoints exist but not confirmed wired to editor save/open.
- No recursive repo file-listing endpoint confirmed.

### Code Review (PARTIAL)
- `backend/app/api/v1/reviews.py` + `backend/app/services/reviews.py`: approval/review endpoints exist.
- `reviews.py` service appears minimal; no automated diff analysis, comment generation, or PR integration.

### Audit Logging (REAL)
- `AuditLog` model + `log_audit()` in `terminal.py`; called on terminal session/command lifecycle.
- Migration `006_audit_action_api_request` suggests API-request audit intent; middleware not confirmed.

### Secrets / Encryption (PARTIAL)
- `backend/app/services/secrets.py`: encryption helpers present.
- `.env`: `ENCRYPTION_KEY=dev-encryption-key-do-not-use-in-production`, `SECRET_KEY=dev-secret-key-do-not-use-in-production`.
- Provider API keys stored via `ModelProvider.api_key_encrypted` but no key rotation.

### Events / WebSocket (PARTIAL)
- `backend/app/services/events.py`: `AgentEventBus` emits to DB + in-memory `connection_manager` broadcast.
- Frontend terminal panel has WebSocket client; assistant uses HTTP streaming.
- **Gap:** No unified event subscription frontend; assistant streaming not over WS.

### Infrastructure (MIXED)
- **PostgreSQL + SQLAlchemy async + Alembic:** REAL. `database.py` async engine/session; 6 migrations; tests use in-memory SQLite (`conftest.py`) — not Postgres.
- **Redis:** MISSING in code (present in `docker-compose.yml` and config `redis_url`, but no usage found).
- **Minio:** MISSING in code (present in `docker-compose.yml` and config `minio_*`, but no usage found).
- **Docker:** PARTIAL — `DockerManager` implemented with secure container config, but falls back to host subprocess.

### Frontend pages (UI ONLY)
- `ProjectsListPage.tsx`, `ProjectPage.tsx`, `RepositoriesPage.tsx`, `DashboardPage.tsx`, `LoginPage.tsx`, `RegisterPage.tsx`: UI shells render; backend data loading/mutations not fully wired.
- `AIAssistant.tsx`: chat UI present; backend streaming endpoint exists but frontend integration unverified.
- `GitPanel.tsx`, `SearchPanel.tsx`, `CommandPalette.tsx`: UI present; backend integration unverified.

---

## Fake / production-unsafe behavior removed (Wave 2 — complete)

1. `.env` placeholders: `SECRET_KEY=dev-secret-key...`, `ENCRYPTION_KEY=dev-encryption-key...`, `OPENAI_API_KEY=test-key`, `ANTHROPIC_API_KEY=test-key` → removed. SECRET_KEY/ENCRYPTION_KEY now auto-generated by config `default_factory` (must be set via env var in production); OPENAI_API_KEY/ANTHROPIC_API_KEY empty → providers disabled, fail-closed. (`backend/.env`)
2. `terminal.py` `execute_command_secure` / `stream_command_output`: replaced `shell=True` (injection risk) with `shell=False` via `shlex.split`; removed host-subprocess fallback — both now require Docker and raise `RuntimeError` when Docker unavailable. (`backend/app/services/terminal.py`)
3. `assistant.py` `get_provider`: verified it already fails closed with `ValueError("No available provider")` when no provider API key is configured — no mock/silent fallback. No change needed.

## Fake / production-unsafe behavior remaining

4. `tests/conftest.py`: in-memory SQLite instead of PostgreSQL — tests don't exercise the real Postgres dialect. Kept as-is because no PostgreSQL/Docker is available in this environment to run integration tests against; documented as a known limitation. Production uses PostgreSQL (per `DATABASE_URL`).
5. No Redis/Minio usage despite `docker-compose.yml` and config (`redis_url`, `s3_*`) — config present but no code uses them. Documented as MISSING/unused; production enhancement, not actively fake.
6. Frontend pages are UI shells without confirmed data wiring — must connect to backend endpoints or mark as stubs (Wave 3+).

---

## Verdict (post-Wave 2)

**FUNCTIONALLY PARTIAL.** Core backend (auth, projects, orgs, users, git, assistant, model gateway, agents, approvals, audit logging) is implemented with real code. Wave 2 removed the dev placeholder secrets/test-key API keys (`.env`) and the unsafe terminal host-subprocess fallback (`terminal.py` now requires Docker + `shell=False` via `shlex.split`). Remaining PARTIAL areas: indexing search is ILIKE not vector; terminal requires Docker (unavailable in this env, so not exercisable locally); Redis/Minio unused; Docker optional in config. Frontend is largely UI ONLY (pages/components not wired to backend API). Not production-ready until real provider API keys and SECRET_KEY/ENCRYPTION_KEY are set via environment variables and Docker is available for command execution.
