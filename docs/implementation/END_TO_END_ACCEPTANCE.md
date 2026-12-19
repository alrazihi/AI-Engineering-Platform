# End-to-End Acceptance Criteria

**Source:** `C:\dev\AI Engineering Platform`
**Date:** 2026-12-19
**Scope:** Minimum viable end-to-end flows that must work before the platform can be considered FUNCTIONALLY PARTIAL.

---

## Prerequisites (must be configured before acceptance tests)

| # | Requirement | How to satisfy |
|---|-------------|----------------|
| P1 | Backend running | `uvicorn backend.app.main:app` or Docker Compose (PostgreSQL + backend) |
| P2 | Frontend built | `npm run build` in `frontend/` |
| P3 | Database | PostgreSQL running; Alembic migrations `001`–`006` applied |
| P4 | SECRET_KEY + ENCRYPTION_KEY | Set via environment variables (not dev placeholders) |
| P5 | At least one LLM provider API key | OPENROUTER_API_KEY (or OpenAI/Anthropic) set in provider config |
| P6 | Docker available | Required for terminal command execution (backend raises RuntimeError without it) |

---

## Acceptance flows

### Flow 1: User registration and login

**Steps:**
1. Navigate to `/register`
2. Fill in username, email, password (12+ chars), confirm password
3. Click "Create account"
4. Verify redirect to `/dashboard`
5. Navigate to `/login`
6. Enter credentials, click "Sign in"
7. Verify redirect to `/dashboard`, user avatar/name shown in header

**Pass criteria:**
- Registration validates all fields client-side and calls `POST /auth/register`
- Login calls `POST /auth/login`, stores access + refresh tokens in localStorage
- Authenticated requests include `Authorization: Bearer <access_token>`
- 401 responses trigger refresh-token rotation and request retry

**Backend endpoints exercised:** `POST /auth/register`, `POST /auth/login`, `POST /refresh`, `GET /auth/me`

---

### Flow 2: Create a project

**Steps:**
1. From dashboard, click "New Project" or navigate to `/projects`
2. Select a workspace
3. Click "New Project", fill name/slug/description
4. Click "Create Project"
5. Verify project appears in list, click to open `/projects/{id}`

**Pass criteria:**
- `GET /workspaces` returns workspace list
- `POST /projects` creates project and returns project object
- Navigation to project page works

**Backend endpoints exercised:** `GET /workspaces`, `POST /projects`, `GET /projects/{id}`

---

### Flow 3: Open and edit a file

**Steps:**
1. Inside a project, click a file in the file tree
2. Verify Monaco editor opens with file content
3. Edit content, press Ctrl+S
4. Verify "dirty" indicator clears after save
5. Reopen the file, verify persisted content

**Pass criteria:**
- `GET /projects/{id}/files/{path}` returns file content
- `PUT /projects/{id}/files/{path}` saves content and clears dirty flag
- Editor tab opens/closes correctly

**Backend endpoints exercised:** `GET /projects/{id}/files/{path}`, `PUT /projects/{id}/files/{path}`

---

### Flow 4: Git status, stage, commit

**Steps:**
1. Open Git panel in project
2. Verify `status`, `commits`, `branches` load
3. Stage an unstaged file
4. Enter commit message, click "Commit"
5. Verify commit appears in history, file moves to staged/clean

**Pass criteria:**
- `GET /git/projects/{id}/status` returns staged/unstaged/untracked
- `POST /git/projects/{id}/stage` stages a file
- `POST /git/projects/{id}/commit` creates a commit
- `GET /git/projects/{id}/commits` lists commits

**Backend endpoints exercised:** `GET /git/projects/{id}/status`, `POST /git/projects/{id}/stage`, `POST /git/projects/{id}/commit`, `GET /git/projects/{id}/commits`

---

### Flow 5: AI assistant chat

**Steps:**
1. Open AI Assistant panel in a project
2. Type a message, press Enter
3. Verify streaming response appears
4. Verify message persists in conversation

**Pass criteria:**
- `POST /assistant/projects/{id}/chat` returns SSE stream
- Messages render with user/assistant styling
- Conversation created if none exists

**Backend endpoints exercised:** `POST /assistant/conversations`, `POST /assistant/projects/{id}/chat`, `GET /assistant/conversations/{id}/messages`

**Requires:** Live LLM provider API key configured (OpenRouter/OpenAI/Anthropic)

---

### Flow 6: Admin — add LLM provider

**Steps:**
1. Log in as admin/super_admin
2. Navigate to `/admin`
3. Select an organization
4. Click "Add provider", fill name/type/base URL/API key/default model
5. Click "Create provider"
6. Verify provider appears in table with masked API key

**Pass criteria:**
- `GET /admin/organizations/{id}/providers` lists providers
- `POST /admin/organizations/{id}/providers` creates provider
- API key stored encrypted (`api_key_encrypted`), masked in UI

**Backend endpoints exercised:** `GET /admin/organizations/{id}/providers`, `POST /admin/organizations/{id}/providers`

---

### Flow 7: Admin — update organization settings

**Steps:**
1. In admin panel, edit settings JSON
2. Click "Save settings"
3. Verify settings persist on reload

**Pass criteria:**
- `GET /admin/organizations/{id}/settings` returns settings
- `PATCH /admin/organizations/{id}/settings` updates settings

**Backend endpoints exercised:** `GET /admin/organizations/{id}/settings`, `PATCH /admin/organizations/{id}/settings`

---

### Flow 8: Terminal command execution (requires Docker)

**Steps:**
1. Open Terminal panel in a project
2. Verify auto-connect creates session and WebSocket opens
3. Type a command (e.g. `ls`), press Enter
4. Verify command output appears in terminal

**Pass criteria:**
- `GET /terminal/projects/{id}/environments` returns environments
- `POST /terminal/environments/{id}/sessions` creates session
- WebSocket `/terminal/sessions/{id}/stream` exchanges command/output

**Requires:** Docker running (backend `TerminalService.execute_command` raises `RuntimeError` without Docker)

---

## Exit criteria

All 8 flows must pass in a single test session. Any failure blocks "FUNCTIONALLY PARTIAL" verdict.

If Docker is unavailable, Flows 1–7 can still pass; Flow 8 is marked "blocked by infrastructure" but does not block the verdict if documented.
