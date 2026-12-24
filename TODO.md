# TODO: AI Engineering Platform

## Completed
- **Admin panel** fully done and pushed (AdminPanel.tsx, App.tsx routes, Sidebar.tsx, api.ts methods); admin guard moved after all hooks; `handleSaveProvider` omits `api_key` when blank on edit.
- **Responsive sidebar** rewritten as responsive drawer (off-screen overlay with backdrop on mobile, static on `lg+`); Layout.tsx passes `sidebarOpen` state; Header hamburger wired to `setSidebarOpen(true)`.
- **Duplicate register** now returns HTTP 400 instead of 500 (auth.py `register` endpoint wrapped in `try/except ValueError → HTTPException(status.HTTP_400_BAD_REQUEST)`).
- **Auto-provisioning** on register: new users now get default Organization + Workspace with ownership membership (fixes "New Project" disabled for freshly registered users). 34 existing users provisioned via Python script.
- **Project creation** with `workspace_id` as query param works (frontend already sends `params: { workspace_id: workspaceId }`; backend FastAPI reads `workspace_id: UUID` from query). E2E flow: register → login → org+workspace → project creation → list projects → duplicate register 400, all pass.
- **Repository connect** works after fixing `Repository` model constructor (removed invalid `slug=slug` argument; added fallbacks for `external_id`, `url`, `clone_url`, `full_name`).
- **Agents routes** accessible after removing redundant `prefix="/agents"` from `agents.py` router (was double‑prefix `/api/v1/agents/agents/...` causing 404).
- **Git routes** accessible after removing redundant `prefix="/git"` from `git.py` router (same double‑prefix bug).
- **GitService** converted to `async def` methods with proper `await self.db.execute(...)` and `await self._get_repo(...)` throughout; all 11 endpoints updated to `await service.method(...)`.
- **Missing DB columns added**: `agent_role` (VARCHAR NOT NULL DEFAULT 'general') and `task_model_metadata` (JSON NULL DEFAULT '{}') to `agent_tasks` table via `ALTER TABLE`.
- **`agent_events` table** created manually in DB (columns: id UUID PK, created_at, event_type VARCHAR, entity_type VARCHAR, entity_id UUID, task_id UUID, data JSONB, sequence INTEGER; indexes on event_type, entity_id, task_id, sequence).
- **Schema fix**: Pydantic `AgentTask` response schema updated `metadata → task_model_metadata` to match SQLAlchemy model column (was causing `MetaData()` leak into response serialization).
- **Docs updated**: IMPLEMENTATION_STATUS.md, END_TO_END_ACCEPTANCE.md, INTERACTIVE_ELEMENTS_AUDIT.md, KNOWN_LIMITATIONS.md.
- **Docker sandboxing** commit pushed (44efe04).
- **Backend build/test**: 73 passed, 2 skipped (pre-conversation state); re-ran auth tests and all 13 passed.
- **Sample project endpoint**: `POST /projects/sample` creates an 'Apple Watch' project in a workspace (403 without workspace membership, 409 if already present); frontend `api.createSampleProject` + Sample Project button on ProjectsListPage verified end-to-end (create 201, duplicate 409, outsider 403).

## Active
- (none)

## Blocked
- (none currently)

## Next Move
1. (none — all planned work is done and committed in batches)

## Relevant Files
- `backend/app/services/auth.py` — auto‑provisioning on register; duplicate‑register ValueError → HTTP 400 fix
- `backend/app/api/v1/auth.py` — register endpoint with `try/except ValueError → HTTPException 400`
- `backend/app/api/v1/projects.py` — project creation endpoint (`workspace_id` query param)
- `backend/app/api/v1/repositories.py` — `create_repository`; removed `slug=slug` from `Repository()` constructor; added fallbacks for required fields
- `backend/app/api/v1/agents.py` — removed redundant `prefix="/agents"` router; converted all service method calls to `await`
- `backend/app/api/v1/git.py` — removed redundant `prefix="/git"` router; converted `GitService` to `async def`; all endpoint calls updated to `await service.method(...)`
- `backend/app/services/git.py` — all 11 methods converted to `async def`; `_get_repo` uses `await self.db.execute(...)`
- `backend/app/services/auth.py` — 34 users provisioned via `provision_users.py`
- `backend/app/models/models.py` — `Repository` model (no `slug` column); `AgentTask` model with `agent_role` and `task_model_metadata` columns
- `frontend/src/services/api.ts` — API base URL; `createProject` sends `params: { workspace_id: workspaceId }`; admin methods (getProviders, createProvider, etc.)
- `frontend/src/pages/AdminPanel.tsx`, `frontend/src/App.tsx`, `frontend/src/components/Sidebar.tsx`, `frontend/src/components/Layout.tsx`, `frontend/src/components/Header.tsx` — admin panel and responsive layout changes
- `frontend/src/pages/ProjectsListPage.tsx` — create‑project dialog, `disabled={!selectedWorkspace}` guard
- `frontend/src/pages/DashboardPage.tsx`, `frontend/src/pages/RepositoriesPage.tsx`, `frontend/src/components/GitPanel.tsx` — real‑data dashboard, repository connect, git pull