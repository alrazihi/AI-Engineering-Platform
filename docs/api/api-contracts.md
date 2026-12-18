# API Contracts

## Versioning

All API endpoints are versioned under `/api/v1/`. Breaking changes require a new version path.

## Base URL

```
Production:  https://sowft.example.com/api/v1
Development: http://localhost:8000/api/v1
```

## Authentication

### JWT Token Flow

1. **Login**: `POST /auth/login` → returns `access_token` (15 min) + `refresh_token` (30 days, httpOnly cookie)
2. **Authenticated Requests**: `Authorization: Bearer <access_token>`
3. **Refresh**: `POST /auth/refresh` with refresh token cookie → new access token
4. **Logout**: `POST /auth/logout` → revokes refresh token

### MFA

- `POST /auth/mfa/setup` → returns TOTP secret + QR code + recovery codes
- `POST /auth/mfa/verify` → enables MFA
- `POST /auth/mfa/disable` → disables MFA

## Core Endpoints

### Users

| Method | Path | Description |
|--------|------|-------------|
| GET | `/users/me` | Current user profile |
| PATCH | `/users/me` | Update profile |
| DELETE | `/users/me` | Delete account |
| GET | `/users/me/sessions` | Active sessions |
| DELETE | `/users/me/sessions/{id}` | Revoke session |
| GET | `/users/me/api-keys` | List API keys |
| POST | `/users/me/api-keys` | Create API key |
| DELETE | `/users/me/api-keys/{id}` | Revoke API key |

### Organizations

| Method | Path | Description |
|--------|------|-------------|
| GET | `/organizations` | List user's organizations |
| POST | `/organizations` | Create organization |
| GET | `/organizations/{id}` | Get organization |
| PATCH | `/organizations/{id}` | Update organization |
| DELETE | `/organizations/{id}` | Delete organization |
| GET | `/organizations/{id}/members` | List members |
| POST | `/organizations/{id}/members` | Invite member |
| PATCH | `/organizations/{id}/members/{user_id}` | Update member role |
| DELETE | `/organizations/{id}/members/{user_id}` | Remove member |

### Workspaces

| Method | Path | Description |
|--------|------|-------------|
| GET | `/workspaces` | List user's workspaces |
| POST | `/workspaces` | Create workspace |
| GET | `/workspaces/{id}` | Get workspace |
| PATCH | `/workspaces/{id}` | Update workspace |
| DELETE | `/workspaces/{id}` | Delete workspace |
| GET | `/workspaces/{id}/members` | List members |
| POST | `/workspaces/{id}/members` | Add member |
| PATCH | `/workspaces/{id}/members/{user_id}` | Update member role |
| DELETE | `/workspaces/{id}/members/{user_id}` | Remove member |

### Projects

| Method | Path | Description |
|--------|------|-------------|
| GET | `/projects?workspace_id={id}` | List projects in workspace |
| POST | `/projects?workspace_id={id}` | Create project |
| GET | `/projects/{id}` | Get project |
| PATCH | `/projects/{id}` | Update project |
| DELETE | `/projects/{id}` | Delete project |
| GET | `/projects/{id}/members` | List members |
| POST | `/projects/{id}/members` | Add member |
| PATCH | `/projects/{id}/members/{user_id}` | Update member role |
| DELETE | `/projects/{id}/members/{user_id}` | Remove member |

### Repositories

| Method | Path | Description |
|--------|------|-------------|
| GET | `/repositories` | List accessible repositories |
| POST | `/repositories` | Create repository connection |
| GET | `/repositories/{id}` | Get repository |
| PATCH | `/repositories/{id}` | Update repository |
| DELETE | `/repositories/{id}` | Delete repository |

### Files

| Method | Path | Description |
|--------|------|-------------|
| GET | `/projects/{project_id}/files/tree` | File tree |
| GET | `/projects/{project_id}/files/content?path={path}` | File content |
| POST | `/projects/{project_id}/files/content` | Write file |
| POST | `/projects/{project_id}/files` | Create file |
| DELETE | `/projects/{project_id}/files` | Delete file |
| GET | `/projects/{project_id}/files/search` | Search files |

### Indexing

| Method | Path | Description |
|--------|------|-------------|
| POST | `/indexing` | Start indexing job |
| GET | `/indexing/jobs/{id}` | Job status |
| GET | `/indexing/search` | Semantic code search |

### Conversations

| Method | Path | Description |
|--------|------|-------------|
| GET | `/conversations?project_id={id}` | List conversations |
| POST | `/conversations` | Create conversation |
| GET | `/conversations/{id}` | Get conversation |
| PATCH | `/conversations/{id}` | Update conversation |
| DELETE | `/conversations/{id}` | Delete conversation |
| GET | `/conversations/{id}/messages` | List messages |
| POST | `/conversations/{id}/messages` | Send message |

