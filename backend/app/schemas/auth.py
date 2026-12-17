"""
Authentication schemas.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from uuid import UUID


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100, pattern=r'^[a-zA-Z0-9_-]+$')
    password: str = Field(..., min_length=12, max_length=128)
    full_name: Optional[str] = Field(None, max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    remember_me: bool = False
    mfa_code: Optional[str] = Field(None, pattern=r'^\d{6}$')


class TokenData(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    refresh_token: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    password: str = Field(..., min_length=12, max_length=128)


class EmailVerificationRequest(BaseModel):
    token: str


class MFASetupResponse(BaseModel):
    secret: str
    qr_code: str
    recovery_codes: List[str]


class MFAVerifyRequest(BaseModel):
    code: str = Field(..., pattern=r'^\d{6}$')


class OAuth2AuthorizeResponse(BaseModel):
    url: str
    state: str


class UserBase(BaseModel):
    email: EmailStr
    username: str
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    role: str
    is_active: bool
    is_verified: bool
    mfa_enabled: bool
    preferences: dict
    created_at: datetime
    updated_at: datetime


class User(UserBase):
    id: UUID
    last_login_at: Optional[datetime] = None
    email_verified_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, max_length=255)
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    preferences: Optional[dict] = None


class UserSession(BaseModel):
    id: UUID
    user_id: UUID
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class APIKeyBase(BaseModel):
    name: str
    key_prefix: str
    scopes: List[str]
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: datetime


class APIKey(APIKeyBase):
    id: UUID

    model_config = ConfigDict(from_attributes=True)


class APIKeyCreate(BaseModel):
    name: str = Field(..., max_length=100)
    scopes: List[str]
    expires_at: Optional[datetime] = None


class APIKeyResponse(APIKey):
    key: str


# Agent Schemas
class AgentTaskBase(BaseModel):
    title: str
    description: str
    task_type: str = "general"
    priority: int = 0
    context: Dict[str, Any] = {}


class AgentTaskCreate(AgentTaskBase):
    pass


class AgentTask(AgentTaskBase):
    id: UUID
    project_id: UUID
    creator_id: UUID
    status: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    total_tokens: int
    total_cost: float
    metadata: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentPlanBase(BaseModel):
    description: str
    steps: List[Dict[str, Any]]


class AgentPlan(AgentPlanBase):
    id: UUID
    task_id: UUID
    version: int
    is_active: bool
    approved_by_id: Optional[UUID] = None
    approved_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentPlanApprove(BaseModel):
    approved: bool
    feedback: Optional[str] = None


class AgentExecutionBase(BaseModel):
    task_id: UUID
    plan_id: Optional[UUID] = None
    status: str
    current_step: int
    total_steps: int
    logs: List[Dict[str, Any]] = []
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    tokens_used: int
    cost: float


class AgentExecution(AgentExecutionBase):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentStepBase(BaseModel):
    task_id: UUID
    execution_id: Optional[UUID] = None
    step_number: int
    name: str
    description: str
    tool: Optional[str] = None
    parameters: Dict[str, Any] = {}
    status: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    requires_approval: bool
    approved_by_id: Optional[UUID] = None
    approved_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    tokens_used: int
    cost: float


class AgentStep(AgentStepBase):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ToolApprovalRequest(BaseModel):
    tool_call_id: UUID
    approved: bool
    feedback: Optional[str] = None


# Terminal Schemas
class ExecutionEnvironmentBase(BaseModel):
    name: str
    image: str
    dockerfile: Optional[str] = None
    environment_variables: Dict[str, str] = {}
    working_directory: str = "/workspace"
    cpu_limit: float = 2.0
    memory_limit_mb: int = 4096
    disk_limit_mb: int = 10240
    network_enabled: bool = False
    gpu_enabled: bool = False
    timeout_seconds: int = 300


class ExecutionEnvironmentCreate(ExecutionEnvironmentBase):
    pass


class ExecutionEnvironment(ExecutionEnvironmentBase):
    id: UUID
    project_id: UUID
    status: str
    container_id: Optional[str] = None
    is_default: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TerminalSessionBase(BaseModel):
    environment_id: UUID
    name: str
    shell: str = "bash"
    cols: int = 80
    rows: int = 24


class TerminalSessionCreate(TerminalSessionBase):
    pass


class TerminalSession(TerminalSessionBase):
    id: UUID
    user_id: UUID
    status: str
    pid: Optional[int] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CommandExecute(BaseModel):
    command: str
    timeout: int = 30


class CommandResult(BaseModel):
    exit_code: int
    output: str
    error_output: str
    duration_ms: int


class TerminalCommand(BaseModel):
    id: UUID
    session_id: UUID
    command: str
    exit_code: Optional[int] = None
    output: Optional[str] = None
    error_output: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: int

    model_config = ConfigDict(from_attributes=True)


# Git Schemas
class GitCommitRequest(BaseModel):
    message: str
    files: Optional[List[str]] = None
    amend: bool = False
    signoff: bool = False


class GitPushRequest(BaseModel):
    remote: str = "origin"
    branch: Optional[str] = None
    force: bool = False
    tags: bool = False


class GitPullRequest(BaseModel):
    remote: str = "origin"
    branch: Optional[str] = None
    rebase: bool = False


# Review / PR Schemas
class ReviewRequestCreate(BaseModel):
    project_id: UUID
    title: str
    description: Optional[str] = None
    source_branch: str
    target_branch: str
    reviewers: Optional[List[str]] = None
    is_draft: bool = False


class ReviewCommentCreate(BaseModel):
    content: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    side: Optional[str] = None


class ReviewRequest(BaseModel):
    id: UUID
    project_id: UUID
    author_id: UUID
    title: str
    description: Optional[str] = None
    source_branch: str
    target_branch: str
    status: str
    is_draft: bool
    reviewers: List[UUID]
    approved_by: List[UUID]
    changes_requested_by: List[UUID]
    created_at: datetime
    base_commit: Optional[str] = None
    head_commit: Optional[str] = None


class ReviewComment(BaseModel):
    id: UUID
    review_request_id: UUID
    author_id: UUID
    content: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    side: Optional[str] = None
    is_resolved: bool = False
    resolved_by_id: Optional[UUID] = None
    resolved_at: Optional[datetime] = None
    parent_id: Optional[UUID] = None
    suggestion: Optional[str] = None
    created_at: datetime