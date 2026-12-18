"""
AI Assistant API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from uuid import UUID
from typing import Optional, AsyncGenerator
import json

from app.db.database import get_db_session
from app.api.deps import get_current_user, _verify_project_access
from app.models.models import User, Project, Conversation, Message
from app.schemas.auth import Conversation as ConversationSchema, ConversationCreate, ConversationUpdate, Message as MessageSchema, ChatRequest, ChatResponse
from app.services.assistant import AssistantService, ContextRetriever

router = APIRouter(prefix="/assistant", tags=["Assistant"])


@router.post("/projects/{project_id}/chat")
async def chat_with_assistant(
    project_id: UUID,
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Chat with AI assistant."""
    # Verify project access
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    assistant = AssistantService(db)
    
    # Get context if requested
    context = None
    if request.context and request.context.get("include_context", True):
        retriever = ContextRetriever(db)
        context = await retriever.get_context(
            project_id,
            request.message,
            max_files=request.context.get("max_files", 5),
            max_symbols=request.context.get("max_symbols", 20),
        )
    
    if request.stream:
        return StreamingResponse(
            _stream_chat(assistant, project_id, current_user.id, request, context),
            media_type="text/event-stream",
        )
    else:
        result = await assistant.chat(
            project_id=project_id,
            user_id=current_user.id,
            message=request.message,
            conversation_id=request.conversation_id,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            stream=False,
            context=context,
        )
        return result


async def _stream_chat(
    assistant: AssistantService,
    project_id: UUID,
    user_id: UUID,
    request: ChatRequest,
    context: Optional[dict],
) -> AsyncGenerator[str, None]:
    """Stream chat response as SSE."""
    async for chunk in assistant.chat(
        project_id=project_id,
        user_id=user_id,
        message=request.message,
        conversation_id=request.conversation_id,
        model=request.model,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
        stream=True,
        context=context,
    ):
        yield f"data: {json.dumps(chunk)}\n\n"


@router.get("/projects/{project_id}/conversations")
async def list_conversations(
    project_id: UUID,
    cursor: str = Query(None),
    limit: int = Query(50, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List conversations for a project."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    stmt = select(Conversation).where(
        Conversation.project_id == project_id,
        Conversation.user_id == current_user.id,
        Conversation.is_archived == False,
    ).order_by(desc(Conversation.updated_at)).limit(limit)
    
    result = await db.execute(stmt)
    conversations = list(result.scalars().all())
    
    return {
        "items": [
            {
                "id": str(c.id),
                "title": c.title,
                "model": c.model,
                "is_pinned": c.is_pinned,
                "is_archived": c.is_archived,
                "created_at": c.created_at.isoformat(),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in conversations
        ],
        "next_cursor": None,
        "has_more": len(conversations) == limit,
    }


@router.post("/projects/{project_id}/conversations", response_model=ConversationSchema, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    project_id: UUID,
    request: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new conversation."""
    project = await db.execute(select(Project).where(Project.id == project_id))
    project = project.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    conversation = Conversation(
        project_id=project_id,
        user_id=current_user.id,
        title=request.title,
        model=request.model,
        system_prompt=request.system_prompt,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
    )
    db.add(conversation)
    await db.flush()
    await db.refresh(conversation)
    return conversation


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get conversation details."""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()
    if not conversation or conversation.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    return conversation


@router.patch("/conversations/{conversation_id}")
async def update_conversation(
    conversation_id: UUID,
    request: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update conversation."""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()
    if not conversation or conversation.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    for field, value in request.model_dump(exclude_unset=True).items():
        setattr(conversation, field, value)
    
    await db.flush()
    return conversation


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Delete conversation."""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()
    if not conversation or conversation.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    await db.execute(
        select(Conversation).where(Conversation.id == conversation_id).execution_options(synchronize_session="fetch")
    )
    await db.delete(conversation)
    await db.flush()


@router.get("/conversations/{conversation_id}/messages")
async def list_messages(
    conversation_id: UUID,
    cursor: str = Query(None),
    limit: int = Query(50, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List messages in a conversation."""
    conv = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conversation = conv.scalar_one_or_none()
    if not conversation or conversation.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    stmt = select(Message).where(
        Message.conversation_id == conversation_id
    ).order_by(Message.created_at).limit(limit)
    
    result = await db.execute(stmt)
    messages = list(result.scalars().all())
    
    return {
        "items": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "tool_calls": m.tool_calls,
                "tool_call_id": m.tool_call_id,
                "model": m.model,
                "tokens_input": m.tokens_input,
                "tokens_output": m.tokens_output,
                "cost": m.cost,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
        "next_cursor": None,
        "has_more": len(messages) == limit,
    }