### Assistant (AI Chat)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/assistant/chat` | Non-streaming chat |
| POST | `/assistant/chat/stream` | Streaming chat (SSE) |

### Agents

| Method | Path | Description |
|--------|------|-------------|
| POST | `/agents/tasks` | Create agent task |
| GET | `/agents/tasks` | List tasks |
| GET | `/agents/tasks/{id}` | Get task |
| POST | `/agents/tasks/{id}/plan` | Generate plan |
| POST | `/agents/tasks/{id}/approve` | Approve/reject plan |
| GET | `/agents/tasks/{id}/execution` | Get execution |
| GET | `/agents/tasks/{id}/events` | SSE event stream |

### Terminal

| Method | Path | Description |
|--------|------|-------------|
| GET | `/terminal/environments` | List environments |
| POST | `/terminal/environments` | Create environment |
| GET | `/terminal/environments/{id}` | Get environment |
| PATCH | `/terminal/environments/{id}` | Update environment |
| DELETE | `/terminal/environments/{id}` | Delete environment |
| POST | `/terminal/sessions` | Create session |
| GET | `/terminal/sessions` | List sessions |
| GET | `/terminal/sessions/{id}` | Get session |
| DELETE | `/terminal/sessions/{id}` | Close session |
| POST | `/terminal/sessions/{id}/execute` | Execute command |
| POST | `/terminal/sessions/{id}/resize` | Resize terminal |

### Git

| Method | Path | Description |
|--------|------|-------------|
| POST | `/git/clone` | Clone repository |
| GET | `/git/status` | Repository status |
| GET | `/git/diff` | Diff |
| POST | `/git/commit` | Commit |
| POST | `/git/push` | Push |
| POST | `/git/pull` | Pull |
| GET | `/git/branches` | List branches |
| POST | `/git/branches` | Create branch |

### Reviews

| Method | Path | Description |
|--------|------|-------------|
| POST | `/reviews` | Create review request |
| GET | `/reviews` | List review requests |
| GET | `/reviews/{id}` | Get review request |
| POST | `/reviews/{id}/approve` | Approve |
| POST | `/reviews/{id}/merge` | Merge |
| POST | `/reviews/{id}/comments` | Add comment |
| GET | `/reviews/{id}/comments` | List comments |

## WebSocket Events

### Connection

```
WS /api/v1/ws/agents/tasks/{task_id}        # Agent task events
WS /api/v1/ws/terminal/sessions/{id}/stream # Terminal output
WS /api/v1/ws/projects/{project_id}/files   # File changes
```

### Agent Events

```json
{ "type": "task.created", "task": {...} }
{ "type": "task.planning", "task_id": "...", "plan": {...} }
{ "type": "task.approved", "task_id": "..." }
{ "type": "execution.started", "execution_id": "...", "plan_id": "..." }
{ "type": "step.started", "step": {...} }
{ "type": "tool.call", "tool_call": {...} }
{ "type": "tool.result", "tool_call_id": "...", "result": {...} }
{ "type": "step.completed", "step": {...} }
{ "type": "execution.completed", "execution": {...} }
{ "type": "task.completed", "task": {...} }
{ "type": "error", "message": "..." }
```

### Terminal Events

```json
{ "type": "output", "chunk": "..." }
{ "type": "complete", "exit_code": 0, "stdout": "...", "stderr": "...", "duration_ms": 123 }
{ "type": "error", "message": "..." }
```

### File Events

```json
{ "type": "file.created", "path": "...", "content": "..." }
{ "type": "file.updated", "path": "...", "content": "..." }
{ "type": "file.deleted", "path": "..." }
```

## Error Responses

```json
{
  "detail": "Human-readable error message",
  "code": "ERROR_CODE",
  "fields": { "field_name": "validation error" }
}
```

### HTTP Status Codes

- `200` — Success
- `201` — Created
- `204` — No Content
- `400` — Bad Request (validation error)
- `401` — Unauthorized (invalid/expired token)
- `403` — Forbidden (insufficient permissions)
- `404` — Not Found
- `409` — Conflict (duplicate slug, etc.)
- `422` — Unprocessable Entity (validation)
- `429` — Too Many Requests (rate limited)
- `500` — Internal Server Error

## Rate Limiting

- Default: 100 requests per 60 seconds per IP
- Configurable via `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS`
- Response headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `Retry-After`

## Pagination

List endpoints support:
- `page` (default 1)
- `page_size` (default 20, max 100)

Response format:
```json
{
  "items": [...],
  "total": 150,
  "page": 1,
  "page_size": 20,
  "pages": 8
}
```

## OpenAPI Specification

Full OpenAPI 3.0 spec available at:
- Development: `http://localhost:8000/openapi.json`
- Documentation: `http://localhost:8000/docs` (Swagger UI)