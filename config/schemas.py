"""Pydantic schemas for request/response validation."""

from datetime import datetime
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

# ==================== Enums ====================


class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING_USER = "pending_user"
    PENDING_VENDOR = "pending_vendor"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class TicketCategory(str, Enum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    NETWORK = "network"
    ACCESS = "access"
    EMAIL = "email"
    SECURITY = "security"
    ACCOUNT = "account"
    GENERAL = "general"
    OTHER = "other"


class TicketSource(str, Enum):
    CHAT_AGENT = "chat_agent"
    EMAIL = "email"
    PHONE = "phone"
    PORTAL = "portal"
    WALK_IN = "walk_in"
    MONITORING = "monitoring"


# ==================== Ticket Schemas ====================


class TicketBase(BaseModel):
    """Base ticket fields."""

    title: str = Field(..., min_length=5, max_length=200, description="Ticket title")
    description: str = Field(
        ..., min_length=10, max_length=10000, description="Detailed description"
    )
    priority: TicketPriority = Field(TicketPriority.MEDIUM, description="Priority level")
    category: TicketCategory = Field(TicketCategory.GENERAL, description="Category")
    source: TicketSource = Field(TicketSource.CHAT_AGENT, description="Source of ticket")
    requester_email: str = Field(
        ..., pattern=r"^[^@]+@[^@]+\.[^@]+$", description="Requester email"
    )
    requester_name: str | None = Field(None, max_length=100, description="Requester name")
    assignee_email: str | None = Field(
        None, pattern=r"^[^@]+@[^@]+\.[^@]+$", description="Assignee email"
    )
    tags: list[str] = Field(default_factory=list, description="Tags for categorization")
    related_ticket_ids: list[str] = Field(default_factory=list, description="Related ticket IDs")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class TicketCreate(TicketBase):
    """Schema for creating a ticket."""

    pass


class TicketUpdate(BaseModel):
    """Schema for updating a ticket."""

    title: str | None = Field(None, min_length=5, max_length=200)
    description: str | None = Field(None, min_length=10, max_length=10000)
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    category: TicketCategory | None = None
    assignee_email: str | None = Field(None, pattern=r"^[^@]+@[^@]+\.[^@]+$")
    tags: list[str] | None = None
    resolution: str | None = Field(None, max_length=5000, description="Resolution description")
    metadata: dict[str, Any] | None = None


class TicketResponse(TicketBase):
    """Schema for ticket response."""

    id: str = Field(..., description="Unique ticket ID")
    status: TicketStatus = Field(TicketStatus.OPEN)
    ticket_number: str = Field(..., description="Human-readable ticket number")
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    assignee_email: str | None = None
    assignee_name: str | None = None
    requester_name: str | None = None
    resolution: str | None = None
    sla_due_at: datetime | None = None
    satisfaction_rating: int | None = Field(None, ge=1, le=5)

    model_config = {"from_attributes": True}


class TicketListParams(BaseModel):
    """Parameters for listing tickets."""

    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    status: list[TicketStatus] | None = None
    priority: list[TicketPriority] | None = None
    category: list[TicketCategory] | None = None
    assignee_email: str | None = None
    requester_email: str | None = None
    search_query: str | None = None
    sort_by: Literal["created_at", "updated_at", "priority", "status"] = "created_at"
    sort_order: Literal["asc", "desc"] = "desc"

    @field_validator("search_query")
    @classmethod
    def validate_search(cls, v: str | None) -> str | None:
        if v is not None and len(v.strip()) < 2:
            return None
        return v.strip() if v else None


class TicketListResponse(BaseModel):
    """Paginated ticket list response."""

    tickets: list[TicketResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class TicketHistoryEntry(BaseModel):
    """Single history entry for a ticket."""

    id: str
    ticket_id: str
    field_changed: str
    old_value: str | None
    new_value: str | None
    changed_by: str
    changed_by_name: str | None
    changed_at: datetime
    comment: str | None = None

    model_config = {"from_attributes": True}


# ==================== Knowledge Base Schemas ====================


class KnowledgeDocument(BaseModel):
    """Knowledge base document."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1, max_length=100)
    subcategory: str | None = Field(None, max_length=100)
    tags: list[str] = Field(default_factory=list)
    source_url: str | None = None
    source_type: Literal["manual", "faq", "runbook", "incident", "api_doc", "other"] = "manual"
    author: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = None

    model_config = {"from_attributes": True}


class KnowledgeSearchParams(BaseModel):
    """Parameters for knowledge search."""

    query: str = Field(..., min_length=2, max_length=1000)
    category: str | None = None
    subcategory: str | None = None
    tags: list[str] | None = None
    top_k: int = Field(5, ge=1, le=50)
    similarity_threshold: float = Field(0.7, ge=0.0, le=1.0)
    include_metadata: bool = True


class KnowledgeSearchResult(BaseModel):
    """Single search result."""

    document: KnowledgeDocument
    score: float = Field(..., ge=0.0, le=1.0)
    matched_chunks: list[str] = Field(default_factory=list)


class KnowledgeSearchResponse(BaseModel):
    """Search response."""

    results: list[KnowledgeSearchResult]
    total_found: int
    query: str
    search_time_ms: float


# ==================== Agent/Chat Schemas ====================


class ChatMessage(BaseModel):
    """Single chat message."""

    role: Literal["user", "assistant", "system", "tool"]
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    """Chat request from user."""

    message: str = Field(..., min_length=1, max_length=10000)
    session_id: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    stream: bool = False


class ChatResponse(BaseModel):
    """Chat response to user."""

    message: str
    session_id: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    suggestions: list[str] = Field(default_factory=list)


class SessionContext(BaseModel):
    """Conversation session context."""

    session_id: str = Field(default_factory=lambda: str(uuid4()))
    user_email: str
    user_name: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    message_history: list[ChatMessage] = Field(default_factory=list)
    active_ticket_id: str | None = None
    active_ticket_number: str | None = None
    entities: dict[str, Any] = Field(default_factory=dict)  # Extracted entities
    intent: str | None = None
    language: str = "zh-TW"
    metadata: dict[str, Any] = Field(default_factory=dict)
    max_history_length: int = 50

    def add_message(self, message: ChatMessage) -> None:
        self.message_history.append(message)
        self.updated_at = datetime.utcnow()
        # Trim history if too long
        if len(self.message_history) > self.max_history_length:
            self.message_history = self.message_history[-self.max_history_length :]


# ==================== Tool Result Schemas ====================


class ToolResult(BaseModel):
    """Standard tool execution result."""

    success: bool
    data: Any | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ToolError(BaseModel):
    """Tool error details."""

    code: str
    message: str
    details: dict[str, Any] | None = None
    recoverable: bool = True
