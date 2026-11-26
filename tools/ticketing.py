"""Ticketing system REST API client tools."""

import logging
from typing import Any, Optional

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from config import (
    TicketCreate,
    TicketListParams,
    TicketResponse,
    TicketUpdate,
    ToolResult,
    get_settings,
)

logger = logging.getLogger(__name__)


class TicketingAPIError(Exception):
    """Custom exception for ticketing API errors."""

    def __init__(
        self, message: str, status_code: int | None = None, response_data: dict | None = None
    ):
        super().__init__(message)
        self.status_code = status_code
        self.response_data = response_data


class TicketingClient:
    """Client for interacting with the internal ticketing REST API."""

    def __init__(self):
        self.settings = get_settings().ticketing
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Lazy initialization of HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.settings.api_base_url,
                headers={
                    "Authorization": f"Bearer {self.settings.api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": f"IT-ServiceDesk-Agent/{get_settings().app_version}",
                },
                timeout=self.settings.timeout_seconds,
                verify=self.settings.verify_ssl,
            )
        return self._client

    async def close(self):
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    def _handle_response(self, response: httpx.Response) -> dict:
        """Handle HTTP response, raise on error."""
        try:
            response.raise_for_status()
            return response.json() if response.content else {}
        except httpx.HTTPStatusError as e:
            error_data = {}
            try:
                error_data = e.response.json()
            except Exception:
                error_data = {"raw": e.response.text}

            logger.error(
                "Ticketing API error",
                status_code=e.response.status_code,
                url=str(e.request.url),
                error=error_data,
            )
            raise TicketingAPIError(
                f"API request failed: {e.response.status_code}",
                status_code=e.response.status_code,
                response_data=error_data,
            ) from e

    @retry(
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(
            (httpx.TimeoutException, httpx.NetworkError, TicketingAPIError)
        ),
    )
    async def create_ticket(self, ticket: TicketCreate) -> ToolResult:
        """Create a new ticket."""
        logger.info(
            "Creating ticket",
            extra={"title": ticket.title, "requester": ticket.requester_email}
        )

        payload = ticket.model_dump(mode="json")
        # Convert enums to strings
        payload["priority"] = ticket.priority.value
        payload["category"] = ticket.category.value
        payload["source"] = ticket.source.value

        response = await self.client.post("/api/v1/tickets", json=payload)
        data = self._handle_response(response)

        ticket_response = TicketResponse(**data)
        logger.info(
            "Ticket created",
            extra={"ticket_id": ticket_response.id, "number": ticket_response.ticket_number}
        )

        return ToolResult(success=True, data=ticket_response.model_dump(mode="json"))

    @retry(
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(
            (httpx.TimeoutException, httpx.NetworkError, TicketingAPIError)
        ),
    )
    async def get_ticket(self, ticket_id: str) -> ToolResult:
        """Get ticket by ID."""
        logger.debug("Getting ticket", ticket_id=ticket_id)

        response = await self.client.get(f"/api/v1/tickets/{ticket_id}")
        if response.status_code == 404:
            return ToolResult(success=False, error=f"Ticket {ticket_id} not found")

        data = self._handle_response(response)
        ticket_response = TicketResponse(**data)

        return ToolResult(success=True, data=ticket_response.model_dump(mode="json"))

    @retry(
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(
            (httpx.TimeoutException, httpx.NetworkError, TicketingAPIError)
        ),
    )
    async def update_ticket(self, ticket_id: str, update: TicketUpdate) -> ToolResult:
        """Update an existing ticket."""
        logger.info("Updating ticket", ticket_id=ticket_id)

        payload = update.model_dump(mode="json", exclude_unset=True)
        # Convert enums to strings
        for field in ["priority", "category", "status"]:
            if field in payload and payload[field] is not None:
                payload[field] = (
                    payload[field].value if hasattr(payload[field], "value") else payload[field]
                )

        response = await self.client.patch(f"/api/v1/tickets/{ticket_id}", json=payload)
        if response.status_code == 404:
            return ToolResult(success=False, error=f"Ticket {ticket_id} not found")

        data = self._handle_response(response)
        ticket_response = TicketResponse(**data)

        return ToolResult(success=True, data=ticket_response.model_dump(mode="json"))

    @retry(
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(
            (httpx.TimeoutException, httpx.NetworkError, TicketingAPIError)
        ),
    )
    async def list_tickets(self, params: TicketListParams) -> ToolResult:
        """List tickets with filtering and pagination."""
        logger.debug("Listing tickets", params=params.model_dump())

        query_params = params.model_dump(mode="json", exclude_unset=True)
        # Convert enums
        for field in ["status", "priority", "category"]:
            if field in query_params and query_params[field] is not None:
                query_params[field] = [
                    v.value if hasattr(v, "value") else v for v in query_params[field]
                ]

        response = await self.client.get("/api/v1/tickets", params=query_params)
        data = self._handle_response(response)

        # Handle paginated response
        tickets = [TicketResponse(**t) for t in data.get("tickets", data.get("items", []))]
        total = data.get("total", len(tickets))

        return ToolResult(
            success=True,
            data={
                "tickets": [t.model_dump(mode="json") for t in tickets],
                "total": total,
                "page": params.page,
                "page_size": params.page_size,
                "total_pages": (total + params.page_size - 1) // params.page_size,
            },
        )

    @retry(
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(
            (httpx.TimeoutException, httpx.NetworkError, TicketingAPIError)
        ),
    )
    async def get_ticket_history(self, ticket_id: str) -> ToolResult:
        """Get ticket history/audit trail."""
        logger.debug("Getting ticket history", ticket_id=ticket_id)

        response = await self.client.get(f"/api/v1/tickets/{ticket_id}/history")
        if response.status_code == 404:
            return ToolResult(success=False, error=f"Ticket {ticket_id} not found")

        data = self._handle_response(response)
        return ToolResult(success=True, data=data)

    @retry(
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(
            (httpx.TimeoutException, httpx.NetworkError, TicketingAPIError)
        ),
    )
    async def add_comment(
        self, ticket_id: str, comment: str, author_email: str, internal: bool = False
    ) -> ToolResult:
        """Add a comment to a ticket."""
        logger.info("Adding comment to ticket", ticket_id=ticket_id)

        payload = {"comment": comment, "author_email": author_email, "internal": internal}

        response = await self.client.post(f"/api/v1/tickets/{ticket_id}/comments", json=payload)
        if response.status_code == 404:
            return ToolResult(success=False, error=f"Ticket {ticket_id} not found")

        data = self._handle_response(response)
        return ToolResult(success=True, data=data)


