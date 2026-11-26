"""API Bridge Tool - Direct HTTP call to 8083 for reliable ticket creation."""

import httpx
import json
from typing import Optional
from config import get_settings


async def create_ticket_via_api(
    title: str,
    description: str,
    requester_email: str,
    priority: str = "medium",
    category: str = "general",
    requester_name: str = "",
    assignee_email: str = "",
    tags: str = "",
) -> dict:
    """
    Create a ticket by directly calling the 8083 REST API.
    This bypasses ADK function calling and uses plain HTTP - 100% reliable.

    Args:
        title: Brief summary of the issue (5-200 chars)
        description: Detailed description of the problem (10-10000 chars)
        requester_email: Email of the person requesting support
        priority: Priority level - low, medium, high, critical (default: medium)
        category: Category - hardware, software, network, access, email, security, account, general, other (default: general)
        requester_name: Optional name of requester
        assignee_email: Optional email of assignee
        tags: Optional comma-separated tags

    Returns:
        Dict with success status, ticket_number, and ticket details or error
    """
    settings = get_settings()
    api_url = settings.ticketing.api_base_url.rstrip("/") + "/api/v1/tickets"
    api_key = settings.ticketing.api_key

    payload = {
        "title": title,
        "description": description,
        "requester_email": requester_email,
        "priority": priority.lower(),
        "category": category.lower(),
    }

    if requester_name:
        payload["requester_name"] = requester_name
    if assignee_email:
        payload["assignee_email"] = assignee_email
    if tags:
        payload["tags"] = [t.strip() for t in tags.split(",") if t.strip()]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": f"IT-ServiceDesk-Agent-Bridge/1.0",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(api_url, json=payload, headers=headers)

        if resp.status_code == 201:
            data = resp.json()
            return {
                "success": True,
                "ticket_number": data.get("ticket_number"),
                "ticket_id": data.get("id"),
                "title": data.get("title"),
                "status": data.get("status"),
                "message": f"工單已建立：{data.get('ticket_number')}",
            }
        else:
            error_detail = ""
            try:
                error_data = resp.json()
                error_detail = error_data.get("detail", str(error_data))
            except Exception:
                error_detail = resp.text

            return {
                "success": False,
                "error": f"API Error {resp.status_code}: {error_detail}",
                "status_code": resp.status_code,
            }

    except httpx.TimeoutException:
        return {"success": False, "error": "Request timeout - API server may be down"}
    except httpx.ConnectError:
        return {"success": False, "error": "Cannot connect to API server (port 8083)"}
    except Exception as e:
        return {"success": False, "error": f"Unexpected error: {type(e).__name__}: {e}"}


async def create_ticket_via_api_simple(json_string: str) -> dict:
    """
    Create ticket from a JSON string - for Agent to pass structured data easily.

    Expected JSON format:
    {
        "title": "標題",
        "description": "描述",
        "requester_email": "user@xbria.com",
        "priority": "high",
        "category": "hardware",
        "requester_name": "可選",
        "assignee_email": "可選",
        "tags": "tag1,tag2"
    }
    """
    try:
        data = json.loads(json_string)
        return await create_ticket_via_api(
            title=data.get("title", ""),
            description=data.get("description", ""),
            requester_email=data.get("requester_email", ""),
            priority=data.get("priority", "medium"),
            category=data.get("category", "general"),
            requester_name=data.get("requester_name", ""),
            assignee_email=data.get("assignee_email", ""),
            tags=data.get("tags", ""),
        )
    except json.JSONDecodeError as e:
        return {"success": False, "error": f"Invalid JSON: {e}"}
    except Exception as e:
        return {"success": False, "error": f"Error: {type(e).__name__}: {e}"}