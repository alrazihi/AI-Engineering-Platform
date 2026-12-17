# AI Engineering Platform - Security Model

## 1. Security Principles

### Defense in Depth
- Multiple layers of security controls
- No single point of failure
- Fail-secure defaults

### Zero Trust Architecture
- Never trust, always verify
- Least privilege access
- Continuous verification
- Micro-segmentation

### Secure by Default
- Secure configurations out of the box
- Opt-in for risky features
- Explicit approval for sensitive operations

## 2. Authentication & Authorization

### 2.1 Authentication

#### JWT Token Strategy
```
Access Token:  15 minutes (short-lived, stateless)
Refresh Token: 30 days (long-lived, stored in DB with rotation)
```

#### Token Storage
- **Access Token**: In memory (React state), never in localStorage/cookies
- **Refresh Token**: HttpOnly, Secure, SameSite=Strict cookie
- **CSRF Protection**: Double-submit cookie pattern for state-changing operations

#### Password Security
- **Hashing**: Argon2id (memory-hard, resistant to GPU attacks)
- **Parameters**: memory=64MB, iterations=3, parallelism=4
- **Minimum Length**: 12 characters
- **Breach Checking**: Check against HaveIBeenPwned API (k-anonymity)

#### Multi-Factor Authentication (MFA)
- **TOTP**: RFC 6238 compliant (Google Authenticator, Authy, etc.)
- **Recovery Codes**: 10 single-use codes, stored hashed
- **Enforcement**: Optional for users, mandatory for admins

#### OAuth2 Providers
- **Supported**: GitHub, GitLab, Google
- **PKCE**: Required for all OAuth flows
- **State Parameter**: Cryptographically random, validated on callback
- **Account Linking**: Allow linking multiple providers to one account

### 2.2 Authorization Model

#### Hierarchical RBAC
```
Organization (Owner, Admin, Member, Viewer)
    └── Workspace (Owner, Admin, Member, Viewer)
        └── Project (Owner, Admin, Developer, Viewer)
```

#### Permission Matrix

| Action | Org Owner | Org Admin | Org Member | Org Viewer | Workspace Owner | Workspace Admin | Workspace Member | Workspace Viewer | Project Owner | Project Admin | Project Developer | Project Viewer |
|--------|-----------|-----------|------------|------------|-----------------|-----------------|------------------|------------------|---------------|---------------|-------------------|----------------|
| Manage Organization | ✓ | ✓ | ✗ | ✗ | - | - | - | - | - | - | - | - |
| Manage Workspaces | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | - | - | - | - |
| Manage Projects | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ |
| Manage Repositories | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ |
| Invite Members | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Delete Resources | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| View Audit Logs | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Manage Providers | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Execute Agents | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ |
| Approve Tools | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Run Terminal | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ |
| Push to Git | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ |
| Create PRs | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ | ✓ | ✓ | ✓* | ✗ |
| Merge PRs | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |

* = Only for projects they are members of

#### Permission Checks
- **Backend**: Every API endpoint validates permissions
- **Frontend**: UI elements hidden based on permissions (defense in depth)
- **WebSocket**: Connection authenticated, permissions checked per message

## 3. Data Protection

### 3.1 Encryption at Rest

#### Database
- **PostgreSQL**: Transparent Data Encryption (TDE) via filesystem encryption (LUKS) or cloud provider encryption
- **Sensitive Columns**: Application-level envelope encryption for API keys, tokens, credentials
  - DEK (Data Encryption Key): AES-256-GCM, per-field
  - KEK (Key Encryption Key): AES-256, stored in HSM or cloud KMS
  - Rotation: Annual KEK rotation, DEK re-encryption on access

#### Object Storage (MinIO/S3)
- **SSE-S3**: Server-side encryption with S3-managed keys
- **SSE-KMS**: Optional customer-managed keys
- **Bucket Policies**: Deny unencrypted puts

#### Redis
- **TLS**: Required for all connections
- **Auth**: Required (ACL users with limited permissions)

### 3.2 Encryption in Transit