# Singleton instance
_ticketing_client: TicketingClient | None = None


def get_ticketing_client() -> TicketingClient:
    """Get or create the ticketing client singleton."""
    global _ticketing_client
    if _ticketing_client is None:
        _ticketing_client = TicketingClient()
    return _ticketing_client


# ADK Function Tools
async def create_ticket_tool(
    title: str,
    description: str,
    requester_email: str,
    priority: str,
    category: str,
    requester_name: str = "",
    assignee_email: str = "",
    tags: str = "",
) -> dict:
    """
    Create a new IT support ticket.

    Args:
        title: Brief summary of the issue (5-200 chars)
        description: Detailed description of the problem (10-10000 chars)
        requester_email: Email of the person requesting support
        priority: Priority level - low, medium, high, critical
        category: Category - hardware, software, network, access, email, security, account, general, other
        requester_name: Optional name of requester
        assignee_email: Optional email of assignee
        tags: Optional comma-separated tags
    """
    from config.schemas import TicketCategory, TicketPriority, TicketSource

    client = get_ticketing_client()

    try:
        ticket = TicketCreate(
            title=title,
            description=description,
            requester_email=requester_email,
            priority=TicketPriority(priority.lower()),
            category=TicketCategory(category.lower()),
            source=TicketSource.CHAT_AGENT,
            requester_name=requester_name if requester_name else None,
            assignee_email=assignee_email if assignee_email else None,
            tags=[t.strip() for t in tags.split(",") if t.strip()] if tags else [],
        )
        result = await client.create_ticket(ticket)
        return result.model_dump(mode="json")
    except ValueError as e:
        return ToolResult(success=False, error=f"Invalid input: {e}").model_dump(mode="json")
    except TicketingAPIError as e:
        return ToolResult(success=False, error=str(e)).model_dump(mode="json")


async def get_ticket_tool(ticket_id: str) -> dict:
    """
    Retrieve a ticket by its ID or ticket number.

    Args:
        ticket_id: The ticket ID or ticket number (e.g., "INC-12345")

    Returns:
        Ticket details or error if not found
    """
    client = get_ticketing_client()
    result = await client.get_ticket(ticket_id)
    return result.model_dump(mode="json")


