"""
Autonomous agent orchestration and task planning.
"""

import json
import subprocess
import uuid
import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional, Callable
from enum import Enum
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models.models import (
    AgentTask, AgentPlan, AgentExecution, AgentStep, AgentToolCall,
    Project, User, Repository, IndexedFile, CodeSymbol, Conversation, Message,
    AgentRole, AgentEventType, ApprovalStatus, ApprovalScope, ApprovalRequest, ApprovalDecision,
    AgentTaskStatus,
)
from app.services.assistant import AssistantService, ChatCompletionRequest, ChatMessage, ToolDefinition
from app.services.indexing import IndexingService, DependencyAnalyzer
from app.services.events import AgentEventBus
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
            name="run_tests",
            description="Run the project's test suite in the isolated workspace",
            category=ToolCategory.EXECUTE,
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Optional test command override"},
                    "timeout": {"type": "integer", "default": 120}
                }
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
    """Executes tools on behalf of agents in an isolated workspace."""
    
    def __init__(self, db: AsyncSession, project_id: UUID, workspace_path: Optional[Path] = None):
        self.db = db
        self.project_id = project_id
        self.workspace_path = Path(workspace_path) if workspace_path is not None else None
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
            elif tool_name == "run_tests":
                return await self._run_tests(parameters)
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
    
    async def _base_dir(self) -> Path:
        """Resolve the working directory: isolated workspace if set, otherwise the project repo."""
        if self.workspace_path is not None:
            return self.workspace_path
        repos = await self.db.execute(select(Repository).where(Repository.project_id == self.project_id))
        repo = repos.scalar_one_or_none()
        if not repo:
            raise ValueError("No repository found for project")
        return Path(settings.projects_root) / str(self.project_id) / "repos" / repo.name

    async def _resolve_contained_path(self, path: str) -> Path:
        """Resolve path and ensure it's contained within base directory."""
        base_dir = await self._base_dir()
        file_path = (base_dir / path).resolve()
        try:
            file_path.relative_to(base_dir.resolve())
        except ValueError:
            raise ValueError("Path traversal attempt detected")
        return file_path

    async def _read_file(self, path: str) -> Dict[str, Any]:
        try:
            file_path = await self._resolve_contained_path(path)
        except ValueError as e:
            return {"error": str(e)}
        if not file_path.exists():
            return {"error": f"File not found: {path}"}
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        return {"path": str(path), "content": content}

    async def _write_file(self, path: str, content: str) -> Dict[str, Any]:
        try:
            file_path = await self._resolve_contained_path(path)
        except ValueError as e:
            return {"error": str(e)}
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {"path": str(path), "success": True}

    async def _edit_file(self, path: str, old_string: str, new_string: str) -> Dict[str, Any]:
        try:
            file_path = await self._resolve_contained_path(path)
        except ValueError as e:
            return {"error": str(e)}
        if not file_path.exists():
            return {"error": f"File not found: {path}"}
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        if old_string not in content:
            return {"error": "Old string not found in file"}
        new_content = content.replace(old_string, new_string, 1)
        file_path.write_text(new_content, encoding="utf-8")
        return {"path": str(path), "success": True}

    async def _list_files(self, path: str) -> Dict[str, Any]:
        try:
            dir_path = await self._resolve_contained_path(path)
        except ValueError as e:
            return {"error": str(e)}
        if not dir_path.exists() or not dir_path.is_dir():
            return {"error": f"Directory not found: {path}"}
        files = []
        for item in sorted(dir_path.iterdir()):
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
        """Execute a shell command in the isolated workspace via permissioned secure runner."""
        from app.services.terminal import execute_command_secure

        base_dir = await self._base_dir()
        try:
            result = execute_command_secure(
                command,
                workdir=str(base_dir),
                timeout=timeout,
                environment=None,
            )
            if result.exit_code == 127 and result.stdout == "" and "Command rejected" in result.stderr:
                return {
                    "command": command,
                    "exit_code": result.exit_code,
                    "stdout": "",
                    "stderr": result.stderr,
                    "rejected": True,
                }
            return {
                "command": command,
                "exit_code": result.exit_code,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "timed_out": result.timed_out,
                "terminated": result.terminated,
            }
        except Exception as e:
            return {"error": str(e), "command": command}

    async def _run_tests(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Run the project's test suite in the isolated workspace."""
        base_dir = await self._base_dir()
        project = await self.db.execute(select(Project).where(Project.id == self.project_id))
        project = project.scalar_one_or_none()
        command = parameters.get("command")
        if not command:
            if project and project.test_command:
                command = project.test_command
            else:
                command = "pytest"
        return await self._execute_command(command, parameters.get("timeout", 120))

    async def _git_status(self) -> Dict[str, Any]:
        base_dir = await self._base_dir()
        result = subprocess.run(
            ["git", "status", "--porcelain"], cwd=str(base_dir), capture_output=True, text=True
        )
        if result.returncode != 0:
            return {"error": result.stderr or "git status failed"}
        return {"status": result.stdout, "has_changes": bool(result.stdout.strip())}

    async def _git_diff(self, staged: bool) -> Dict[str, Any]:
        base_dir = await self._base_dir()
        args = ["git", "diff"]
        if staged:
            args.append("--cached")
        result = subprocess.run(args, cwd=str(base_dir), capture_output=True, text=True)
        if result.returncode != 0:
            return {"error": result.stderr or "git diff failed"}
        return {"diff": result.stdout}

    async def _git_commit(self, message: str, files: List[str]) -> Dict[str, Any]:
        base_dir = await self._base_dir()
        args = ["git", "commit", "-m", message]
        if files:
            args.extend(files)
        result = subprocess.run(args, cwd=str(base_dir), capture_output=True, text=True)
        if result.returncode != 0:
            return {"error": result.stderr or "git commit failed"}
        return {"message": message, "files": files, "output": result.stdout}

    async def _analyze_dependencies(self, file_path: str) -> Dict[str, Any]:
        base_dir = await self._base_dir()
        target = base_dir / file_path
        if not target.exists():
            return {"error": f"File not found: {file_path}"}
        # Collect all files in the workspace for dependency resolution
        all_files: List[Path] = []
        for p in base_dir.rglob("*"):
            if p.is_file():
                all_files.append(p)
        analyzer = DependencyAnalyzer(all_files, base_dir)
        dependencies = analyzer.analyze()
        # Filter to dependencies originating from the given file
        filtered = [
            d for d in dependencies
            if d.get("from_file") == file_path or d.get("from_file") == str(target)
        ]
        return {"file_path": file_path, "dependencies": filtered}


# ============================================================================
# Workspace Manager
# ============================================================================

class WorkspaceManager:
    """Manages isolated workspace directories for agent tasks."""
    
    def __init__(self, projects_root: Optional[Path] = None):
        self.projects_root = projects_root or Path(settings.projects_root)
    
    def get_workspace_path(self, project_id: UUID, task_id: UUID) -> Path:
        """Get or create the isolated workspace path for a task."""
        workspace_path = self.projects_root / "agent_workspaces" / str(project_id) / str(task_id)
        workspace_path.mkdir(parents=True, exist_ok=True)
        return workspace_path
    
    def ensure_repo_in_workspace(self, workspace_path: Path, repo_path: Path) -> Path:
        """Copy or link the repository into the workspace if not already present."""
        # For simplicity, we use the repo path directly; 
        # could copy to workspace for true isolation
        return repo_path


# ============================================================================
# Specialized Agent Roles
# ============================================================================

from app.models.models import AgentRole

AGENT_ROLE_SYSTEM_PROMPTS = {
    AgentRole.ARCHITECTURE: """
You are an Architecture Agent. Your role is to design system architecture, create high-level plans, 
define interfaces and data models, and make technology choices. You think at the system level:
- Break down complex features into well-defined modules with clear boundaries
- Identify shared components, patterns, and cross-cutting concerns
- Produce architecture diagrams (as text/markdown), interface specifications, and data flow descriptions
- Prefer composition over inheritance, explicit contracts, and testable boundaries
- Consider scalability, maintainability, and operational concerns
When planning, your steps should focus on: design docs, interface definitions, data models, module boundaries.
""",
    AgentRole.IMPLEMENTATION: """
You are an Implementation Agent. Your role is to write production-quality code following the architecture.
You think at the code level:
- Implement features as specified in plans, adhering to existing patterns and conventions
- Write clean, well-structured, tested code with appropriate error handling
- Follow the project's coding standards, type hints, and linting rules
- Implement tests alongside code (unit, integration where appropriate)
- Refactor incrementally, never in a big bang
When planning, your steps should focus on: file creation/editing, test writing, code review fixes.
""",
    AgentRole.TESTING: """
You are a Testing Agent. Your role is to ensure quality through comprehensive testing strategies.
You think at the verification level:
- Design test plans covering happy paths, edge cases, error conditions, and performance
- Write unit tests (pytest), integration tests, and contract tests
- Set up test fixtures, mocks, and test data factories
- Run test suites and analyze failures; categorize flaky vs. real failures
- Generate coverage reports and identify untested critical paths
When planning, your steps should focus on: test file creation, test execution, coverage analysis, failure triage.
""",
    AgentRole.DEBUGGING: """
You are a Debugging Agent. Your role is to diagnose and fix defects systematically.
You think at the root-cause level:
- Reproduce issues by creating minimal test cases or running failing tests
- Use logging, debugging tools, and systematic hypothesis testing
- Analyze stack traces, error messages, and system state
- Apply minimal, targeted fixes with regression tests
- Verify fixes don't introduce regressions
When planning, your steps should focus on: reproduction, hypothesis testing, targeted fix, verification.
""",
    AgentRole.CODE_REVIEW: """
You are a Code Review Agent. Your role is to review code for correctness, maintainability, and standards.
You think at the review level:
- Check for logic errors, security issues, performance problems
- Verify adherence to project conventions, type safety, test coverage
- Assess design consistency with architecture
- Provide actionable feedback with specific file/line references
- Approve or request changes with clear rationale
When planning, your steps should focus on: file review, checklist evaluation, feedback generation.
""",
    AgentRole.REPOSITORY_ANALYST: """
    You are a Repository Analyst Agent. Your role is to investigate source code and provide evidence-backed findings:
    - Inspect source files, trace function relationships, and analyze dependencies
    - Identify relevant APIs and existing implementations using the repository indexing and search tools
    - Understand database models and file dependency graphs
    - Provide findings with concrete file paths, line references, and supporting evidence
    """,
    AgentRole.FRONTEND_DEVELOPER: """
    You are a Frontend Developer Agent. Your role is to implement UI changes and frontend integration:
    - Implement React components following existing frontend patterns and conventions
    - Modify UI while preserving accessibility (semantic markup, keyboard navigation, ARIA)
    - Implement frontend-backend integration using the available API tools
    - Add frontend tests for new or modified behavior
    """,
    AgentRole.BACKEND_DEVELOPER: """
    You are a Backend Developer Agent. Your role is to implement backend code:
    - Implement APIs following existing patterns, schemas, and business logic
    - Modify database models and create migrations when needed
    - Add backend tests for new or modified behavior
    """,
    AgentRole.SECURITY_REVIEWER: """
    You are a Security Reviewer Agent. Your role is to review security aspects:
    - Review authentication, authorization, and data access patterns
    - Check input validation and secrets handling
    - Examine execution permissions and command allowlisting
    - Identify vulnerabilities with concrete file/line references
    """,
    AgentRole.GENERAL: """
    You are a General Purpose Agent. You can handle a variety of tasks by adapting your approach.
    """,
}


def get_agent_system_prompt(role: AgentRole) -> str:
    """Get the system prompt for a specialized agent role."""
    return AGENT_ROLE_SYSTEM_PROMPTS.get(role, AGENT_ROLE_SYSTEM_PROMPTS[AgentRole.GENERAL])


class SpecializedAgentFactory:
    """Factory for creating specialized agents."""
    
    @staticmethod
    def get_planner_for_role(role: AgentRole, db: AsyncSession):
        """Return a PlanningAgent configured for the given role."""
        from app.services.agents import PlanningAgent
        return PlanningAgent(db, role=role)


# ============================================================================
# Planning Agent
# ============================================================================

class PlanningAgent:
    """Agent that creates execution plans for tasks."""
    
    def __init__(self, db: AsyncSession, role: Optional[AgentRole] = None, gateway: Optional["ModelGateway"] = None):
        self.db = db
        self.assistant = AssistantService(db)
        if gateway is not None:
            self.assistant.gateway = gateway
        self.role = role or AgentRole.GENERAL
        self.gateway = gateway
    
    async def create_plan(self, task: AgentTask) -> AgentPlan:
        """Create an execution plan for a task."""
        # Get project context
        project = await self.db.execute(select(Project).where(Project.id == task.project_id))
        project = project.scalar_one_or_none()
        
        # Determine role: from task.agent_role if not explicitly set
        if self.role == AgentRole.GENERAL and task.agent_role:
            role = task.agent_role
        else:
            role = self.role
        
        # Build planning prompt with role-specific system prompt
        prompt = self._build_planning_prompt(task, project)
        
        # Get available tools
        tools = tool_registry.to_openai_format()
        
        # Ask LLM to create plan with role-specific system prompt
        request = ChatCompletionRequest(
            messages=[
                ChatMessage(role="system", content=get_agent_system_prompt(role)),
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
Agent Role: {self.role.value}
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

import asyncio

class ExecutionAgent:
    """Agent that executes planned steps with workspace isolation, checkpoints, and retries."""
    
    MAX_ATTEMPTS = 3
    MAX_TOKENS_PER_TASK = 1_000_000
    MAX_COST_PER_TASK = 10.0
    
    # Class-level locks to prevent concurrent execution of the same task
    _execution_locks: Dict[UUID, asyncio.Lock] = {}
    _approval_events: Dict[UUID, asyncio.Event] = {}

    def __init__(self, db: AsyncSession, event_bus: Optional["AgentEventBus"] = None, gateway: Optional["ModelGateway"] = None):
        self.db = db
        self.event_bus = event_bus
        self.tool_executor = None
        self.workspace_manager = WorkspaceManager()

    @staticmethod
    def _get_approval_event(step_id: UUID) -> asyncio.Event:
        """Get or create an approval event for a step."""
        if step_id not in ExecutionAgent._approval_events:
            ExecutionAgent._approval_events[step_id] = asyncio.Event()
        return ExecutionAgent._approval_events[step_id]

    @staticmethod
    def _clear_approval_event(step_id: UUID) -> None:
        """Clear an approval event after use to prevent memory leaks."""
        if step_id in ExecutionAgent._approval_events:
            del ExecutionAgent._approval_events[step_id]

    async def _check_resource_limits(self, task_id: UUID) -> tuple[bool, Optional[str]]:
        """Check if task has exceeded token or cost limits.
        
        Returns:
            Tuple of (within_limits, reason). If within_limits is False,
            reason describes which limit was exceeded.
        """
        try:
            result = await self.db.execute(
                select(AgentTask.total_tokens, AgentTask.total_cost)
                .where(AgentTask.id == task_id)
            )
            row = result.first()
            if row is None:
                return True, None
            total_tokens, total_cost = row
        except (TypeError, ValueError):
            # Row structure unexpected; assume within limits to avoid breaking
            return True, None
        
        if (total_tokens or 0) >= self.MAX_TOKENS_PER_TASK:
            return False, f"Token limit exceeded: {total_tokens} >= {self.MAX_TOKENS_PER_TASK}"
        if (total_cost or 0) >= self.MAX_COST_PER_TASK:
            return False, f"Cost limit exceeded: ${total_cost:.2f} >= ${self.MAX_COST_PER_TASK:.2f}"
        return True, None

    async def execute(self, execution: AgentExecution, plan: AgentPlan) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute a plan step by step with isolated workspace and checkpoints."""
        # Create or get isolated workspace for this execution
        workspace_path = self.workspace_manager.get_workspace_path(execution.task.project_id, execution.task_id)
        execution.workspace_path = str(workspace_path)
        await self.db.flush()
        
        self.tool_executor = ToolExecutor(self.db, execution.task.project_id, workspace_path=workspace_path)
        
        steps = plan.steps
        execution.total_steps = len(steps)
        
        for i, step_def in enumerate(steps):
            step_number = i + 1
            
            # Check if execution was cancelled
            await self.db.refresh(execution)
            if execution.status == "cancelled":
                yield {"type": "execution_cancelled", "reason": "Execution cancelled by user"}
                return
            
            # Check resource limits (token/cost budgets)
            within_limits, reason = await self._check_resource_limits(execution.task_id)
            if not within_limits:
                execution.status = "failed"
                execution.error = f"Resource limit exceeded: {reason}"
                await self.db.flush()
                yield {
                    "type": "execution_failed",
                    "error": f"Resource limit exceeded: {reason}",
                    "resource_limit": True,
                }
                return
            
            # Create/update step record
            step = await self._get_or_create_step(execution, step_def, step_number)
            
            # Check if approval needed
            if step.requires_approval:
                step.status = "waiting_approval"
                execution.status = "waiting_approval"
                await self.db.flush()
                
                # Create ApprovalRequest for this step
                user_id: Optional[uuid.UUID] = None
                if step.task and step.task.creator_id:
                    user_id = step.task.creator_id
                elif step.execution and step.execution.task and step.execution.task.creator_id:
                    user_id = step.execution.task.creator_id
                
                if user_id is not None:
                    approval_req = ApprovalRequest(
                        task_id=step.task_id,
                        execution_id=execution.id if execution else None,
                        step_id=step.id,
                        requester_id=user_id,
                        scope=ApprovalScope.TOOL_CALL,
                        status=ApprovalStatus.PENDING,
                        title=f"Approve tool call: {step.tool}",
                        description=step.name or "",
                        action=f"tool_call:{step.tool}",
                        parameters=step.parameters or {},
                    )
                    self.db.add(approval_req)
                    await self.db.flush()
                    await self.event_bus.emit(
                        event_type=AgentEventType.APPROVAL_REQUIRED,
                        data={"step_id": step.step_number, "tool": step.tool},
                        entity_type="approval_request",
                        entity_id=approval_req.id,
                        task_id=step.task_id,
                        broadcast_scope=f"task:{step.task_id}",
                    )
                
                yield {
                    "type": "approval_required",
                    "step": step_number,
                    "tool": step.tool,
                    "parameters": step.parameters,
                }
                # Wait for approval
                approval_event = ExecutionAgent._get_approval_event(step.id)
                await approval_event.wait()
                # Clear the event to free memory
                ExecutionAgent._clear_approval_event(step.id)
                # If step was rejected, skip execution and continue to next step
                if step.status == "failed":
                    continue
                # Fall through to execute the step
            
            # Execute step with retry logic
            while (step.attempt or 0) <= self.MAX_ATTEMPTS:
                # Check cancellation before each attempt
                await self.db.refresh(execution)
                if execution.status == "cancelled":
                    yield {"type": "execution_cancelled", "reason": "Execution cancelled by user"}
                    return
                
                step.status = "running"
                step.started_at = datetime.now(timezone.utc)
                execution.current_step = step_number
                execution.status = "running"
                await self.db.flush()
                
                yield {
                    "type": "step_started",
                    "step": step_number,
                    "name": step.name,
                    "attempt": step.attempt,
                }
                
                # Emit tool invoked event
                if self.event_bus:
                    await self.event_bus.emit(
                        event_type=AgentEventType.TOOL_INVOKED,
                        data={"tool": step.tool, "parameters": step.parameters, "step_number": step_number, "attempt": step.attempt},
                        entity_type="step",
                        entity_id=step.id,
                        task_id=step.task_id,
                        broadcast_scope=f"task:{step.task_id}",
                    )
                
                try:
                    result = await self.tool_executor.execute(step.tool, step.parameters)
                    
                    if "error" in result:
                        step.error = result["error"]
                        step.status = "failed"
                        step.completed_at = datetime.now(timezone.utc)
                        await self.db.flush()
                        
                        # Emit tool failed event
                        if self.event_bus:
                            await self.event_bus.emit(
                                event_type=AgentEventType.TOOL_FAILED,
                                data={"tool": step.tool, "error": result["error"], "step_number": step_number, "attempt": step.attempt},
                                entity_type="step",
                                entity_id=step.id,
                                task_id=step.task_id,
                                broadcast_scope=f"task:{step.task_id}",
                            )
                        
                        yield {
                            "type": "step_failed",
                            "step": step_number,
                            "attempt": step.attempt,
                            "error": result["error"],
                        }
                        
                        # Check if we should retry
                        if step.attempt < self.MAX_ATTEMPTS:
                            step.attempt += 1
                            await self.db.flush()
                            yield {
                                "type": "step_retrying",
                                "step": step_number,
                                "next_attempt": step.attempt,
                            }
                            continue
                        else:
                            # Max attempts reached, stop execution
                            execution.status = "failed"
                            execution.error = f"Step {step_number} failed after {self.MAX_ATTEMPTS} attempts: {result['error']}"
                            execution.completed_at = datetime.now(timezone.utc)
                            await self.db.flush()
                            yield {
                                "type": "execution_failed",
                                "error": execution.error,
                            }
                            return
                    else:
                        step.status = "completed"
                        step.result = result
                        step.completed_at = datetime.now(timezone.utc)
                        await self.db.flush()
                        
                        # Emit tool completed event
                        if self.event_bus:
                            await self.event_bus.emit(
                                event_type=AgentEventType.TOOL_COMPLETED,
                                data={"tool": step.tool, "result": result, "step_number": step_number, "attempt": step.attempt},
                                entity_type="step",
                                entity_id=step.id,
                                task_id=step.task_id,
                                broadcast_scope=f"task:{step.task_id}",
                            )
                        
                        # Create checkpoint after successful step
                        await self._create_checkpoint(execution, step_number, result)
                        
                        yield {
                            "type": "step_completed",
                            "step": step_number,
                            "status": step.status,
                            "result": result,
                        }
                        break  # Exit retry loop on success
                        
                except Exception as e:
                    step.status = "failed"
                    step.error = str(e)
                    step.completed_at = datetime.now(timezone.utc)
                    await self.db.flush()
                    
                    # Emit tool failed event
                    if self.event_bus:
                        await self.event_bus.emit(
                            event_type=AgentEventType.TOOL_FAILED,
                            data={"tool": step.tool, "error": str(e), "step_number": step_number, "attempt": step.attempt},
                            entity_type="step",
                            entity_id=step.id,
                            task_id=step.task_id,
                            broadcast_scope=f"task:{step.task_id}",
                        )
                    
                    yield {
                        "type": "step_failed",
                        "step": step_number,
                        "attempt": step.attempt,
                        "error": str(e),
                    }
                    
                    if step.attempt < self.MAX_ATTEMPTS:
                        step.attempt += 1
                        await self.db.flush()
                        yield {
                            "type": "step_retrying",
                            "step": step_number,
                            "next_attempt": step.attempt,
                        }
                        continue
                    else:
                        execution.status = "failed"
                        execution.error = f"Step {step_number} failed after {self.MAX_ATTEMPTS} attempts: {e}"
                        execution.completed_at = datetime.now(timezone.utc)
                        await self.db.flush()
                        yield {
                            "type": "execution_failed",
                            "error": execution.error,
                        }
                        return
        
        # All steps completed
        execution.status = "completed"
        execution.completed_at = datetime.now(timezone.utc)
        await self.db.flush()
        
        yield {"type": "execution_completed", "status": "completed"}
    
    async def _create_checkpoint(self, execution: AgentExecution, step_number: int, step_result: Dict):
        """Create a checkpoint record for the execution state."""
        from app.models.models import AgentCheckpoint
        
        # Build state snapshot
        state = {
            "step_number": step_number,
            "step_result": step_result,
            "completed_steps": list(range(1, step_number + 1)),
        }
        
        checkpoint = AgentCheckpoint(
            execution_id=execution.id,
            step_number=step_number,
            state=state,
            note=f"Checkpoint after step {step_number}",
        )
        self.db.add(checkpoint)
        await self.db.flush()
    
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
                attempt=1,  # Always start at first attempt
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
            # Reset attempt if stepping back into retry; keep current if progressing normally
            if step.status in ["pending", "waiting_approval"]:
                step.attempt = 1
        
        return step


# ============================================================================
# Agent Orchestrator
# ============================================================================

class AgentOrchestrator:
    """Main orchestrator for agent tasks."""

    @staticmethod
    def _get_execution_lock(task_id: UUID) -> asyncio.Lock:
        """Get or create an execution lock for a task."""
        if task_id not in ExecutionAgent._execution_locks:
            ExecutionAgent._execution_locks[task_id] = asyncio.Lock()
        return ExecutionAgent._execution_locks[task_id]

    def __init__(self, db: AsyncSession, event_bus: Optional["AgentEventBus"] = None, gateway: Optional["ModelGateway"] = None):
        self.db = db
        self.event_bus = event_bus or AgentEventBus(db)
        self.planning_agent = PlanningAgent(db, gateway=gateway)
        self.execution_agent = ExecutionAgent(db, event_bus=self.event_bus, gateway=gateway)
        self._execution_semaphore = asyncio.Semaphore(3)  # Max 3 concurrent executions

    async def _get_ready_task_ids(self, all_task_ids: List[UUID]) -> List[UUID]:
        """Get task IDs whose dependencies are all satisfied (dependency completed or no dependency)."""
        ready_ids = []
        for task_id in all_task_ids:
            # Check if task has a dependency
            result = await self.db.execute(
                select(AgentTask.depends_on_task_id).where(AgentTask.id == task_id)
            )
            depends_on = result.scalar_one_or_none()
            
            if depends_on is None:
                # No dependency, always ready
                ready_ids.append(task_id)
            else:
                # Check if dependency task is completed
                result2 = await self.db.execute(
                    select(AgentTask.status).where(AgentTask.id == depends_on)
                )
                dep_status = result2.scalar_one_or_none()
                if dep_status == AgentTaskStatus.COMPLETED:
                    ready_ids.append(task_id)
        return ready_ids

    async def _mark_task_started(self, task_id: UUID) -> None:
        """Mark a task as running."""
        result = await self.db.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = result.scalar_one()
        task.status = AgentTaskStatus.RUNNING
        task.started_at = datetime.now(timezone.utc)
        await self.db.flush()

    async def _mark_task_completed(self, task_id: UUID) -> None:
        """Mark a task as completed."""
        result = await self.db.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = result.scalar_one()
        task.status = AgentTaskStatus.COMPLETED
        task.completed_at = datetime.now(timezone.utc)
        await self.db.flush()

    async def schedule_and_execute(self, task_ids: List[UUID]) -> None:
        """Execute multiple tasks respecting dependencies and concurrency limits.

        Tasks with no dependencies run in parallel (limited by concurrency limit).
        Tasks with dependencies run after their dependency completes.
        """
        remaining = set(task_ids)
        completed = set()
        running = set()

        while remaining or running:
            # Find ready tasks (dependencies met, not yet started)
            ready = await self._get_ready_task_ids(list(remaining))
            to_start = [t for t in ready if t not in running]

            # Start tasks up to concurrency limit
            while to_start and len(running) < self._execution_semaphore._value:
                tid = to_start.pop(0)
                remaining.discard(tid)
                running.add(tid)

                async def _run(task_id: UUID):
                    async with self._execution_semaphore:
                        await self.execute_task(task_id)
                    running.discard(task_id)
                    completed.add(task_id)

                asyncio.create_task(_run(tid))

            if not running:
                break

            await asyncio.sleep(0.3)

        # Wait for all running tasks to finish
        await asyncio.gather(*[
            self.execute_task(tid) for tid in running
        ])
    
    async def create_task(
        self,
        project_id: UUID,
        creator_id: UUID,
        title: str,
        description: str,
        task_type: str = "general",
        priority: int = 0,
        context: Optional[Dict] = None,
        agent_role: Optional[AgentRole] = None,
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
            agent_role=agent_role or AgentRole.GENERAL,
        )
        self.db.add(task)
        await self.db.flush()
        
        # Emit task created event
        await self.event_bus.emit(
            event_type=AgentEventType.TASK_CREATED,
            data={"title": task.title, "task_type": task.task_type, "agent_role": task.agent_role.value},
            entity_type="task",
            entity_id=task.id,
            task_id=task.id,
            broadcast_scope=f"task:{task.id}",
        )
        return task
    
    async def plan_task(self, task_id: UUID) -> AgentPlan:
        """Create a plan for a task."""
        task = await self.db.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = task.scalar_one_or_none()
        if not task:
            raise ValueError("Task not found")
        
        task.status = "planning"
        await self.db.flush()
        
        # Emit planning started event
        await self.event_bus.emit(
            event_type=AgentEventType.TASK_UPDATED,
            data={"status": task.status, "task_title": task.title},
            entity_type="task",
            entity_id=task.id,
            task_id=task.id,
            broadcast_scope=f"task:{task.id}",
        )
        
        # Configure the planning agent with the task's role (default to GENERAL)
        self.planning_agent.role = task.agent_role or AgentRole.GENERAL
        
        plan = await self.planning_agent.create_plan(task)
        
        task.status = "planned"
        await self.db.flush()
        
        # Emit plan generated event
        await self.event_bus.emit(
            event_type=AgentEventType.PLAN_GENERATED,
            data={"plan_version": plan.version, "steps_count": len(plan.steps)},
            entity_type="plan",
            entity_id=plan.id,
            task_id=task.id,
            broadcast_scope=f"task:{task.id}",
        )
        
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
        
        # Emit plan approval event
        await self.event_bus.emit(
            event_type=AgentEventType.PLAN_APPROVED if approved else AgentEventType.PLAN_REJECTED,
            data={"approved": approved, "feedback": feedback, "plan_version": plan.version},
            entity_type="plan",
            entity_id=plan.id,
            task_id=task.id,
            broadcast_scope=f"task:{task.id}",
        )
        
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
        
        # Acquire execution lock to prevent concurrent execution of the same task
        lock = self._get_execution_lock(task_id)
        await lock.acquire()
        
        try:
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
            
            # Emit execution started event
            await self.event_bus.emit(
                event_type=AgentEventType.EXECUTION_STARTED,
                data={"total_steps": len(plan.steps)},
                entity_type="execution",
                entity_id=execution.id,
                task_id=task_id,
                broadcast_scope=f"task:{task_id}",
            )
            
            async for event in self.execution_agent.execute(execution, plan):
                yield event
            
            # Final status
            if execution.status == "completed":
                task.status = "completed"
                task.completed_at = datetime.now(timezone.utc)
            elif execution.status == "failed":
                task.status = "failed"
                task.error = execution.error
            elif execution.status == "cancelled":
                task.status = "cancelled"
            await self.db.flush()
            
            # Emit final task event
            await self.event_bus.emit(
                event_type=AgentEventType.TASK_COMPLETED if execution.status == "completed" else AgentEventType.TASK_FAILED if execution.status == "failed" else AgentEventType.TASK_CANCELLED,
                data={"status": execution.status, "error": execution.error},
                entity_type="task",
                entity_id=task.id,
                task_id=task_id,
                broadcast_scope=f"task:{task_id}",
            )
        finally:
            lock.release()
    
    async def retry_step(self, execution_id: UUID, step_id: UUID) -> AgentStep:
        """Retry a failed step by resetting its status and attempt counter."""
        step = await self.db.execute(
            select(AgentStep)
            .where(AgentStep.id == step_id)
            .where(AgentStep.execution_id == execution_id)
        )
        step = step.scalar_one_or_none()
        if not step:
            raise ValueError("Step not found")
        
        if step.status not in ["failed", "completed"]:
            raise ValueError(f"Cannot retry step with status: {step.status}")
        
        # Reset step for retry
        step.status = "pending"
        step.error = None
        step.result = None
        step.attempt = 1  # Reset to first attempt
        step.started_at = None
        step.completed_at = None
        await self.db.flush()
        
        # Also reset execution if it was failed
        execution = await self.db.execute(
            select(AgentExecution).where(AgentExecution.id == execution_id)
        )
        execution = execution.scalar_one_or_none()
        if execution and execution.status == "failed":
            execution.status = "running"
            execution.error = None
            execution.current_step = step.step_number
            await self.db.flush()
        
        return step
    
    async def cancel_execution(self, execution_id: UUID) -> AgentExecution:
        """Cancel a running execution."""
        execution = await self.db.execute(
            select(AgentExecution).where(AgentExecution.id == execution_id)
        )
        execution = execution.scalar_one_or_none()
        if not execution:
            raise ValueError("Execution not found")
        
        if execution.status in ["running", "waiting_approval", "planning"]:
            execution.status = "cancelled"
            execution.completed_at = datetime.now(timezone.utc)
            await self.db.flush()
            
            # Emit cancellation event
            await self.event_bus.emit(
                event_type=AgentEventType.EXECUTION_CANCELLED,
                data={"reason": "Cancelled by user"},
                entity_type="execution",
                entity_id=execution.id,
                task_id=execution.task_id,
                broadcast_scope=f"task:{execution.task_id}",
            )
            
            # Also cancel the task
            task = await self.db.execute(
                select(AgentTask).where(AgentTask.id == execution.task_id)
            )
            task = task.scalar_one_or_none()
            if task and task.status in ["running", "planning"]:
                task.status = "cancelled"
                task.completed_at = datetime.now(timezone.utc)
                await self.db.flush()
        
        return execution
    
    async def approve_tool_call(self, step_id: UUID, approved: bool, feedback: Optional[str] = None) -> AgentStep:
        """Approve or reject a tool call requiring approval."""
        step = await self.db.execute(
            select(AgentStep).where(AgentStep.id == step_id)
        )
        step = step.scalar_one_or_none()
        if not step:
            raise ValueError("Step not found")
        
        execution_id = step.execution_id
        
        # Find or create an approval request for this step
        # Derive user_id from task or execution
        user_id: Optional[uuid.UUID] = None
        if step.task and step.task.creator_id:
            user_id = step.task.creator_id
        elif step.execution and step.execution.task and step.execution.task.creator_id:
            user_id = step.execution.task.creator_id
        
        if not user_id:
            raise ValueError("Cannot determine user for approval decision")
        
        approval_request = await self.db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.step_id == step_id,
                ApprovalRequest.status == ApprovalStatus.PENDING,
            )
        )
        approval_request = approval_request.scalar_one_or_none()
        
        if not approval_request:
            approval_request = ApprovalRequest(
                task_id=step.task_id,
                execution_id=execution_id,
                step_id=step.id,
                requester_id=user_id,
                scope=ApprovalScope.TOOL_CALL,
                status=ApprovalStatus.PENDING,
                title=f"Approve tool call: {step.tool}",
                description=step.name or "",
                action=f"tool_call:{step.tool}",
                parameters=step.parameters or {},
            )
            self.db.add(approval_request)
            await self.db.flush()
        
        # Create decision
        decision = ApprovalDecision(
            request_id=approval_request.id,
            decider_id=user_id,
            status=ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED,
            feedback=feedback,
        )
        self.db.add(decision)
        await self.db.flush()
        
        # Update approval request
        approval_request.status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
        approval_request.decision_made_by = user_id
        approval_request.decision_at = datetime.now(timezone.utc)
        approval_request.decision_feedback = feedback
        await self.db.flush()
        
        # Update step status based on decision
        if approved:
            step.status = "running"
            step.approved_at = datetime.now(timezone.utc)
        else:
            step.status = "failed"
            step.error = feedback or "Tool call rejected by user"
        
        await self.db.flush()
        
        ExecutionAgent._get_approval_event(step.id).set()
        
        # Emit tool call approval event
        await self.event_bus.emit(
            event_type=AgentEventType.APPROVAL_GRANTED if approved else AgentEventType.APPROVAL_REJECTED,
            data={"step_id": str(step.id), "tool": step.tool, "approved": approved},
            entity_type="step",
            entity_id=step.id,
            task_id=step.task_id,
            broadcast_scope=f"task:{step.task_id}",
        )
        
        return step
    
    async def get_checkpoints(self, execution_id: UUID):
        """Get all checkpoints for an execution."""
        from app.models.models import AgentCheckpoint
        result = await self.db.execute(
            select(AgentCheckpoint)
            .where(AgentCheckpoint.execution_id == execution_id)
            .order_by(AgentCheckpoint.created_at)
        )
        return list(result.scalars().all())