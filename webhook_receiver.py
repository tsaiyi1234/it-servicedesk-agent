"""Webhook Receiver for IT ServiceDesk - accepts JSON, calls Bridge Tool to create tickets.

Deploy: uv run python webhook_receiver.py
Endpoint: POST http://localhost:8084/webhook/ticket
"""

import uvicorn
from fastapi import FastAPI, Request, HTTPException, Header
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from tools.api_bridge import create_ticket_via_api
from config import get_settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
WEBHOOK_SECRET = settings.webhook.secret if hasattr(settings, 'webhook') else "change-me-in-config"

app = FastAPI(title="IT ServiceDesk Webhook Receiver", version="1.0.0")


class TicketWebhookPayload(BaseModel):
    """Incoming webhook payload for ticket creation."""
    title: str = Field(..., min_length=5, max_length=200, description="Ticket title")
    description: str = Field(..., min_length=10, max_length=10000, description="Detailed description")
    requester_email: EmailStr = Field(..., description="Requester email")
    priority: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    category: str = Field(
        default="general",
        pattern="^(hardware|software|network|access|email|security|account|general|other)$"
    )
    requester_name: Optional[str] = Field(default="", max_length=100)
    assignee_email: Optional[EmailStr] = None
    tags: Optional[str] = Field(default="", max_length=500)
    source: Optional[str] = Field(default="webhook", max_length=50)


class WebhookResponse(BaseModel):
    success: bool
    ticket_number: Optional[str] = None
    ticket_id: Optional[str] = None
    message: str
    error: Optional[str] = None


def verify_webhook_secret(x_webhook_secret: Optional[str] = Header(None)) -> bool:
    """Verify webhook secret header."""
    if WEBHOOK_SECRET == "change-me-in-config":
        logger.warning("WEBHOOK_SECRET not configured - allowing all requests (DEV ONLY)")
        return True
    if not x_webhook_secret or x_webhook_secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")
    return True


@app.get("/health")
async def health():
    return {"status": "ok", "service": "webhook-receiver"}


@app.post("/webhook/ticket", response_model=WebhookResponse)
async def receive_ticket_webhook(
    payload: TicketWebhookPayload,
    request: Request,
    _verified: bool = verify_webhook_secret,
):
    """Receive webhook and create ticket via Bridge Tool (direct HTTP to 8083)."""
    client_ip = request.client.host if request.client else "unknown"
    logger.info(f"Webhook received from {client_ip}: {payload.title}")

    # Call Bridge Tool - direct HTTP to 8083 API
    result = await create_ticket_via_api(
        title=payload.title,
        description=payload.description,
        requester_email=payload.requester_email,
        priority=payload.priority,
        category=payload.category,
        requester_name=payload.requester_name or "",
        assignee_email=payload.assignee_email or "",
        tags=payload.tags or "",
    )

    if result.get("success"):
        logger.info(f"Ticket created: {result['ticket_number']} from {client_ip}")
        return WebhookResponse(
            success=True,
            ticket_number=result["ticket_number"],
            ticket_id=result["ticket_id"],
            message=result["message"],
        )
    else:
        logger.error(f"Ticket creation failed: {result.get('error')}")
        return WebhookResponse(
            success=False,
            message="Failed to create ticket",
            error=result.get("error"),
        )


@app.post("/webhook/ticket/batch", response_model=list[WebhookResponse])
async def receive_batch_tickets(
    payloads: list[TicketWebhookPayload],
    request: Request,
    _verified: bool = verify_webhook_secret,
):
    """Receive multiple tickets in one call."""
    client_ip = request.client.host if request.client else "unknown"
    logger.info(f"Batch webhook received from {client_ip}: {len(payloads)} tickets")

    results = []
    for payload in payloads:
        result = await create_ticket_via_api(
            title=payload.title,
            description=payload.description,
            requester_email=payload.requester_email,
            priority=payload.priority,
            category=payload.category,
            requester_name=payload.requester_name or "",
            assignee_email=payload.assignee_email or "",
            tags=payload.tags or "",
        )
        results.append(WebhookResponse(
            success=result.get("success", False),
            ticket_number=result.get("ticket_number"),
            ticket_id=result.get("ticket_id"),
            message=result.get("message", ""),
            error=result.get("error"),
        ))

    success_count = sum(1 for r in results if r.success)
    logger.info(f"Batch complete: {success_count}/{len(results)} succeeded")
    return results


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8084, log_level="info")