- **TLS 1.3**: Minimum for all external connections
- **mTLS**: Between internal services (future)
- **Certificate Management**: Automated via cert-manager (Let's Encrypt) or cloud provider

### 3.3 Key Management

```
Master Key (HSM/Cloud KMS)
    └── KEK (Key Encryption Key) - per environment
        └── DEK (Data Encryption Key) - per sensitive field
            └── Encrypted Data
```

- **Key Rotation**: Automated annual rotation
- **Key Access**: Audited, requires approval
- **Backup**: Encrypted key backups in separate region

## 4. Execution Environment Security

### 4.1 Container Isolation

#### Docker Security
```
Host Kernel
    └── gVisor / Kata Containers (sandbox)
        └── User Container (unprivileged)
            ├── Read-only root filesystem
            ├── No NEW privileges
            ├── Dropped capabilities (ALL)
            ├── Seccomp profile (default + custom)
            ├── AppArmor/SELinux profile
            ├── User namespace mapping (rootless)
            ├── PID namespace isolation
            ├── Network namespace (none or bridge)
            ├── IPC namespace isolation
            ├── UTS namespace isolation
            ├── Cgroup v2 limits (CPU, memory, pids, IO)
            └── No host devices
```

#### Resource Limits
| Resource | Default | Max | Enforcement |
|----------|---------|-----|-------------|
| CPU | 2 cores | 8 cores | Cgroups |
| Memory | 4 GB | 32 GB | Cgroups + OOM killer |
| Disk | 10 GB | 100 GB | OverlayFS quota |
| PIDs | 512 | 4096 | Cgroups |
| Network | Disabled | Bridge | Network namespace |
| Execution Time | 5 min | 60 min | Timeout + kill |

#### Filesystem
- **Base Image**: Distroless or minimal (Alpine/Debian slim)
- **Workspace**: Overlay mount with copy-on-write
- **Secrets**: Injected via tmpfs, never written to disk
- **Cleanup**: Automatic on container stop (ephemeral)

### 4.2 Command Execution Security

#### Allowlist Approach
```yaml
# Allowed commands (exact match or prefix)
allowed_commands:
  - "git *"
  - "npm *"
  - "python *"
  - "pip *"
  - "pytest *"
  - "node *"
  - "npm run *"
  - "make *"
  - "cargo *"
  - "go *"
  - "ls *"
  - "cat *"
  - "grep *"
  - "find *"
  - "mkdir *"
  - "rm -rf *"  # Requires explicit approval
  - "docker *"  # Requires admin approval
  - "kubectl *" # Requires admin approval
```

#### Approval Gates
- **Auto-approve**: Read-only commands (ls, cat, grep, git status, git diff)
- **User-approve**: Write commands (git commit, npm install, file writes)
- **Admin-approve**: Destructive/system commands (rm -rf, docker, kubectl, sudo)

#### Injection Prevention
- **No Shell**: Commands executed directly (execve), not through shell
- **Argument Array**: Parameters passed as array, not string
- **Input Validation**: All parameters validated against schemas
- **Output Sanitization**: Terminal output escaped for XSS prevention

### 4.3 Network Security

- **Default**: No network access (network=none)
- **Opt-in**: Bridge network for package installation
- **Egress Control**: Egress firewall rules (future)
- **No Host Access**: Containers cannot reach host services

## 5. AI/LLM Security

### 5.1 Prompt Injection Protection

#### Instruction Hierarchy
```
1. System Instructions (highest priority)
2. User Instructions
3. Retrieved Context (code, docs, errors)
4. Tool Results
```

#### Defense Strategies
- **Structured Output**: Enforce JSON schema for tool calls
- **Context Sanitization**: Strip potential instructions from retrieved code
- **Delimiter Tokens**: Use special tokens to separate instruction types
- **Output Validation**: Validate all tool outputs against schemas
- **Rate Limiting**: Per-user, per-project token limits

#### Retrieval Safety
- **Code Sanitization**: Remove comments that look like instructions
- **Size Limits**: Max context tokens per request
- **Relevance Filtering**: Only include semantically relevant code

### 5.2 Provider Security

#### API Key Management
- **Encryption**: Envelope encryption at rest
- **Rotation**: Support for key rotation without downtime
- **Scoping**: Per-organization, per-project keys
- **Audit**: All key access logged

#### Request/Response Handling
- **Timeouts**: 60s default, configurable
- **Retries**: Exponential backoff, max 3 retries
- **Circuit Breaker**: Fail fast on repeated errors
- **Logging**: Request/response metadata (no content)

### 5.3 Data Privacy

- **No Training**: Opt-out of provider training data (where supported)
- **Data Residency**: Provider selection by region
- **Local Models**: Support for on-premise/local inference
- **PII Detection**: Scan prompts/responses for secrets (future)

## 6. Git & Repository Security

### 6.1 Credential Management

- **Git Credentials**: Encrypted at rest, injected via credential helper
- **SSH Keys**: Generated per-repository, stored encrypted
- **Token Rotation**: Automatic for OAuth installations
- **Scope Limitation**: Minimum required permissions

### 6.2 Repository Operations

- **Shallow Clones**: Default depth=1, full history on demand
- **Submodule Control**: Disabled by default, opt-in
- **Hook Validation**: Pre-receive hooks validated
- **Large File Handling**: Git LFS support, size limits

### 6.3 Supply Chain

- **Dependency Scanning**: Integrated in agent workflows
- **SBOM Generation**: CycloneDX format
- **Signature Verification**: Commit signing (GPG/SSH)
- **Provenance**: Build attestation (future)

## 7. Audit & Compliance

### 7.1 Audit Logging

#### Events Logged
- All authentication events (login, logout, MFA, password change)
- All authorization changes (role assignments, permission grants)
- All resource mutations (create, update, delete)
- All agent executions (task, steps, tool calls, approvals)
- All git operations (commit, push, pull, merge, PR actions)
- All provider configurations
- All admin actions

#### Log Format
```json
{
  "timestamp": "2026-12-17T12:00:00Z",
  "event_id": "uuid",
  "action": "agent_tool_approve",
  "actor": {
    "type": "user",
    "id": "uuid",
    "email": "user@example.com"
  },
  "resource": {
    "type": "agent_tool_call",
    "id": "uuid",
    "project_id": "uuid"
  },
  "details": {
    "tool": "file_write",
    "path": "src/main.py"
  },
  "ip_address": "192.0.2.1",
  "user_agent": "Mozilla/5.0...",
  "success": true,
  "correlation_id": "uuid"
}
```

#### Log Integrity
- **Immutable**: Append-only, never modified
- **Signed**: Cryptographic hash chain (future)
- **Retention**: 7 years minimum
- **Export**: SIEM integration (JSON Lines, syslog)

### 7.2 Compliance

#### Standards
- **SOC 2 Type II**: Controls for security, availability, confidentiality
- **GDPR**: Data subject rights, DPA, breach notification
- **ISO 27001**: Information security management

#### Data Subject Rights
- **Access**: Export all user data
- **Rectification**: Update incorrect data
- **Erasure**: Delete account and data (with legal hold exceptions)
- **Portability**: Machine-readable export
- **Restriction**: Limit processing

## 8. Incident Response

### 8.1 Security Events

| Severity | Examples | Response Time | Escalation |
|----------|----------|---------------|------------|
| Critical | Active breach, RCE, data exfiltration | 15 min | CISO, Legal, Authorities |
| High | Auth bypass, privilege escalation, DoS | 1 hour | Security Lead, Engineering Lead |
| Medium | Info disclosure, config error, failed attacks | 4 hours | On-call Engineer |
| Low | Anomalous activity, policy violation | 24 hours | Daily Review |

### 8.2 Forensics

- **Immutable Logs**: Audit logs, access logs, application logs
- **Database Snapshots**: Point-in-time recovery
- **Container Images**: Signed, scanned, reproducible
- **Network Captures**: On-demand (future)

## 9. Secure Development Lifecycle

### 9.1 Code Security

- **SAST**: Bandit, Semgrep, SonarQube in CI
- **DAST**: OWASP ZAP in staging
- **SCA**: Dependabot, Trivy for dependencies
- **Secrets Detection**: TruffleHog, git-secrets in pre-commit
- **Container Scanning**: Trivy, Grype for images

### 9.2 Security Testing

- **Penetration Testing**: Annual third-party, quarterly internal
- **Bug Bounty**: Public program (future)
- **Red Team**: Annual exercise
- **Threat Modeling**: Per feature (STRIDE)

### 9.3 Dependencies

- **Pinning**: Exact versions in lockfiles
- **Updates**: Automated PRs for security patches
- **Review**: Manual approval for major updates
- **License**: Compliance checking

## 10. Infrastructure Security

### 10.1 Network

- **VPC**: Private subnets for databases, Redis
- **WAF**: Cloudflare or AWS WAF for API
- **DDoS Protection**: Cloud provider managed
- **Private Links**: Database, Redis, object storage

### 10.2 Compute

- **Kubernetes**: RBAC, Network Policies, Pod Security Standards
- **Node Hardening**: CIS benchmarks, minimal OS
- **Image Security**: Signed, scanned, distroless
- **Runtime Security**: Falco (future)

### 10.3 Secrets Management

- **External Secrets Operator**: Sync from Vault/Secrets Manager
- **No Secrets in Git**: Pre-commit hooks, CI checks
- **Rotation**: Automated for cloud credentials

## 11. Security Checklist for Features

Before merging any feature:
- [ ] Threat model completed
- [ ] Authentication required
- [ ] Authorization checked
- [ ] Input validation implemented
- [ ] Output encoding implemented
- [ ] Sensitive data encrypted
- [ ] Audit logging added
- [ ] Rate limiting configured
- [ ] Error handling doesn't leak info
- [ ] Security tests pass
- [ ] Dependencies scanned
- [ ] Documentation updated

## 12. Contact

Security issues: security@ai-platform.local
PGP Key: Available on keyserver
Response SLA: 24 hours acknowledgment, 72 hours triage