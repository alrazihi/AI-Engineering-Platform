# Interactive Elements Audit

**Source:** `frontend/` source code at `C:\dev\AI Engineering Platform`
**Date:** 2026-12-19
**Classification scale:** WIRED (calls backend API) | UI ONLY (no backend call) | STUB (console.log / prompt only)

---

## Audit summary — by page/component

### LoginPage (`frontend/src/pages/LoginPage.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Email input | text input | UI ONLY | — | Controlled input, no validation call |
| 2 | Password input | password input | UI ONLY | — | Controlled input, toggle show/hide |
| 3 | Show/hide password button | button | UI ONLY | — | Toggles input type |
| 4 | Remember me checkbox | checkbox | UI ONLY | — | Local state only, not sent |
| 5 | Forgot password link | link | UI ONLY | — | `/auth/password/reset` route doesn't exist |
| 6 | Sign in submit button | form submit | WIRED | `POST /auth/login` via `useAuthStore().login()` | JWT access/refresh returned |
| 7 | GitHub OAuth button | button | UI ONLY | — | No onClick handler, disabled state only |
| 8 | GitLab OAuth button | button | UI ONLY | — | No onClick handler |
| 9 | Google OAuth button | button | UI ONLY | — | No onClick handler |
| 10 | Sign up link | link | UI ONLY | — | Navigates to `/register` |

### RegisterPage (`frontend/src/pages/RegisterPage.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Full name input | text input | UI ONLY | — | Optional field |
| 2 | Username input | text input | UI ONLY | client-side validation only | fieldErrors local state |
| 3 | Email input | email input | UI ONLY | client-side validation only | |
| 4 | Password input | password input | UI ONLY | client-side validation only | strength meter local |
| 5 | Show/hide password button | button | UI ONLY | — | |
| 6 | Confirm password input | password input | UI ONLY | client-side validation only | |
| 7 | Create account submit button | form submit | WIRED | `POST /auth/register` via `useAuthStore().register()` | Returns user, navigates to `/dashboard` |
| 8 | Sign in link | link | UI ONLY | — | Navigates to `/login` |
| 9 | Terms of Service link | link | UI ONLY | — | `/terms` route doesn't exist |
| 10 | Privacy Policy link | link | UI ONLY | — | `/privacy` route doesn't exist |

### DashboardPage (`frontend/src/pages/DashboardPage.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | New Project button (header) | button | UI ONLY | — | Navigates to `/projects` |
| 2 | New Project button (empty state) | button | UI ONLY | — | Navigates to `/projects` |
| 3 | Project card (link) | link | UI ONLY | — | No onClick, visual only |
| 4 | Project card "Code" button | button | UI ONLY | — | No handler |
| 5 | Project card "Terminal" button | button | UI ONLY | — | No handler |
| 6 | Project card "More" button | button | UI ONLY | — | No handler |
| 7 | Quick action buttons (6) | button | UI ONLY | — | Navigate to routes that don't exist (`/terminal`, `/assistant`, `/memory`) |
| 8 | Activity list items | div | UI ONLY | — | Hardcoded mock data, not from API |

### ProjectsListPage (`frontend/src/pages/ProjectsListPage.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | New Project button | button | UI ONLY | — | Opens create dialog |
| 2 | Workspace select dropdown | select | WIRED | `GET /workspaces`, `GET /projects/{workspace_id}` | Changes selected workspace |
| 3 | Search input | text input | UI ONLY | — | Local debounced filter only |
| 4 | Project link (list item) | link | UI ONLY | — | Navigates to `/projects/{id}` |
| 5 | Create Project button (dialog) | form submit | WIRED | `POST /projects` via `api.createProject()` | Creates project, navigates |
| 6 | Cancel button (dialog) | button | UI ONLY | — | Closes dialog |
| 7 | Name/Slug/Description inputs (dialog) | text input/textarea | UI ONLY | — | Controlled local state |

