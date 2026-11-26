"""Pytest configuration and fixtures."""

from unittest.mock import AsyncMock

import pytest

from config.schemas import TicketCategory, TicketCreate, TicketPriority
from tools.knowledge import KnowledgeBase
from tools.session import SessionManager
from tools.ticketing import TicketingClient


@pytest.fixture
def mock_httpx_client():
    """Mock httpx AsyncClient."""
    client = AsyncMock()
    client.post = AsyncMock()
    client.get = AsyncMock()
    client.patch = AsyncMock()
    client.aclose = AsyncMock()
    return client


@pytest.fixture
def ticketing_client(mock_httpx_client):
    """Create TicketingClient with mocked HTTP client."""
    client = TicketingClient()
    client._client = mock_httpx_client
    return client


@pytest.fixture
def knowledge_base():
    """Create KnowledgeBase with mocked ChromaDB."""
    kb = KnowledgeBase()
    kb._collection = AsyncMock()
    kb._client = AsyncMock()
    return kb


@pytest.fixture
def session_manager():
    """Create SessionManager for testing."""
    return SessionManager()


@pytest.fixture
def sample_ticket_create():
    """Sample ticket creation data."""
    return TicketCreate(
        title="測試工單：Outlook 無法發送郵件",
        description="用戶反映 Outlook 2019 無法發送郵件，錯誤代碼 0x80040115。已嘗試重新啟動、檢查網路連線、修復 Office 皆無效。影響日常業務往來。",
        requester_email="user@company.com",
        requester_name="測試用戶",
        priority=TicketPriority.HIGH,
        category=TicketCategory.SOFTWARE,
        tags=["outlook", "email", "error-0x80040115"],
    )


@pytest.fixture
def mock_ticket_response():
    """Mock ticket API response."""
    return {
        "id": "ticket-uuid-123",
        "ticket_number": "INC-2025001234",
        "title": "測試工單：Outlook 無法發送郵件",
        "description": "用戶反映 Outlook 2019 無法發送郵件...",
        "status": "open",
        "priority": "high",
        "category": "software",
        "source": "chat_agent",
        "requester_email": "user@company.com",
        "requester_name": "測試用戶",
        "assignee_email": None,
        "tags": ["outlook", "email", "error-0x80040115"],
        "metadata": {},
        "created_at": "2025-01-15T10:30:00Z",
        "updated_at": "2025-01-15T10:30:00Z",
        "resolved_at": None,
        "closed_at": None,
        "sla_due_at": "2025-01-16T10:30:00Z",
    }


# Pytest asyncio configuration
pytest_plugins = ["pytest_asyncio"]
