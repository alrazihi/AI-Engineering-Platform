# Agent Architecture

## Overview

Sowft Coder's multi-agent engineering system centers on an orchestrator that assigns work to specialized agents. Each agent has a defined role, capabilities, and tools. The orchestrator remains independent of the frontend and individual AI model providers.

## Agent Roles

| Agent | Responsibility | Tools |
|-------|---------------|-------|
| Architect | Understands requirements, designs solutions | read_file, search_code, plan |
| Repository Analyst | Maps codebase, dependencies, architecture | read_file, search_code, index_repo |
| Developer | Implements features, modifies files | read_file, write_file, edit_file, search_code |
| Frontend Specialist | React, UI, browser implementation | read_file, write_file, edit_file, search_code |
| Backend Specialist | APIs, databases, business logic | read_file, write_file, edit_file, search_code, execute_command |
| Test Engineer | Creates and runs tests | write_file, edit_file, execute_command, run_tests |
| Debugger | Investigates failures, proposes fixes | read_file, edit_file, execute_command, run_tests |
| Security Reviewer | Reviews vulnerabilities, access controls | read_file, search_code |
| Code Reviewer | Reviews diffs, implementation quality | read_file, search_code, diff |

## Orchestrator Lifecycle

1. **Understand** — Parse user task request
2. **Investigate** — Query repository index, code symbols, dependencies
3. **Plan** — Generate implementation plan with ordered steps
4. **Delegate** — Assign tasks to appropriate specialist agents
5. **Coordinate** — Manage task dependencies, shared file conflicts
6. **Execute** — Run agent steps via ToolExecutor with validation
7. **Test** — Test Engineer runs test suites
8. **Debug** — Debugger investigates failures, proposes corrections
9. **Review** — Security Reviewer + Code Reviewer validate changes
10. **Present** — Human approves or rejects final changes

## Task Ownership & Conflict Prevention

- **Task Ownership**: Each task assigned to one agent at a time
- **File Conflict Detection**: Checks if another task is editing the same files
- **Checkpoints**: AgentExecution checkpoints saved before each step
- **Git Worktrees**: Isolated workspaces for parallel agent execution
- **Approval Gates**: Steps marked `requires_approval` pause for human sign-off

## Agent Flow

```
User Task → Orchestrator
  → Investigate repo → Generate Plan
  → Plan Approval (human gate)
  → Delegate steps to agents
    → Agent validates tool call against schema
    → ToolExecutor executes tool
    → Result recorded, checkpoint saved
    → WebSocket broadcast progress
  → If tests fail → Debugger investigates
  → Security + Code Review → Final approval
```

## Tool Registry

Built-in tools (defined in `backend/app/services/agents.py:ToolRegistry`):

- `read_file` — Read file contents (path containment enforced)
- `write_file` — Write/create file (path containment enforced)
- `edit_file` — Edit file (path containment enforced)
- `search_code` — Semantic/code search across repository
- `execute_command` — Run shell command (permissioned, allowlisted)
- `run_tests` — Run project test suite
- `git_*` — Git operations (clone, status, diff, commit, push, pull)
- `index_repo` — Trigger repository indexing

Each tool has:
- JSON schema for parameter validation
- `requires_approval` flag
- `destructive` flag
- Safety checks (path containment, command allowlisting)

## State Persistence

- **AgentTask**: Task definition, status, result
- **AgentPlan**: Versioned plans with approval tracking
- **AgentExecution**: Execution records with logs
- **AgentStep**: Individual step execution with tool calls
- **AgentToolCall**: Granular tool call records

## Orchestrator Independence

- No direct frontend references
- No model-provider-specific logic
- Communicates via database + WebSocket events
- Runnable as standalone background worker
- Provider abstraction in `backend/app/services/assistant.py`