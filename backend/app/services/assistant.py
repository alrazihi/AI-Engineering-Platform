"""
AI Provider abstraction and assistant service.
"""

import json
import os
from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator, Dict, List, Optional, Union
from dataclasses import dataclass, field
from uuid import UUID
from datetime import datetime, timezone

import httpx
from pydantic import BaseModel, Field

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models.models import (
    Conversation, Message, ModelProvider, Project, Repository, 
    IndexedFile, CodeSymbol, MemoryEntry, ModelTaskType
)
from app.services.indexing import IndexingService
from app.services.gateway import ModelGateway, GatewayRequest, GatewayResponse
from app.services.secrets import decrypt_secret
from app.core.config import settings


# ============================================================================
# Provider Models
# ============================================================================

class ChatMessage(BaseModel):
    role: str  # system, user, assistant, tool
    content: Optional[str] = None
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    tool_call_id: Optional[str] = None
    name: Optional[str] = None


class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: Dict[str, Any]


class ChatCompletionRequest(BaseModel):
    messages: List[ChatMessage]
    model: str
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    tools: List[ToolDefinition] = Field(default_factory=list)
    tool_choice: Optional[Union[str, Dict]] = None
    stream: bool = False


class ChatCompletionResponse(BaseModel):
    message: ChatMessage
    usage: Dict[str, int]
    cost: float
    model: str


class EmbeddingRequest(BaseModel):
    input: Union[str, List[str]]
    model: str


class EmbeddingResponse(BaseModel):
    embeddings: List[List[float]]
    usage: Dict[str, int]


# ============================================================================
# Provider Interface
# ============================================================================

class BaseProvider(ABC):
    """Abstract base class for LLM providers."""
    
    def __init__(self, api_key: str, base_url: Optional[str] = None, **kwargs):
        self.api_key = api_key
        self.base_url = base_url
        self.config = kwargs
        self.client = httpx.AsyncClient(timeout=60.0)
    
    @abstractmethod
    async def chat_completion(self, request: ChatCompletionRequest) -> ChatCompletionResponse:
        """Generate chat completion."""
        pass
    
    @abstractmethod
    async def chat_completion_stream(
        self, request: ChatCompletionRequest
    ) -> AsyncGenerator[ChatMessage, None]:
        """Generate streaming chat completion."""
        pass
    
    @abstractmethod
    async def embeddings(self, request: EmbeddingRequest) -> EmbeddingResponse:
        """Generate embeddings."""
        pass
    
    @abstractmethod
    def count_tokens(self, text: str, model: str) -> int:
        """Count tokens in text."""
        pass
    
    @abstractmethod
    def calculate_cost(self, usage: Dict[str, int], model: str) -> float:
        """Calculate cost from usage."""
        pass
    
    async def close(self):
        await self.client.aclose()


# ============================================================================
# OpenAI Provider
# ============================================================================

