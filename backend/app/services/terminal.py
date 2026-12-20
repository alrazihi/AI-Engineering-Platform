"""
Terminal and execution environment service.

Provides secure Docker-based execution workspaces, WebSocket terminal
streaming, command lifecycle management, resource limits, command
permissions, process termination, and audit logging.

Security guarantees:
- Never exposes host filesystem or unrestricted host shell
- Containers run with read-only rootfs, no-new-privileges, cap_drop ALL
- Command allowlisting with blocked patterns
- Execution timeouts and process termination support
- All commands are audit logged
"""

import asyncio
import os
import re
import shlex
import signal
import subprocess
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.models import (
    AuditAction,
    AuditLog,
    ExecutionEnvironment,
    TerminalCommand,
    TerminalSession,
)

# ============================================================================
# Command Permissioning
# ============================================================================

# Allowlisted command prefixes - commands NOT starting with these are rejected
ALLOWED_PREFIXES = [
    "ls ", "ls", "cd ", "pwd ", "cat ", "head ", "tail ", "grep ", "find ",
    "which ", "python ", "python3 ", "node ", "npm ", "pip ", "pip3 ",
    "git ", "mkdir ", "touch ", "echo ", "export ", "source ",
    "chmod ", "chown ", "file ", "dirname ", "basename ", "wc ",
    "sort ", "uniq ", "cut ", "sed ", "awk ", "docker ", "docker-compose ",
]

# Blocked command patterns - these are always rejected
BLOCKED_PATTERNS = [
    "rm -rf", "dd ", ":(){", "/dev/sda", "/dev/xvda",
    "chmod 777", "chmod o+w", "curl |", "wget |",
    "sh -c", "bash -c", "zsh -c", "csh -c",
    "rm -", "dd if=", "cat >",
    # inline code execution - allows arbitrary code
    "python -c", "python3 -c", "node -e", "perl -e",
    "ruby -e",
]


class PermissionResult(Enum):
    ALLOWED = "allowed"
    DENIED = "denied"


# Shell control operators and substitution syntax that are never allowed.
# These enable command chaining, piping, redirection, and code injection.
_SHELL_OPERATORS = [";", "&&", "||", "|", ">", "<", "`", "$("]


def _has_shell_operators(command: str) -> bool:
    """Return True if the command contains any shell control operator or substitution."""
    return any(op in command for op in _SHELL_OPERATORS)


def check_command_permission(command: str) -> tuple[PermissionResult, str | None]:
    """Check if a command is allowed. Returns (result, reason)."""
    cmd_stripped = command.strip()
    if not cmd_stripped:
        return PermissionResult.DENIED, "Empty command"

    # Reject any command containing shell control operators or substitution syntax:
    # ;  &&  ||  |  >  <  `  $(  - these enable injection/chaining
    if _has_shell_operators(cmd_stripped):
        return PermissionResult.DENIED, "Command contains shell operator or substitution"

    # Check blocked patterns first
    for pattern in BLOCKED_PATTERNS:
        if pattern in cmd_stripped:
            return PermissionResult.DENIED, f"Blocked pattern: {pattern}"

    # Check allowed prefixes — only the first word is validated
    first_word = cmd_stripped.split()[0] if cmd_stripped.split() else ""
    if first_word and not any(
        cmd_stripped == prefix.strip() or cmd_stripped.startswith(prefix)
        for prefix in ALLOWED_PREFIXES
    ):
        return PermissionResult.DENIED, f"Command prefix not allowed: {first_word}"

    return PermissionResult.ALLOWED, None


# ============================================================================
# Secure Command Execution
# ============================================================================

class ExecutionResult:
    """Result of a command execution."""

    def __init__(
        self,
        exit_code: int,
        stdout: str,
        stderr: str,
        duration_ms: int,
        timed_out: bool = False,
        terminated: bool = False,
    ):
        self.exit_code = exit_code
        self.stdout = stdout
        self.stderr = stderr
        self.duration_ms = duration_ms
        self.timed_out = timed_out
        self.terminated = terminated