async def update_ticket_tool(
    ticket_id: str,
    status: str = "",
    priority: str = "",
    category: str = "",
    assignee_email: str = "",
    resolution: str = "",
    tags: str = "",
) -> dict:
    """
    Update an existing ticket.

    Args:
        ticket_id: The ticket ID or ticket number
        status: New status - open, in_progress, pending_user, pending_vendor, resolved, closed, cancelled
        priority: New priority - low, medium, high, critical
        category: New category
        assignee_email: New assignee email
        resolution: Resolution description (required when closing/resolving)
        tags: New comma-separated tags (replaces existing)
    """
    from config.schemas import TicketCategory, TicketPriority, TicketStatus

    client = get_ticketing_client()

    try:
        update_data = {}
        if status:
            update_data["status"] = TicketStatus(status.lower())
        if priority:
            update_data["priority"] = TicketPriority(priority.lower())
        if category:
            update_data["category"] = TicketCategory(category.lower())
        if assignee_email:
            update_data["assignee_email"] = assignee_email
        if resolution:
            update_data["resolution"] = resolution
        if tags:
            update_data["tags"] = [t.strip() for t in tags.split(",") if t.strip()]

        update = TicketUpdate(**update_data)
        result = await client.update_ticket(ticket_id, update)
        return result.model_dump(mode="json")
    except ValueError as e:
        return ToolResult(success=False, error=f"Invalid input: {e}").model_dump(mode="json")
    except TicketingAPIError as e:
        return ToolResult(success=False, error=str(e)).model_dump(mode="json")


async def list_tickets_tool(
    page: int,
    page_size: int,
    sort_by: str,
    sort_order: str,
    status: str = "",
    priority: str = "",
    category: str = "",
    assignee_email: str = "",
    requester_email: str = "",
    search_query: str = "",
) -> dict:
    """
    List tickets with filtering and pagination.

    Args:
        page: Page number (1-based)
        page_size: Number of tickets per page (max 100)
        status: Comma-separated filter by status list
        priority: Comma-separated filter by priority list
        category: Comma-separated filter by category list
        assignee_email: Filter by assignee
        requester_email: Filter by requester
        search_query: Search in title/description
        sort_by: Sort field - created_at, updated_at, priority, status
        sort_order: asc or desc

    Returns:
        Paginated list of tickets
    """
    from config.schemas import TicketCategory, TicketPriority, TicketStatus

    client = get_ticketing_client()

    try:
        params = TicketListParams(
            page=page,
            page_size=min(page_size, 100),
            status=[TicketStatus(s.strip().lower()) for s in status.split(",") if s.strip()] if status else None,
            priority=[TicketPriority(p.strip().lower()) for p in priority.split(",") if p.strip()] if priority else None,
            category=[TicketCategory(c.strip().lower()) for c in category.split(",") if c.strip()] if category else None,
            assignee_email=assignee_email if assignee_email else None,
            requester_email=requester_email if requester_email else None,
            search_query=search_query if search_query else None,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        result = await client.list_tickets(params)
        return result.model_dump(mode="json")
    except ValueError as e:
        return ToolResult(success=False, error=f"Invalid input: {e}").model_dump(mode="json")
    except TicketingAPIError as e:
        return ToolResult(success=False, error=str(e)).model_dump(mode="json")


async def get_ticket_history_tool(ticket_id: str) -> dict:
    """
    Get the history/audit trail of a ticket.

    Args:
        ticket_id: The ticket ID or ticket number

    Returns:
        List of history entries showing field changes, comments, status transitions
    """
    client = get_ticketing_client()
    result = await client.get_ticket_history(ticket_id)
    return result.model_dump(mode="json")


async def add_ticket_comment_tool(
    ticket_id: str, comment: str, author_email: str, internal: bool = False
) -> dict:
    """
    Add a comment to a ticket.

    Args:
        ticket_id: The ticket ID or ticket number
        comment: Comment text
        author_email: Email of comment author
        internal: Whether this is an internal note (not visible to requester)

    Returns:
        Comment details
    """
    client = get_ticketing_client()
    result = await client.add_comment(ticket_id, comment, author_email, internal)
    return result.model_dump(mode="json")