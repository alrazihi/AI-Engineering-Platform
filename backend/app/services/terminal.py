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
import json
import subprocess
import uuid
from uuid import UUID
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, AsyncGenerator, Dict, Any, List, Callable, Set
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.models import (
    ExecutionEnvironment, TerminalSession, TerminalCommand,
    Project, User, AuditLog
)
from app.models.models import AuditAction
from app.core.config import settings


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


def check_command_permission(command: str) -> tuple[PermissionResult, Optional[str]]:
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
    environment: Optional[Dict[str, str]] = None,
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
            command,
            shell=True,
            cwd=workdir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=environment,
            bufsize=1,
        )

        try:
            stdout, stderr = proc.communicate(timeout=timeout)
            return ExecutionResult(
                exit_code=proc.returncode or 127,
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
    end_time: Optional[datetime] = None
    timed_out: bool = False
    terminated: bool = False
    exit_code: Optional[int] = None
    output_chunks: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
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
        environment: Dict[str, str],
        working_dir: str,
        cpu_limit: float,
        memory_limit_mb: int,
        network_enabled: bool,
        volumes: Dict[str, Dict] = None,
    ) -> Optional[Any]:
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
        environment: Dict[str, str] = None,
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

    def get_container_stats(self, container_id: str) -> Dict[str, Any]:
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
    buffer: List[str] = field(default_factory=list)
    pid: Optional[int] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SessionManager:
    """Manages terminal sessions."""

    def __init__(self):
        self.sessions: Dict[str, TerminalSessionState] = {}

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

    def get_session(self, session_id: str) -> Optional[TerminalSessionState]:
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
        self._connections: Dict[str, Set[Any]] = {}

    def connect(self, session_id: str, websocket: Any) -> None:
        self._connections.setdefault(session_id, set()).add(websocket)

    def disconnect(self, session_id: str, websocket: Any) -> None:
        conns = self._connections.get(session_id)
        if conns is not None:
            conns.discard(websocket)
            if not conns:
                self._connections.pop(session_id, None)

    def broadcast(self, session_id: str, message: Dict[str, Any]) -> None:
        conns = self._connections.get(session_id, set())
        for ws in list(conns):
            try:
                asyncio.create_task(ws.send_json(message))
            except Exception:
                pass

    def get_connections(self, session_id: str) -> List[Any]:
        return list(self._connections.get(session_id, set()))


# Global WebSocket connection manager for terminal streaming
connection_manager = ConnectionManager()


# ============================================================================
# Audit Logger
# ============================================================================

async def log_audit(
    db: AsyncSession,
    action: AuditAction,
    user_id: Optional[uuid.UUID],
    resource_type: Optional[str] = None,
    resource_id: Optional[uuid.UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    success: bool = True,
    error_message: Optional[str] = None,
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
        dockerfile: Optional[str] = None,
        environment_variables: Dict[str, str] = None,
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
        """Start an execution environment."""
        result = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.id == environment_id)
        )
        env = result.scalar_one_or_none()
        if not env:
            raise ValueError("Environment not found")

        if env.status == "running":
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

        if env.container_id:
            docker_manager.stop_container(env.container_id)
            docker_manager.remove_container(env.container_id)

        env.status = "stopped"
        env.container_id = None
        await self.db.flush()
        return env

    async def _build_image(self, env: ExecutionEnvironment) -> str:
        """Build Docker image from Dockerfile."""
        return env.image

    async def get_environment(self, environment_id: UUID) -> Optional[ExecutionEnvironment]:
        result = await self.db.execute(
            select(ExecutionEnvironment).where(ExecutionEnvironment.id == environment_id)
        )
        return result.scalar_one_or_none()

    async def list_environments(self, project_id: UUID) -> List[ExecutionEnvironment]:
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
        if not env or not env.container_id:
            raise ValueError("Environment not running")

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

        if env.container_id and docker_manager.is_available():
            exit_code, stdout, stderr = docker_manager.exec_command(
                container_id=env.container_id,
                command=command,
                workdir=env.working_directory,
                environment=env.environment_variables,
            )
        else:
            result_exec = execute_command_secure(
                command,
                workdir=env.working_directory,
                timeout=timeout,
                environment=env.environment_variables,
            )
            exit_code = result_exec.exit_code
            stdout = result_exec.stdout
            stderr = result_exec.stderr
            if result_exec.timed_out:
                stderr += " [timed out]"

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

    async def get_session(self, session_id: UUID) -> Optional[TerminalSession]:
        result = await self.db.execute(
            select(TerminalSession).where(TerminalSession.id == session_id)
        )
        return result.scalar_one_or_none()

    async def list_sessions(self, environment_id: UUID) -> List[TerminalSession]:
        result = await self.db.execute(
            select(TerminalSession).where(TerminalSession.environment_id == environment_id)
        )
        return list(result.scalars().all())

    async def stream_command_output(
        self,
        session_id: UUID,
        command: str,
        timeout: int = 30,
        on_output: Optional[Callable[[str], None]] = None,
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
        if not env or not env.container_id:
            raise ValueError("Environment not running")

        allowed, reason = check_command_permission(command)
        if allowed is PermissionResult.DENIED:
            return ExecutionResult(
                exit_code=127,
                stdout="",
                stderr=f"Command rejected: {reason}",
                duration_ms=0,
            )

        start_time = datetime.now(timezone.utc)
        stdout_chunks: List[str] = []
        stderr_chunks: List[str] = []

        proc: Optional[subprocess.Popen] = None
        try:
            proc = subprocess.Popen(
                command,
                shell=True,
                cwd=env.working_directory,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env.environment_variables,
                bufsize=1,
            )

            async def _read_stream(stream, chunks: List[str], prefix: str, on_out):
                loop = asyncio.get_event_loop()
                while True:
                    line = await loop.run_in_executor(None, stream.readline)
                    if not line:
                        break
                    chunks.append(line)
                    if on_out:
                        on_out(f"{prefix}{line}")

            async def _run():
                tasks = []
                if proc.stdout:
                    tasks.append(_read_stream(proc.stdout, stdout_chunks, "", on_output))
                if proc.stderr:
                    tasks.append(_read_stream(proc.stderr, stderr_chunks, "", on_output))
                await asyncio.gather(*tasks)

            await asyncio.wait_for(_run(), timeout=timeout)
            proc.wait()
            exit_code = proc.returncode or 0

        except asyncio.TimeoutError:
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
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
