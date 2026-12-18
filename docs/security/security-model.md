# Security Model

## Threat Model

| Threat | Mitigation |
|--------|------------|
| Credential theft | Encrypted at rest (Fernet), short-lived JWT, httpOnly cookies |
| SQL injection | SQLAlchemy ORM with parameterized queries |
| XSS | CSP headers, React auto-escaping, no `dangerouslySetInnerHTML` |
| CSRF | SameSite=Strict cookies, JWT in Authorization header |
| Path traversal | `Path.resolve().relative_to(base)` containment checks |
| Shell injection | Command allowlist, shell metacharacter blocking |
| Container escape | Read-only rootfs, dropped caps, no-new-privileges, seccomp |
| Prompt injection | Not yet implemented (Phase 2) |
| Rate abuse | Per-IP token bucket rate limiting |
| Audit gap | Comprehensive audit logging middleware |

## Authentication

### Password Hashing

- **Algorithm**: Argon2id
- **Parameters**: time_cost=3, memory_cost=64MB, parallelism=4
- **Library**: `passlib[argon2]`
- **Verification**: Constant-time comparison

### JWT Tokens

- **Algorithm**: HS256
- **Access Token**: 15 minutes expiry
- **Refresh Token**: 30 days expiry, stored hashed in DB
- **Claims**: `sub` (user_id), `exp`, `iat`, `type` (access/refresh)
- **Secret**: `SECRET_KEY` from environment (min 32 chars)

### MFA (TOTP)

- **Algorithm**: TOTP (RFC 6238), SHA-1, 30s period, 6 digits
- **Secret Storage**: Encrypted at rest via Fernet
- **Recovery Codes**: 8 single-use codes, stored hashed
- **Library**: `pyotp`

### Session Management

- **Table**: `user_sessions`
- **Fields**: id, user_id, user_agent, ip_address, refresh_token_hash, expires_at, revoked_at
- **Revocation**: On logout, password change, admin action
- **Cleanup**: Expired sessions purged periodically

## Authorization

### RBAC Model

```
Organization: owner > admin > member
Workspace:    owner > admin > member
Project:      owner > admin > member > viewer
```

### Enforcement Points

- **Every endpoint**: Validates membership + role for resource
- **Middleware**: `get_current_user` dependency extracts user from JWT
- **Service Layer**: Additional checks before mutations
- **Database**: Foreign keys with CASCADE, but no RLS (app-layer enforcement)

### Resource Access Pattern

```python
# Typical pattern in every endpoint:
result = await db.execute(
    select(Member)
    .join(Resource)
    .where(Resource.id == resource_id)
    .where(Member.user_id == current_user.id)
    .where(Member.role.in_(["owner", "admin"]))  # or appropriate roles
)
if not result.scalar_one_or_none():
    raise HTTPException(403, "Not authorized")
```

## Secret Encryption

### Encryption Service

- **Algorithm**: Fernet (AES-128-GCM via `cryptography.fernet`)
- **Key Derivation**: `encryption_key` (base64) → SHA256 → base64url
- **Key Source**: `ENCRYPTION_KEY` env var (generated: `secrets.token_urlsafe(32)`)

### Encrypted Fields

| Table | Column | Purpose |
|-------|--------|---------|
| users | mfa_secret_encrypted | TOTP secret |
| repositories | credentials_encrypted | OAuth tokens, SSH keys |
| model_providers | api_key_encrypted | Provider API keys |

### API

```python
from app.services.secrets import encrypt_secret, decrypt_secret

encrypted = encrypt_secret(plaintext)  # Returns base64url string
plaintext = decrypt_secret(encrypted)  # Returns str or raises
```

## Execution Sandboxing

### Command Allowlist

Located in `backend/app/services/terminal.py`:

```python
ALLOWED_PREFIXES = [
    "ls", "cat", "head", "tail", "grep", "find", "git",
    "python", "pip", "npm", "node", "cargo", "go",
    "pytest", "jest", "make", "cmake", "docker",
    # ... 50+ allowed commands
]

BLOCKED_PATTERNS = [
    "rm -rf", "dd if=", "mkfs", "fdisk",
    "python -c", "python3 -c", "node -e", "perl -e", "ruby -e",
    # ... shell metacharacters
]
```

### Validation Logic

```python
def check_command_permission(command: str) -> PermissionResult:
    # 1. Parse command into tokens
    # 2. Check base command against ALLOWED_PREFIXES
    # 3. Scan for shell metacharacters (; && || | > < $() `)
    # 4. Check BLOCKED_PATTERNS
    # 5. Return ALLOWED / DENIED / REQUIRES_APPROVAL
