"""
Autonomous agent orchestration and task planning.
"""

import json
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Dict, List, Optional, Callable
from enum import Enum
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models.models import (
    AgentTask, AgentPlan, AgentExecution, AgentStep, AgentToolCall,
    Project, User, Repository, IndexedFile, CodeSymbol, Conversation, Message
)
from app.services.assistant import AssistantService, ChatCompletionRequest, ChatMessage, ToolDefinition
from app.services.indexing import IndexingService
from app.core.config import settings


# ============================================================================
# Tool Definitions
# ============================================================================

class ToolCategory(str, Enum):
    FILE = "file"
    SEARCH = "search"
    EXECUTE = "execute"
    GIT = "git"
    ANALYZE = "analyze"


@dataclass
class Tool:
    """Tool definition for agents."""
    name: str
    description: str
    category: ToolCategory
    parameters: Dict[str, Any]
    requires_approval: bool = False
    handler: Optional[Callable] = None


class ToolRegistry:
    """Registry of available tools for agents."""
    
    def __init__(self):
        self._tools: Dict[str, Tool] = {}
        self._register_default_tools()
    
    def _register_default_tools(self):
        """Register built-in tools."""
        self.register(Tool(
            name="read_file",
            description="Read a file from the repository",
            category=ToolCategory.FILE,
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path relative to repository root"}
                },
                "required": ["path"]
            },
            requires_approval=False,
        ))
        
        self.register(Tool(
            name="write_file",
            description="Write content to a file",
            category=ToolCategory.FILE,
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path"},
                    "content": {"type": "string", "description": "File content"}
                },
                "required": ["path", "content"]
            },
            requires_approval=True,
        ))
        
        self.register(Tool(
            name="edit_file",
            description="Edit a file using search/replace",
            category=ToolCategory.FILE,
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_string": {"type": "string"},
                    "new_string": {"type": "string"}
                },
                "required": ["path", "old_string", "new_string"]
            },
            requires_approval=True,
        ))
        
        self.register(Tool(
            name="list_files",
            description="List files in a directory",
            category=ToolCategory.FILE,
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "default": "."}
                }
            },
            requires_approval=False,
        ))
        
        self.register(Tool(
            name="search_code",
            description="Search for code symbols or text",
            category=ToolCategory.SEARCH,
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "type": {"type": "string", "enum": ["symbol", "text", "semantic"], "default": "semantic"},
                    "limit": {"type": "integer", "default": 20}
                },
                "required": ["query"]
            },
            requires_approval=False,
        ))
        
        self.register(Tool(
            name="execute_command",
            description="Execute a shell command in the project environment",
            category=ToolCategory.EXECUTE,
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "timeout": {"type": "integer", "default": 30}
                },
                "required": ["command"]
            },
            requires_approval=True,
        ))
        
        self.register(Tool(
            name="git_status",
            description="Get git repository status",
            category=ToolCategory.GIT,
            parameters={"type": "object", "properties": {}},
            requires_approval=False,
        ))
        
        self.register(Tool(
            name="git_diff",
            description="Get git diff",
            category=ToolCategory.GIT,
            parameters={
                "type": "object",
                "properties": {
                    "staged": {"type": "boolean", "default": False}
                }
            },
            requires_approval=False,
        ))
        
        self.register(Tool(
            name="git_commit",
            description="Create a git commit",
            category=ToolCategory.GIT,
            parameters={
                "type": "object",
                "properties": {
                    "message": {"type": "string"},
                    "files": {"type": "array", "items": {"type": "string"}}
                },
                "required": ["message"]
            },
            requires_approval=True,
        ))
        
        self.register(Tool(
            name="analyze_dependencies",
            description="Analyze code dependencies",
            category=ToolCategory.ANALYZE,
            parameters={
                "type": "object",
                "properties": {
                    "file_path": {"type": "string"}
                },
                "required": ["file_path"]
            },
            requires_approval=False,
        ))
    
    def register(self, tool: Tool):
        self._tools[tool.name] = tool
    
    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)
    
    def get_all(self) -> List[Tool]:
        return list(self._tools.values())
    
    def get_by_category(self, category: ToolCategory) -> List[Tool]:
        return [t for t in self._tools.values() if t.category == category]
    
    def to_openai_format(self) -> List[Dict[str, Any]]:
        """Convert tools to OpenAI function calling format."""
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                }
            }
            for tool in self._tools.values()
        ]


# Global tool registry
tool_registry = ToolRegistry()


# ============================================================================
# Tool Handlers
# ============================================================================

