"""
Database models for AI Engineering Platform.

This module contains all SQLAlchemy 2.0 models organized by domain.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)

if TYPE_CHECKING:
    from collections.abc import Sequence


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


# ============================================================================
# Enums
# ============================================================================

class UserRole(str, enum.Enum):
    """Global user roles."""
    USER = "user"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


class OrganizationRole(str, enum.Enum):
    """Organization membership roles."""
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class WorkspaceRole(str, enum.Enum):
    """Workspace membership roles."""
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class ProjectRole(str, enum.Enum):
    """Project membership roles."""
    OWNER = "owner"
    ADMIN = "admin"
    DEVELOPER = "developer"
    VIEWER = "viewer"


class RepositoryProvider(str, enum.Enum):
    """Git repository providers."""
    GITHUB = "github"
    GITLAB = "gitlab"
    BITBUCKET = "bitbucket"
    AZURE_DEVOPS = "azure_devops"
    GENERIC = "generic"
    LOCAL = "local"


class RepositorySyncStatus(str, enum.Enum):
    """Repository synchronization status."""
    PENDING = "pending"
    CLONING = "cloning"
    INDEXING = "indexing"
    READY = "ready"
    ERROR = "error"
    OUTDATED = "outdated"


class AgentTaskStatus(str, enum.Enum):
    """Agent task execution status."""
    PENDING = "pending"
    PLANNING = "planning"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentStepStatus(str, enum.Enum):
    """Agent step execution status."""
    PENDING = "pending"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ToolCallStatus(str, enum.Enum):
    """Tool call status."""
    PENDING = "pending"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class AgentRole(str, enum.Enum):
    """Specialized agent roles."""
    ARCHITECTURE = "architecture"
    IMPLEMENTATION = "implementation"
    TESTING = "testing"
    DEBUGGING = "debugging"
    CODE_REVIEW = "code_review"
    GENERAL = "general"
    REPOSITORY_ANALYST = "repository_analyst"
    FRONTEND_DEVELOPER = "frontend_developer"
    BACKEND_DEVELOPER = "backend_developer"
    SECURITY_REVIEWER = "security_reviewer"


class ConversationRole(str, enum.Enum):
    """Conversation message roles."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ProviderType(str, enum.Enum):
    """LLM provider types."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    COHERE = "cohere"
    MISTRAL = "mistral"
    LOCAL = "local"
    OPENROUTER = "openrouter"
    CUSTOM = "custom"


class AuditAction(str, enum.Enum):
    """Audit log actions."""
    # Auth
    LOGIN = "login"
    LOGOUT = "logout"
    REGISTER = "register"
    PASSWORD_RESET = "password_reset"
    MFA_ENABLED = "mfa_enabled"
    MFA_DISABLED = "mfa_disabled"
    API_REQUEST = "api_request"
    # Organization
    ORG_CREATE = "org_create"
    ORG_UPDATE = "org_update"
    ORG_DELETE = "org_delete"
    ORG_MEMBER_INVITE = "org_member_invite"
    ORG_MEMBER_REMOVE = "org_member_remove"
    ORG_MEMBER_ROLE_CHANGE = "org_member_role_change"
    # Workspace
    WORKSPACE_CREATE = "workspace_create"
    WORKSPACE_UPDATE = "workspace_update"
    WORKSPACE_DELETE = "workspace_delete"
    # Project
    PROJECT_CREATE = "project_create"
    PROJECT_UPDATE = "project_update"
    PROJECT_DELETE = "project_delete"
    PROJECT_MEMBER_ADD = "project_member_add"
    PROJECT_MEMBER_REMOVE = "project_member_remove"
    PROJECT_MEMBER_ROLE_CHANGE = "project_member_role_change"
    # Repository
    REPO_CONNECT = "repo_connect"
    REPO_DISCONNECT = "repo_disconnect"
    REPO_SYNC = "repo_sync"
    # Agent
    AGENT_TASK_CREATE = "agent_task_create"
    AGENT_TASK_START = "agent_task_start"
    AGENT_TASK_COMPLETE = "agent_task_complete"
    AGENT_TASK_FAIL = "agent_task_fail"
    AGENT_TOOL_APPROVE = "agent_tool_approve"
    AGENT_TOOL_REJECT = "agent_tool_reject"
    # Git
    GIT_COMMIT = "git_commit"
    GIT_PUSH = "git_push"
    GIT_PULL = "git_pull"
    GIT_MERGE = "git_merge"
    PR_CREATE = "pr_create"
    PR_MERGE = "pr_merge"
    PR_CLOSE = "pr_close"
    # Provider
    PROVIDER_ADD = "provider_add"
    PROVIDER_UPDATE = "provider_update"
    PROVIDER_DELETE = "provider_delete"
    # Settings
    SETTINGS_CHANGE = "settings_change"


# ============================================================================
# Mixins
# ============================================================================

class TimestampMixin:
    """Mixin for created_at and updated_at timestamps."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class UUIDMixin:
    """Mixin for UUID primary key."""

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )


# ============================================================================
# Core Models
# ============================================================================

