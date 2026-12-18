"""
Agent orchestration event bus and WebSocket broadcasting (Phase 4).

Provides:
- Persistent event logging for audit and recovery
- WebSocket connection management for real-time event streaming
- Event sequence tracking for replay support
"""

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import AgentEvent, AgentEventType
from app.core.config import settings


class ConnectionManager:
    """Tracks WebSocket connections per task/agent scope for event broadcasting."""

    def __init__(self):
        self._connections: Dict[str, Set[WebSocket]] = {}

    def connect(self, scope_id: str, websocket: WebSocket) -> None:
        self._connections.setdefault(scope_id, set()).add(websocket)

    def disconnect(self, scope_id: str, websocket: WebSocket) -> None:
        conns = self._connections.get(scope_id)
        if conns is not None:
            conns.discard(websocket)
            if not conns:
                self._connections.pop(scope_id, None)

    async def broadcast(self, scope_id: str, message: Dict[str, Any]) -> None:
        conns = self._connections.get(scope_id, set())
        dead = []
        for ws in list(conns):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            conns.discard(ws)
        if not conns:
            self._connections.pop(scope_id, None)

    def get_connection_count(self, scope_id: str) -> int:
        return len(self._connections.get(scope_id, set()))


# Global connection manager
connection_manager = ConnectionManager()


class EventRecorder:
    """Persists orchestration events to the database."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._seq_offset = 0

    async def record(
        self,
        event_type: AgentEventType,
        data: Dict[str, Any],
        entity_type: str = "task",
        entity_id: Optional[UUID] = None,
        task_id: Optional[UUID] = None,
        entity_type_secondary: Optional[str] = None,
    ) -> AgentEvent:
        """Persist an event and assign it a sequence number."""
        seq_result = await self.db.execute(
            select(AgentEvent.sequence)
            .where(AgentEvent.task_id == task_id)
            .order_by(desc(AgentEvent.sequence))
            .limit(1)
        )
        last_seq = seq_result.scalar_one_or_none()
        next_seq = (last_seq or 0) + 1

        event = AgentEvent(
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_type_secondary=entity_type_secondary,
            task_id=task_id,
            data=data,
            sequence=next_seq,
        )
        self.db.add(event)
        await self.db.flush()
        return event


class AgentEventBus:
    """Central event bus for orchestration events.

    Combines persistence and WebSocket broadcasting. The orchestrator and
    agents should call emit() whenever an orchestration state change occurs.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.recorder = EventRecorder(db)

    async def emit(
        self,
        event_type: AgentEventType,
        data: Dict[str, Any],
        entity_type: str = "task",
        entity_id: Optional[UUID] = None,
        task_id: Optional[UUID] = None,
        entity_type_secondary: Optional[str] = None,
        broadcast_scope: Optional[str] = None,
    ) -> AgentEvent:
        """Persist and broadcast an event."""
        event = await self.recorder.record(
            event_type=event_type,
            data=data,
            entity_type=entity_type,
            entity_id=entity_id,
            task_id=task_id,
            entity_type_secondary=entity_type_secondary,
        )
        await self.db.commit()

        payload = event.to_dict()

        # Broadcast via WebSocket
        scope = broadcast_scope or f"task:{task_id}" if task_id else "global"
        if scope:
            await connection_manager.broadcast(scope, payload)

        return event


# Convenience factory
async def create_event_bus(db: AsyncSession) -> AgentEventBus:
    return AgentEventBus(db)
