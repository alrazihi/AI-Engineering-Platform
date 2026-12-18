# Phase 6 — Preflight Assessment Document

**Platform:** AI Engineering Platform (backend FastAPI + frontend React/Vite)
**Date:** 2026-12-18
**Scope:** Production-readiness preflight covering authentication, authorization, tenant isolation, encrypted secrets, execution sandboxing, prompt-injection defenses, audit logs, API security, database durability, concurrency, rate limits, observability, backups, disaster recovery, performance.
**Test results:** 73 passed, 2 skipped (no regressions).

---

## Executive Summary

Core security controls are implemented and verified by tests: JWT/HS256 auth with Argon2id password hashing, RBAC at org/workspace/project levels, MFA with secret encryption at rest, per-IP rate limiting, security headers, request audit logging, command allowlist hardening, agent command/file sandboxing, and WebSocket event broadcasting.

**Release readiness: NOT READY.** Migration `002_approval_tables` is not applied to the live DB, approval policies/resource controls/scheduling are not implemented, prompt-injection defenses are missing, two `*_encrypted` columns store no encrypted data, backups/disaster recovery are absent, and observability is minimal. These gaps block an unqualified production release.

---

## Verified / Passing Items

| # | Finding | Evidence | Status |
|---|---------|----------|--------|
| 1 | JWT HS256 access tokens (15 min), refresh tokens (30 days) | `app/core/config.py:60` | ✅ |
| 2 | Argon2id password hashing | `app/services/auth.py:43-49` | ✅ |
| 3 | Refresh tokens stored hashed + expiry checked | `UserSession.refresh_token_hash` | ✅ |
| 4 | MFA via TOTP (`pyotp`) | `app/services/auth.py` imports pyotp | ✅ |
| 5 | MFA secret encrypted at rest (Fernet) | `app/services/secrets.py`, `auth.py:269` | ✅ |
| 6 | RBAC: USER/ADMIN/SUPER_ADMIN; org/workspace/project roles | `app/models/models.py:50-78` | ✅ |
| 7 | Route-level membership/role validation | routes filter by membership | ✅ |
| 8 | Per-IP rate limiting (100 req / 60s token bucket) | `app/middleware/rate_limit.py` | ✅ |
| 9 | Security headers (X-Frame-Options, CSP, HSTS, etc.) | `app/middleware/security_headers.py` | ✅ |
| 10 | Request audit logging middleware | `app/middleware/audit_logging.py` | ✅ |
| 11 | Command allowlist hardening (metacharacters rejected) | `app/services/terminal.py:check_command_permission` | ✅ |
| 12 | Agent command sandboxing (execute_command_secure) | `app/services/agents.py:_execute_command` | ✅ |
| 13 | Agent file path containment | `app/services/agents.py:_resolve_contained_path` | ✅ |
| 14 | Docker hardening (read-only rootfs, cap_drop ALL, pids/mem limits) | `DockerManager.create_container` | ✅ |
| 15 | WebSocket event broadcasting + persistence | `app/services/events.py`, `/ws/events/{task_id}` | ✅ |
| 16 | Org → workspace → project API flow | `app/api/v1/organizations.py` etc. | ✅ |
| 17 | Alembic migration `001_initial` applied to live DB | `alembic current` → `001_initial` | ✅ |
| 18 | Backend test suite 73 passed / 2 skipped | `pytest tests/ -q` | ✅ |

---

## Gaps / Blockers (must resolve before production)

| # | Gap | Evidence | Severity |
|---|-----|----------|----------|
| B1 | Alembic migration `002_approval_tables` NOT applied to live DB | `alembic current` → `001_initial`; migration file `alembic/versions/002_approval_tables.py` unapplied | **High** — approval tables missing |
| B2 | Approval policy infrastructure not implemented | No `ApprovalRequest`/`ApprovalDecision` API enforcement; `ApprovalRequest`/`ApprovalDecision` models defined only in `models.py:1274-1360` | **High** |
| B3 | Parallel/dependent task scheduling not implemented | `ExecutionAgent` lacks scheduling + execution locks | **High** |
| B4 | Resource controls not implemented | No max concurrent agents, model call budgets, token/cost limits | **High** |
| B5 | Worker recovery mechanisms not implemented | No failed-worker restart/resume logic | **High** |
| B6 | Prompt-injection defenses NOT implemented | User-controlled `system_prompt` injected verbatim (`assistant.py _build_system_prompt`); no instruction hierarchy/delimiters; tool-call params unvalidated | **High** |
| B7 | `repositories.credentials_encrypted` unimplemented | Column declared but no encrypt/decrypt (`app/services/indexing.py` TODO) | **High** |
| B8 | `model_providers.api_key_encrypted` unimplemented | Column declared but no encrypt/decrypt (`app/services/assistant.py:543`) | **High** |
| B9 | Backups / disaster recovery NOT implemented | No backup scripts, DB dump/restore, or DR procedures (repo-wide) | **High** |
| B10 | Observability NOT implemented | No structured logging, Prometheus metrics, or tracing; `/health` only | **High** |

