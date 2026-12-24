"""
Authentication schemas.
"""

import enum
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
    task_model_metadata: Dict[str, Any]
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


class TerminalSessionCreate(BaseModel):
    name: str
    shell: str = "bash"
    cols: int = 80
    rows: int = 24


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


# Workspace Schemas
class WorkspaceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    settings: Dict[str, Any] = {}


class WorkspaceCreate(WorkspaceBase):
    organization_id: UUID


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    slug: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    settings: Optional[Dict[str, Any]] = None


class Workspace(WorkspaceBase):
    id: UUID
    organization_id: UUID

    model_config = ConfigDict(from_attributes=True)


class WorkspaceMemberBase(BaseModel):
    role: str


class WorkspaceMemberCreate(WorkspaceMemberBase):
    user_id: UUID


class WorkspaceMember(WorkspaceMemberBase):
    id: UUID
    workspace_id: UUID
    user_id: UUID

    model_config = ConfigDict(from_attributes=True)


# Organization Schemas
class OrganizationRole(str, enum.Enum):
    owner = "owner"
    admin = "admin"
    member = "member"


class OrganizationBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    avatar_url: Optional[str] = Field(None, max_length=500)
    settings: Dict[str, Any] = {}


class OrganizationCreate(OrganizationBase):
    billing_email: Optional[str] = Field(None, max_length=255)
    billing_plan: str = Field(default="free", max_length=50)
    billing_status: str = Field(default="active", max_length=50)


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    slug: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    avatar_url: Optional[str] = Field(None, max_length=500)
    settings: Optional[Dict[str, Any]] = None


class Organization(OrganizationBase):
    id: UUID

    model_config = ConfigDict(from_attributes=True)


class OrganizationMemberBase(BaseModel):
    role: OrganizationRole


class OrganizationMemberCreate(OrganizationMemberBase):
    user_id: UUID


class OrganizationMember(OrganizationMemberBase):
    id: UUID
    organization_id: UUID
    user_id: UUID
    invited_by_id: Optional[UUID] = None
    invited_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationMemberInvite(BaseModel):
    email: EmailStr
    role: OrganizationRole = OrganizationRole.member
    message: Optional[str] = None


class OrganizationMemberUpdate(BaseModel):
    role: OrganizationRole


# Model Provider Schemas
class ProviderType(str, enum.Enum):
    openai = "openai"
    anthropic = "anthropic"
    openrouter = "openrouter"
    google = "google"
    cohere = "cohere"
    mistral = "mistral"
    local = "local"
    custom = "custom"


class ModelProviderBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    provider_type: ProviderType
    api_base_url: Optional[str] = Field(None, max_length=500)
    models: List[str] = []
    default_model: Optional[str] = Field(None, max_length=100)
    is_enabled: bool = True
    priority: int = 0
    rate_limit_rpm: Optional[int] = Field(None, ge=1)
    rate_limit_tpm: Optional[int] = Field(None, ge=1)
    monthly_budget: Optional[float] = Field(None, ge=0)


class ModelProviderCreate(ModelProviderBase):
    api_key: str = Field(..., min_length=1)


class ModelProviderUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    provider_type: Optional[ProviderType] = None
    api_base_url: Optional[str] = Field(None, max_length=500)
    api_key: Optional[str] = Field(None, min_length=1)
    models: Optional[List[str]] = None
    default_model: Optional[str] = Field(None, max_length=100)
    is_enabled: Optional[bool] = None
    priority: Optional[int] = None
    rate_limit_rpm: Optional[int] = Field(None, ge=1)
    rate_limit_tpm: Optional[int] = Field(None, ge=1)
    monthly_budget: Optional[float] = Field(None, ge=0)


class ModelProvider(ModelProviderBase):
    id: UUID
    organization_id: UUID
    api_key_masked: Optional[str] = None
    has_api_key: bool = False
    current_month_spend: float
    last_used_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Project Schemas
class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    language: Optional[str] = Field(None, max_length=50)
    framework: Optional[str] = Field(None, max_length=100)


class ProjectCreate(ProjectBase):
    """workspace_id is provided as a query parameter by the create_project endpoint."""


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    language: Optional[str] = Field(None, max_length=50)
    framework: Optional[str] = Field(None, max_length=100)


class Project(ProjectBase):
    id: UUID
    workspace_id: UUID
    is_archived: bool = False

    model_config = ConfigDict(from_attributes=True)


class ProjectMemberBase(BaseModel):
    role: str


class ProjectMemberAdd(ProjectMemberBase):
    user_id: UUID


class ProjectMember(ProjectMemberBase):
    id: UUID
    project_id: UUID
    user_id: UUID

    model_config = ConfigDict(from_attributes=True)


class ProjectMemberUpdate(BaseModel):
    role: str


# Repository Schemas
class RepositoryProvider(str, enum.Enum):
    github = "github"
    gitlab = "gitlab"
    bitbucket = "bitbucket"
    azure_devops = "azure_devops"
    generic = "generic"
    local = "local"


class RepositoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=1, max_length=100)
    provider: RepositoryProvider
    external_id: Optional[str] = Field(None, max_length=255)
    url: Optional[str] = Field(None, max_length=500)
    full_name: Optional[str] = Field(None, max_length=500)
    clone_url: Optional[str] = Field(None, max_length=500)
    ssh_url: Optional[str] = Field(None, max_length=500)
    default_branch: str = Field(default="main", max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    is_private: bool = False


class RepositoryCreate(RepositoryBase):
    project_id: UUID


class RepositoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=1, max_length=100)
    url: Optional[str] = Field(None, max_length=500)
    full_name: Optional[str] = Field(None, max_length=500)
    clone_url: Optional[str] = Field(None, max_length=500)
    ssh_url: Optional[str] = Field(None, max_length=500)
    default_branch: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    is_private: Optional[bool] = None


class Repository(RepositoryBase):
    id: UUID
    project_id: UUID
    sync_status: str = "pending"
    commit_count: int = 0
    file_count: int = 0
    size_bytes: int = 0

    model_config = ConfigDict(from_attributes=True)


# Conversation and Message Schemas
class ConversationBase(BaseModel):
    project_id: UUID
    title: Optional[str] = Field(None, max_length=500)
    model: Optional[str] = Field(None, max_length=100)
    system_prompt: Optional[str] = Field(None, max_length=5000)
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    is_pinned: bool = False
    is_archived: bool = False


class ConversationCreate(ConversationBase):
    pass


class ConversationUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=500)
    model: Optional[str] = Field(None, max_length=100)
    is_pinned: Optional[bool] = None
    is_archived: Optional[bool] = None


class Conversation(ConversationBase):
    id: UUID

    model_config = ConfigDict(from_attributes=True)


class MessageBase(BaseModel):
    conversation_id: UUID
    role: str
    content: str
    tool_calls: Optional[Dict[str, Any]] = None
    tool_call_id: Optional[str] = Field(None, max_length=100)
    model: Optional[str] = Field(None, max_length=100)
    tokens_input: Optional[int] = None
    tokens_output: Optional[int] = None
    cost: Optional[float] = None


class MessageCreate(MessageBase):
    pass


class Message(MessageBase):
    id: UUID

    model_config = ConfigDict(from_attributes=True)


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[UUID] = None
    context: Optional[Dict[str, Any]] = None
    stream: Optional[bool] = None


class ChatResponse(BaseModel):
    response: str
    conversation_id: UUID
    model: str
    tokens_used: int