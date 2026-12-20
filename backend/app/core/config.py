"""
Application configuration using Pydantic Settings.
"""

import secrets
from functools import lru_cache
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "AI Engineering Platform"
    app_version: str = "0.1.0"
    environment: str = Field(default="development", pattern="^(development|staging|production)$")
    debug: bool = True
    log_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    reload: bool = True

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/ai_platform",
        description="Async PostgreSQL connection URL",
    )
    database_echo: bool = False
    database_pool_size: int = 20
    database_max_overflow: int = 10
    database_pool_timeout: int = 30
    database_pool_recycle: int = 3600
    database_pool_disabled: bool = False

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
    )
    redis_max_connections: int = 50

    # Security
    secret_key: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32),
        description="Secret key for JWT signing",
    )
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    jwt_issuer: str = "ai-engineering-platform"
    jwt_audience: str = "ai-engineering-platform"
    password_min_length: int = 12
    bcrypt_rounds: int = 12

    # CORS
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173"],
        description="Allowed CORS origins",
    )
    cors_allow_credentials: bool = True
    cors_allow_methods: list[str] = ["*"]
    cors_allow_headers: list[str] = ["*"]

    # Email (for verification, invitations)
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_use_tls: bool = True
    email_from: str = "noreply@ai-platform.local"
    email_from_name: str = "AI Engineering Platform"

    # OAuth2 Providers
    github_client_id: Optional[str] = None
    github_client_secret: Optional[str] = None
    gitlab_client_id: Optional[str] = None
    gitlab_client_secret: Optional[str] = None
    google_client_id: Optional[str] = None
    google_client_secret: Optional[str] = None

    # Encryption (for API keys, credentials)
    encryption_key: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32),
        description="Key for encrypting sensitive data",
    )

    # Object Storage (MinIO/S3)
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "ai-platform"
    s3_region: str = "us-east-1"
    s3_use_ssl: bool = False

    # Vector Database (pgvector/Qdrant)
    vector_db_url: Optional[str] = None
    vector_db_type: str = Field(default="pgvector", pattern="^(pgvector|qdrant)$")

    # Docker Execution
    docker_host: str = "unix:///var/run/docker.sock"
    docker_network: str = "bridge"
    default_execution_image: str = "python:3.11-slim"
    execution_network_enabled: bool = False
    execution_default_cpu: float = 2.0
    execution_default_memory_mb: int = 4096
    execution_default_disk_mb: int = 10240
    execution_default_timeout: int = 300

    # Projects storage
    projects_root: str = "/workspace/projects"

    # Execution backend: "local" or "docker"
    execution_backend: str = Field(default="local", pattern="^(local|docker)$")

    # Workspace security for local execution
    workspace_roots: list[str] = Field(
        default=["/workspace/projects"],
        description="Allowed workspace root directories for local command execution",
    )
    execution_max_output_bytes: int = Field(
        default=1024 * 1024,
        description="Maximum command output bytes before truncation",
    )
    execution_env_sanitize: bool = Field(
        default=True,
        description="Strip sensitive environment variables from child process environment",
    )

    # AI Providers
    openai_api_key: Optional[str] = None
    openai_org_id: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    cohere_api_key: Optional[str] = None
    mistral_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # Rate Limiting
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 100
    rate_limit_window_seconds: int = 60

    # WebSocket
    ws_heartbeat_interval: int = 30
    ws_max_message_size: int = 16 * 1024 * 1024  # 16MB

    # File Upload
    max_file_size: int = 100 * 1024 * 1024  # 100MB
    allowed_extensions: list[str] = [
        ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml",
        ".md", ".txt", ".toml", ".ini", ".cfg", ".conf", ".sh", ".bash",
        ".dockerfile", ".gitignore", ".env.example", ".sql", ".graphql",
        ".proto", ".rs", ".go", ".java", ".kt", ".swift", ".cpp", ".c",
        ".h", ".hpp", ".cs", ".php", ".rb", ".pl", ".lua", ".r", ".m",
        ".scala", ".clj", ".ex", ".exs", ".elm", ".hs", ".ml", ".fs",
        ".vim", ".zsh", ".fish", ".ps1", ".bat", ".cmd",
    ]

    # Monitoring
    sentry_dsn: Optional[str] = None
    sentry_environment: Optional[str] = None
    sentry_traces_sample_rate: float = 0.1
    sentry_profiles_sample_rate: float = 0.1

    # Feature Flags
    feature_agents_enabled: bool = True
    feature_collaboration_enabled: bool = True
    feature_vector_search_enabled: bool = True
    feature_local_models_enabled: bool = True

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    @field_validator("allowed_extensions", mode="before")
    @classmethod
    def parse_extensions(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [ext.strip() for ext in v.split(",")]
        return v


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()