---

## Minor / Medium Risks

| # | Risk | Evidence |
|---|------|----------|
| M1 | `encryption_key` auto-generated per-process restart; encrypted-at-rest lost across restarts | `app/core/config.py:93-96` default `secrets.token_urlsafe(32)` |
| M2 | `get_current_superuser` defined but never used (dead code) | `app/api/deps.py` (referenced in Phase 6 report) |
| M3 | Password reset / email verify endpoints are stubs (no-ops) | `auth.py` `confirm_password_reset`, `verify_email` |
| M4 | OAuth2 callback not implemented (`NotImplementedError`) | `auth.py:326` `handle_oauth_callback` |
| M5 | MFA recovery codes generated but never persisted to DB | `auth.py:264` returns codes, no storage |
| M6 | Rate limiting in-memory only (lost on restart, not shared across instances) | `app/middleware/rate_limit.py` `RateLimiter` |
| M7 | CSP allows `unsafe-inline`/`unsafe-eval` | `app/middleware/security_headers.py:38-39` |
| M8 | No request body size limits beyond FastAPI defaults | `app/main.py` |
| M9 | `debug: bool = True` default (exposes debug info in production) | `app/core/config.py:27` |
| M10 | Audit logging swallows exceptions silently | `app/middleware/audit_logging.py:76-78` |

---

## Schema Mismatch (tool_call_id vs step_id)

The approval endpoint `/steps/{step_id}/approve` (`app/api/v1/agents.py:188-202`) accepts `step_id` as a path parameter but the request body schema `ToolApprovalRequest` (`app/schemas/auth.py:241-244`) defines `tool_call_id: UUID`. The orchestrator method `approve_tool_call(step_id=..., ...)` uses the path parameter, so `tool_call_id` in the body is ignored / misleading.

**Fix:** Align the schema and endpoint — either remove `tool_call_id` from `ToolApprovalRequest` (since `step_id` comes from the path) or accept `tool_call_id` in the body and resolve the step via `AgentToolCall.step_id`.

---

## Security Vulnerabilities Found

1. **Host execution for agent tools** — `execute_command`/`run_tests`/git run via `subprocess` on the host, not containerized (`app/services/agents.py`). Risk: container escape / host compromise.
2. **Docker partial hardening** — no seccomp/AppArmor/user-namespace; repo bind-mounted `rw` (`DockerManager.create_container`). Risk: container escape exposes host.
3. **In-memory rate limiting** — per-process only; bypassable under scale-out and lost on restart (`app/middleware/rate_limit.py`).
4. **`encryption_key` per-process** — MFA secrets decryptable only within a single process lifetime (`app/core/config.py:93-96`).
5. **Prompt injection** — user-controlled system prompt and retrieved context injected verbatim with no isolation (`assistant.py _build_system_prompt`).
6. **No refresh-token family revocation** — token reuse detection incomplete (`app/services/auth.py:178-222`).

---

## Recommendations (in priority order)

1. Apply migration `002_approval_tables` to the live DB (`python -m alembic upgrade head`).
2. Implement `ApprovalRequest`/`ApprovalDecision` enforcement and approval gates on critical operations.
3. Implement parallel/dependent task scheduling + execution locks in `ExecutionAgent`.
4. Implement resource controls (max concurrent agents, model call budgets, token/cost limits) + worker recovery.
5. Implement prompt-injection defenses: input sanitization, delimiter-based context isolation, instruction hierarchy, `jsonschema` validation of tool-call params.
6. Implement encryption for `repositories.credentials_encrypted` and `model_providers.api_key_encrypted` via `EncryptionService` (or remove misleading column names).
7. Persist `encryption_key` across restarts (KMS / secret manager).
8. Replace in-memory rate limiting with Redis-backed distributed limiter.
9. Add Docker seccomp/AppArmor/user-namespace; non-root user; stop bind-mounting host repo rw.
10. Add backups / DB dump-restore automation and document DR procedures.
11. Add structured logging, Prometheus metrics, and request tracing.
12. Fix `ToolApprovalRequest` schema/path-parameter mismatch.
13. Add API body size limits and request validation middleware.

---

## Release Readiness Verdict

**NOT READY for production.** Ten high-severity gaps (B1–B10) must be resolved before an unqualified production release. Once resolved, re-run the full backend test suite (target 73/73 pass), verify WebSocket event broadcasting end-to-end, and confirm migration `002_approval_tables` is applied.

**Signed off by:** Kilo — Software Engineering Agent
**Test evidence:** `pytest tests/ -q` → 73 passed, 2 skipped; `alembic current` → `001_initial` (002 unapplied)