### ProjectPage (`frontend/src/pages/ProjectPage.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Back to Dashboard navlink | link | UI ONLY | — | Navigates to `/dashboard` |
| 2 | Search Files button | button | UI ONLY | — | Opens search overlay |
| 3 | Command Palette button | button | UI ONLY | — | Opens command palette |
| 4 | Sidebar tabs (4) | button | UI ONLY | — | Switches between explorer/search/git/terminal/assistant |
| 5 | Collapse sidebar button | button | UI ONLY | — | Toggles sidebar width |
| 6 | FileTree file click | callback | WIRED | `GET /projects/{id}/files/{path}` via `api.getFileContent()` | Opens file in editor tab |
| 7 | FileTree create file | callback | WIRED | `POST /projects/{id}/files` via `api.createFile()` | Then dispatches refresh event |
| 8 | FileTree create folder | callback | WIRED | `POST /projects/{id}/folders` via `api.createFolder()` | Uses `window.prompt` |
| 9 | FileTree rename | callback | WIRED | `POST /projects/{id}/rename` via `api.renameFile()` | Uses `window.prompt` |
| 10 | FileTree delete | callback | WIRED | `DELETE /projects/{id}/files/{path}` via `api.deleteFile()` | Confirm via `window.confirm` |
| 11 | Folder toggle | button | UI ONLY | — | Local expandedFolders state |
| 12 | Editor tab click | button | UI ONLY | — | Switches active tab |
| 13 | Editor tab close | button | UI ONLY | — | Removes tab |
| 14 | Monaco editor content change | textarea | UI ONLY | — | Marks tab dirty, no auto-save |
| 15 | Save file (Ctrl+S) | keyboard | WIRED | `PUT /projects/{id}/files/{path}` via `api.saveFileContent()` | |
| 16 | Sidebar resize handle | mouse drag | UI ONLY | — | Local state |
| 17 | Panel tabs (4) | button | UI ONLY | — | Switches assistant/terminal/git/problems |
| 18 | Collapse panel button | button | UI ONLY | — | Toggles panel width |
| 19 | Panel maximize buttons (3) | button | UI ONLY | — | Toggles maximized view |
| 20 | Panel resize handle | mouse drag | UI ONLY | — | Local state |
| 21 | Command palette: New File | button | UI ONLY | — | Calls `handleFileClick('new-file.txt')` |
| 22 | Command palette: New Folder | button | STUB | — | `console.log('New folder')` |
| 23 | Command palette: Save/Save All | button | WIRED | `PUT /projects/{id}/files/{path}` via `api.saveFileContent()` | Saves dirty tabs |
| 24 | Command palette: Toggle Terminal/Git/AI/Explorer | button | UI ONLY | — | Toggles panel state |
| 25 | Command palette: Open Settings | button | STUB | — | `console.log('Open settings')` |
| 26 | Command palette: Search Files/Symbols/Run Command | button | UI ONLY / STUB | — | Search files opens panel; others are `console.log` |

### RepositoriesPage (`frontend/src/pages/RepositoriesPage.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Connect Repository button | button | UI ONLY | — | Opens create dialog |
| 2 | Project select dropdown | select | UI ONLY | — | Populated from `GET /workspaces` + `GET /projects` |
| 3 | Name input | text input | UI ONLY | — | |
| 4 | Provider select dropdown | select | UI ONLY | — | github/gitlab/bitbucket/local options |
| 5 | Repository URL input | url input | UI ONLY | — | |
| 6 | Description textarea | textarea | UI ONLY | — | |
| 7 | Connect submit button | form submit | WIRED | `POST /repositories` via `api.request()` | Creates repo connection, reloads data |
| 8 | Cancel button | button | UI ONLY | — | Closes dialog |
| 9 | Close dialog button (X) | button | UI ONLY | — | Closes dialog |

