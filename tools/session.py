"""Session and conversation context management tools."""

import logging
from datetime import datetime, timedelta
from typing import Any, Optional
from uuid import uuid4

from config import ChatMessage, SessionContext, ToolResult, get_settings

logger = logging.getLogger(__name__)


class SessionManager:
    """Manages conversation sessions with in-memory storage (extensible to Firestore/Redis)."""

    def __init__(self):
        self.settings = get_settings().session
        self._sessions: dict[str, SessionContext] = {}
        self._ttl = timedelta(hours=self.settings.ttl_hours)

    def create_session(self, user_email: str, user_name: str | None = None) -> SessionContext:
        """Create a new session."""
        session = SessionContext(
            session_id=str(uuid4()), user_email=user_email, user_name=user_name
        )
        self._sessions[session.session_id] = session
        logger.info("Session created", extra={"session_id": session.session_id, "user": user_email})
        return session

    def get_session(self, session_id: str) -> SessionContext | None:
        """Get session by ID, return None if not found or expired."""
        session = self._sessions.get(session_id)
        if session is None:
            return None

        # Check expiration
        if datetime.utcnow() - session.updated_at > self._ttl:
            self.delete_session(session_id)
            return None

        return session

    def update_session(self, session: SessionContext) -> SessionContext:
        """Update session (extends TTL)."""
        session.updated_at = datetime.utcnow()
        self._sessions[session.session_id] = session
        return session

    def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            logger.info("Session deleted", extra={"session_id": session_id})
            return True
        return False

    def add_message(self, session_id: str, message: ChatMessage) -> SessionContext | None:
        """Add a message to session history."""
        session = self.get_session(session_id)
        if session is None:
            return None

        session.add_message(message)
        self._sessions[session_id] = session
        return session

    def get_or_create_session(
        self, session_id: str | None, user_email: str, user_name: str | None = None
    ) -> SessionContext:
        """Get existing session or create new one."""
        if session_id:
            session = self.get_session(session_id)
            if session:
                return session

        return self.create_session(user_email, user_name)

    def cleanup_expired(self) -> int:
        """Remove expired sessions. Returns count of removed sessions."""
        now = datetime.utcnow()
        expired = [
            sid for sid, session in self._sessions.items() if now - session.updated_at > self._ttl
        ]
        for sid in expired:
            del self._sessions[sid]
        if expired:
            logger.info("Cleaned up expired sessions", count=len(expired))
        return len(expired)

    def list_sessions(self, user_email: str | None = None) -> list[SessionContext]:
        """List sessions, optionally filtered by user."""
        sessions = list(self._sessions.values())
        if user_email:
            sessions = [s for s in sessions if s.user_email == user_email]
        return sessions


# Singleton instance
_session_manager: SessionManager | None = None


def get_session_manager() -> SessionManager:
    """Get or create the session manager singleton."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


# ADK Function Tools
async def create_session_tool(user_email: str, user_name: Optional[str] = None) -> dict:
    """
    Create a new conversation session.

    Args:
        user_email: User's email address
        user_name: Optional user's display name

    Returns:
        New session details including session_id
    """
    manager = get_session_manager()
    session = manager.create_session(user_email, user_name)
    return ToolResult(success=True, data=session.model_dump(mode="json")).model_dump(mode="json")


async def get_session_tool(session_id: str) -> dict:
    """
    Get session details by ID.

    Args:
        session_id: Session identifier

    Returns:
        Session context or error if not found
    """
    manager = get_session_manager()
    session = manager.get_session(session_id)
    if session is None:
        return ToolResult(success=False, error="Session not found or expired").model_dump(
            mode="json"
        )
    return ToolResult(success=True, data=session.model_dump(mode="json")).model_dump(mode="json")


async def update_session_context_tool(
    session_id: str,
    active_ticket_id: Optional[str] = None,
    active_ticket_number: Optional[str] = None,
    entities: Optional[dict[str, Any]] = None,
    intent: Optional[str] = None,
) -> dict:
    """
    Update session context with extracted information.

    Args:
        session_id: Session identifier
        active_ticket_id: Currently discussed ticket ID
        active_ticket_number: Currently discussed ticket number
        entities: Extracted entities (system names, error codes, etc.)
        intent: Current user intent

    Returns:
        Updated session context
    """
    manager = get_session_manager()
    session = manager.get_session(session_id)
    if session is None:
        return ToolResult(success=False, error="Session not found or expired").model_dump(
            mode="json"
        )

    if active_ticket_id is not None:
        session.active_ticket_id = active_ticket_id
    if active_ticket_number is not None:
        session.active_ticket_number = active_ticket_number
    if entities is not None:
        session.entities.update(entities)
    if intent is not None:
        session.intent = intent

    manager.update_session(session)
    return ToolResult(success=True, data=session.model_dump(mode="json")).model_dump(mode="json")


async def add_message_to_session_tool(
    session_id: str,
    role: str,
    content: str,
    tool_calls: Optional[list[dict]] = None,
    tool_call_id: Optional[str] = None,
) -> dict:
    """
    Add a message to the session history.

    Args:
        session_id: Session identifier
        role: Message role - user, assistant, system, tool
        content: Message content
        tool_calls: Optional tool calls made by assistant
        tool_call_id: Optional tool call ID for tool responses

    Returns:
        Updated session
    """
    manager = get_session_manager()
    session = manager.get_session(session_id)
    if session is None:
        return ToolResult(success=False, error="Session not found or expired").model_dump(
            mode="json"
        )

    message = ChatMessage(
        role=role,  # type: ignore
        content=content,
        tool_calls=tool_calls,
        tool_call_id=tool_call_id,
    )

    manager.add_message(session_id, message)
    return ToolResult(success=True, data=session.model_dump(mode="json")).model_dump(mode="json")


async def get_session_history_tool(session_id: str, limit: int = 20) -> dict:
    """
    Get recent message history for a session.

    Args:
        session_id: Session identifier
        limit: Maximum number of messages to return

    Returns:
        List of recent messages
    """
    manager = get_session_manager()
    session = manager.get_session(session_id)
    if session is None:
        return ToolResult(success=False, error="Session not found or expired").model_dump(
            mode="json"
        )

    messages = session.message_history[-limit:]
    return ToolResult(
        success=True,
        data={"messages": [m.model_dump(mode="json") for m in messages], "session_id": session_id},
    ).model_dump(mode="json")


async def end_session_tool(session_id: str) -> dict:
    """
    End (delete) a session.

    Args:
        session_id: Session identifier

    Returns:
        Success confirmation
    """
    manager = get_session_manager()
    deleted = manager.delete_session(session_id)
    if not deleted:
        return ToolResult(success=False, error="Session not found").model_dump(mode="json")
    return ToolResult(success=True, data={"message": "Session ended"}).model_dump(mode="json")
