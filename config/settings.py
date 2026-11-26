"""Configuration management using Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class TicketingConfig(BaseSettings):
    """Ticketing system REST API configuration."""

    model_config = SettingsConfigDict(
        env_prefix="TICKETING_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    api_base_url: str = Field(..., description="Base URL of ticketing REST API")
    api_key: str = Field(..., description="API Key for authentication")
    timeout_seconds: int = Field(30, ge=5, le=300)
    max_retries: int = Field(3, ge=0, le=10)
    verify_ssl: bool = Field(True)

    # Default values for ticket creation
    default_priority: Literal["low", "medium", "high", "critical"] = "medium"
    default_category: str = "general"
    default_source: str = "chat_agent"


class VertexAIConfig(BaseSettings):
    """Google Cloud Vertex AI configuration."""

    model_config = SettingsConfigDict(
        env_prefix="VERTEX_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    project_id: str = Field(..., description="GCP Project ID")
    location: str = Field("us-central1", description="Vertex AI region")
    staging_bucket: str | None = Field(None, description="GCS bucket for staging")

    # Agent Engine
    agent_engine_id: str | None = Field(None, description="Existing Agent Engine ID")
    service_account: str | None = Field(None, description="Service account for Agent Engine")

    # Models
    gemini_model: str = Field("gemini-1.5-pro-001", description="Generative model")
    embedding_model: str = Field("all-MiniLM-L6-v2", description="Embedding model")

    # Vector Search (optional, for production)
    vector_search_index_endpoint: str | None = Field(None)
    vector_search_index_id: str | None = Field(None)


class ChromaDBConfig(BaseSettings):
    """ChromaDB local vector store configuration."""

    model_config = SettingsConfigDict(
        env_prefix="CHROMA_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    persist_directory: str = Field("./data/chromadb", description="Persistence directory")
    collection_name: str = Field("it_knowledge_base", description="Collection name")
    distance_metric: Literal["cosine", "l2", "ip"] = Field("cosine")
    anonymized_telemetry: bool = Field(False)


class SessionConfig(BaseSettings):
    """Session/Conversation memory configuration."""

    model_config = SettingsConfigDict(
        env_prefix="SESSION_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    ttl_hours: int = Field(24, ge=1, le=168)
    max_history_length: int = Field(50, ge=10, le=200)
    summary_interval: int = Field(10, ge=5, le=50)
    storage_backend: Literal["memory", "firestore", "redis"] = "memory"
    firestore_collection: str | None = Field("agent_sessions")


class LoggingConfig(BaseSettings):
    """Logging configuration."""

    model_config = SettingsConfigDict(
        env_prefix="LOG_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    format: Literal["json", "console"] = "console"
    include_timestamp: bool = True
    log_file: str | None = Field(None, description="Optional log file path")


class KnowledgeConfig(BaseSettings):
    """Knowledge base ingestion configuration."""

    model_config = SettingsConfigDict(
        env_prefix="KNOWLEDGE_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    source_paths: list[str] = Field(
        default_factory=lambda: ["./knowledge_sources"],
        description="Paths to knowledge source files",
    )
    chunk_size: int = Field(1000, ge=100, le=5000)
    chunk_overlap: int = Field(200, ge=0, le=1000)
    batch_size: int = Field(100, ge=1, le=1000)
    supported_extensions: list[str] = Field(
        default_factory=lambda: [".md", ".txt", ".pdf", ".docx", ".html", ".json"]
    )
    auto_ingest_on_startup: bool = Field(False)


class WebhookConfig(BaseSettings):
    """Webhook receiver configuration."""

    model_config = SettingsConfigDict(
        env_prefix="WEBHOOK_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    secret: str = Field("change-me-in-config", description="Shared secret for webhook verification")
    host: str = Field("0.0.0.0", description="Webhook server host")
    port: int = Field(8084, ge=1024, le=65535, description="Webhook server port")
    max_batch_size: int = Field(100, ge=1, le=1000, description="Max tickets per batch request")


class AppConfig(BaseSettings):
    """Main application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    # Sub-configurations
    ticketing: TicketingConfig = Field(default_factory=TicketingConfig)
    vertex_ai: VertexAIConfig = Field(default_factory=VertexAIConfig)
    chromadb: ChromaDBConfig = Field(default_factory=ChromaDBConfig)
    session: SessionConfig = Field(default_factory=SessionConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    knowledge: KnowledgeConfig = Field(default_factory=KnowledgeConfig)
    webhook: WebhookConfig = Field(default_factory=WebhookConfig)

    # App metadata
    app_name: str = "it-servicedesk-agent"
    app_version: str = "0.1.0"
    environment: Literal["development", "staging", "production"] = "development"

    @field_validator("environment", mode="before")
    @classmethod
    def validate_env(cls, v: str) -> str:
        return v.lower()

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_development(self) -> bool:
        return self.environment == "development"


@lru_cache
def get_settings() -> AppConfig:
    """Get cached settings instance."""
    return AppConfig()


# For backwards compatibility
settings = get_settings()