class User(UUIDMixin, TimestampMixin, Base):
    """User account."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=UserRole.USER,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mfa_secret: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    preferences: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    # Relationships
    organization_memberships: Mapped[list[OrganizationMember]] = relationship(
        back_populates="user", cascade="all, delete-orphan",
        foreign_keys="OrganizationMember.user_id"
    )
    workspace_memberships: Mapped[list[WorkspaceMember]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    project_memberships: Mapped[list[ProjectMember]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    sessions: Mapped[list[UserSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    api_keys: Mapped[list[APIKey]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    agent_tasks: Mapped[list[AgentTask]] = relationship(
        back_populates="creator", cascade="all, delete-orphan"
    )


class UserSession(UUIDMixin, TimestampMixin, Base):
    """User session for token management."""

    __tablename__ = "user_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    refresh_token_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")

    __table_args__ = (
        Index("ix_user_sessions_user_expires", "user_id", "expires_at"),
    )


class APIKey(UUIDMixin, TimestampMixin, Base):
    """API key for programmatic access."""

    __tablename__ = "api_keys"

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    key_prefix: Mapped[str] = mapped_column(String(20), nullable=False)
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="api_keys")


# ============================================================================
# Organization Models
# ============================================================================

class Organization(UUIDMixin, TimestampMixin, Base):
    """Organization/team."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    billing_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    billing_plan: Mapped[str] = mapped_column(String(50), default="free", nullable=False)
    billing_status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)

    # Relationships
    members: Mapped[list[OrganizationMember]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )
    workspaces: Mapped[list[Workspace]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )
    providers: Mapped[list[ModelProvider]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )


class OrganizationMember(UUIDMixin, TimestampMixin, Base):
    """Organization membership."""

    __tablename__ = "organization_members"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[OrganizationRole] = mapped_column(
        Enum(OrganizationRole, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=OrganizationRole.MEMBER,
        nullable=False,
    )
    invited_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    invited_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    joined_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="organization_memberships", foreign_keys=[user_id])
    invited_by: Mapped[Optional[User]] = relationship(foreign_keys=[invited_by_id])

    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", name="uq_org_member"),
    )


class Workspace(UUIDMixin, TimestampMixin, Base):
    """Workspace within an organization."""

    __tablename__ = "workspaces"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="workspaces")
    members: Mapped[list[WorkspaceMember]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan"
    )
    projects: Mapped[list[Project]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_workspace_slug"),
    )


class WorkspaceMember(UUIDMixin, TimestampMixin, Base):
    """Workspace membership."""

    __tablename__ = "workspace_members"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[WorkspaceRole] = mapped_column(
        Enum(WorkspaceRole, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=WorkspaceRole.MEMBER,
        nullable=False,
    )

    workspace: Mapped[Workspace] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="workspace_memberships")

    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),
    )


# ============================================================================
# Project Models
# ============================================================================

