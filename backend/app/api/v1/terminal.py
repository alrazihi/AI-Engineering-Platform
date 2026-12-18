"""
Terminal and execution environment API routes.

Provides traditional REST endpoints for execution environments and
sessions, plus WebSocket streaming for real-time terminal output.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from typing import Optional, AsyncGenerator, Dict, Any
import json
import asyncio

from app.db.database import get_db_session
from app.api.deps import get_current_user, _verify_project_access
from app.models.models import User, Project, ExecutionEnvironment, TerminalSession, TerminalCommand
from app.services.terminal import ExecutionEnvironmentService, TerminalService, connection_manager
from app.schemas.auth import (
    ExecutionEnvironment as ExecutionEnvironmentSchema, ExecutionEnvironmentCreate,
    TerminalSession as TerminalSessionSchema, TerminalSessionCreate,
    TerminalCommand as TerminalCommandSchema, CommandExecute, CommandResult
)

router = APIRouter(prefix="/terminal", tags=["Terminal"])


async def _verify_environment_access(
    environment_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> ExecutionEnvironment:
    result = await db.execute(
        select(ExecutionEnvironment).where(ExecutionEnvironment.id == environment_id)
    )
    env = result.scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")
    await _verify_project_access(env.project_id, current_user, db)
    return env


async def _verify_session_access(
    session_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> TerminalSession:
    result = await db.execute(
        select(TerminalSession).where(TerminalSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No access to this session")
    return session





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
    await _verify_project_access(project_id, current_user, db)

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
    await _verify_project_access(project_id, current_user, db)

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
    env = await _verify_environment_access(environment_id, current_user, db)
    return env


@router.post("/environments/{environment_id}/start")
async def start_environment(
    environment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Start an execution environment."""
    await _verify_environment_access(environment_id, current_user, db)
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
    await _verify_environment_access(environment_id, current_user, db)
    service = ExecutionEnvironmentService(db)
    env = await service.stop_environment(environment_id)
    return {"status": env.status}


# ---------- Terminal Session routes ----------