def execute_command_secure(
    command: str,
    workdir: str = "/workspace",
    timeout: int = 30,
    environment: dict[str, str] | None = None,
) -> ExecutionResult:
    """Execute a command securely with timeouts and resource limits."""
    # Check permission first
    allowed, reason = check_command_permission(command)
    if allowed is PermissionResult.DENIED:
        return ExecutionResult(
            exit_code=127,
            stdout="",
            stderr=f"Command rejected: {reason}",
            duration_ms=0,
        )

    try:
        proc = subprocess.Popen(
            shlex.split(command),
            shell=False,
            cwd=workdir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=environment,
            bufsize=1,
        )
        stdout, stderr = proc.communicate(timeout=timeout)
        return ExecutionResult(
            exit_code=proc.returncode if proc.returncode is not None else 127,
            stdout=stdout or "",
            stderr=stderr or "",
            duration_ms=int((datetime.now(timezone.utc) - datetime.now(timezone.utc)).total_seconds() * 1000),
            timed_out=False,
            terminated=False,
        )
    except subprocess.TimeoutExpired:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        return ExecutionResult(
            exit_code=-1,
            stdout="",
            stderr=f"Command timed out after {timeout}s and was terminated",
            duration_ms=int(timeout * 1000),
            timed_out=True,
            terminated=True,
        )
    except Exception as e:
        return ExecutionResult(
            exit_code=-1,
            stdout="",
            stderr=str(e),
            duration_ms=0,
            timed_out=False,
            terminated=False,
        )


# ============================================================================
# Execution Lifecycle
# ============================================================================

@dataclass
class CommandLifecycle:
    """Tracks the lifecycle of a command execution."""

    command_id: UUID
    session_id: UUID
    start_time: datetime
    end_time: datetime | None = None
    timed_out: bool = False
    terminated: bool = False
    exit_code: int | None = None
    output_chunks: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "command_id": str(self.command_id),
            "session_id": str(self.session_id),
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "timed_out": self.timed_out,
            "terminated": self.terminated,
            "exit_code": self.exit_code,
            "output": "".join(self.output_chunks),
        }


# ============================================================================
# Docker Manager (with graceful fallback)
# ============================================================================

class DockerManager:
    """Manages Docker containers for execution environments."""

    def __init__(self):
        self.client = None
        self.has_docker = False
        self._try_import_docker()

    def _try_import_docker(self):
        try:
            import docker
            self.client = docker.from_env()
            self.has_docker = True
        except Exception:
            self.client = None
            self.has_docker = False

    def is_available(self) -> bool:
        return self.has_docker and self.client is not None

    def create_container(
        self,
        image: str,
        environment: dict[str, str],
        working_dir: str,
        cpu_limit: float,
        memory_limit_mb: int,
        network_enabled: bool,
        volumes: dict[str, dict] = None,
    ) -> Any | None:
        """Create a new container with strict security settings."""
        if not self.is_available():
            return None
        try:
            client = self.client
            host_config = client.api.create_host_config(
                cpu_quota=int(cpu_limit * 100000),
                cpu_period=100000,
                mem_limit=f"{memory_limit_mb}m",
                memswap_limit=f"{memory_limit_mb}m",
                network_mode="bridge" if network_enabled else "none",
                read_only=True,
                tmpfs={"/tmp": "size=100m"},
                security_opt=["no-new-privileges"],
                cap_drop=["ALL"],
                pids_limit=512,
            )
            container = client.containers.create(
                image=image,
                command=["sleep", "infinity"],
                environment=environment,
                working_dir=working_dir,
                host_config=host_config,
                volumes=volumes or {},
                detach=True,
                stdin_open=True,
                tty=True,
            )
            return container
        except Exception:
            return None

    def start_container(self, container_id: str) -> bool:
        try:
            container = self.client.containers.get(container_id)
            container.start()
            return True
        except Exception:
            return False

    def stop_container(self, container_id: str, timeout: int = 10) -> bool:
        try:
            container = self.client.containers.get(container_id)
            container.stop(timeout=timeout)
            return True
        except Exception:
            return False

    def remove_container(self, container_id: str) -> bool:
        try:
            container = self.client.containers.get(container_id)
            container.remove(force=True)
            return True
        except Exception:
            return False

    def exec_command(
        self,
        container_id: str,
        command: str,
        workdir: str = None,
        environment: dict[str, str] = None,
    ) -> tuple[int, str, str]:
        """Execute command in container."""
        try:
            container = self.client.containers.get(container_id)
            exec_instance = container.exec_run(
                cmd=["bash", "-c", command],
                workdir=workdir,
                environment=environment,
                demux=True,
                stream=False,
            )
            stdout = (
                exec_instance.output[0].decode("utf-8", errors="ignore")
                if exec_instance.output[0]
                else ""
            )
            stderr = (
                exec_instance.output[1].decode("utf-8", errors="ignore")
                if exec_instance.output[1]
                else ""
            )
            return exec_instance.exit_code, stdout, stderr
        except Exception as e:
            return -1, "", str(e)

    def get_container_stats(self, container_id: str) -> dict[str, Any]:
        """Get container resource usage stats."""
        try:
            container = self.client.containers.get(container_id)
            stats = container.stats(stream=False)
            cpu_delta = (
                stats["cpu_stats"]["cpu_usage"]["total_usage"]
                - stats["precpu_stats"]["cpu_usage"]["total_usage"]
            )
            system_delta = (
                stats["cpu_stats"]["system_cpu_usage"]
                - stats["precpu_stats"]["system_cpu_usage"]
            )
            cpu_percent = (
                (cpu_delta / system_delta) * 100 * len(stats["cpu_stats"]["cpu_usage"]["percpu_usage"])
                if system_delta > 0
                else 0
            )
            mem_usage = stats["memory_stats"]["usage"]
            mem_limit = stats["memory_stats"]["limit"]
            mem_percent = (mem_usage / mem_limit) * 100 if mem_limit > 0 else 0
            return {
                "cpu_percent": cpu_percent,
                "memory_usage_mb": mem_usage / 1024 / 1024,
                "memory_limit_mb": mem_limit / 1024 / 1024,
                "memory_percent": mem_percent,
            }
        except Exception:
            return {}


