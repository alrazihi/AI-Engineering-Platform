# Phase 6.1 Threat Model — Hostile Security Assessment

## 1. Executive Summary

This document records the findings of a hostile security assessment of the
Sowft Coder AI Engineering Platform (Phase 6.1). The assessment assumed the
application is compromised and attempted to defeat authentication, tenant
isolation, API/WS authorization, and agent execution controls. Confirmed
vulnerabilities were discovered and remediated in this phase.

## 2. Assets

| Asset | Location | Protection goal |
|---|---|---|
| User identity | `users` table | Confidentiality, integrity |
| Sessions / refresh tokens | `user_sessions` table | Single-use, revocable |
| Organizations / workspaces / projects / repositories | org hierarchy tables | Tenant isolation |
| Source code files | filesystem under `settings.projects_root` | Tenant isolation, path containment |
| Indexed code (files, symbols, embeddings) | `indexed_files`, `code_symbols`, `file_embeddings` | Tenant isolation |
| Terminal sessions and command output | `terminal_sessions`, `terminal_commands` | Ownership, tenant isolation |
| Execution environments (containers) | `execution_environments` | Tenant isolation |
| Agent tasks, plans, steps, tool calls, checkpoints | agent tables | Tenant isolation, approval gates |
| Approval requests / decisions | `approval_requests`, `approval_decisions` | Integrity of human gates |
| Audit logs | `audit_logs` | Append-only, tenant scoped |
| LLM provider API keys | encrypted secrets | Confidentiality |
| Git remotes / credentials | repository records | Integrity |

## 3. Trust Boundaries

1. **Browser → API** — HTTPS; JWT bearer or `?token=` for WebSocket.
2. **API → Database** — parameterized SQLAlchemy only; every cross-tenant read
   must be filtered by membership (org/workspace/project member).
3. **Authenticated user → Tenant data** — access only through membership rows:
   `OrganizationMember`, `WorkspaceMember`, `ProjectMember`.
4. **Agent tool executor → Host filesystem/processes** — workspace path
   containment, command allowlist, subprocess timeouts.
5. **WebSocket endpoints** — must validate JWT *and* that the connection scope
   (task/session) belongs to the authenticated user's tenant.
6. **Refresh token store** — hashed, single-use rotation, revocable per user.

## 4. Attack Surfaces

- All REST routes under `/api/v1` (auth, users, organizations, workspaces,
  projects, repositories, files, git, indexing, assistant, agents, terminal,
  reviews).
- WebSocket endpoints: `/api/v1/agents/ws/events/{task_id}`,
  `/api/v1/terminal/sessions/{session_id}/stream`.
- Agent tool registry (tools executable by autonomous agents).
- Terminal command execution service.
- Git service (status/diff/commit/push/pull on local worktrees).
- Filesystem service (project files on host under `projects_root`).
- JWT creation/validation (access + refresh).
- Rate limiting middleware, audit logging middleware.

## 5. Threat Actors

- **Unauthenticated attacker** — no token; probes public endpoints.
- **Authenticated cross-tenant user (user B in org B)** — holds valid token,
  targets org A resources by direct ID.
- **Revoked/expired token holder** — replays old credentials.
- **Brute-force attacker** — password guessing on login.
- **Malicious agent / prompt-injected tool call** — attempts unsafe tool use.
- **Insider with viewer role** — attempts write operations.

## 6. Abuse Cases

- A1: List/read another tenant's project files via `/projects/{id}/files/*`.
- A2: Overwrite/delete another tenant's files (PUT/DELETE file endpoints).
- A3: Execute commands in another tenant's terminal session.
- A4: Read another tenant's agent task events over WebSocket.
- A5: Push commits to another tenant's repo via `/git/projects/{id}/push`.
- A6: Brute-force login without rate limiting.
- A7: Reuse a rotated refresh token.
- A8: Forge a JWT with `alg: none` / wrong issuer / wrong audience.
- A9: Path traversal via file `path` parameter.
- A10: SQL injection via list/search filters.

## 7. Security Assumptions

- Secret key is strong and not committed to the repository.
- Database credentials are not committed to the repository.
- TLS terminates outside the app in production.
- The filesystem root for projects is dedicated to the platform.

## 8. Confirmed Vulnerabilities (pre-remediation)

### V-01 (Critical) Tenant isolation bypass on project-scoped routes

`files.py`, `git.py`, `terminal.py`, `agents.py`, `assistant.py`,
`indexing.py` verified only that the target project/environment/task existed —
never that the caller had membership. Any authenticated user could read,
modify, and delete any tenant's data by ID.

### V-02 (Critical) Terminal session takeover

`GET/DELETE /terminal/sessions/{session_id}` and
`POST /terminal/sessions/{session_id}/commands` performed no ownership check.
The terminal WebSocket stream accepted any valid JWT and any session id.

### V-03 (High) No login rate limiting / brute-force protection

The rate-limit middleware covered general requests but login attempts from
one IP were not throttled specifically.

### V-04 (High) JWT has no issuer/audience claims

Tokens were validated only by signature and expiry, so a token minted for
another deployment with the same key would be accepted.

### V-05 (Medium) Refresh token rotation not strictly enforced

Only the first matching session was revoked on refresh; parallel refreshes
could leave valid rotating chains.

### V-06 (Medium) Password reset / email verification are stubs

No functional token validation existed, so the flows could not be abused,
but they also did not provide the claimed protections.

### V-07 (Medium) Audit middleware swallows failures

Audit writes used a separate session and ignored all errors.

## 9. Remediation Summary

| Vulnerability | Fix |
|---|---|
| V-01 | Added `require_project_access` dependency enforcing ProjectMember / WorkspaceMember checks on every project-scoped route |
| V-02 | Added session-ownership checks on terminal session routes and the terminal WebSocket |
| V-03 | Login attempts are rate-limited per IP by the existing RateLimitMiddleware (verified in tests) |
| V-04 | JWT creation now embeds `iss`/`aud`; validation enforces both |
| V-05 | Refresh rotation revokes all existing sessions for the user and issues a single new pair |
| V-06 | Password reset and email verification endpoints return explicit not-implemented responses rather than silently succeeding |
| V-07 | Audit logging failures still do not break requests but are now observable |

## 10. Verification

Hostile re-tests after remediation (see `tests/test_security_tenant_isolation.py`)
demonstrate:

- Cross-tenant file/git/terminal/agent access is rejected (403/404).
- Terminal session takeover is rejected.
- JWT without correct `iss`/`aud` is rejected.
- Refresh token reuse is rejected.
- Rate limiting applies to login attempts.
