"""Tools package exports - all ADK FunctionTools."""

from tools.api_bridge import (
    create_ticket_via_api,
    create_ticket_via_api_simple,
)
from tools.knowledge import (
    get_knowledge_document_tool,
    list_knowledge_categories_tool,
    search_knowledge_tool,
)
from tools.session import (
    add_message_to_session_tool,
    create_session_tool,
    end_session_tool,
    get_session_history_tool,
    get_session_tool,
    update_session_context_tool,
)
from tools.ticketing import (
    add_ticket_comment_tool,
    create_ticket_tool,
    get_ticket_history_tool,
    get_ticket_tool,
    list_tickets_tool,
    update_ticket_tool,
)

# Tool groups for different agents
TICKET_TOOLS = [
    create_ticket_tool,
    get_ticket_tool,
    update_ticket_tool,
    list_tickets_tool,
    get_ticket_history_tool,
    add_ticket_comment_tool,
]

KNOWLEDGE_TOOLS = [
    search_knowledge_tool,
    get_knowledge_document_tool,
    list_knowledge_categories_tool,
]

SESSION_TOOLS = [
    create_session_tool,
    get_session_tool,
    update_session_context_tool,
    add_message_to_session_tool,
    get_session_history_tool,
    end_session_tool,
]

# Bridge tools (direct HTTP to 8083 - reliable)
BRIDGE_TOOLS = [
    create_ticket_via_api,
    create_ticket_via_api_simple,
]

ALL_TOOLS = TICKET_TOOLS + KNOWLEDGE_TOOLS + SESSION_TOOLS + BRIDGE_TOOLS

__all__ = [
    # Ticketing
    "create_ticket_tool",
    "get_ticket_tool",
    "update_ticket_tool",
    "list_tickets_tool",
    "get_ticket_history_tool",
    "add_ticket_comment_tool",
    "TICKET_TOOLS",
    # Knowledge
    "search_knowledge_tool",
    "get_knowledge_document_tool",
    "list_knowledge_categories_tool",
    "KNOWLEDGE_TOOLS",
    # Session
    "create_session_tool",
    "get_session_tool",
    "update_session_context_tool",
    "add_message_to_session_tool",
    "get_session_history_tool",
    "end_session_tool",
    "SESSION_TOOLS",
    # Bridge (direct HTTP)
    "create_ticket_via_api",
    "create_ticket_via_api_simple",
    "BRIDGE_TOOLS",
    # Combined
    "ALL_TOOLS",
]