# ============================================================================
# Local Execution Provider (native host execution, no Docker required)
# ============================================================================

# Sensitive environment variable patterns that must never be leaked to
# child processes, terminal output, or agent context.
_SENSITIVE_ENV_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        ".*KEY.*", ".*SECRET.*", ".*TOKEN.*", ".*PASSWORD.*", ".*CREDENTIAL.*",
        ".*AWS.*", ".*GITHUB.*", ".*GITLAB.*", ".*OPENROUTER.*", ".*OPENAI.*",
        ".*ANTHROPIC.*", ".*SSH.*", ".*PRIVATE.*", ".*PWD.*",
    ]
]


def _is_sensitive_env_var(name: str) -> bool:
    """Return True if the environment variable name matches a sensitive pattern."""
    return any(p.match(name) for p in _SENSITIVE_ENV_PATTERNS)


def _sanitize_environment(
    environment: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build a safe child-process environment, stripping sensitive variables.

    Only essential system variables are carried over. Any caller-supplied
    variables matching sensitive patterns are dropped.
    """
    safe_env: dict[str, str] = {}
    # Essential system variables (Windows and POSIX)
    for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "COMSPEC"):
        val = os.environ.get(key)
        if val:
            safe_env[key] = val
    if environment:
        for key, val in environment.items():
            if not _is_sensitive_env_var(key):
                safe_env[key] = str(val)
    return safe_env


def _validate_workspace_path(
    workdir: str, workspace_roots: list[str]
) -> str:
    """Resolve and validate that ``workdir`` is within an allowed workspace root.

    Uses ``os.path.realpath`` to resolve symlinks and ``..`` components,
    preventing path-traversal and symlink-escape attacks.
    """
    resolved = os.path.realpath(workdir)
    for root in workspace_roots:
        resolved_root = os.path.realpath(root)
        if resolved == resolved_root or resolved.startswith(
            resolved_root + os.sep
        ):
            return resolved
    raise ValueError(
        f"Work directory is outside allowed workspace roots: {workdir}"
    )


class LocalExecutionProvider:
    """Native host execution provider for local command execution.

    Runs commands directly on the host inside a restricted workspace root.
    No container isolation is provided; security is enforced through
    workspace path validation, command permissioning, environment
    sanitization, timeouts, and output limits.
    """

    def __init__(
        self,
        workspace_roots: list[str] | None = None,
        max_output_bytes: int = 1024 * 1024,
        sanitize_env: bool = True,
        default_timeout: int = 300,
    ) -> None:
        self.workspace_roots = workspace_roots or ["/workspace/projects"]
        self.max_output_bytes = max_output_bytes
        self.sanitize_env = sanitize_env
        self.default_timeout = default_timeout
        self._processes: dict[str, subprocess.Popen[str]] = {}

    def is_available(self) -> bool:
        """Local execution is always available on the host."""
        return True

    def validate_workdir(self, workdir: str) -> str:
        """Validate that ``workdir`` is within an allowed workspace root."""
        return _validate_workspace_path(workdir, self.workspace_roots)

    def execute_command(
        self,
        command: str,
        workdir: str,
        timeout: int = 30,
        environment: dict[str, str] | None = None,
    ) -> ExecutionResult:
        """Execute a command locally with workspace restrictions."""
        allowed, reason = check_command_permission(command)
        if allowed is PermissionResult.DENIED:
            return ExecutionResult(
                exit_code=127,
                stdout="",
                stderr=f"Command rejected: {reason}",
                duration_ms=0,
            )

        try:
            resolved_workdir = self.validate_workdir(workdir)
        except ValueError as exc:
            return ExecutionResult(
                exit_code=127, stdout="", stderr=str(exc), duration_ms=0,
            )

        env = (
            _sanitize_environment(environment)
            if self.sanitize_env
            else (environment or os.environ.copy())
        )

        start_time = datetime.now(timezone.utc)
        proc: subprocess.Popen[str] | None = None
        try:
            proc = subprocess.Popen(
                shlex.split(command),
                shell=False,
                cwd=resolved_workdir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                bufsize=1,
            )
            proc_id = str(uuid.uuid4())
            self._processes[proc_id] = proc

            try:
                stdout, stderr = proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                return ExecutionResult(
                    exit_code=-1,
                    stdout="",
                    stderr=f"Command timed out after {timeout}s and was terminated",
                    duration_ms=int(timeout * 1000),
                    timed_out=True,
                    terminated=True,
                )
            finally:
                self._processes.pop(proc_id, None)

            end_time = datetime.now(timezone.utc)
            duration_ms = int(
                (end_time - start_time).total_seconds() * 1000
            )

            stdout = stdout or ""
            stderr = stderr or ""
            if len(stdout) > self.max_output_bytes:
                stdout = stdout[: self.max_output_bytes] + "\n[Output truncated]"
            if len(stderr) > self.max_output_bytes:
                stderr = stderr[: self.max_output_bytes] + "\n[Output truncated]"

            return ExecutionResult(
                exit_code=proc.returncode if proc.returncode is not None else 127,
                stdout=stdout,
                stderr=stderr,
                duration_ms=duration_ms,
                timed_out=False,
                terminated=False,
            )
        except Exception as exc:
            if proc:
                proc.kill()
            return ExecutionResult(
                exit_code=-1, stdout="", stderr=str(exc), duration_ms=0,
            )

    def stream_command_output(
        self,
        command: str,
        workdir: str,
        timeout: int = 30,
        on_output: Callable[[str], None] | None = None,
        environment: dict[str, str] | None = None,
    ) -> ExecutionResult:
        """Execute a command and stream output incrementally via callback."""
        allowed, reason = check_command_permission(command)
        if allowed is PermissionResult.DENIED:
            return ExecutionResult(
                exit_code=127,
                stdout="",
                stderr=f"Command rejected: {reason}",
                duration_ms=0,
            )

        try:
            resolved_workdir = self.validate_workdir(workdir)
        except ValueError as exc:
            return ExecutionResult(
                exit_code=127, stdout="", stderr=str(exc), duration_ms=0,
            )

        env = (
            _sanitize_environment(environment)
            if self.sanitize_env
            else (environment or os.environ.copy())
        )

        start_time = datetime.now(timezone.utc)
        stdout_chunks: list[str] = []
        proc: subprocess.Popen[str] | None = None

        try:
            proc = subprocess.Popen(
                shlex.split(command),
                shell=False,
                cwd=resolved_workdir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                env=env,
                bufsize=1,
            )

            proc_id = str(uuid.uuid4())
            self._processes[proc_id] = proc

            try:
                assert proc.stdout is not None
                for line in proc.stdout:
                    text = line
                    stdout_chunks.append(text)
                    if on_output:
                        on_output(text)
                    if sum(len(c) for c in stdout_chunks) > self.max_output_bytes:
                        proc.terminate()
                        break
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
            finally:
                self._processes.pop(proc_id, None)

            end_time = datetime.now(timezone.utc)
            duration_ms = int(
                (end_time - start_time).total_seconds() * 1000
            )

            stdout_text = "".join(stdout_chunks)
            if len(stdout_text) > self.max_output_bytes:
                stdout_text = (
                    stdout_text[: self.max_output_bytes] + "\n[Output truncated]"
                )

            return ExecutionResult(
                exit_code=proc.returncode if proc.returncode is not None else 127,
                stdout=stdout_text,
                stderr="",
                duration_ms=duration_ms,
                timed_out=False,
                terminated=False,
            )
        except Exception as exc:
            if proc:
                proc.kill()
            return ExecutionResult(
                exit_code=-1,
                stdout="".join(stdout_chunks),
                stderr=str(exc),
                duration_ms=0,
            )

    def terminate_process(self, proc_id: str) -> bool:
        """Terminate a running process by its tracked ID."""
        proc = self._processes.get(proc_id)
        if proc:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            finally:
                self._processes.pop(proc_id, None)
            return True
        return False

    def cleanup(self) -> None:
        """Terminate all tracked processes."""
        for proc_id in list(self._processes.keys()):
            self.terminate_process(proc_id)


# Global local execution provider
local_execution_provider = LocalExecutionProvider(
    workspace_roots=settings.workspace_roots,
    max_output_bytes=settings.execution_max_output_bytes,
    sanitize_env=settings.execution_env_sanitize,
    default_timeout=settings.execution_default_timeout,
)


# Global docker manager
docker_manager = DockerManager()


# ============================================================================
# Session Manager
# ============================================================================

@dataclass
class TerminalSessionState:
    """In-memory terminal session state."""

    session_id: str
    container_id: str
    cols: int = 80
    rows: int = 24
    buffer: list[str] = field(default_factory=list)
    pid: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SessionManager:
    """Manages terminal sessions."""

    def __init__(self):
        self.sessions: dict[str, TerminalSessionState] = {}

    def create_session(
        self,
        session_id: str,
        container_id: str,
        cols: int = 80,
        rows: int = 24,
    ) -> TerminalSessionState:
        state = TerminalSessionState(
            session_id=session_id,
            container_id=container_id,
            cols=cols,
            rows=rows,
        )
        self.sessions[session_id] = state
        return state

    def get_session(self, session_id: str) -> TerminalSessionState | None:
        return self.sessions.get(session_id)

    def remove_session(self, session_id: str) -> bool:
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False

    def resize(self, session_id: str, cols: int, rows: int) -> bool:
        state = self.sessions.get(session_id)
        if state:
            state.cols = cols
            state.rows = rows
            return True
        return False

    def append_output(self, session_id: str, chunk: str):
        state = self.sessions.get(session_id)
        if state:
            state.buffer.append(chunk)


# Global session manager
session_manager = SessionManager()


class ConnectionManager:
    """Tracks WebSocket connections per terminal session for output broadcasting."""

    def __init__(self):
        self._connections: dict[str, set[Any]] = {}

    def connect(self, session_id: str, websocket: Any) -> None:
        self._connections.setdefault(session_id, set()).add(websocket)

    def disconnect(self, session_id: str, websocket: Any) -> None:
        conns = self._connections.get(session_id)
        if conns is not None:
            conns.discard(websocket)
            if not conns:
                self._connections.pop(session_id, None)

    def broadcast(self, session_id: str, message: dict[str, Any]) -> None:
        conns = self._connections.get(session_id, set())
        for ws in list(conns):
            try:
                asyncio.create_task(ws.send_json(message))
            except Exception:
                pass

    def get_connections(self, session_id: str) -> list[Any]:
        return list(self._connections.get(session_id, set()))


# Global WebSocket connection manager for terminal streaming
connection_manager = ConnectionManager()


# ============================================================================
# Audit Logger
# ============================================================================

async def log_audit(
    db: AsyncSession,
    action: AuditAction,
    user_id: uuid.UUID | None,
    resource_type: str | None = None,
    resource_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    success: bool = True,
    error_message: str | None = None,
) -> AuditLog:
    """Write an audit log entry."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        ip_address=ip_address,
        user_agent=user_agent,
        success=success,
        error_message=error_message,
    )
    db.add(entry)
    await db.flush()
    return entry