### AdminPanel (`frontend/src/pages/AdminPanel.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Organization select dropdown | select | WIRED | `GET /organizations`, `GET /admin/organizations/{id}/providers`, `GET /admin/organizations/{id}/settings` | Changes selected org |
| 2 | Add provider button | button | UI ONLY | — | Opens provider modal |
| 3 | Edit provider button (per row) | button | UI ONLY | — | Opens edit modal with provider data |
| 4 | Delete provider button (per row) | button | WIRED | `DELETE /admin/organizations/{org_id}/providers/{id}` | Confirm via `window.confirm` |
| 5 | Provider table (rows) | table | UI ONLY | — | Read-only display |
| 6 | Settings textarea | textarea | UI ONLY | — | JSON editor, local state |
| 7 | Save settings button | button | WIRED | `PATCH /admin/organizations/{org_id}/settings` | Parses JSON, sends to API |
| 8 | Provider modal: name input | text input | UI ONLY | — | |
| 9 | Provider modal: type select | select | UI ONLY | — | |
| 10 | Provider modal: base URL input | text input | UI ONLY | — | |
| 11 | Provider modal: API key input | password input | UI ONLY | — | |
| 12 | Provider modal: default model input | text input | UI ONLY | — | |
| 13 | Provider modal: enabled checkbox | checkbox | UI ONLY | — | |
| 14 | Provider modal: Cancel button | button | UI ONLY | — | Closes modal |
| 15 | Provider modal: Create/Update submit | form submit | WIRED | `POST /admin/organizations/{org_id}/providers` or `PUT /admin/organizations/{org_id}/providers/{id}` | |
| 16 | Provider modal: Close (X) button | button | UI ONLY | — | Closes modal |
| 17 | Modal backdrop click | div | UI ONLY | — | Closes modal |

### Sidebar (`frontend/src/components/Sidebar.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Nav links (7) | NavLink | UI ONLY | — | Client-side navigation only |
| 2 | Admin nav link (conditional) | NavLink | UI ONLY | — | Navigates to `/admin`, admin-gated |
| 3 | Collapse/expand button | button | UI ONLY | — | Toggles sidebar collapsed state |

### Header (`frontend/src/components/Header.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Menu button | button | UI ONLY | — | Mobile menu toggle |
| 2 | Search input | text input | UI ONLY | — | Local state, no search call |
| 3 | Notifications button | button | UI ONLY | — | Opens dropdown, static "No notifications" |
| 4 | Profile menu button | button | UI ONLY | — | Opens dropdown |
| 5 | Profile dropdown: Profile button | button | UI ONLY | — | No handler |
| 6 | Profile dropdown: Sign out button | button | UI ONLY | — | Calls `onLogout` prop (clears auth store) |

### AIAssistant (`frontend/src/components/AIAssistant.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Conversation list items | button | UI ONLY | — | Selects conversation, loads messages |
| 2 | Close conversations button | button | UI ONLY | — | Closes history sidebar |
| 3 | Show history toggle | button | UI ONLY | — | Toggles conversation sidebar |
| 4 | New Chat button | button | WIRED | `POST /assistant/conversations` via `api.request()` | Creates conversation |
| 5 | Minimize/Close buttons | button | UI ONLY | — | Calls props |
| 6 | Quick action buttons (4) | button | UI ONLY | — | Sets input text, may create conversation |
| 7 | Copy message button | button | UI ONLY | — | `navigator.clipboard.writeText()` |
| 8 | Error dismiss button | button | UI ONLY | — | Clears error state |
| 9 | Message textarea | textarea | UI ONLY | — | Controlled input |
| 10 | Send message button | button | WIRED | `POST /assistant/projects/{id}/chat` (fetch SSE stream) | Streams response via EventSource-like reader |
| 11 | Enter key (send) | keyboard | WIRED | Same as send button | Shift+Enter = new line |

### GitPanel (`frontend/src/components/GitPanel.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Refresh button | button | WIRED | `GET /git/projects/{id}/status`, `/commits`, `/branches`, `/diff` | Reloads all git data |
| 2 | Push button | button | WIRED | `POST /git/projects/{id}/push` | |
| 3 | Pull button | button | WIRED | `POST /git/projects/{id}/pull` | |
| 4 | Stage/Unstage button (per file) | button | WIRED | `POST /git/projects/{id}/stage` or `/unstage` | |
| 5 | Commit message textarea | textarea | UI ONLY | — | |
| 6 | Commit button | button | WIRED | `POST /git/projects/{id}/commit` | |
| 7 | Diff view toggle (per file) | button | UI ONLY | — | Expands/collapses diff hunk |
| 8 | Branch switch button | button | WIRED | `POST /git/projects/{id}/checkout` | |
| 9 | Tab buttons (Changes/History/Branches) | button | UI ONLY | — | Switches view |