```

### Docker Container Hardening

```python
# In DockerManager.create_container():
container = client.containers.run(
    image=image,
    detach=True,
    read_only=True,                    # Read-only rootfs
    security_opt=["no-new-privileges"],
    cap_drop=["ALL"],
    cap_add=[],                        # No capabilities
    pids_limit=100,                    # Process limit
    mem_limit="4g",                    # Memory limit
    cpu_period=100000,
    cpu_quota=200000,                  # 2 CPU cores
    network_mode="none",               # No network (configurable)
    user="1000:1000",                  # Non-root user
    volumes={                          # Workspace mount only
        host_path: {"bind": "/workspace", "mode": "rw"}
    }
)
```

### Missing Hardening (Future)

- [ ] Seccomp profile (default Docker profile)
- [ ] AppArmor profile
- [ ] User namespace mapping
- [ ] Network policy enforcement
- [ ] Image signature verification

## Audit Logging

### Middleware

`backend/app/middleware/audit_logging.py` — `AuditLoggingMiddleware`

### Logged Fields

| Field | Description |
|-------|-------------|
| id | UUID |
| organization_id | Org context |
| user_id | Acting user (from JWT) |
| action | `audit_action` enum (50+ values) |
| resource_type | e.g., "project", "file", "agent_task" |
| resource_id | UUID of affected resource |
| details | JSON context |
| ip_address | Client IP (from headers) |
| user_agent | Browser/client UA |
| created_at | Timestamp |

### Actions Logged

- Authentication: LOGIN, LOGOUT, MFA_SETUP, MFA_VERIFY, PASSWORD_RESET
- CRUD: CREATE, UPDATE, DELETE for all resources
- Execution: EXECUTE_COMMAND, AGENT_TASK_START, AGENT_TASK_COMPLETE, AGENT_TOOL_CALL
- Files: FILE_READ, FILE_WRITE, FILE_DELETE
- Git: GIT_CLONE, GIT_COMMIT, GIT_PUSH, GIT_PULL
- System: HEALTH_CHECK, CONFIG_CHANGE

### Retention

- No automated cleanup (append-only)
- Admin can export/purge via CLI (future)

## Network Security

### Reverse Proxy (Nginx/Caddy)

- TLS termination (Let's Encrypt or custom certs)
- Rate limiting (redundant with app-layer)
- Security headers (duplicate of app middleware)
- Static file serving (frontend assets)

### Internal Network

- Docker Compose network isolates all services
- Only `nginx` exposes ports 80/443
- `backend` accessible only via nginx
- `postgres`, `redis`, `minio` internal only
- Execution workers on separate network (future)

### CORS

```python
# backend/app/main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,  # Specific domains only
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
```

## Input Validation

- **Pydantic v2**: All request/response models validated
- **Path Containment**: `resolve().relative_to(base)` for all file operations
- **Command Validation**: Allowlist + metacharacter blocking
- **UUID Validation**: FastAPI path parameter type coercion
- **Size Limits**: File upload limits (configurable)

## Security Headers

`backend/app/middleware/security_headers.py` — `SecurityHeadersMiddleware`

| Header | Value |
|--------|-------|
| X-Frame-Options | DENY |
| X-Content-Type-Options | nosniff |
| X-XSS-Protection | 1; mode=block |
| Referrer-Policy | strict-origin-when-cross-origin |
| Content-Security-Policy | `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self' ws: wss:` |
| Strict-Transport-Security | max-age=31536000; includeSubDomains (HTTPS only) |

## Environment Separation

| Env | Config |
|-----|--------|
| Development | DEBUG=true, SQLite/test DB, no TLS, relaxed CORS |
| Staging | DEBUG=false, PostgreSQL, TLS, production CORS |
| Production | DEBUG=false, PostgreSQL, TLS, strict CORS, secrets in vault |

### Required Environment Variables

```bash
# Secrets (never in code, never in repo)
SECRET_KEY=           # 32+ chars, JWT signing
ENCRYPTION_KEY=       # 32+ chars, Fernet key derivation
DATABASE_URL=         # postgresql+asyncpg://user:pass@host:5432/db
REDIS_URL=            # redis://host:6379/0

# Optional
S3_ENDPOINT=          # MinIO/S3 for artifacts
S3_ACCESS_KEY=
S3_SECRET_KEY=
S3_BUCKET=
S3_USE_SSL=false

# AI Providers
OPENAI_API_KEY=       # Or provider-specific keys
```

## Known Gaps (Phase 2+)

1. **Prompt Injection Defense** — No instruction hierarchy, delimiter isolation, or schema validation for agent tool calls
2. **Distributed Rate Limiting** — In-memory only, not Redis-backed
3. **Seccomp/AppArmor** — Not configured for execution containers
4. **Image Verification** — No signature/checksum validation
5. **Secret Rotation** — No automated key rotation
6. **WAF** — No application firewall layer
7. **Vulnerability Scanning** — No dependency scanning pipeline