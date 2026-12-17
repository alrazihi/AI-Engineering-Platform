"""
Terminal and execution environment API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from typing import Optional, AsyncGenerator
import json

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.models.models import User, Project, ExecutionEnvironment, TerminalSession, TerminalCommand
from app.schemas.auth import (
    ExecutionEnvironment, ExecutionEnvironmentCreate,
    TerminalSession, TerminalSessionCreate,
    TerminalCommand, CommandExecute, CommandResult
)
from app.services.terminal import ExecutionEnvironmentService, TerminalService

router = APIRouter(prefix="/terminal", tags=["Terminal"])


@router.get("/projects/{project_id}/environments")
async def list_environments(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List execution environments for a project."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    service = ExecutionEnvironmentService(db)
    envs = await service.list_environments(project_id)
    
    return [
        {
            "id": str(e.id),
            "name": e.name,
            "image": e.image,
            "status": e.status,
            "cpu_limit": e.cpu_limit,
            "memory_limit_mb": e.memory_limit_mb,
            "is_default": e.is_default,
        }
        for e in envs
    ]


@router.post("/projects/{project_id}/environments", status_code=status.HTTP_201_CREATED)
async def create_environment(
    project_id: UUID,
    request: ExecutionEnvironmentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new execution environment."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    service = ExecutionEnvironmentService(db)
    env = await service.create_environment(
        project_id=project_id,
        name=request.name,
        image=request.image,
        dockerfile=request.dockerfile,
        environment_variables=request.environment_variables,
        working_directory=request.working_directory,
        cpu_limit=request.cpu_limit,
        memory_limit_mb=request.memory_limit_mb,
        disk_limit_mb=request.disk_limit_mb,
        network_enabled=request.network_enabled,
        gpu_enabled=request.gpu_enabled,
        timeout_seconds=request.timeout_seconds,
    )
    return env


@router.get("/environments/{environment_id}")
async def get_environment(
    environment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get execution environment details."""
    service = ExecutionEnvironmentService(db)
    env = await service.get_environment(environment_id)
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")
    return env


@router.post("/environments/{environment_id}/start")
async def start_environment(
    environment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Start an execution environment."""
    service = ExecutionEnvironmentService(db)
    env = await service.start_environment(environment_id)
    return {"status": env.status, "container_id": env.container_id}


@router.post("/environments/{environment_id}/stop")
async def stop_environment(
    environment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Stop an execution environment."""
    service = ExecutionEnvironmentService(db)
    env = await service.stop_environment(environment_id)
    return {"status": env.status}


@router.post("/environments/{environment_id}/sessions", status_code=status.HTTP_201_CREATED)
async def create_terminal_session(
    environment_id: UUID,
    request: TerminalSessionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new terminal session."""
    service = TerminalService(db)
    session = await service.create_session(
        environment_id=environment_id,
        user_id=current_user.id,
        name=request.name,
        shell=request.shell,
        cols=request.cols,
        rows=request.rows,
    )
    return session


@router.get("/environments/{environment_id}/sessions")
async def list_terminal_sessions(
    environment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List terminal sessions for an environment."""
    service = TerminalService(db)
    sessions = await service.list_sessions(environment_id)
    return sessions


@router.get("/sessions/{session_id}")
async def get_terminal_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get terminal session details."""
    service = TerminalService(db)
    session = await service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def close_terminal_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Close a terminal session."""
    service = TerminalService(db)
    await service.close_session(session_id)


@router.post("/sessions/{session_id}/commands")
async def execute_command(
    session_id: UUID,
    request: CommandExecute,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Execute a command in a terminal session."""
    service = TerminalService(db)
    cmd = await service.execute_command(
        session_id=session_id,
        command=request.command,
        timeout=request.timeout,
    )
    return CommandResult(
        exit_code=cmd.exit_code,
        output=cmd.output,
        error_output=cmd.error_output,
        duration_ms=cmd.duration_ms,
    )


@router.post("/sessions/{session_id}/resize")
async def resize_session(
    session_id: UUID,
    cols: int = Query(...),
    rows: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Resize terminal session."""
    service = TerminalService(db)
    success = await service.resize_session(session_id, cols, rows)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"success": True}