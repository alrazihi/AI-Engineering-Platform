"""
Terminal and execution environment service.
"""

import asyncio
import docker
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, AsyncGenerator, Dict, Any, List
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models.models import (
    ExecutionEnvironment, TerminalSession, TerminalCommand,
    Project, User
)
from app.core.config import settings


# ============================================================================
# Docker Manager
# ============================================================================

class DockerManager:
    """Manages Docker containers for execution environments."""
    
    def __init__(self):
        self.client = docker.from_env()
    
    def create_container(
        self,
        image: str,
        environment: Dict[str, str],
        working_dir: str,
        cpu_limit: float,
        memory_limit_mb: int,
        network_enabled: bool,
        volumes: Dict[str, Dict] = None,
    ) -> docker.models.containers.Container:
        """Create a new container."""
        # Prepare host config
        host_config = self.client.api.create_host_config(
            cpu_quota=int(cpu_limit * 100000),
            cpu_period=100000,
            mem_limit=f"{memory_limit_mb}m",
            memswap_limit=f"{memory_limit_mb}m",
            network_mode="bridge" if network_enabled else "none",
            read_only=False,
            tmpfs={"/tmp": "size=100m"},
            security_opt=["no-new-privileges"],
            cap_drop=["ALL"],
            pids_limit=512,
        )
        
        # Create container
        container = self.client.containers.create(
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
    
    def start_container(self, container_id: str) -> bool:
        """Start a container."""
        try:
            container = self.client.containers.get(container_id)
            container.start()
            return True
        except Exception:
            return False
    
    def stop_container(self, container_id: str, timeout: int = 10) -> bool:
        """Stop a container."""
        try:
            container = self.client.containers.get(container_id)
            container.stop(timeout=timeout)
            return True
        except Exception:
            return False
    
    def remove_container(self, container_id: str) -> bool:
        """Remove a container."""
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
            
            stdout = exec_instance.output[0].decode("utf-8", errors="ignore") if exec_instance.output[0] else ""
            stderr = exec_instance.output[1].decode("utf-8", errors="ignore") if exec_instance.output[1] else ""
            
            return exec_instance.exit_code, stdout, stderr
        except Exception as e:
            return -1, "", str(e)
    
    def get_container_stats(self, container_id: str) -> Dict[str, Any]:
        """Get container resource usage stats."""
        try:
            container = self.client.containers.get(container_id)
            stats = container.stats(stream=False)
            
            # Calculate CPU %
            cpu_delta = stats["cpu_stats"]["cpu_usage"]["total_usage"] - stats["precpu_stats"]["cpu_usage"]["total_usage"]
            system_delta = stats["cpu_stats"]["system_cpu_usage"] - stats["precpu_stats"]["system_cpu_usage"]
            cpu_percent = (cpu_delta / system_delta) * 100 * len(stats["cpu_stats"]["cpu_usage"]["percpu_usage"]) if system_delta > 0 else 0
            
            # Memory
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


# Global session manager
session_manager = SessionManager()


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
        
        # Build image if dockerfile provided
        image = env.image
        if env.dockerfile:
            image = await self._build_image(env)
        
        # Prepare volumes
        repo_path = Path(settings.projects_root) / str(env.project_id) / "repos"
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
        
        # Create container
        container = docker_manager.create_container(
            image=image,
            environment=env.environment_variables,
            working_dir=env.working_directory,
            cpu_limit=env.cpu_limit,
            memory_limit_mb=env.memory_limit_mb,
            network_enabled=env.network_enabled,
            volumes=volumes,
        )
        
        # Start container
        container.start()
        
        # Update environment
        env.status = "running"
        env.container_id = container.id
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
        # This would build the image - simplified for now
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
        
        # Create in-memory state
        session_manager.create_session(
            session_id=str(session.id),
            container_id=env.container_id,
            cols=cols,
            rows=rows,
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
        
        start_time = datetime.now(timezone.utc)
        
        # Execute in container
        exit_code, stdout, stderr = docker_manager.exec_command(
            container_id=env.container_id,
            command=command,
            workdir=env.working_directory,
            environment=env.environment_variables,
        )
        
        end_time = datetime.now(timezone.utc)
        duration_ms = int((end_time - start_time).total_seconds() * 1000)
        
        # Record command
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