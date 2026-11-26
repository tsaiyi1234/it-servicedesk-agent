"""Agent package exports."""

from agent.knowledge_agent import knowledge_agent
from agent.root_agent import root_agent
from agent.ticket_agent import ticket_agent

# ADK CLI expects 'agent' attribute
agent = root_agent

__all__ = ["agent", "root_agent", "ticket_agent", "knowledge_agent"]
