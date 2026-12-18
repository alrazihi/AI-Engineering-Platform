"""
Agent orchestration API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from uuid import UUID
from datetime import timezone
from typing import Optional, AsyncGenerator
import json

from app.db.database import get_db_session
from app.api.deps import get_current_user, _verify_project_access
from app.models.models import User, Project, AgentTask, AgentPlan, AgentExecution, AgentStep, AgentEvent
from app.schemas.auth import AgentTask as AgentTaskSchema, AgentTaskCreate, AgentPlan as AgentPlanSchema, AgentPlanApprove, AgentExecution as AgentExecutionSchema, AgentStep as AgentStepSchema, ToolApprovalRequest
from app.services.agents import AgentOrchestrator
from app.services.events import connection_manager, create_event_bus
from app.core.config import settings
from app.services.auth import decode_token

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.post("/projects/{project_id}/tasks", response_model=AgentTaskSchema, status_code=status.HTTP_201_CREATED)
async def create_agent_task(
    project_id: UUID,
    request: AgentTaskCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new agent task."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    orchestrator = AgentOrchestrator(db)
    task = await orchestrator.create_task(
        project_id=project_id,
        creator_id=current_user.id,
        title=request.title,
        description=request.description,
        task_type=request.task_type,
        priority=request.priority,
        context=request.context,
    )
    return task


@router.get("/projects/{project_id}/tasks")
async def list_agent_tasks(
    project_id: UUID,
    status: str = Query(None),
    cursor: str = Query(None),
    limit: int = Query(50, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List agent tasks for a project."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    stmt = select(AgentTask).where(AgentTask.project_id == project_id)
    if status:
        stmt = stmt.where(AgentTask.status == status)
    stmt = stmt.order_by(desc(AgentTask.created_at)).limit(limit)
    
    result = await db.execute(stmt)
    tasks = list(result.scalars().all())
    
    return {
        "items": [
            {
                "id": str(t.id),
                "title": t.title,
                "description": t.description,
                "task_type": t.task_type,
                "status": t.status,
                "priority": t.priority,
                "created_at": t.created_at.isoformat(),
                "started_at": t.started_at.isoformat() if t.started_at else None,
                "completed_at": t.completed_at.isoformat() if t.completed_at else None,
            }
            for t in tasks
        ],
        "next_cursor": None,
        "has_more": len(tasks) == limit,
    }


@router.get("/tasks/{task_id}")
async def get_agent_task(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get agent task details."""
    result = await db.execute(select(AgentTask).where(AgentTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/tasks/{task_id}/plan")
async def create_task_plan(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a plan for a task."""
    orchestrator = AgentOrchestrator(db)
    plan = await orchestrator.plan_task(task_id)
    return plan


@router.get("/tasks/{task_id}/plan")
async def get_active_plan(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get the active plan for a task."""
    result = await db.execute(
        select(AgentPlan).where(AgentPlan.task_id == task_id, AgentPlan.is_active == True)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="No active plan")
    return plan


@router.post("/tasks/{task_id}/plan/approve")
async def approve_plan(
    task_id: UUID,
    request: AgentPlanApprove,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Approve or reject a task plan."""
    orchestrator = AgentOrchestrator(db)
    plan = await orchestrator.approve_plan(task_id, request.approved, request.feedback)
    return plan


@router.post("/tasks/{task_id}/execute")
async def execute_task(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Execute a task with its approved plan."""
    orchestrator = AgentOrchestrator(db)
    
    return StreamingResponse(
        _stream_execution(orchestrator, task_id),
        media_type="text/event-stream",
    )


async def _stream_execution(
    orchestrator: AgentOrchestrator,
    task_id: UUID,
) -> AsyncGenerator[str, None]:
    """Stream task execution events."""
    async for event in orchestrator.execute_task(task_id):
        yield f"data: {json.dumps(event)}\n\n"


@router.get("/executions/{execution_id}")
async def get_execution(
    execution_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get execution details."""
    result = await db.execute(select(AgentExecution).where(AgentExecution.id == execution_id))
    execution = result.scalar_one_or_none()
    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")
    return execution


@router.post("/steps/{step_id}/approve")
async def approve_tool_call(
    step_id: UUID,
    request: ToolApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Approve or reject a tool call requiring approval."""
    orchestrator = AgentOrchestrator(db)
    step = await orchestrator.approve_tool_call(
        step_id=step_id,
        approved=request.approved,
        feedback=request.feedback,
    )
    return step


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_task(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Cancel a task."""
    result = await db.execute(select(AgentTask).where(AgentTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if task.status in ["running", "planning"]:
        task.status = "cancelled"
        task.completed_at = datetime.now(timezone.utc)
        await db.flush()


# ============================================================================
# WebSocket Event Streaming
# ============================================================================

@router.websocket("/ws/events/{task_id}")
async def ws_task_events(
    websocket: WebSocket,
    task_id: UUID,
    token: Optional[str] = None,
):
    """WebSocket endpoint for real-time task orchestration events.

    Clients connect to receive live events about task execution:
    plan_generated, agent_assigned, tool_invoked, tool_completed,
    agent_completed, task_completed, etc.

    Authentication: pass a valid JWT as `token` query parameter
    (browser WebSocket clients cannot set Authorization headers).
    """
    from app.db.database import SessionLocal

    db = SessionLocal()
    try:
        if token:
            try:
                payload = decode_token(token)
                if payload.type != "access":
                    await websocket.close(code=4001, reason="Invalid token type")
                    return
            except ValueError:
                await websocket.close(code=4001, reason="Authentication error")
                return
    except Exception:
        await websocket.close(code=4001, reason="Authentication error")
        return
    finally:
        db.close()

    scope_id = f"task:{task_id}"
    await websocket.accept()
    connection_manager.connect(scope_id, websocket)

    try:
        # Send existing events for this task (replay)
        db = SessionLocal()
        try:
            result = await db.execute(
                select(AgentEvent)
                .where(AgentEvent.task_id == task_id)
                .order_by(AgentEvent.sequence.asc())
            )
            events = list(result.scalars().all())
            for ev in events:
                try:
                    await websocket.send_json(ev.to_dict())
                except Exception:
                    break
        finally:
            db.close()

        # Keep connection alive until client disconnects
        while True:
            try:
                await websocket.receive_text()
            except WebSocketDisconnect:
                break
    except WebSocketDisconnect:
        pass
    finally:
        connection_manager.disconnect(scope_id, websocket)


@router.get("/tasks/{task_id}/events")
async def list_task_events(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    limit: int = Query(100, le=500),
    since_sequence: Optional[int] = Query(None, description="Replay events after this sequence"),
):
    """List orchestration events for a task (HTTP fallback for non-WebSocket clients)."""
    result = await db.execute(
        select(AgentEvent)
        .where(AgentEvent.task_id == task_id)
        .order_by(AgentEvent.sequence.asc())
    )
    events = list(result.scalars().all())
    if since_sequence is not None:
        events = [e for e in events if e.sequence > since_sequence]
    events = events[-limit:]
    return {
        "items": [e.to_dict() for e in events],
        "limit": limit,
        "has_more": False,
    }