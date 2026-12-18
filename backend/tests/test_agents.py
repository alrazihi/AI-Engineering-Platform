"""
Unit tests for agent orchestration.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone

from app.services.agents import (
    ToolRegistry, ToolExecutor, PlanningAgent, ExecutionAgent, AgentOrchestrator,
    Tool, ToolCategory
)
from app.models.models import (
    AgentTask, AgentPlan, AgentExecution, AgentStep, AgentToolCall,
    Project, User, ExecutionEnvironment, TerminalSession
)
from app.services.assistant import ChatCompletionRequest, ChatMessage, ToolDefinition


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    return AsyncMock()


@pytest.fixture
def tool_registry():
    """Create a fresh tool registry."""
    registry = ToolRegistry()
    return registry


class TestToolRegistry:
    """Tests for ToolRegistry."""
    
    def test_default_tools_registered(self, tool_registry):
        """Test that default tools are registered."""
        tools = tool_registry.get_all()
        tool_names = [t.name for t in tools]
        
        assert "read_file" in tool_names
        assert "write_file" in tool_names
        assert "edit_file" in tool_names
        assert "list_files" in tool_names
        assert "search_code" in tool_names
        assert "execute_command" in tool_names
        assert "git_status" in tool_names
        assert "git_diff" in tool_names
        assert "git_commit" in tool_names
        assert "analyze_dependencies" in tool_names
    
    def test_tool_categories(self, tool_registry):
        """Test tool categorization."""
        file_tools = tool_registry.get_by_category(ToolCategory.FILE)
        search_tools = tool_registry.get_by_category(ToolCategory.SEARCH)
        execute_tools = tool_registry.get_by_category(ToolCategory.EXECUTE)
        git_tools = tool_registry.get_by_category(ToolCategory.GIT)
        
        assert len(file_tools) >= 4
        assert len(search_tools) >= 1
        assert len(execute_tools) >= 1
        assert len(git_tools) >= 3
    
    def test_tool_approval_flags(self, tool_registry):
        """Test approval requirement flags."""
        read_tool = tool_registry.get("read_file")
        write_tool = tool_registry.get("write_file")
        exec_tool = tool_registry.get("execute_command")
        
        assert read_tool.requires_approval is False
        assert write_tool.requires_approval is True
        assert exec_tool.requires_approval is True
    
    def test_openai_format(self, tool_registry):
        """Test conversion to OpenAI format."""
        openai_tools = tool_registry.to_openai_format()
        
        assert len(openai_tools) > 0
        for tool in openai_tools:
            assert tool["type"] == "function"
            assert "name" in tool["function"]
            assert "description" in tool["function"]
            assert "parameters" in tool["function"]
    
    def test_register_custom_tool(self, tool_registry):
        """Test registering a custom tool."""
        custom_tool = Tool(
            name="custom_tool",
            description="A custom tool",
            category=ToolCategory.ANALYZE,
            parameters={"type": "object", "properties": {}},
        )
        
        tool_registry.register(custom_tool)
        
        retrieved = tool_registry.get("custom_tool")
        assert retrieved is not None
        assert retrieved.name == "custom_tool"


class TestToolExecutor:
    """Tests for ToolExecutor."""
    
    @pytest.fixture
    def mock_db(self):
        return AsyncMock()
    
    @pytest.fixture
    def executor(self, mock_db):
        return ToolExecutor(mock_db, uuid4())
    
    @pytest.mark.asyncio
    async def test_unknown_tool(self, executor):
        """Test executing unknown tool."""
        result = await executor.execute("unknown_tool", {})
        
        assert "error" in result
        assert "Unknown tool" in result["error"]
    
    @pytest.mark.asyncio
    async def test_read_file_not_found(self, executor, mock_db):
        """Test reading non-existent file."""
        # Mock no repository
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result
        
        result = await executor.execute("read_file", {"path": "nonexistent.py"})
        
        assert "error" in result
        assert "repository" in result["error"].lower()


class TestPlanningAgent:
    """Tests for PlanningAgent."""
    
    @pytest.fixture
    def mock_db(self):
        return AsyncMock()
    
    @pytest.fixture
    def planning_agent(self, mock_db):
        return PlanningAgent(mock_db)
    
    @pytest.fixture
    def sample_task(self):
        return AgentTask(
            id=uuid4(),
            project_id=uuid4(),
            creator_id=uuid4(),
            title="Create a hello world function",
            description="Create a simple Python function that prints hello world",
            task_type="code_generation",
            context={"language": "python"},
        )
    
    @pytest.fixture
    def sample_project(self):
        return Project(
            id=uuid4(),
            name="Test Project",
        )
    
    def test_build_planning_prompt(self, planning_agent, sample_task, sample_project):
        """Test planning prompt generation."""
        prompt = planning_agent._build_planning_prompt(sample_task, sample_project)
        
        assert "Create a hello world function" in prompt
        assert "simple Python function" in prompt
        assert "python" in prompt
        assert "read_file" in prompt  # Tool names should be in prompt
    
    def test_parse_plan_json(self, planning_agent):
        """Test parsing JSON plan."""
        json_plan = '''[
            {"step_number": 1, "name": "Create file", "tool": "write_file", "parameters": {"path": "hello.py", "content": "print('hello')"}},
            {"step_number": 2, "name": "Run file", "tool": "execute_command", "parameters": {"command": "python hello.py"}}
        ]'''
        
        steps = planning_agent._parse_plan(json_plan)
        
        assert len(steps) == 2
        assert steps[0]["name"] == "Create file"
        assert steps[0]["tool"] == "write_file"
        assert steps[1]["tool"] == "execute_command"
    
    def test_parse_plan_markdown(self, planning_agent):
        """Test parsing plan from markdown code block."""
        markdown_plan = '''```json
[
    {"step_number": 1, "name": "Test", "tool": "read_file", "parameters": {"path": "test.py"}}
]
```'''
        
        steps = planning_agent._parse_plan(markdown_plan)
        
        assert len(steps) == 1
        assert steps[0]["name"] == "Test"


class TestExecutionAgent:
    """Tests for ExecutionAgent."""
    
    @pytest.fixture
    def mock_db(self):
        return AsyncMock()
    
    @pytest.fixture
    def execution_agent(self, mock_db):
        agent = ExecutionAgent(mock_db)
        # Mock tool executor
        from unittest.mock import AsyncMock, MagicMock
        mock_executor = MagicMock()
        mock_executor.execute = AsyncMock()
        agent.tool_executor = mock_executor
        return agent
    
    @pytest.fixture
    def sample_execution(self):
        task = AgentTask(
            id=uuid4(),
            project_id=uuid4(),
            creator_id=uuid4(),
            title="Test Task",
            description="Test",
        )
        execution = AgentExecution(
            id=uuid4(),
            task_id=task.id,
            plan_id=uuid4(),
            status="pending",
            current_step=0,
            total_steps=2,
        )
        execution.task = task
        return execution
    
    @pytest.fixture
    def sample_plan(self):
        return AgentPlan(
            id=uuid4(),
            task_id=uuid4(),
            version=1,
            description="Test plan",
            steps=[
                {"step_number": 1, "name": "Step 1", "tool": "read_file", "parameters": {"path": "test.py"}},
                {"step_number": 2, "name": "Step 2", "tool": "write_file", "parameters": {"path": "out.py", "content": "test"}},
            ],
        )
    
    @pytest.mark.asyncio
    async def test_execute_steps(self, execution_agent, sample_execution, sample_plan, mock_db):
        """Test executing plan steps."""
        # Mock tool executor results
        mock_execute = AsyncMock(side_effect=[
            {"content": "file content"},
            {"success": True},
        ])
        
        # Patch ToolExecutor to return our mock
        with patch('app.services.agents.ToolExecutor') as mock_tool_executor_class:
            mock_tool_executor_class.return_value.execute = mock_execute
            
            # Mock database operations
            mock_result = MagicMock()
            mock_result.scalar_one_or_none = MagicMock(return_value=None)
            mock_db.execute = AsyncMock(return_value=mock_result)
            mock_db.flush = AsyncMock()
            mock_db.add = MagicMock()
            
            events = []
            async for event in execution_agent.execute(sample_execution, sample_plan):
                events.append(event)
            
            # Should have step started and completed events
            assert len(events) >= 4  # 2 steps * (started + completed)
            
            # Check tool executor was called
            assert mock_execute.call_count == 2
    @pytest.mark.asyncio
    async def test_execute_with_approval(self, execution_agent, sample_execution, sample_plan, mock_db):
        """Test execution with approval-required step."""
        # Modify plan to require approval
        sample_plan.steps[0]["requires_approval"] = True

        # Mock database operations
        mock_result = MagicMock()
        mock_result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=mock_result)
        mock_db.flush = AsyncMock()
        mock_db.add = MagicMock()

        events = []
        gen = execution_agent.execute(sample_execution, sample_plan)

        # Get events one at a time; when approval_required arrives, set the approval event
        while True:
            try:
                event = await asyncio.wait_for(
                    gen.__anext__(), timeout=2.0
                )
                events.append(event)
                if event.get("type") == "approval_required":
                    # Set all pending approval events to resume execution
                    for ev in ExecutionAgent._approval_events.values():
                        ev.set()
            except StopAsyncIteration:
                break
            except asyncio.TimeoutError:
                # Timeout waiting for events - this shouldn't happen in normal operation
                break

        # Should have approval required event
        approval_events = [e for e in events if e.get("type") == "approval_required"]
        assert len(approval_events) == 1

        # After approval, the execution should complete all steps
        # (tool executor mock returns success, but the mock_execute in
        # test_execute_steps sets the call_count; we just verify approval event received)

class TestAgentOrchestrator:
    """Tests for AgentOrchestrator."""
    
    @pytest.fixture
    def mock_db(self):
        return AsyncMock()
    
    @pytest.fixture
    def orchestrator(self, mock_db):
        return AgentOrchestrator(mock_db)
    
    @pytest.mark.asyncio
    async def test_create_task(self, orchestrator, mock_db):
        """Test creating a new task."""
        project_id = uuid4()
        creator_id = uuid4()

        mock_db.add = MagicMock()
        mock_db.flush = AsyncMock()

        # Mock sequence query for event recorder (returns None for first event)
        mock_seq_result = MagicMock()
        mock_seq_result.scalar_one_or_none.return_value = None
        mock_db.execute.side_effect = [mock_seq_result]

        task = await orchestrator.create_task(
            project_id=project_id,
            creator_id=creator_id,
            title="Test Task",
            description="Test Description",
            task_type="code_generation",
        )

        assert task.title == "Test Task"
        assert task.description == "Test Description"
        assert task.task_type == "code_generation"
        assert task.status == "pending"
        assert task.project_id == project_id
        assert task.creator_id == creator_id
        # db.add called for task and for the AgentEvent created by event recorder
        assert mock_db.add.call_count >= 1
        mock_db.flush.assert_called()
    
    @pytest.mark.asyncio
    async def test_plan_task(self, orchestrator, mock_db):
        """Test creating a plan for a task."""
        task_id = uuid4()
        project_id = uuid4()

        # Mock task
        task = AgentTask(
            id=task_id,
            project_id=project_id,
            title="Test",
            description="Test",
        )
        
        # Mock project
        project = Project(
            id=project_id,
            name="Test Project",
        )
        
        # Mock database execute results in call order:
        # 1st: get task, 2nd: event sequence (TASK_UPDATED), 3rd: get project (in create_plan),
        # 4th: event sequence (PLAN_GENERATED), 5th: optional extra
        mock_task_result = MagicMock()
        mock_task_result.scalar_one_or_none.return_value = task
        
        mock_seq_result1 = MagicMock()
        mock_seq_result1.scalar_one_or_none.return_value = 0
        
        mock_project_result = MagicMock()
        mock_project_result.scalar_one_or_none.return_value = project
        
        mock_seq_result2 = MagicMock()
        mock_seq_result2.scalar_one_or_none.return_value = 1
        
        mock_db.execute.side_effect = [
            mock_task_result,        # 1: get task
            mock_seq_result1,        # 2: event sequence for TASK_UPDATED
            mock_project_result,     # 3: get project (inside planning_agent.create_plan)
            mock_seq_result2,        # 4: event sequence for PLAN_GENERATED
        ]
        mock_db.flush = AsyncMock()
        mock_db.add = MagicMock()
        
        # Mock provider response
        with patch.object(orchestrator.planning_agent, 'assistant') as mock_assistant:
            mock_provider = AsyncMock()
            mock_provider.chat_completion = AsyncMock(return_value=MagicMock(
                message=MagicMock(content='[{"step_number": 1, "name": "Test", "tool": "read_file", "parameters": {}}]')
            ))
            mock_assistant.get_provider = MagicMock(return_value=mock_provider)
            
            plan = await orchestrator.plan_task(task_id)
            
            assert plan is not None
            assert plan.task_id == task_id
    
    @pytest.mark.asyncio
    async def test_approve_plan(self, orchestrator, mock_db):
        """Test approving a plan."""
        task_id = uuid4()
        plan_id = uuid4()
        
        task = AgentTask(id=task_id, status="planning")
        plan = AgentPlan(id=plan_id, task_id=task_id, is_active=True)
        
        mock_task_result = MagicMock()
        mock_task_result.scalar_one_or_none.return_value = task
        mock_plan_result = MagicMock()
        mock_plan_result.scalar_one_or_none.return_value = plan
        
        # Mock sequence result for event recorder
        mock_seq_result = MagicMock()
        mock_seq_result.scalar_one_or_none.return_value = 0
        
        mock_db.execute.side_effect = [mock_task_result, mock_plan_result, mock_seq_result]
        mock_db.flush = AsyncMock()
        
        approved_plan = await orchestrator.approve_plan(task_id, True, "Looks good")
        
        assert approved_plan.is_active is True
        assert approved_plan.approved_at is not None
        assert task.status == "ready"
        
        # Test rejection
        plan2 = AgentPlan(id=uuid4(), task_id=task_id, is_active=True)
        mock_plan_result2 = MagicMock()
        mock_plan_result2.scalar_one_or_none.return_value = plan2
        
        # Reset side_effect for rejection test
        mock_db.execute.side_effect = [mock_task_result, mock_plan_result2, mock_seq_result]
        
        rejected_plan = await orchestrator.approve_plan(task_id, False, "Needs changes")
        
        assert rejected_plan.is_active is False
        assert task.status == "planning"


class TestAgentModels:
    """Tests for agent model validation."""
    
    def test_agent_task_creation(self):
        """Test creating an agent task."""
        from app.models.models import AgentTaskStatus
        
        task = AgentTask(
            project_id=uuid4(),
            creator_id=uuid4(),
            title="Test Task",
            description="Test Description",
            task_type="code_generation",
            priority=1,
            context={"language": "python"},
            status=AgentTaskStatus.PENDING,
        )
        
        assert task.title == "Test Task"
        assert task.status == AgentTaskStatus.PENDING
        assert task.priority == 1
        assert task.context["language"] == "python"
    
    def test_agent_plan_creation(self):
        """Test creating an agent plan."""
        plan = AgentPlan(
            task_id=uuid4(),
            version=1,
            description="Test plan",
            steps=[
                {"name": "Step 1", "tool": "read_file"},
                {"name": "Step 2", "tool": "write_file"},
            ],
            is_active=True,
        )
        
        assert plan.version == 1
        assert len(plan.steps) == 2
        assert plan.is_active is True
    
    def test_agent_step_approval(self):
        """Test agent step approval fields."""
        step = AgentStep(
            task_id=uuid4(),
            execution_id=uuid4(),
            step_number=1,
            name="Test Step",
            description="Test",
            tool="write_file",
            parameters={"path": "test.py"},
            requires_approval=True,
        )
        
        assert step.requires_approval is True
        assert step.approved_at is None
        assert step.approved_by_id is None