### SearchPanel (`frontend/src/components/SearchPanel.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Search input | text input | WIRED | `GET /search/files?project_id={id}&q={query}` via `api.searchFiles()` | Debounced 300ms |
| 2 | Clear search button | button | UI ONLY | — | Clears local query |
| 3 | Result item click | div | UI ONLY | — | Calls `onOpenFile(path)` prop |
| 4 | Arrow navigation | keyboard | UI ONLY | — | Local selectedIndex |
| 5 | Enter to open | keyboard | UI ONLY | — | Calls `onOpenFile` |
| 6 | Escape to close | keyboard | UI ONLY | — | Calls `onClose` |

### TerminalPanel (`frontend/src/components/TerminalPanel.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Copy button | button | UI ONLY | — | `navigator.clipboard.writeText()` |
| 2 | Clear button | button | UI ONLY | — | `xterm.clear()` |
| 3 | Minimize/Close buttons | button | UI ONLY | — | Calls props |
| 4 | Retry button | button | UI ONLY | — | Calls `connect()` again |
| 5 | Terminal input (xterm) | terminal | WIRED | WebSocket `wss://.../terminal/sessions/{id}/stream` | Sends commands, receives output |
| 6 | Auto-connect on mount | effect | WIRED | `GET /terminal/projects/{id}/environments`, `POST /terminal/environments/{id}/sessions`, WebSocket | Connects on mount |

### CommandPalette (`frontend/src/components/CommandPalette.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | All action buttons | button | UI ONLY | — | Call props passed from ProjectPage |

### MonacoEditor / EditorTabs / FileTree (`frontend/src/components/MonacoEditor.tsx`)

| # | Element | Type | Status | Backend target | Notes |
|---|---------|------|--------|----------------|-------|
| 1 | Monaco editor instance | editor | UI ONLY | — | Editor component, content passed as prop |
| 2 | File tab click | button | UI ONLY | — | Calls `onTabClick` prop |
| 3 | File tab close | button | UI ONLY | — | Calls `onTabClose` prop |
| 4 | File tree item click | div | UI ONLY | — | Calls `onFileClick` prop |

---

## Wiring summary

| Category | WIRED | UI ONLY | STUB |
|----------|-------|---------|------|
| Auth (Login/Register) | 2 | 18 | 0 |
| Dashboard | 0 | 12 | 0 |
| Projects | 3 | 5 | 0 |
| Repositories | 2 | 7 | 0 |
| AdminPanel | 7 | 10 | 0 |
| Sidebar | 0 | 4 | 0 |
| Header | 0 | 6 | 0 |
| AI Assistant | 3 | 8 | 0 |
| Git Panel | 6 | 4 | 0 |
| Search Panel | 1 | 4 | 0 |
| Terminal Panel | 1 | 5 | 0 |
| Project Page | 8 | 16 | 2 |
| Monaco/FileTree/Tabs | 0 | 6 | 0 |
| **Total** | **30** | **105** | **2** |

**WIRED rate: ~21%** of interactive elements call a backend API. The remainder are UI shells, local-state only, or stubs (`console.log` / `window.prompt`).

---

## Notable gaps

1. OAuth buttons (GitHub/GitLab/Google) on LoginPage — no handlers, permanently non-functional.
2. `/terms` and `/privacy` links — routes don't exist.
3. Dashboard quick actions navigate to `/terminal`, `/assistant`, `/memory` — routes don't exist.
4. Dashboard activity feed — hardcoded mock data, not from API.
5. Command palette "New Folder" / "Open Settings" / "Search Symbols" / "Run Command" — stubs (`console.log`).
6. Most ProjectPage buttons (sidebar tabs, panel tabs, resize handles) — UI state only, no API.
7. File editor content changes — dirty-tracking only, no auto-save or debounced save.