class ToolExecutor:
    """Executes tools on behalf of agents."""
    
    def __init__(self, db: AsyncSession, project_id: UUID):
        self.db = db
        self.project_id = project_id
        self.indexing = IndexingService(db)
    
    async def execute(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool and return result."""
        tool = tool_registry.get(tool_name)
        if not tool:
            return {"error": f"Unknown tool: {tool_name}"}
        
        try:
            if tool_name == "read_file":
                return await self._read_file(parameters["path"])
            elif tool_name == "write_file":
                return await self._write_file(parameters["path"], parameters["content"])
            elif tool_name == "edit_file":
                return await self._edit_file(parameters["path"], parameters["old_string"], parameters["new_string"])
            elif tool_name == "list_files":
                return await self._list_files(parameters.get("path", "."))
            elif tool_name == "search_code":
                return await self._search_code(parameters["query"], parameters.get("type", "semantic"), parameters.get("limit", 20))
            elif tool_name == "execute_command":
                return await self._execute_command(parameters["command"], parameters.get("timeout", 30))
            elif tool_name == "git_status":
                return await self._git_status()
            elif tool_name == "git_diff":
                return await self._git_diff(parameters.get("staged", False))
            elif tool_name == "git_commit":
                return await self._git_commit(parameters["message"], parameters.get("files", []))
            elif tool_name == "analyze_dependencies":
                return await self._analyze_dependencies(parameters["file_path"])
            else:
                return {"error": f"No handler for tool: {tool_name}"}
        except Exception as e:
            return {"error": str(e)}
    
    async def _read_file(self, path: str) -> Dict[str, Any]:
        repo_path = Path(settings.projects_root) / str(self.project_id) / "repos"
        repos = await self.db.execute(select(Repository).where(Repository.project_id == self.project_id))
        repo = repos.scalar_one_or_none()
        if not repo:
            return {"error": "No repository found"}
        
        file_path = repo_path / repo.name / path
        if not file_path.exists():
            return {"error": f"File not found: {path}"}
        
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        return {"path": path, "content": content}
    
    async def _write_file(self, path: str, content: str) -> Dict[str, Any]:
        repo_path = Path(settings.projects_root) / str(self.project_id) / "repos"
        repos = await self.db.execute(select(Repository).where(Repository.project_id == self.project_id))
        repo = repos.scalar_one_or_none()
        if not repo:
            return {"error": "No repository found"}
        
        file_path = repo_path / repo.name / path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {"path": path, "success": True}
    
    async def _edit_file(self, path: str, old_string: str, new_string: str) -> Dict[str, Any]:
        result = await self._read_file(path)
        if "error" in result:
            return result
        
        content = result["content"]
        if old_string not in content:
            return {"error": "Old string not found in file"}
        
        new_content = content.replace(old_string, new_string, 1)
        return await self._write_file(path, new_content)
    
    async def _list_files(self, path: str) -> Dict[str, Any]:
        repo_path = Path(settings.projects_root) / str(self.project_id) / "repos"
        repos = await self.db.execute(select(Repository).where(Repository.project_id == self.project_id))
        repo = repos.scalar_one_or_none()
        if not repo:
            return {"error": "No repository found"}
        
        dir_path = repo_path / repo.name / path
        if not dir_path.exists():
            return {"error": f"Directory not found: {path}"}
        
        files = []
        for item in dir_path.iterdir():
            files.append({
                "name": item.name,
                "type": "directory" if item.is_dir() else "file",
                "size": item.stat().st_size if item.is_file() else None,
            })
        return {"path": path, "files": files}
    
    async def _search_code(self, query: str, search_type: str, limit: int) -> Dict[str, Any]:
        repos = await self.db.execute(select(Repository).where(Repository.project_id == self.project_id))
        repo = repos.scalar_one_or_none()
        if not repo:
            return {"error": "No repository found"}
        
        if search_type == "semantic":
            results = await self.indexing.semantic_search(repo.id, query, limit=limit)
        else:
            results = await self.indexing.search_symbols(repo.id, query, limit=limit)
        
        return {"results": results}
    
    async def _execute_command(self, command: str, timeout: int) -> Dict[str, Any]:
        # This would integrate with the terminal service
        # For now, return a placeholder
        return {"error": "Command execution not implemented yet", "command": command}
    
    async def _git_status(self) -> Dict[str, Any]:
        # Placeholder for git status
        return {"error": "Git status not implemented yet"}
    
    async def _git_diff(self, staged: bool) -> Dict[str, Any]:
        return {"error": "Git diff not implemented yet"}
    
    async def _git_commit(self, message: str, files: List[str]) -> Dict[str, Any]:
        return {"error": "Git commit not implemented yet"}
    
    async def _analyze_dependencies(self, file_path: str) -> Dict[str, Any]:
        return {"error": "Dependency analysis not implemented yet"}


# ============================================================================
# Planning Agent
# ============================================================================

class PlanningAgent:
    """Agent that creates execution plans for tasks."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.assistant = AssistantService(db)
    
    async def create_plan(self, task: AgentTask) -> AgentPlan:
        """Create an execution plan for a task."""
        # Get project context
        project = await self.db.execute(select(Project).where(Project.id == task.project_id))
        project = project.scalar_one_or_none()
        
        # Build planning prompt
        prompt = self._build_planning_prompt(task, project)
        
        # Get available tools
        tools = tool_registry.to_openai_format()
        
        # Ask LLM to create plan
        request = ChatCompletionRequest(
            messages=[
                ChatMessage(role="system", content="You are a planning agent. Break down the task into clear, executable steps. Each step should specify which tool to use and what parameters to pass. Return a JSON array of steps."),
                ChatMessage(role="user", content=prompt),
            ],
            model="gpt-4o-mini",
            temperature=0.3,
            tools=[ToolDefinition(**t["function"]) for t in tools],
            tool_choice="auto",
        )
        
        response = await self.assistant.get_provider(task.project_id).chat_completion(request)
        
        # Parse plan from response
        steps = self._parse_plan(response.message.content or "[]")
        
        plan = AgentPlan(
            task_id=task.id,
            version=1,
            description=f"Plan for: {task.title}",
            steps=steps,
            is_active=True,
        )
        self.db.add(plan)
        await self.db.flush()
        return plan
    
    def _build_planning_prompt(self, task: AgentTask, project: Optional[Project]) -> str:
        return f"""
Task: {task.title}
Description: {task.description}
Task Type: {task.task_type}
Project: {project.name if project else 'Unknown'}
Context: {json.dumps(task.context, indent=2)}

Available tools:
{json.dumps([{"name": t.name, "description": t.description, "parameters": t.parameters, "requires_approval": t.requires_approval} for t in tool_registry.get_all()], indent=2)}

Create a step-by-step plan to accomplish this task. Each step should be a tool call with specific parameters.
Return as JSON array of steps with: step_number, name, description, tool, parameters, requires_approval.
"""
    
    def _parse_plan(self, content: str) -> List[Dict[str, Any]]:
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown
            import re
            match = re.search(r'```json\n(.*?)\n```', content, re.DOTALL)
            if match:
                return json.loads(match.group(1))
            return []


# ============================================================================
# Execution Agent
# ============================================================================

class ExecutionAgent:
    """Agent that executes planned steps."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.tool_executor = None  # Set per execution
    
    async def execute(self, execution: AgentExecution, plan: AgentPlan) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute a plan step by step."""
        self.tool_executor = ToolExecutor(self.db, execution.task.project_id)
        
        steps = plan.steps
        execution.total_steps = len(steps)
        
        for i, step_def in enumerate(steps):
            step_number = i + 1
            
            # Create/update step record
            step = await self._get_or_create_step(execution, step_def, step_number)
            
            # Check if approval needed
            if step.requires_approval:
                step.status = "waiting_approval"
                execution.status = "waiting_approval"
                await self.db.flush()
                
                yield {
                    "type": "approval_required",
                    "step": step_number,
                    "tool": step.tool,
                    "parameters": step.parameters,
                }
                # Wait for approval (would be triggered by API)
                continue
            
            # Execute step
            step.status = "running"
            step.started_at = datetime.now(timezone.utc)
            execution.current_step = step_number
            execution.status = "running"
            await self.db.flush()
            
            yield {
                "type": "step_started",
                "step": step_number,
                "name": step.name,
            }
            
            try:
                result = await self.tool_executor.execute(step.tool, step.parameters)
                
                if "error" in result:
                    step.status = "failed"
                    step.error = result["error"]
                else:
                    step.status = "completed"
                    step.result = result
                
                step.completed_at = datetime.now(timezone.utc)
                await self.db.flush()
                
                yield {
                    "type": "step_completed",
                    "step": step_number,
                    "status": step.status,
                    "result": result,
                }
                
            except Exception as e:
                step.status = "failed"
                step.error = str(e)
                step.completed_at = datetime.now(timezone.utc)
                await self.db.flush()
                
                yield {
                    "type": "step_failed",
                    "step": step_number,
                    "error": str(e),
                }
                
                # Stop execution on failure
                execution.status = "failed"
                execution.error = str(e)
                execution.completed_at = datetime.now(timezone.utc)
                await self.db.flush()
                return
        
        # All steps completed
        execution.status = "completed"
        execution.completed_at = datetime.now(timezone.utc)
        await self.db.flush()
        
        yield {"type": "execution_completed", "status": "completed"}
    
    async def _get_or_create_step(self, execution: AgentExecution, step_def: Dict, step_number: int) -> AgentStep:
        """Get or create step record."""
        result = await self.db.execute(
            select(AgentStep)
            .where(AgentStep.execution_id == execution.id)
            .where(AgentStep.step_number == step_number)
        )
        step = result.scalar_one_or_none()
        
        if not step:
            step = AgentStep(
                task_id=execution.task_id,
                execution_id=execution.id,
                step_number=step_number,
                name=step_def.get("name", f"Step {step_number}"),
                description=step_def.get("description", ""),
                tool=step_def.get("tool"),
                parameters=step_def.get("parameters", {}),
                requires_approval=step_def.get("requires_approval", False),
            )
            self.db.add(step)
            await self.db.flush()
        else:
            # Update with latest definition
            step.name = step_def.get("name", step.name)
            step.description = step_def.get("description", step.description)
            step.tool = step_def.get("tool", step.tool)
            step.parameters = step_def.get("parameters", step.parameters)
            step.requires_approval = step_def.get("requires_approval", step.requires_approval)
        
        return step


# ============================================================================
# Agent Orchestrator
# ============================================================================

class AgentOrchestrator:
    """Main orchestrator for agent tasks."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.planning_agent = PlanningAgent(db)
        self.execution_agent = ExecutionAgent(db)
    
    async def create_task(
        self,
        project_id: UUID,
        creator_id: UUID,
        title: str,
        description: str,
        task_type: str = "general",
        priority: int = 0,
        context: Optional[Dict] = None,
    ) -> AgentTask:
        """Create a new agent task."""
        task = AgentTask(
            project_id=project_id,
            creator_id=creator_id,
            title=title,
            description=description,
            task_type=task_type,
            priority=priority,
            context=context or {},
            status="pending",
        )
        self.db.add(task)
        await self.db.flush()
        return task
    
    async def plan_task(self, task_id: UUID) -> AgentPlan:
        """Create a plan for a task."""
        task = await self.db.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = task.scalar_one_or_none()
        if not task:
            raise ValueError("Task not found")
        
        task.status = "planning"
        await self.db.flush()
        
        plan = await self.planning_agent.create_plan(task)
        
        task.status = "planned"
        await self.db.flush()
        return plan
    
    async def approve_plan(self, task_id: UUID, approved: bool, feedback: Optional[str] = None) -> AgentPlan:
        """Approve or reject a plan."""
        task = await self.db.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = task.scalar_one_or_none()
        if not task:
            raise ValueError("Task not found")
        
        plan = await self.db.execute(
            select(AgentPlan).where(AgentPlan.task_id == task_id, AgentPlan.is_active == True)
        )
        plan = plan.scalar_one_or_none()
        if not plan:
            raise ValueError("No active plan")
        
        if approved:
            plan.is_active = True
            plan.approved_at = datetime.now(timezone.utc)
            task.status = "ready"
        else:
            plan.is_active = False
            task.status = "planning"  # Will re-plan
        
        await self.db.flush()
        return plan
    
    async def execute_task(self, task_id: UUID) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute a task with its approved plan."""
        task = await self.db.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = task.scalar_one_or_none()
        if not task:
            raise ValueError("Task not found")
        
        plan = await self.db.execute(
            select(AgentPlan).where(AgentPlan.task_id == task_id, AgentPlan.is_active == True)
        )
        plan = plan.scalar_one_or_none()
        if not plan:
            raise ValueError("No approved plan")
        
        # Create execution record
        execution = AgentExecution(
            task_id=task_id,
            plan_id=plan.id,
            status="running",
            current_step=0,
            total_steps=len(plan.steps),
        )
        self.db.add(execution)
        await self.db.flush()
        
        task.status = "running"
        task.started_at = datetime.now(timezone.utc)
        await self.db.flush()
        
        async for event in self.execution_agent.execute(execution, plan):
            yield event
        
        # Final status
        if execution.status == "completed":
            task.status = "completed"
            task.completed_at = datetime.now(timezone.utc)
        await self.db.flush()
    
    async def approve_tool_call(self, execution_id: UUID, step_id: UUID, approved: bool) -> AgentStep:
        """Approve or reject a tool call requiring approval."""
        step = await self.db.execute(
            select(AgentStep)
            .where(AgentStep.id == step_id)
            .where(AgentStep.execution_id == execution_id)
        )
        step = step.scalar_one_or_none()
        if not step:
            raise ValueError("Step not found")
        
        if approved:
            step.status = "running"
            step.approved_at = datetime.now(timezone.utc)
        else:
            step.status = "failed"
            step.error = "Tool call rejected by user"
        
        await self.db.flush()
        return step


# Add missing import
from pathlib import Path