@router.post("/environments/{environment_id}/sessions", status_code=status.HTTP_201_CREATED)
async def create_terminal_session(
    environment_id: UUID,
    request: TerminalSessionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new terminal session."""
    await _verify_environment_access(environment_id, current_user, db)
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
    await _verify_environment_access(environment_id, current_user, db)
    service = TerminalService(db)
    sessions = await service.list_sessions(environment_id)
    return [
        {
            "id": str(s.id),
            "name": s.name,
            "status": s.status,
            "shell": s.shell,
            "cols": s.cols,
            "rows": s.rows,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in sessions
    ]


@router.get("/sessions/{session_id}")
async def get_terminal_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get terminal session details."""
    session = await _verify_session_access(session_id, current_user, db)
    return {
        "id": str(session.id),
        "name": session.name,
        "status": session.status,
        "shell": session.shell,
        "cols": session.cols,
        "rows": session.rows,
        "user_id": str(session.user_id) if session.user_id else None,
        "pid": session.pid,
        "started_at": session.started_at.isoformat() if session.started_at else None,
        "ended_at": session.ended_at.isoformat() if session.ended_at else None,
        "created_at": session.created_at.isoformat() if session.created_at else None,
    }


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def close_terminal_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Close a terminal session."""
    await _verify_session_access(session_id, current_user, db)
    service = TerminalService(db)
    await service.close_session(session_id)


# ---------- Command execution (polling) ----------

@router.post("/sessions/{session_id}/commands")
async def execute_command(
    session_id: UUID,
    request: CommandExecute,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Execute a command in a terminal session."""
    await _verify_session_access(session_id, current_user, db)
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


# ---------- Terminal Streaming (WebSocket) ----------

@router.websocket("/sessions/{session_id}/stream")
async def terminal_stream(
    websocket: WebSocket,
    session_id: UUID,
    token: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db_session),
):
    """WebSocket endpoint for real-time terminal output streaming.
    
    Browser WebSocket clients cannot set Authorization headers, so a `token`
    query parameter is accepted as an alternative bearer credential.
    Commands are sent as JSON {command, timeout} and output is streamed
    incrementally until completion or timeout. The connection remains open
    for additional commands (interactive session).
    """
    # --- Authentication: accept token query param or Authorization header ---
    User = None  # type: ignore
    if token:
        # Use token query param (browser WebSocket can't set Authorization header)
        from fastapi import HTTPException as Exc
        from starlette.status import HTTP_401_UNAUTHORIZED
        credentials_exception = Exc(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )
        try:
            from app.services.auth import decode_token, TokenPayload
            payload = decode_token(token)
            if payload.type != "access":
                raise credentials_exception
            user_id = payload.sub
            if not user_id:
                raise credentials_exception
            from sqlalchemy import select
            from app.models.models import User as UserModel
            result = await db.execute(select(UserModel).where(UserModel.id == user_id))
            User = result.scalar_one_or_none()
            if not User or not User.is_active:
                User = None
        except Exception:
            User = None
    else:
        # Fall back to Authorization header
        from fastapi import HTTPException as Exc
        from starlette.status import HTTP_401_UNAUTHORIZED
        credentials_exception = Exc(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            User = await get_current_user(token or "", db)  # type: ignore
        except Exception:
            User = None
    
    if not User:
        await websocket.close(code=4001, reason="Unauthorized")
        return
    
    # Verify session exists and belongs to the authenticated user
    tservice = TerminalService(db)
    session = await tservice.get_session(session_id)
    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return
    if session.user_id != User.id:
        await websocket.close(code=4003, reason="Forbidden")
        return
    
    # Get execution environment (no container_id requirement for local subprocess fallback)
    env = await db.execute(
        select(ExecutionEnvironment).where(ExecutionEnvironment.id == session.environment_id)
    )
    env = env.scalar_one_or_none()
    if not env:
        await websocket.close(code=4004, reason="Environment not found")
        return
    
    await websocket.accept()
    connection_manager.connect(str(session_id), websocket)
    
    try:
        while True:
            # Wait for next client message
            try:
                msg = await websocket.receive_json()
            except Exception:
                break
            
            if msg.get("type") == "resize":
                # Propagate resize to all connected clients
                cols = msg.get("cols", 80)
                rows = msg.get("rows", 24)
                await connection_manager.broadcast(
                    str(session_id), {
                        "type": "resize",
                        "cols": cols,
                        "rows": rows,
                    }
                )
            elif msg.get("type") == "command":
                command = msg.get("command", "")
                timeout = msg.get("timeout", 30)
                
                if not command.strip():
                    continue
                
                # Execute command and stream output
                result = await tservice.stream_command_output(
                    session_id=session_id,
                    command=command,
                    timeout=timeout,
                    on_output=lambda chunk: connection_manager.broadcast(
                        session_id, {"type": "output", "chunk": chunk}
                    ),
                )
                
                # Send final result to all connected clients
                await connection_manager.broadcast(
                    session_id, {
                        "type": "complete",
                        "exit_code": result.exit_code,
                        "stdout": result.stdout,
                        "stderr": result.stderr,
                        "duration_ms": result.duration_ms,
                        "timed_out": result.timed_out,
                        "terminated": result.terminated,
                    }
                )
            else:
                # Unknown message type - ignore
                continue
    except WebSocketDisconnect:
        connection_manager.disconnect(str(session_id), websocket)
    except Exception as e:
        try:
            await connection_manager.broadcast(
                session_id, {"type": "error", "message": str(e)}
            )
        except Exception:
            pass
        try:
            connection_manager.disconnect(str(session_id), websocket)
        except Exception:
            pass
        try:
            await websocket.close()
        except Exception:
            pass


# ---------- Session resize ----------

@router.post("/sessions/{session_id}/resize")
async def resize_session(
    session_id: UUID,
    cols: int = Query(...),
    rows: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    await _verify_session_access(session_id, current_user, db)
    service = TerminalService(db)
    success = await service.resize_session(session_id, cols, rows)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"success": True}