class Project(UUIDMixin, TimestampMixin, Base):
    """Project within a workspace."""

    __tablename__ = "projects"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    default_branch: Mapped[str] = mapped_column(String(100), default="main", nullable=False)
    language: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    framework: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    build_command: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    test_command: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    dev_command: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    install_command: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    workspace: Mapped[Workspace] = relationship(back_populates="projects")
    members: Mapped[list[ProjectMember]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    repositories: Mapped[list[Repository]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    agent_tasks: Mapped[list[AgentTask]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    memory_entries: Mapped[list[MemoryEntry]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    context: Mapped[Optional[ProjectContext]] = relationship(
        back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    index_jobs: Mapped[list[IndexJob]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    review_requests: Mapped[list[ReviewRequest]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("workspace_id", "slug", name="uq_project_slug"),
    )


class ProjectMember(UUIDMixin, TimestampMixin, Base):
    """Project membership."""

    __tablename__ = "project_members"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[ProjectRole] = mapped_column(
        Enum(ProjectRole, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=ProjectRole.DEVELOPER,
        nullable=False,
    )

    project: Mapped[Project] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="project_memberships")

    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_member"),
    )


# ============================================================================
# Repository Models
# ============================================================================

class Repository(UUIDMixin, TimestampMixin, Base):
    """Git repository connection."""

    __tablename__ = "repositories"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[RepositoryProvider] = mapped_column(
        Enum(RepositoryProvider, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    clone_url: Mapped[str] = mapped_column(String(500), nullable=False)
    ssh_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    default_branch: Mapped[str] = mapped_column(String(100), default="main", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    credentials_encrypted: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    webhook_secret: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    webhook_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sync_status: Mapped[RepositorySyncStatus] = mapped_column(
        Enum(RepositorySyncStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=RepositorySyncStatus.PENDING,
        nullable=False,
    )
    sync_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    indexed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    commit_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    file_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    project: Mapped[Project] = relationship(back_populates="repositories")
    indexed_files: Mapped[list[IndexedFile]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    code_symbols: Mapped[list[CodeSymbol]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    file_embeddings: Mapped[list[FileEmbedding]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    index_jobs: Mapped[list[IndexJob]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("project_id", "provider", "external_id", name="uq_repo_external"),
    )


class IndexedFile(UUIDMixin, TimestampMixin, Base):
    """Indexed file metadata."""

    __tablename__ = "indexed_files"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    path: Mapped[str] = mapped_column(String(1000), nullable=False)
    language: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lines_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encoding: Mapped[str] = mapped_column(String(20), default="utf-8", nullable=False)
    is_binary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_indexed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    repository: Mapped[Repository] = relationship(back_populates="indexed_files")
    symbols: Mapped[list[CodeSymbol]] = relationship(
        back_populates="file", cascade="all, delete-orphan"
    )
    embeddings: Mapped[list[FileEmbedding]] = relationship(
        back_populates="file", cascade="all, delete-orphan"
    )
    outgoing_dependencies: Mapped[list[FileDependency]] = relationship(
        back_populates="from_file",
        foreign_keys="[FileDependency.from_file_id]",
        cascade="all, delete-orphan",
    )
    incoming_dependencies: Mapped[list[FileDependency]] = relationship(
        back_populates="to_file",
        foreign_keys="[FileDependency.to_file_id]",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("repository_id", "path", name="uq_indexed_file_path"),
        Index("ix_indexed_files_repo_hash", "repository_id", "content_hash"),
    )


class CodeSymbol(UUIDMixin, TimestampMixin, Base):
    """Extracted code symbol (function, class, etc.)."""

    __tablename__ = "code_symbols"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("indexed_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    qualified_name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # function, class, interface, etc.
    signature: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    docstring: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)
    start_column: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    end_column: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_exported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_async: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_generator: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    decorators: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    type_parameters: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    parameters: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    return_type: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    complexity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    extra_model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    repository: Mapped[Repository] = relationship(back_populates="code_symbols")
    file: Mapped[IndexedFile] = relationship(back_populates="symbols")
    references: Mapped[list[SymbolReference]] = relationship(
        back_populates="symbol", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_code_symbols_repo_kind", "repository_id", "kind"),
        Index("ix_code_symbols_qualified", "qualified_name"),
    )


class SymbolReference(UUIDMixin, TimestampMixin, Base):
    """Reference to a symbol from another location."""

    __tablename__ = "symbol_references"

    symbol_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("code_symbols.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("indexed_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reference_kind: Mapped[str] = mapped_column(String(50), nullable=False)  # import, call, inheritance, etc.
    line: Mapped[int] = mapped_column(Integer, nullable=False)
    column: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    symbol: Mapped[CodeSymbol] = relationship(back_populates="references")
    file: Mapped[IndexedFile] = relationship()


class FileEmbedding(UUIDMixin, TimestampMixin, Base):
    """Vector embedding for file content."""

    __tablename__ = "file_embeddings"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("indexed_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(JSON, nullable=False)  # pgvector stores as JSON
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)

    repository: Mapped[Repository] = relationship(back_populates="file_embeddings")
    file: Mapped[IndexedFile] = relationship(back_populates="embeddings")

    __table_args__ = (
        UniqueConstraint("file_id", "chunk_index", name="uq_file_embedding_chunk"),
        Index("ix_file_embeddings_repo_model", "repository_id", "model"),
    )


# ============================================================================
# Agent Models
# ============================================================================

class AgentTask(UUIDMixin, TimestampMixin, Base):
    """Agent task definition and execution."""

    __tablename__ = "agent_tasks"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    creator_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    task_type: Mapped[str] = mapped_column(String(100), default="general", nullable=False)
    agent_role: Mapped[AgentRole] = mapped_column(
        Enum(AgentRole, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=AgentRole.GENERAL,
        nullable=False,
    )
    depends_on_task_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_tasks.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    status: Mapped[AgentTaskStatus] = mapped_column(
        Enum(AgentTaskStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=AgentTaskStatus.PENDING,
        nullable=False,
        index=True,
    )
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    context: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_cost: Mapped[float] = mapped_column(default=0.0, nullable=False)
    task_model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    project: Mapped[Project] = relationship(back_populates="agent_tasks")
    creator: Mapped[User] = relationship(back_populates="agent_tasks")
    depends_on_task: Mapped[Optional["AgentTask"]] = relationship(
        remote_side="AgentTask.id",
        foreign_keys=[depends_on_task_id],
    )
    plans: Mapped[list[AgentPlan]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    executions: Mapped[list[AgentExecution]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    steps: Mapped[list[AgentStep]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class AgentPlan(UUIDMixin, TimestampMixin, Base):
    """Agent execution plan."""

    __tablename__ = "agent_plans"

    task_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    steps: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    task: Mapped[AgentTask] = relationship(back_populates="plans")
    approved_by: Mapped[Optional[User]] = relationship()


class AgentExecution(UUIDMixin, TimestampMixin, Base):
    """Agent execution run."""

    __tablename__ = "agent_executions"

    task_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    plan_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_plans.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[AgentTaskStatus] = mapped_column(
        Enum(AgentTaskStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=AgentTaskStatus.PENDING,
        nullable=False,
    )
    current_step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_steps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    logs: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost: Mapped[float] = mapped_column(default=0.0, nullable=False)
    workspace_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    task: Mapped[AgentTask] = relationship(back_populates="executions")
    plan: Mapped[Optional[AgentPlan]] = relationship()
    checkpoints: Mapped[list["AgentCheckpoint"]] = relationship(
        back_populates="execution", cascade="all, delete-orphan"
    )
    tool_calls: Mapped[list[AgentToolCall]] = relationship(
        back_populates="execution", cascade="all, delete-orphan"
    )


class AgentStep(UUIDMixin, TimestampMixin, Base):
    """Agent execution step."""

    __tablename__ = "agent_steps"

    task_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_executions.id", ondelete="SET NULL"),
        nullable=True,
    )
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    tool: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[AgentStepStatus] = mapped_column(
        Enum(AgentStepStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=AgentStepStatus.PENDING,
        nullable=False,
    )
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost: Mapped[float] = mapped_column(default=0.0, nullable=False)

    task: Mapped[AgentTask] = relationship(back_populates="steps")
    execution: Mapped[Optional[AgentExecution]] = relationship()
    approved_by: Mapped[Optional[User]] = relationship()
    tool_calls: Mapped[list[AgentToolCall]] = relationship(
        back_populates="step", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("task_id", "step_number", name="uq_agent_step_number"),
    )


class AgentToolCall(UUIDMixin, TimestampMixin, Base):
    """Tool invocation during agent execution."""

    __tablename__ = "agent_tool_calls"

    execution_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_executions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_steps.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[ToolCallStatus] = mapped_column(
        Enum(ToolCallStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=ToolCallStatus.PENDING,
        nullable=False,
    )
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    execution: Mapped[AgentExecution] = relationship(back_populates="tool_calls")
    step: Mapped[Optional[AgentStep]] = relationship(back_populates="tool_calls")
    approved_by: Mapped[Optional[User]] = relationship()


class AgentCheckpoint(UUIDMixin, TimestampMixin, Base):
    """Snapshot of execution state for checkpoint/resume support."""

    __tablename__ = "agent_checkpoints"

    execution_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_executions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    execution: Mapped[AgentExecution] = relationship(back_populates="checkpoints")


# ============================================================================
# Conversation Models
# ============================================================================

class Conversation(UUIDMixin, TimestampMixin, Base):
    """Chat conversation."""

    __tablename__ = "conversations"

    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    system_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    temperature: Mapped[float] = mapped_column(default=0.7, nullable=False)
    max_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    conversation_model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    project: Mapped[Optional[Project]] = relationship(back_populates="conversations")
    user: Mapped[User] = relationship(back_populates="conversations")
    messages: Mapped[list[Message]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at"
    )


class Message(UUIDMixin, TimestampMixin, Base):
    """Chat message."""

    __tablename__ = "messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[ConversationRole] = mapped_column(
        Enum(ConversationRole, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tool_calls: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    tool_call_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tokens_input: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_output: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost: Mapped[float] = mapped_column(default=0.0, nullable=False)
    message_model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")

    __table_args__ = (
        Index("ix_messages_conversation_created", "conversation_id", "created_at"),
    )


# ============================================================================
# Memory Models
# ============================================================================

class MemoryEntry(UUIDMixin, TimestampMixin, Base):
    """Project memory/knowledge base entry."""

    __tablename__ = "memory_entries"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_format: Mapped[str] = mapped_column(String(20), default="markdown", nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    entry_type: Mapped[str] = mapped_column(String(50), default="note", nullable=False)  # note, adr, doc, decision
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("memory_entries.id", ondelete="SET NULL"),
        nullable=True,
    )
    embeddings: Mapped[list[MemoryEmbedding]] = relationship(
        back_populates="entry", cascade="all, delete-orphan"
    )

    project: Mapped[Project] = relationship(back_populates="memory_entries")
    author: Mapped[User] = relationship()
    parent: Mapped[Optional[MemoryEntry]] = relationship(remote_side="MemoryEntry.id")


class MemoryEmbedding(UUIDMixin, TimestampMixin, Base):
    """Vector embedding for memory entry."""

    __tablename__ = "memory_embeddings"

    entry_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("memory_entries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)

    entry: Mapped[MemoryEntry] = relationship(back_populates="embeddings")

    __table_args__ = (
        UniqueConstraint("entry_id", "chunk_index", name="uq_memory_embedding_chunk"),
    )


# ============================================================================
# Git & Review Models
# ============================================================================

class ReviewRequest(UUIDMixin, TimestampMixin, Base):
    """Pull request / code review request."""

    __tablename__ = "review_requests"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_branch: Mapped[str] = mapped_column(String(255), nullable=False)
    target_branch: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="open", nullable=False)  # open, merged, closed, draft
    is_draft: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reviewers: Mapped[list[uuid.UUID]] = mapped_column(JSON, default=list, nullable=False)
    approved_by: Mapped[list[uuid.UUID]] = mapped_column(JSON, default=list, nullable=False)
    changes_requested_by: Mapped[list[uuid.UUID]] = mapped_column(JSON, default=list, nullable=False)
    merged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    merged_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    base_commit: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    head_commit: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    review_model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    project: Mapped[Project] = relationship(back_populates="review_requests")
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    merged_by: Mapped[Optional[User]] = relationship(foreign_keys=[merged_by_id])
    comments: Mapped[list[ReviewComment]] = relationship(
        back_populates="review_request", cascade="all, delete-orphan"
    )


class ReviewComment(UUIDMixin, TimestampMixin, Base):
    """Comment on a review request."""

    __tablename__ = "review_comments"

    review_request_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("review_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    line_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    side: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # LEFT, RIGHT
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resolved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("review_comments.id", ondelete="SET NULL"),
        nullable=True,
    )
    suggestion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    review_request: Mapped[ReviewRequest] = relationship(back_populates="comments")
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    resolved_by: Mapped[Optional[User]] = relationship(foreign_keys=[resolved_by_id])
    parent: Mapped[Optional[ReviewComment]] = relationship(remote_side="ReviewComment.id")


# ============================================================================
# Approval Policy Models
# ============================================================================

class ApprovalStatus(str, enum.Enum):
    """Status of an approval request."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class ApprovalScope(str, enum.Enum):
    """Scope of what requires approval."""
    TOOL_CALL = "tool_call"
    PLAN = "plan"
    AGENT_ACTION = "agent_action"
    CRITICAL_OPERATION = "critical_operation"


class ApprovalRequest(UUIDMixin, TimestampMixin, Base):
    """An approval request for an agent action requiring human/automated sign-off."""
    __tablename__ = "approval_requests"

    task_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_executions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    step_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("agent_steps.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    requester_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    scope: Mapped[ApprovalScope] = mapped_column(
        Enum(ApprovalScope, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=ApprovalStatus.PENDING,
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    action: Mapped[str] = mapped_column(String(255), nullable=False)  # e.g. "tool_call:write_file"
    parameters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    required_approvers: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approver_ids: Mapped[list[uuid.UUID]] = mapped_column(JSON, default=list, nullable=False)
    decision_made_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    decision_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approval_model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    task: Mapped[AgentTask] = relationship(foreign_keys=[task_id])
    execution: Mapped[Optional[AgentExecution]] = relationship(foreign_keys=[execution_id])
    step: Mapped[Optional[AgentStep]] = relationship(foreign_keys=[step_id])
    requester: Mapped[User] = relationship(foreign_keys=[requester_id])
    decisions: Mapped[list["ApprovalDecision"]] = relationship(
        back_populates="request", cascade="all, delete-orphan"
    )


class ApprovalDecision(UUIDMixin, TimestampMixin, Base):
    """An individual approval decision on an approval request."""
    __tablename__ = "approval_decisions"

    request_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("approval_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    decider_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    approval_model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    request: Mapped[ApprovalRequest] = relationship(back_populates="decisions")
    decider: Mapped[User] = relationship(foreign_keys=[decider_id])


# ============================================================================
# Provider Models
# ============================================================================

class ModelProvider(UUIDMixin, TimestampMixin, Base):
    """LLM provider configuration."""

    __tablename__ = "model_providers"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    provider_type: Mapped[ProviderType] = mapped_column(
        Enum(ProviderType, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    api_base_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    api_key_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    models: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    default_model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rate_limit_rpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rate_limit_tpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    monthly_budget: Mapped[Optional[float]] = mapped_column(nullable=True)
    current_month_spend: Mapped[float] = mapped_column(default=0.0, nullable=False)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="providers")

    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_provider_name"),
    )


# ============================================================================
# Audit & Monitoring Models
# ============================================================================

class AuditLog(UUIDMixin, TimestampMixin, Base):
    """Audit log for security and compliance."""

    __tablename__ = "audit_logs"

    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[AuditAction] = mapped_column(
        Enum(AuditAction, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        index=True,
    )
    resource_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    resource_id: Mapped[Optional[uuid.UUID]] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped[Optional[User]] = relationship(back_populates="audit_logs")
    organization: Mapped[Optional[Organization]] = relationship(back_populates="audit_logs")

    __table_args__ = (
        Index("ix_audit_logs_org_action_time", "organization_id", "action", "created_at"),
        Index("ix_audit_logs_user_action_time", "user_id", "action", "created_at"),
    )


class UsageMetric(UUIDMixin, TimestampMixin, Base):
    """Usage metrics for billing and monitoring."""

    __tablename__ = "usage_metrics"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_providers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    metric_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # tokens, requests, cost, time
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[float] = mapped_column(default=0.0, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="count", nullable=False)
    metric_model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    organization: Mapped[Organization] = relationship()
    project: Mapped[Optional[Project]] = relationship()
    user: Mapped[Optional[User]] = relationship()
    provider: Mapped[Optional[ModelProvider]] = relationship()

    __table_args__ = (
        Index("ix_usage_metrics_org_type_time", "organization_id", "metric_type", "recorded_at"),
        Index("ix_usage_metrics_project_type_time", "project_id", "metric_type", "recorded_at"),
    )


# ============================================================================
# Terminal/Execution Models
# ============================================================================

class ExecutionEnvironment(UUIDMixin, TimestampMixin, Base):
    """Docker execution environment configuration."""

    __tablename__ = "execution_environments"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    image: Mapped[str] = mapped_column(String(500), nullable=False)
    dockerfile: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    environment_variables: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    working_directory: Mapped[str] = mapped_column(String(500), default="/workspace", nullable=False)
    cpu_limit: Mapped[float] = mapped_column(default=2.0, nullable=False)
    memory_limit_mb: Mapped[int] = mapped_column(default=4096, nullable=False)
    disk_limit_mb: Mapped[int] = mapped_column(default=10240, nullable=False)
    network_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gpu_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(default=300, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="stopped", nullable=False)
    container_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    project: Mapped[Project] = relationship()
    sessions: Mapped[list[TerminalSession]] = relationship(
        back_populates="environment", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_env_name"),
    )


class TerminalSession(UUIDMixin, TimestampMixin, Base):
    """Terminal session."""

    __tablename__ = "terminal_sessions"

    environment_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("execution_environments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    shell: Mapped[str] = mapped_column(String(50), default="bash", nullable=False)
    cols: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    rows: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)
    pid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    environment: Mapped[ExecutionEnvironment] = relationship(back_populates="sessions")
    user: Mapped[User] = relationship()
    commands: Mapped[list[TerminalCommand]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class TerminalCommand(UUIDMixin, TimestampMixin, Base):
    """Executed terminal command."""

    __tablename__ = "terminal_commands"

    session_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("terminal_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    command: Mapped[str] = mapped_column(Text, nullable=False)
    exit_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    session: Mapped[TerminalSession] = relationship(back_populates="commands")

    __table_args__ = (
        Index("ix_terminal_commands_session_time", "session_id", "started_at"),
    )


# ============================================================================
# Indexing Job Models
# ============================================================================

class JobType(str, enum.Enum):
    """Types of indexing jobs."""
    INDEX = "index"
    SYNC = "sync"


class JobStatus(str, enum.Enum):
    """Indexing job status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class IndexJob(UUIDMixin, TimestampMixin, Base):
    """Async indexing job tracking."""

    __tablename__ = "index_jobs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repository_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    job_type: Mapped[JobType] = mapped_column(
        Enum(JobType, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=JobType.INDEX,
        nullable=False,
    )
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=JobStatus.PENDING,
        nullable=False,
        index=True,
    )
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    files_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    files_changed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    symbols_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embeddings_generated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errors: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    project: Mapped[Project] = relationship(back_populates="index_jobs")
    repository: Mapped[Optional[Repository]] = relationship(back_populates="index_jobs")

    __table_args__ = (
        Index("ix_index_jobs_project_status", "project_id", "status"),
        Index("ix_index_jobs_repo_status", "repository_id", "status"),
    )


# ============================================================================
# Project Context Models
# ============================================================================

class ProjectContext(UUIDMixin, TimestampMixin, Base):
    """Persistent AI context configuration for a project."""

    __tablename__ = "project_contexts"

    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        unique=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, default="default")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    system_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    selected_model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    provider_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    include_symbols: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    include_memory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_context_files: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    max_context_symbols: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    auto_index_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    context_settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    project: Mapped[Project] = relationship(back_populates="context", uselist=False)

    __table_args__ = (
        Index("ix_project_contexts_project", "project_id"),
    )


# ============================================================================
# File Dependency Models
# ============================================================================

class DependencyType(str, enum.Enum):
    """Types of file dependencies."""
    IMPORT = "import"
    CALL = "call"
    INHERIT = "inherit"
    REFERENCE = "reference"


class FileDependency(UUIDMixin, TimestampMixin, Base):
    """Dependency edge between two indexed files."""

    __tablename__ = "file_dependencies"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_file_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("indexed_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    to_file_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("indexed_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dependency_type: Mapped[DependencyType] = mapped_column(
        Enum(DependencyType, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    symbol_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    weight: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    repository: Mapped[Repository] = relationship()
    from_file: Mapped[IndexedFile] = relationship(
        back_populates="outgoing_dependencies", foreign_keys=[from_file_id]
    )
    to_file: Mapped[IndexedFile] = relationship(
        back_populates="incoming_dependencies", foreign_keys=[to_file_id]
    )

    __table_args__ = (
        UniqueConstraint(
            "repository_id", "from_file_id", "to_file_id", "dependency_type", "symbol_name",
            name="uq_file_dependency",
        ),
        Index("ix_file_dependencies_from", "repository_id", "from_file_id"),
        Index("ix_file_dependencies_to", "repository_id", "to_file_id"),
    )


# ============================================================================
# Agent Event Models (Phase 4: real-time orchestration events)
# ============================================================================

class AgentEventType(str, enum.Enum):
    """Types of orchestration events."""
    TASK_CREATED = "task_created"
    TASK_UPDATED = "task_updated"
    TASK_DELETED = "task_deleted"
    PLAN_GENERATED = "plan_generated"
    PLAN_APPROVED = "plan_approved"
    PLAN_REJECTED = "plan_rejected"
    AGENT_ASSIGNED = "agent_assigned"
    AGENT_STARTED = "agent_started"
    AGENT_COMPLETED = "agent_completed"
    AGENT_BLOCKED = "agent_blocked"
    AGENT_FAILED = "agent_failed"
    AGENT_CANCELLED = "agent_cancelled"
    TOOL_INVOKED = "tool_invoked"
    TOOL_COMPLETED = "tool_completed"
    TOOL_FAILED = "tool_failed"
    TOOL_REJECTED = "tool_rejected"
    APPROVAL_REQUIRED = "approval_required"
    APPROVAL_GRANTED = "approval_granted"
    APPROVAL_REJECTED = "approval_rejected"
    TEST_STARTED = "test_started"
    TEST_COMPLETED = "test_completed"
    TEST_FAILED = "test_failed"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    TASK_CANCELLED = "task_cancelled"
    EXECUTION_STARTED = "execution_started"
    EXECUTION_COMPLETED = "execution_completed"
    EXECUTION_FAILED = "execution_failed"
    EXECUTION_CANCELLED = "execution_cancelled"
    CHECKPOINT_CREATED = "checkpoint_created"
    CONFLICT_DETECTED = "conflict_detected"
    REVIEW_COMPLETED = "review_completed"
    REVIEW_FINDINGS = "review_findings"


class AgentEvent(UUIDMixin, TimestampMixin, Base):
    """Persistent audit of orchestration events."""
    __tablename__ = "agent_events"

    event_type: Mapped[AgentEventType] = mapped_column(
        Enum(AgentEventType, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    entity_type_secondary: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )
    task_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize event for API output."""
        return {
            "id": str(self.id),
            "event_type": self.event_type.value if hasattr(self.event_type, "value") else str(self.event_type),
            "entity_type": self.entity_type,
            "entity_id": str(self.entity_id) if self.entity_id else None,
            "task_id": str(self.task_id) if self.task_id else None,
            "data": self.data,
            "sequence": self.sequence,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

# ============================================================================
# Model Gateway Models (Phase 6.2: Intelligent AI Model Management)
# ============================================================================

class ModelCapability(str, enum.Enum):
    """Model capability flags."""
    CHAT = "chat"
    CODE_GENERATION = "code_generation"
    REASONING = "reasoning"
    TOOL_CALLING = "tool_calling"
    STRUCTURED_OUTPUT = "structured_output"
    STREAMING = "streaming"
    VISION = "vision"
    EMBEDDING = "embedding"
    SUMMARIZATION = "summarization"
    DEBUGGING = "debugging"


class ModelTaskType(str, enum.Enum):
    """Task types for model routing."""
    SIMPLE_CHAT = "simple_chat"
    CODE_GENERATION = "code_generation"
    ARCHITECTURE_PLANNING = "architecture_planning"
    REPOSITORY_EXPLORATION = "repository_exploration"
    CODE_REVIEW = "code_review"
    DEBUGGING = "debugging"
    SUMMARIZATION = "summarization"
    EMBEDDINGS = "embeddings"
    AGENT_PLANNING = "agent_planning"
    AGENT_EXECUTION = "agent_execution"
    TEST_FAILURE_ANALYSIS = "test_failure_analysis"


class RetryPolicy(str, enum.Enum):
    """Retry policy modes."""
    NONE = "none"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    FIXED_DELAY = "fixed_delay"


class FallbackPolicy(str, enum.Enum):
    """Provider failover policies."""
    PRIMARY_ONLY = "primary_only"
    PRIMARY_WITH_SAME_PROVIDER = "primary_with_same_provider"
    PRIMARY_WITH_CROSS_PROVIDER = "primary_with_cross_provider"
    CHEAPEST_ELIGIBLE = "cheapest_eligible"
    FASTEST_ELIGIBLE = "fastest_eligible"
    HIGHEST_QUALITY_ELIGIBLE = "highest_quality_eligible"


class ErrorCategory(str, enum.Enum):
    """Normalized error categories for retry classification."""
    TRANSIENT = "transient"
    RATE_LIMITED = "rate_limited"
    AUTH = "auth"
    QUOTA = "quota"
    BILLING = "billing"
    INVALID_REQUEST = "invalid_request"
    UNSUPPORTED_MODEL = "unsupported_model"
    CONTEXT_TOO_LONG = "context_too_long"
    CONTENT_POLICY = "content_policy"
    UNKNOWN = "unknown"


class RequestStatus(str, enum.Enum):
    """Model request status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    CANCELLED = "cancelled"
    FAILED_OVER = "failed_over"


class CircuitState(str, enum.Enum):
    """Circuit breaker states."""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class ModelInfo(UUIDMixin, TimestampMixin, Base):
    """Model registry entry with verified capabilities."""
    __tablename__ = "model_info"

    provider_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_providers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_id: Mapped[str] = mapped_column(String(200), nullable=False)
    context_window: Mapped[int] = mapped_column(Integer, nullable=False)
    max_output_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    input_price_per_1m: Mapped[Optional[float]] = mapped_column(nullable=True)
    output_price_per_1m: Mapped[Optional[float]] = mapped_column(nullable=True)
    capabilities: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    allowed_task_types: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_approved_by_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    embedding_dimensions: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    stream_support: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tool_calling_support: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    structured_output_support: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    vision_support: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reasoning_support: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    model_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    provider = relationship("ModelProvider")

    __table_args__ = (
        UniqueConstraint("provider_id", "model_id", name="uq_model_info_provider_model"),
        Index("ix_model_info_enabled", "is_enabled"),
        Index("ix_model_info_provider", "provider_id"),
    )


class ModelRoutingPolicyModel(UUIDMixin, TimestampMixin, Base):
    """Task-based model routing policy."""
    __tablename__ = "model_routing_policies"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_type: Mapped[ModelTaskType] = mapped_column(
        Enum(ModelTaskType, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    primary_provider: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    primary_model: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    fallback_chain: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    fallback_policy: Mapped[FallbackPolicy] = mapped_column(
        Enum(FallbackPolicy, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=FallbackPolicy.PRIMARY_WITH_SAME_PROVIDER,
        nullable=False,
    )
    retry_policy: Mapped[RetryPolicy] = mapped_column(
        Enum(RetryPolicy, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=RetryPolicy.EXPONENTIAL_BACKOFF,
        nullable=False,
    )
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    max_retry_seconds: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    initial_backoff_ms: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    max_backoff_ms: Mapped[int] = mapped_column(Integer, default=30000, nullable=False)
    cost_limit_per_request: Mapped[Optional[float]] = mapped_column(nullable=True)
    max_context_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    require_tool_calling: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    require_streaming: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "task_type", name="uq_routing_policy_org_task"),
        Index("ix_routing_policy_org", "organization_id"),
    )


class ModelRequestLog(UUIDMixin, TimestampMixin, Base):
    """Persistent model request history."""
    __tablename__ = "model_request_logs"

    request_id: Mapped[str] = mapped_column(String(200), nullable=False, index=True, unique=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    agent_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    task_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    task_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    operation_type: Mapped[str] = mapped_column(String(50), nullable=False)
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=RequestStatus.PENDING,
        nullable=False,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(default=0.0, nullable=False)
    actual_cost: Mapped[Optional[float]] = mapped_column(nullable=True)
    error_category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fallback_occurred: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cancelled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)


class ModelRequestAttempt(UUIDMixin, TimestampMixin, Base):
    """Individual retry attempts for a model request."""
    __tablename__ = "model_request_attempts"

    request_id: Mapped[str] = mapped_column(String(200), ForeignKey("model_request_logs.request_id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=RequestStatus.IN_PROGRESS,
        nullable=False,
    )
    error_category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(default=0.0, nullable=False)
    retry_delay_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    provider_request_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    __table_args__ = (
        UniqueConstraint("request_id", "attempt_number", name="uq_attempt_request_number"),
        Index("ix_attempt_request", "request_id"),
    )


class ProviderHealthRecord(UUIDMixin, TimestampMixin, Base):
    """Provider health metrics."""
    __tablename__ = "provider_health"

    provider_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("model_providers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    success_rate: Mapped[float] = mapped_column(default=1.0, nullable=False)
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(nullable=True)
    last_error_category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    last_error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_error_at: Mapped[Optional[DateTime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[Optional[DateTime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_healthy: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    provider = relationship("ModelProvider")

    __table_args__ = (
        UniqueConstraint("provider_id", "model", name="uq_health_provider_model"),
        Index("ix_health_provider", "provider_id"),
    )


class CircuitBreakerStateModel(UUIDMixin, TimestampMixin, Base):
    """Circuit breaker state per provider/model."""
    __tablename__ = "circuit_breaker_states"

    provider_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("model_providers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    state: Mapped[CircuitState] = mapped_column(
        Enum(CircuitState, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=CircuitState.CLOSED,
        nullable=False,
    )
    failure_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recovery_timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    opened_at: Mapped[Optional[DateTime]] = mapped_column(DateTime(timezone=True), nullable=True)
    half_open_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    half_open_max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    last_failure_at: Mapped[Optional[DateTime]] = mapped_column(DateTime(timezone=True), nullable=True)
    probe_success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("provider_id", "model", name="uq_circuit_provider_model"),
        Index("ix_circuit_state", "state"),
    )


class RateLimitStateRecord(UUIDMixin, TimestampMixin, Base):
    """Rate limit state per provider/model."""
    __tablename__ = "rate_limit_states"

    provider_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("model_providers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    limit_type: Mapped[str] = mapped_column(String(50), nullable=False)
    limit_value: Mapped[int] = mapped_column(Integer, nullable=False)
    remaining: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reset_at: Mapped[Optional[DateTime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_concurrent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_concurrent_reached: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("provider_id", "model", "limit_type", name="uq_rate_limit_provider_model_type"),
        Index("ix_rate_limit_reset", "reset_at"),
    )


class TokenUsageRecord(UUIDMixin, TimestampMixin, Base):
    """Token usage accounting per request."""
    __tablename__ = "token_usage_records"

    request_id: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cached_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reasoning_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        Index("ix_token_usage_org_date", "organization_id", "created_at"),
        Index("ix_token_usage_project_date", "project_id", "created_at"),
    )


class CostRecord(UUIDMixin, TimestampMixin, Base):
    """Cost accounting per request."""
    __tablename__ = "cost_records"

    request_id: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    estimated_cost: Mapped[float] = mapped_column(default=0.0, nullable=False)
    actual_cost: Mapped[Optional[float]] = mapped_column(nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)

    __table_args__ = (
        Index("ix_cost_org_date", "organization_id", "created_at"),
    )


class ModelFallbackEvent(UUIDMixin, TimestampMixin, Base):
    """Recorded provider/model failover events."""
    __tablename__ = "model_fallback_events"

    request_id: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_provider: Mapped[str] = mapped_column(String(100), nullable=False)
    from_model: Mapped[str] = mapped_column(String(200), nullable=False)
    to_provider: Mapped[str] = mapped_column(String(100), nullable=False)
    to_model: Mapped[str] = mapped_column(String(200), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    __table_args__ = (
        Index("ix_fallback_org_date", "organization_id", "created_at"),
    )


class UsageBudget(UUIDMixin, TimestampMixin, Base):
    """Usage budgets at org/project/user level."""
    __tablename__ = "usage_budgets"

    scope_type: Mapped[str] = mapped_column(String(50), nullable=False)
    scope_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    budget_type: Mapped[str] = mapped_column(String(50), nullable=False)
    limit_value: Mapped[float] = mapped_column(nullable=False)
    used_value: Mapped[float] = mapped_column(default=0.0, nullable=False)
    warning_threshold: Mapped[float] = mapped_column(default=0.8, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alert_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    period: Mapped[str] = mapped_column(String(50), default="monthly", nullable=False)
    reset_at: Mapped[Optional[DateTime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("scope_type", "scope_id", "budget_type", "period", name="uq_budget_scope_type_period"),
        Index("ix_budget_scope", "scope_type", "scope_id"),
    )