class OpenAIProvider(BaseProvider):
    """OpenAI API provider."""
    
    DEFAULT_MODELS = {
        "gpt-4o": {"input": 5.00, "output": 15.00, "context": 128000},
        "gpt-4o-mini": {"input": 0.15, "output": 0.60, "context": 128000},
        "gpt-4-turbo": {"input": 10.00, "output": 30.00, "context": 128000},
        "gpt-3.5-turbo": {"input": 0.50, "output": 1.50, "context": 16385},
        "text-embedding-3-small": {"input": 0.02, "dimensions": 1536},
        "text-embedding-3-large": {"input": 0.13, "dimensions": 3072},
    }
    
    def __init__(self, api_key: str, base_url: Optional[str] = None, org_id: Optional[str] = None):
        super().__init__(api_key, base_url or "https://api.openai.com/v1")
        self.org_id = org_id
    
    def _get_headers(self) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if self.org_id:
            headers["OpenAI-Organization"] = self.org_id
        return headers
    
    async def chat_completion(self, request: ChatCompletionRequest) -> ChatCompletionResponse:
        payload = {
            "model": request.model,
            "messages": [m.model_dump(exclude_none=True) for m in request.messages],
            "temperature": request.temperature,
            "stream": False,
        }
        
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens
        if request.tools:
            payload["tools"] = [t.model_dump() for t in request.tools]
            if request.tool_choice:
                payload["tool_choice"] = request.tool_choice
        
        response = await self.client.post(
            f"{self.base_url}/chat/completions",
            headers=self._get_headers(),
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        
        choice = data["choices"][0]
        usage = data.get("usage", {})
        
        return ChatCompletionResponse(
            message=ChatMessage(**choice["message"]),
            usage=usage,
            cost=self.calculate_cost(usage, request.model),
            model=request.model,
        )
    
    async def chat_completion_stream(
        self, request: ChatCompletionRequest
    ) -> AsyncGenerator[ChatMessage, None]:
        payload = {
            "model": request.model,
            "messages": [m.model_dump(exclude_none=True) for m in request.messages],
            "temperature": request.temperature,
            "stream": True,
        }
        
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens
        if request.tools:
            payload["tools"] = [t.model_dump() for t in request.tools]
            if request.tool_choice:
                payload["tool_choice"] = request.tool_choice
        
        async with self.client.stream(
            "POST",
            f"{self.base_url}/chat/completions",
            headers=self._get_headers(),
            json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        if chunk["choices"][0]["delta"]:
                            yield ChatMessage(**chunk["choices"][0]["delta"])
                    except json.JSONDecodeError:
                        continue
    
    async def embeddings(self, request: EmbeddingRequest) -> EmbeddingResponse:
        payload = {
            "model": request.model,
            "input": request.input if isinstance(request.input, list) else [request.input],
        }
        
        response = await self.client.post(
            f"{self.base_url}/embeddings",
            headers=self._get_headers(),
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        
        return EmbeddingResponse(
            embeddings=[d["embedding"] for d in data["data"]],
            usage=data.get("usage", {}),
        )
    
    def count_tokens(self, text: str, model: str) -> int:
        # Approximate: 1 token ≈ 4 chars for English
        return len(text) // 4
    
    def calculate_cost(self, usage: Dict[str, int], model: str) -> float:
        model_info = self.DEFAULT_MODELS.get(model, {"input": 0, "output": 0})
        input_cost = usage.get("prompt_tokens", 0) * model_info.get("input", 0) / 1_000_000
        output_cost = usage.get("completion_tokens", 0) * model_info.get("output", 0) / 1_000_000
        return input_cost + output_cost


# ============================================================================
# Anthropic Provider
# ============================================================================

class AnthropicProvider(BaseProvider):
    """Anthropic API provider."""
    
    DEFAULT_MODELS = {
        "claude-3-5-sonnet-20241022": {"input": 3.00, "output": 15.00, "context": 200000},
        "claude-3-5-haiku-20241022": {"input": 0.80, "output": 4.00, "context": 200000},
        "claude-3-opus-20240229": {"input": 15.00, "output": 75.00, "context": 200000},
        "claude-3-sonnet-20240229": {"input": 3.00, "output": 15.00, "context": 200000},
        "claude-3-haiku-20240307": {"input": 0.25, "output": 1.25, "context": 200000},
    }
    
    def __init__(self, api_key: str, base_url: Optional[str] = None):
        super().__init__(api_key, base_url or "https://api.anthropic.com/v1")
    
    def _get_headers(self) -> Dict[str, str]:
        return {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
    
    def _convert_messages(self, messages: List[ChatMessage]) -> tuple:
        """Convert to Anthropic format (system prompt separate)."""
        system = None
        converted = []
        
        for msg in messages:
            if msg.role == "system":
                system = msg.content
            else:
                converted.append({"role": msg.role, "content": msg.content or ""})
        
        return system, converted
    
    async def chat_completion(self, request: ChatCompletionRequest) -> ChatCompletionResponse:
        system, messages = self._convert_messages(request.messages)
        
        payload = {
            "model": request.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens or 4096,
        }
        
        if system:
            payload["system"] = system
        if request.tools:
            payload["tools"] = [t.model_dump() for t in request.tools]
        
        response = await self.client.post(
            f"{self.base_url}/messages",
            headers=self._get_headers(),
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        
        usage = data.get("usage", {})
        
        # Convert tool calls if present
        content = data.get("content", [])
        tool_calls = []
        text_content = ""
        
        for block in content:
            if block["type"] == "text":
                text_content = block["text"]
            elif block["type"] == "tool_use":
                tool_calls.append({
                    "id": block["id"],
                    "type": "function",
                    "function": {
                        "name": block["name"],
                        "arguments": json.dumps(block["input"]),
                    }
                })
        
        return ChatCompletionResponse(
            message=ChatMessage(
                role="assistant",
                content=text_content,
                tool_calls=tool_calls,
            ),
            usage={
                "prompt_tokens": usage.get("input_tokens", 0),
                "completion_tokens": usage.get("output_tokens", 0),
                "total_tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
            },
            cost=self.calculate_cost(usage, request.model),
            model=request.model,
        )
    
    async def chat_completion_stream(
        self, request: ChatCompletionRequest
    ) -> AsyncGenerator[ChatMessage, None]:
        system, messages = self._convert_messages(request.messages)
        
        payload = {
            "model": request.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens or 4096,
            "stream": True,
        }
        
        if system:
            payload["system"] = system
        if request.tools:
            payload["tools"] = [t.model_dump() for t in request.tools]
        
        async with self.client.stream(
            "POST",
            f"{self.base_url}/messages",
            headers=self._get_headers(),
            json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if data.get("type") == "content_block_delta":
                        delta = data.get("delta", {})
                        if delta.get("type") == "text_delta":
                            yield ChatMessage(role="assistant", content=delta.get("text", ""))
    
    async def embeddings(self, request: EmbeddingRequest) -> EmbeddingResponse:
        # Anthropic doesn't have embeddings API yet
        raise NotImplementedError("Anthropic embeddings not available")
    
    def count_tokens(self, text: str, model: str) -> int:
        return len(text) // 4
    
    def calculate_cost(self, usage: Dict[str, int], model: str) -> float:
        model_info = self.DEFAULT_MODELS.get(model, {"input": 0, "output": 0})
        input_cost = usage.get("input_tokens", 0) * model_info.get("input", 0) / 1_000_000
        output_cost = usage.get("output_tokens", 0) * model_info.get("output", 0) / 1_000_000
        return input_cost + output_cost


# ============================================================================
# OpenRouter Provider (OpenAI-compatible)
# ============================================================================

class OpenRouterProvider(OpenAIProvider):
    """OpenAI-compatible provider backed by OpenRouter."""

    DEFAULT_MODELS = {
        "openrouter/auto": {"input": 0, "output": 0, "context": 128000},
        "openai/gpt-4o": {"input": 5.00, "output": 15.00, "context": 128000},
        "openai/gpt-4o-mini": {"input": 0.15, "output": 0.60, "context": 128000},
        "anthropic/claude-3-5-sonnet": {"input": 3.00, "output": 15.00, "context": 200000},
        "anthropic/claude-3-haiku": {"input": 0.25, "output": 1.25, "context": 200000},
        "google/gemini-2.0-flash": {"input": 0.10, "output": 0.40, "context": 1000000},
        "meta-llama/llama-3.1-405b": {"input": 3.00, "output": 9.00, "context": 128000},
    }

    def __init__(self, api_key: str, base_url: Optional[str] = None, **kwargs):
        super().__init__(api_key, base_url or "https://openrouter.ai/api/v1", **kwargs)


# ============================================================================
# Provider Factory
# ============================================================================

class ProviderFactory:
    """Factory for creating provider instances."""
    
    _providers: Dict[str, type] = {
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
        "openrouter": OpenRouterProvider,
    }
    
    @classmethod
    def register(cls, name: str, provider_class: type):
        cls._providers[name] = provider_class
    
    @classmethod
    def create(cls, provider_type: str, **kwargs) -> BaseProvider:
        if provider_type not in cls._providers:
            raise ValueError(f"Unknown provider: {provider_type}")
        return cls._providers[provider_type](**kwargs)
    
    @classmethod
    def get_supported(cls) -> List[str]:
        return list(cls._providers.keys())


# ============================================================================
# Context Retrieval
# ============================================================================

class ContextRetriever:
    """Retrieves relevant context for AI assistant."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.indexing = IndexingService(db)
    
    async def get_context(
        self,
        project_id: UUID,
        query: str,
        max_files: int = 5,
        max_symbols: int = 20,
    ) -> Dict[str, Any]:
        """Get relevant context for a query with file paths and line ranges for citations."""
        # Get project repositories
        repos = await self.db.execute(
            select(Repository.id).where(Repository.project_id == project_id)
        )
        repo_ids = [r[0] for r in repos.all()]
        
        if not repo_ids:
            return {"files": [], "symbols": [], "memory": []}
        
        # Semantic search for files - returns file_path, start_line, end_line, chunk_text, score
        primary_repo = repo_ids[0]
        search_results = await self.indexing.semantic_search(
            primary_repo, query, limit=max_files
        )
        
        # Search symbols with file path and line ranges (join with IndexedFile)
        symbols_stmt = select(
            CodeSymbol, IndexedFile.path
        ).join(
            IndexedFile, CodeSymbol.file_id == IndexedFile.id
        ).where(
            CodeSymbol.repository_id == primary_repo,
            CodeSymbol.name.ilike(f"%{query}%")
        ).limit(max_symbols)
        
        symbols_result = await self.db.execute(symbols_stmt)
        symbols_with_files = symbols_result.all()
        
        # Search memory
        memory = await self.db.execute(
            select(MemoryEntry)
            .where(MemoryEntry.project_id == project_id)
            .where(MemoryEntry.is_published == True)
            .limit(5)
        )
        
        return {
            "files": [
                {
                    "file_path": r.get("file_path", ""),
                    "language": r.get("language", ""),
                    "start_line": r.get("start_line", 0),
                    "end_line": r.get("end_line", 0),
                    "content": r.get("chunk_text", ""),
                    "score": r.get("score", 0.0),
                }
                for r in search_results
            ],
            "symbols": [
                {
                    "name": s.name,
                    "qualified_name": s.qualified_name,
                    "kind": s.kind,
                    "signature": s.signature,
                    "docstring": s.docstring,
                    "file_path": path,
                    "start_line": s.start_line,
                    "end_line": s.end_line,
                }
                for s, path in symbols_with_files
            ],
            "memory": [
                {
                    "title": m.title,
                    "content": m.content[:500],
                    "type": m.entry_type,
                }
                for m in memory.scalars().all()
            ],
        }


# ============================================================================
# Assistant Service
# ============================================================================

class AssistantService:
    """AI Assistant service with context awareness."""
    
    def __init__(self, db: AsyncSession, gateway: Optional[ModelGateway] = None):
        self.db = db
        self.context_retriever = ContextRetriever(db)
        self.gateway = gateway
    
    def get_gateway(self) -> ModelGateway:
        """Get or lazily create the ModelGateway for this service."""
        if self.gateway is None:
            self.gateway = ModelGateway(self.db)
        return self.gateway
    
    async def get_provider(self, project_id: UUID) -> BaseProvider:
        """Get the best available provider for a project."""
        # If ModelGateway is available, use it for routing and provider resolution
        if self.gateway is not None:
            try:
                gateway = self.get_gateway()
                routing_decision = await gateway.router.route(
                    task_type="simple_chat",
                    provider=self._requested_provider,
                    model=self._requested_model,
                )
                if routing_decision.provider and routing_decision.model:
                    provider, _model_info = await gateway._get_provider_instance(
                        routing_decision.provider, routing_decision.model
                    )
                    return provider
            except Exception:
                # Fall through to legacy behavior if gateway routing fails
                pass
        
        # Get project's organization providers
        project = await self.db.execute(
            select(Project).where(Project.id == project_id)
        )
        project = project.scalar_one_or_none()
        if not project:
            raise ValueError("Project not found")
        
        # Get workspace -> organization
        # For now, use default OpenAI if configured
        if settings.openai_api_key:
            return ProviderFactory.create("openai", api_key=settings.openai_api_key)
        
        # Fallback: get from database
        providers = await self.db.execute(
            select(ModelProvider)
            .where(ModelProvider.organization_id == project.workspace_id)  # Approximation
            .where(ModelProvider.is_enabled == True)
            .order_by(ModelProvider.priority.desc())
        )
        
        for provider in providers.scalars().all():
            try:
                encrypted_key = provider.api_key_encrypted.decode("utf-8") if isinstance(provider.api_key_encrypted, bytes) else provider.api_key_encrypted
                return ProviderFactory.create(
                    provider.provider_type.value,
                    api_key=decrypt_secret(encrypted_key),
                    base_url=provider.api_base_url,
                )
            except Exception:
                continue
        
        raise ValueError("No available provider")
    
    @property
    def _requested_provider(self) -> Optional[str]:
        return None
    
    @property
    def _requested_model(self) -> Optional[str]:
        return None

    async def _resolve_model_via_gateway(self, project_id: UUID) -> str:
        """Resolve model using ModelGateway routing when available."""
        if self.gateway is not None:
            try:
                gateway = self.get_gateway()
                routing_decision = await gateway.router.route(
                    task_type="simple_chat",
                )
                if routing_decision.model:
                    return routing_decision.model
            except Exception:
                pass
        return "gpt-4o-mini"
    
    async def chat(
        self,
        project_id: UUID,
        user_id: UUID,
        message: str,
        conversation_id: Optional[UUID] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = True,
        context: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Chat with AI assistant."""
        # Get or create conversation
        if conversation_id:
            conv = await self.db.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conversation = conv.scalar_one_or_none()
            if not conversation:
                raise ValueError("Conversation not found")
        else:
            if model is None and self.gateway is not None:
                model = await self._resolve_model_via_gateway(project_id)
            conversation = Conversation(
                project_id=project_id,
                user_id=user_id,
                title=message[:50] + "..." if len(message) > 50 else message,
                model=model or "gpt-4o-mini",
                temperature=temperature,
                max_tokens=max_tokens,
            )
            self.db.add(conversation)
            await self.db.flush()
        
        # Get provider - uses gateway routing if available
        provider = await self.get_provider(project_id)
        
        # Build messages
        messages = []
        
        # System prompt
        system_prompt = self._build_system_prompt(conversation, context)
        messages.append(ChatMessage(role="system", content=system_prompt))
        
        # Get conversation history
        history = await self.db.execute(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.desc())
            .limit(20)
        )
        for msg in reversed(list(history.scalars().all())):
            messages.append(ChatMessage(
                role=msg.role,
                content=msg.content,
                tool_calls=msg.tool_calls,
                tool_call_id=msg.tool_call_id,
            ))
        
        # Add current message
        messages.append(ChatMessage(role="user", content=message))
        
        # Create request
        request = ChatCompletionRequest(
            messages=messages,
            model=conversation.model,
            temperature=conversation.temperature,
            max_tokens=conversation.max_tokens,
            stream=stream,
        )
        
        if stream:
            return await self._stream_response(provider, request, conversation, message)
        else:
            return await self._complete_response(provider, request, conversation, message)
    
    def _build_system_prompt(self, conversation: Conversation, context: Optional[Dict]) -> str:
        """Build system prompt with context, citation instructions, and fact/assumption rules."""
        base = conversation.system_prompt or "You are an expert software engineer assistant."
        
        if context:
            ctx_parts = []
            if context.get("files"):
                ctx_parts.append("Relevant files (with line ranges):\n" + "\n".join(
                    f"- {f.get('file_path', '')} (lines {f.get('start_line', 0)}-{f.get('end_line', 0)}): {f.get('content', '')[:200]}"
                    for f in context["files"][:5]
                ))
            if context.get("symbols"):
                ctx_parts.append("Relevant symbols (with locations):\n" + "\n".join(
                    f"- {s['name']} ({s['kind']}) at {s.get('file_path', '')}:{s.get('start_line', 0)}-{s.get('end_line', 0)}: {s.get('signature', '')}"
                    for s in context["symbols"][:10]
                ))
            if context.get("memory"):
                ctx_parts.append("Project memory:\n" + "\n".join(
                    f"- {m['title']}: {m['content'][:100]}"
                    for m in context["memory"][:3]
                ))
            
            if ctx_parts:
                base += "\n\nContext:\n" + "\n\n".join(ctx_parts)
        
        # Instructions for accurate, citable answers
        base += (
            "\n\nAnswer guidelines:\n"
            "- Cite the repository file paths and relevant line ranges for any claim you make about the codebase.\n"
            "- Use format: `path/to/file.py:42` or `path/to/file.py:42-56` to reference specific code locations.\n"
            "- Distinguish between facts that are grounded in the retrieved context (indexed code, symbols, chunks, memory) and assumptions, which you should state explicitly as assumptions if they are not supported by the context.\n"
            "- Only assert behavior that is visible in the provided context; do not invent code that is not present.\n"
            "- If the question cannot be answered from the context, say so explicitly."
        )
        
        return base
    
    async def _stream_response(
        self,
        provider: BaseProvider,
        request: ChatCompletionRequest,
        conversation: Conversation,
        user_message: str,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream response from provider."""
        # Save user message
        user_msg = Message(
            conversation_id=conversation.id,
            role="user",
            content=user_message,
        )
        self.db.add(user_msg)
        await self.db.flush()
        
        # Stream response
        assistant_content = ""
        tool_calls = []
        
        async for chunk in provider.chat_completion_stream(request):
            if chunk.content:
                assistant_content += chunk.content
                yield {"type": "content", "content": chunk.content}
            if chunk.tool_calls:
                tool_calls.extend(chunk.tool_calls)
        
        # Save assistant message
        assistant_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=assistant_content,
            tool_calls=tool_calls,
            model=request.model,
        )
        self.db.add(assistant_msg)
        await self.db.flush()
        
        yield {"type": "done", "message_id": str(assistant_msg.id)}
    
    async def _complete_response(
        self,
        provider: BaseProvider,
        request: ChatCompletionRequest,
        conversation: Conversation,
        user_message: str,
    ) -> Dict[str, Any]:
        """Get complete response from provider."""
        response = await provider.chat_completion(request)
        
        # Save messages
        user_msg = Message(
            conversation_id=conversation.id,
            role="user",
            content=user_message,
        )
        assistant_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=response.message.content,
            tool_calls=response.message.tool_calls,
            model=response.model,
            tokens_input=response.usage.get("prompt_tokens", 0),
            tokens_output=response.usage.get("completion_tokens", 0),
            cost=response.cost,
        )
        self.db.add_all([user_msg, assistant_msg])
        await self.db.flush()
        
        return {
            "message": {
                "id": str(assistant_msg.id),
                "role": "assistant",
                "content": response.message.content,
                "tool_calls": response.message.tool_calls,
            },
            "usage": response.usage,
            "cost": response.cost,
        }