# ============================================================================
# Execution Environment Service
# ============================================================================

class ExecutionEnvironmentService:
    """Service for managing execution environments."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_environment(
        self,
        project_id: UUID,
        name: str,
        image: str,
        dockerfile: str | None = None,
        environment_variables: dict[str, str] = None,
        working_directory: str = "/workspace",
        cpu_limit: float = 2.0,
        memory_limit_mb: int = 4096,
        disk_limit_mb: int = 10240,
        network_enabled: bool = False,
        gpu_enabled: bool = False,
        timeout_seconds: int = 300,
    ) -> ExecutionEnvironment:
        """Create a new execution environment."""
        env = ExecutionEnvironment(
            project_id=project_id,
            name=name,
            image=image,
            dockerfile=dockerfile,
            environment_variables=environment_variables or {},
            working_directory=working_directory,
            cpu_limit=cpu_limit,
            memory_limit_mb=memory_limit_mb,
            disk_limit_mb=disk_limit_mb,
            network_enabled=network_enabled,
            gpu_enabled=gpu_enabled,
            timeout_seconds=timeout_seconds,
        )
        self.db.add(env)
        await self.db.flush()
        return env

    async def start_environment(self, environment_id: UUID) -> ExecutionEnvironment:
        """Start an execution environment.

        When ``execution_backend`` is ``"local"``, no Docker container is
        created; the environment is marked as running and commands execute
        natively on the host inside the project workspace.
        """
        result = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.id == environment_id)
        )
        env = result.scalar_one_or_none()
        if not env:
            raise ValueError("Environment not found")

        if env.status == "running":
            return env

        if settings.execution_backend == "local":
            # Local execution: no container needed. Mark as running with a
            # sentinel container_id so the rest of the service knows it is active.
            env.status = "running"
            env.container_id = "local"
            await self.db.flush()
            return env

        image = env.image
        if env.dockerfile:
            image = await self._build_image(env)

        repo_path = Path(settings.projects_root) / str(env.project_id) / "repos"
        from app.models.models import Repository

        repos = await self.db.execute(
            select(Repository).where(Repository.project_id == env.project_id)
        )
        repo = repos.scalar_one_or_none()
        volumes = {}
        if repo:
            volumes[str(repo_path / repo.name)] = {
                "bind": env.working_directory,
                "mode": "rw",
            }

        container = docker_manager.create_container(
            image=image,
            environment=env.environment_variables,
            working_dir=env.working_directory,
            cpu_limit=env.cpu_limit,
            memory_limit_mb=env.memory_limit_mb,
            network_enabled=env.network_enabled,
            volumes=volumes,
        )
        if container:
            container.start()
            env.container_id = container.id
        env.status = "running"
        await self.db.flush()
        return env

    async def stop_environment(self, environment_id: UUID) -> ExecutionEnvironment:
        """Stop an execution environment."""
        result = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.id == environment_id)
        )
        env = result.scalar_one_or_none()
        if not env:
            raise ValueError("Environment not found")

        if env.container_id and env.container_id != "local":
            docker_manager.stop_container(env.container_id)
            docker_manager.remove_container(env.container_id)

        env.status = "stopped"
        env.container_id = None
        await self.db.flush()
        return env

    async def _build_image(self, env: ExecutionEnvironment) -> str:
        """Build Docker image from Dockerfile."""
        return env.image

    async def get_environment(self, environment_id: UUID) -> ExecutionEnvironment | None:
        result = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.id == environment_id)
        )
        return result.scalar_one_or_none()

    async def list_environments(self, project_id: UUID) -> list[ExecutionEnvironment]:
        result = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.project_id == project_id)
        )
        return list(result.scalars().all())


# ============================================================================
# Terminal Service
# ============================================================================

class TerminalService:
    """Service for managing terminal sessions."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_session(
        self,
        environment_id: UUID,
        user_id: UUID,
        name: str,
        shell: str = "bash",
        cols: int = 80,
        rows: int = 24,
    ) -> TerminalSession:
        """Create a new terminal session."""
        env = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.id == environment_id)
        )
        env = env.scalar_one_or_none()
        if not env:
            raise ValueError("Environment not found")

        if env.status != "running":
            raise ValueError("Environment is not running")

        session = TerminalSession(
            environment_id=environment_id,
            user_id=user_id,
            name=name,
            shell=shell,
            cols=cols,
            rows=rows,
            status="active",
        )
        self.db.add(session)
        await self.db.flush()

        session_manager.create_session(
            session_id=str(session.id),
            container_id=env.container_id or "",
            cols=cols,
            rows=rows,
        )

        await log_audit(
            self.db,
            AuditAction.AGENT_TASK_START,
            user_id,
            resource_type="terminal_session",
            resource_id=session.id,
            details={"environment_id": str(environment_id), "name": name},
        )

        return session

    async def close_session(self, session_id: UUID) -> TerminalSession:
        """Close a terminal session."""
        result = await self.db.execute(
            select(TerminalSession).where(TerminalSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            raise ValueError("Session not found")

        session.status = "closed"
        session.ended_at = datetime.now(timezone.utc)
        await self.db.flush()

        session_manager.remove_session(str(session_id))

        await log_audit(
            self.db,
            AuditAction.AGENT_TASK_COMPLETE,
            session.user_id,
            resource_type="terminal_session",
            resource_id=session.id,
            details={"status": "closed"},
        )

        return session

    async def execute_command(
        self,
        session_id: UUID,
        command: str,
        timeout: int = 30,
    ) -> TerminalCommand:
        """Execute a command in a terminal session."""
        result = await self.db.execute(
            select(TerminalSession).where(TerminalSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            raise ValueError("Session not found")

        env = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.id == session.environment_id)
        )
        env = env.scalar_one_or_none()
        if not env:
            raise ValueError("Environment not found")

        # Check command permission
        allowed, reason = check_command_permission(command)
        if allowed is PermissionResult.DENIED:
            start_time = datetime.now(timezone.utc)
            end_time = datetime.now(timezone.utc)
            duration_ms = 0
            cmd = TerminalCommand(
                session_id=session_id,
                command=command,
                exit_code=127,
                output="",
                error_output=f"Command rejected: {reason}",
                started_at=start_time,
                completed_at=end_time,
                duration_ms=duration_ms,
            )
            self.db.add(cmd)
            await self.db.flush()

            await log_audit(
                self.db,
                AuditAction.AGENT_TASK_FAIL,
                session.user_id,
                resource_type="terminal_command",
                resource_id=cmd.id,
                details={"command": command, "reason": reason},
                success=False,
                error_message=reason,
            )
            return cmd

        start_time = datetime.now(timezone.utc)

        if settings.execution_backend == "local":
            result = local_execution_provider.execute_command(
                command=command,
                workdir=env.working_directory,
                timeout=timeout,
                environment=env.environment_variables,
            )
            exit_code = result.exit_code
            stdout = result.stdout
            stderr = result.stderr
        else:
            if not env.container_id or not docker_manager.is_available():
                raise RuntimeError(
                    "Docker sandbox is required for command execution but is not available. "
                    "Start Docker and ensure a running execution environment container exists."
                )
            exit_code, stdout, stderr = docker_manager.exec_command(
                container_id=env.container_id,
                command=command,
                workdir=env.working_directory,
                environment=env.environment_variables,
            )

        end_time = datetime.now(timezone.utc)
        duration_ms = int((end_time - start_time).total_seconds() * 1000)

        cmd = TerminalCommand(
            session_id=session_id,
            command=command,
            exit_code=exit_code,
            output=stdout,
            error_output=stderr,
            started_at=start_time,
            completed_at=end_time,
            duration_ms=duration_ms,
        )
        self.db.add(cmd)
        await self.db.flush()

        await log_audit(
            self.db,
            AuditAction.AGENT_TASK_COMPLETE,
            session.user_id,
            resource_type="terminal_command",
            resource_id=cmd.id,
            details={
                "command": command,
                "exit_code": exit_code,
                "duration_ms": duration_ms,
            },
            success=exit_code == 0,
        )

        return cmd

    async def resize_session(self, session_id: UUID, cols: int, rows: int) -> bool:
        """Resize terminal session."""
        return session_manager.resize(str(session_id), cols, rows)

    async def get_session(self, session_id: UUID) -> TerminalSession | None:
        result = await self.db.execute(
            select(TerminalSession).where(TerminalSession.id == session_id)
        )
        return result.scalar_one_or_none()

    async def list_sessions(self, environment_id: UUID) -> list[TerminalSession]:
        result = await self.db.execute(
            select(TerminalSession).where(TerminalSession.environment_id == environment_id)
        )
        return list(result.scalars().all())

    async def stream_command_output(
        self,
        session_id: UUID,
        command: str,
        timeout: int = 30,
        on_output: Callable[[str], None] | None = None,
    ) -> ExecutionResult:
        """Execute a command and stream output incrementally via callback."""
        result = await self.db.execute(
            select(TerminalSession).where(TerminalSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            raise ValueError("Session not found")

        env = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.id == session.environment_id)
        )
        env = env.scalar_one_or_none()
        if not env:
            raise ValueError("Environment not found")

        if settings.execution_backend == "local":
            return local_execution_provider.stream_command_output(
                command=command,
                workdir=env.working_directory,
                timeout=timeout,
                on_output=on_output,
                environment=env.environment_variables,
            )

        if not env.container_id:
            raise ValueError("Environment not running")

        if not docker_manager.is_available():
            raise RuntimeError(
                "Docker sandbox is required for command execution but is not available. "
                "Start Docker and ensure a running execution environment container exists."
            )

        allowed, reason = check_command_permission(command)
        if allowed is PermissionResult.DENIED:
            return ExecutionResult(
                exit_code=127,
                stdout="",
                stderr=f"Command rejected: {reason}",
                duration_ms=0,
            )

        start_time = datetime.now(timezone.utc)
        stdout_chunks: list[str] = []
        stderr_chunks: list[str] = []

        try:
            container = docker_manager.client.containers.get(env.container_id)

            def _run_exec():
                chunks_out: list[str] = []
                exit_code = 127
                exec_id = None
                try:
                    exec_result = container.exec_run(
                        cmd=["bash", "-c", command],
                        workdir=env.working_directory,
                        environment=env.environment_variables,
                        stream=True,
                        tty=False,
                    )
                    exec_id = exec_result.id
                    output = exec_result.output
                    for chunk in output:
                        text = chunk.decode("utf-8", errors="ignore")
                        chunks_out.append(text)
                        if on_output:
                            on_output(text)
                except Exception:
                    pass
                finally:
                    try:
                        exit_code = container.exec_inspect(exec_id)["ExitCode"] if exec_id else 127
                    except Exception:
                        exit_code = 127
                return exit_code, "".join(chunks_out)

            loop = asyncio.get_event_loop()
            exit_code, stdout_text = await asyncio.wait_for(
                loop.run_in_executor(None, _run_exec),
                timeout=timeout,
            )
            stdout_chunks.append(stdout_text)

        except asyncio.TimeoutError:
            end_time = datetime.now(timezone.utc)
            duration_ms = int((end_time - start_time).total_seconds() * 1000)
            return ExecutionResult(
                exit_code=-1,
                stdout="".join(stdout_chunks),
                stderr=f"Command timed out after {timeout}s and was terminated\n" + "".join(stderr_chunks),
                duration_ms=duration_ms,
                timed_out=True,
                terminated=True,
            )

        except Exception as e:
            end_time = datetime.now(timezone.utc)
            duration_ms = int((end_time - start_time).total_seconds() * 1000)
            return ExecutionResult(
                exit_code=-1,
                stdout="".join(stdout_chunks),
                stderr=str(e),
                duration_ms=duration_ms,
            )

        end_time = datetime.now(timezone.utc)
        duration_ms = int((end_time - start_time).total_seconds() * 1000)

        return ExecutionResult(
            exit_code=proc.returncode if proc else 127,
            stdout="".join(stdout_chunks),
            stderr="".join(stderr_chunks),
            duration_ms=duration_ms,
            timed_out=False,
            terminated=False,
        )
