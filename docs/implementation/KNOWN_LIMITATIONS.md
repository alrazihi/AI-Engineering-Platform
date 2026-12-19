# Known Limitations

**Source:** `C:\dev\AI Engineering Platform`
**Date:** 2026-12-19
**Scope:** Known gaps, workarounds, and production-unsafe areas that remain after Wave 2.

---

## Infrastructure

### L1 — PostgreSQL not available locally for tests

- **Impact:** `backend/tests/conftest.py` uses in-memory SQLite instead of PostgreSQL. Tests do not exercise the real Postgres dialect or async SQLAlchemy against Postgres.
- **Workaround:** Run integration tests against a real PostgreSQL instance (Docker Compose provides one) by overriding `DATABASE_URL` in conftest.
- **Production:** Uses PostgreSQL per `DATABASE_URL`; Alembic migrations `001`–`006` applied.

### L2 — Redis configured but unused

- **Impact:** `docker-compose.yml` includes Redis; `backend/app/core/config.py` has `redis_url`; no code reads/writes Redis for caching, rate limiting, or pub-sub.
- **Workaround:** None — wire Redis into gateway rate limiter and event bus.
- **Production:** Must configure Redis and implement usage before deploying distributed rate limiting.

### L3 — Minio configured but unused

- **Impact:** `docker-compose.yml` includes Minio; config has `minio_*` settings; no code uploads/downloads objects.
- **Workaround:** None — wire Minio into artifact/file storage.
- **Production:** Must configure Minio and implement object storage before deploying file/artifact persistence.

### L4 — Docker required for terminal execution

- **Impact:** `backend/app/services/terminal.py` `execute_command`/`stream_command_output` require Docker and raise `RuntimeError` when Docker unavailable. Terminal panel cannot be exercised locally without Docker.
- **Workaround:** Provide Docker in CI/dev, or add a clearly-marked local dev fallback (not production-safe).
- **Production:** Docker is required for sandboxed command execution.

---

## Authentication & secrets

### L5 — SECRET_KEY / ENCRYPTION_KEY must be set via env var

- **Impact:** Dev placeholders removed from `.env`. Config auto-generates via `default_factory` but must be set via environment variable in production. Without them, JWT signing and Fernet encryption use random per-restart keys (invalidating all tokens and encrypted data on restart).
- **Workaround:** Set `SECRET_KEY` and `ENCRYPTION_KEY` in production environment.
- **Production:** Required. Add `.env.example` documenting required keys.

### L6 — Provider API keys must be configured

- **Impact:** `OPENAI_API_KEY`/`ANTHROPIC_API_KEY` test-key placeholders removed; empty → providers disabled, fail-closed. `OPENROUTER_API_KEY` configured in `.env`. No real LLM calls succeed without a live key.
- **Workaround:** Add provider via admin panel or set `OPENROUTER_API_KEY`/`OPENAI_API_KEY`/`ANTHROPIC_API_KEY` env var.
- **Production:** At least one LLM provider key required for AI features.

---

## Frontend wiring

### L7 — Frontend pages largely UI shells

- **Impact:** ~79% of interactive elements are UI-only (no backend call). Dashboard activity feed is hardcoded mock data. OAuth buttons (GitHub/GitLab/Google) have no handlers. `/terms` and `/privacy` routes don't exist. Dashboard quick actions navigate to non-existent routes (`/terminal`, `/assistant`, `/memory`).
- **Workaround:** Wire pages to backend API endpoints (see `INTERACTIVE_ELEMENTS_AUDIT.md` for the full inventory).
- **Production:** Frontend must be fully wired before user-facing launch.

### L8 — File editor saves only on explicit Ctrl+S

- **Impact:** Monaco editor marks tabs dirty on content change but does not auto-save or debounce. Unsaved changes lost on navigation/refresh.
- **Workaround:** User must press Ctrl+S or use Command Palette Save All.
- **Production:** Consider debounced auto-save.

---

## Security

### L9 — No key rotation for encrypted provider API keys

- **Impact:** `backend/app/services/secrets.py` Fernet encryption used; `ENCRYPTION_KEY` rotation not implemented. Rotating the key re-encrypts nothing — previously encrypted keys become undecryptable.
- **Workaround:** None — implement key versioning/rotation before production.
- **Production:** Required for compliance.

### L10 — Admin panel access control is frontend-only

- **Impact:** Admin nav link hidden for non-admin users in Sidebar, but backend admin routes (`/admin/...`) enforce role via FastAPI dependencies. Frontend-only hiding is UX, not security.
- **Workaround:** Backend enforcement is the control; frontend hiding is secondary.
- **Production:** Acceptable — backend enforces, frontend hints.

---

## Testing

### L11 — No end-to-end acceptance test suite

- **Impact:** Backend unit tests pass (73 passed, 2 skipped). No Playwright/Cypress E2E tests cover auth → project → repo → agent task → approval flows.
- **Workaround:** Write E2E tests per `END_TO_END_ACCEPTANCE.md`.
- **Production:** Required before release.

---

## Summary

| ID | Area | Severity | Blocker for production? |
|----|------|----------|------------------------|
| L1 | Test DB dialect | Medium | No |
| L2 | Redis unused | Medium | Yes (for rate limiting) |
| L3 | Minio unused | Medium | Yes (for object storage) |
| L4 | Docker required | High | Yes (for terminal) |
| L5 | SECRET_KEY/ENCRYPTION_KEY | High | Yes |
| L6 | Provider API keys | High | Yes (for AI features) |
| L7 | Frontend wiring | High | Yes |
| L8 | No auto-save | Low | No |
| L9 | No key rotation | Medium | Yes (compliance) |
| L10 | Admin frontend-only | Low | No |
| L11 | No E2E tests | Medium | Yes (release confidence) |
