#!/usr/bin/env python3
"""
IT ServiceDesk Mock API - Python Client
用於外部系統（監控、郵件、腳本）自動建單/查詢/更新
"""

import httpx
import asyncio
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Category(str, Enum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    NETWORK = "network"
    ACCESS = "access"
    EMAIL = "email"
    SECURITY = "security"
    ACCOUNT = "account"
    GENERAL = "general"
    OTHER = "other"


class Status(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING_USER = "pending_user"
    PENDING_VENDOR = "pending_vendor"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


@dataclass
class Ticket:
    id: str
    ticket_number: str
    title: str
    description: str
    status: str
    priority: str
    category: str
    source: str
    requester_email: str
    requester_name: Optional[str]
    assignee_email: Optional[str]
    tags: List[str]
    metadata: Dict[str, Any]
    created_at: str
    updated_at: str
    resolved_at: Optional[str] = None
    closed_at: Optional[str] = None


class ServiceDeskClient:
    """IT ServiceDesk API 客戶端"""

    def __init__(
        self,
        base_url: str = "http://localhost:8083",
        api_key: str = "test-api-key",
        timeout: float = 30.0
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=self.timeout
        )
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()

    def _parse_ticket(self, data: Dict[str, Any]) -> Ticket:
        return Ticket(**data)

    # ==================== 單筆操作 ====================

    async def create_ticket(
        self,
        title: str,
        description: str,
        requester_email: str,
        priority: Priority = Priority.MEDIUM,
        category: Category = Category.GENERAL,
        requester_name: Optional[str] = None,
        assignee_email: Optional[str] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Ticket:
        """建立新工單"""
        payload = {
            "title": title,
            "description": description,
            "requester_email": requester_email,
            "priority": priority.value,
            "category": category.value,
        }
        if requester_name:
            payload["requester_name"] = requester_name
        if assignee_email:
            payload["assignee_email"] = assignee_email
        if tags:
            payload["tags"] = tags
        if metadata:
            payload["metadata"] = metadata

        resp = await self._client.post("/api/v1/tickets", json=payload)
        resp.raise_for_status()
        return self._parse_ticket(resp.json())

    async def get_ticket(self, ticket_id: str) -> Ticket:
        """查詢單筆工單詳情"""
        resp = await self._client.get(f"/api/v1/tickets/{ticket_id}")
        resp.raise_for_status()
        return self._parse_ticket(resp.json())

    async def get_ticket_by_number(self, ticket_number: str) -> Ticket:
        """透過工單號查詢"""
        resp = await self._client.get(f"/api/v1/tickets/number/{ticket_number}")
        resp.raise_for_status()
        return self._parse_ticket(resp.json())

    async def update_ticket(
        self,
        ticket_id: str,
        status: Optional[Status] = None,
        priority: Optional[Priority] = None,
        category: Optional[Category] = None,
        assignee_email: Optional[str] = None,
        resolution: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> Ticket:
        """更新工單"""
        payload = {}
        if status:
            payload["status"] = status.value
        if priority:
            payload["priority"] = priority.value
        if category:
            payload["category"] = category.value
        if assignee_email:
            payload["assignee_email"] = assignee_email
        if resolution:
            payload["resolution"] = resolution
        if tags is not None:
            payload["tags"] = tags

        resp = await self._client.patch(f"/api/v1/tickets/{ticket_id}", json=payload)
        resp.raise_for_status()
        return self._parse_ticket(resp.json())

    async def add_comment(
        self,
        ticket_id: str,
        comment: str,
        author_email: str,
        internal: bool = False
    ) -> Dict[str, Any]:
        """新增備註"""
        payload = {
            "comment": comment,
            "author_email": author_email,
            "internal": internal
        }
        resp = await self._client.post(f"/api/v1/tickets/{ticket_id}/comments", json=payload)
        resp.raise_for_status()
        return resp.json()

    # ==================== 列表/搜尋 ====================

    async def list_tickets(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[Status] = None,
        priority: Optional[Priority] = None,
        category: Optional[Category] = None,
        assignee_email: Optional[str] = None,
        requester_email: Optional[str] = None,
        search_query: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc"
    ) -> Dict[str, Any]:
        """列出工單（支援分頁、篩選、搜尋）"""
        params = {
            "page": page,
            "page_size": page_size,
            "sort_by": sort_by,
            "sort_order": sort_order
        }
        if status:
            params["status"] = status.value
        if priority:
            params["priority"] = priority.value
        if category:
            params["category"] = category.value
        if assignee_email:
            params["assignee_email"] = assignee_email
        if requester_email:
            params["requester_email"] = requester_email
        if search_query:
            params["search_query"] = search_query

        resp = await self._client.get("/api/v1/tickets", params=params)
        resp.raise_for_status()
        data = resp.json()
        data["tickets"] = [self._parse_ticket(t) for t in data["tickets"]]
        return data

    async def get_ticket_history(self, ticket_id: str) -> List[Dict[str, Any]]:
        """取得工單歷史/審計軌跡"""
        resp = await self._client.get(f"/api/v1/tickets/{ticket_id}/history")
        resp.raise_for_status()
        return resp.json()

    async def get_ticket_comments(self, ticket_id: str) -> List[Dict[str, Any]]:
        """取得工單備註"""
        resp = await self._client.get(f"/api/v1/tickets/{ticket_id}/comments")
        resp.raise_for_status()
        return resp.json()

    # ==================== 健康檢查 ====================

    async def health_check(self) -> Dict[str, Any]:
        """服務健康檢查"""
        resp = await self._client.get("/health")
        resp.raise_for_status()
        return resp.json()


# ==================== 同步封裝（供非 async 環境使用）====================

class SyncServiceDeskClient:
    """同步版客戶端"""

    def __init__(self, base_url: str = "http://localhost:8083", api_key: str = "test-api-key"):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=30.0
        )

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._client.close()

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        resp = self._client.request(method, path, **kwargs)
        resp.raise_for_status()
        return resp

    def create_ticket(self, **kwargs) -> Ticket:
        payload = {k: v.value if isinstance(v, Enum) else v for k, v in kwargs.items() if v is not None}
        resp = self._request("POST", "/api/v1/tickets", json=payload)
        return Ticket(**resp.json())

    def get_ticket(self, ticket_id: str) -> Ticket:
        resp = self._request("GET", f"/api/v1/tickets/{ticket_id}")
        return Ticket(**resp.json())

    def update_ticket(self, ticket_id: str, **kwargs) -> Ticket:
        payload = {k: v.value if isinstance(v, Enum) else v for k, v in kwargs.items() if v is not None}
        resp = self._request("PATCH", f"/api/v1/tickets/{ticket_id}", json=payload)
        return Ticket(**resp.json())

    def list_tickets(self, **kwargs) -> Dict[str, Any]:
        params = {k: v.value if isinstance(v, Enum) else v for k, v in kwargs.items() if v is not None}
        resp = self._request("GET", "/api/v1/tickets", params=params)
        data = resp.json()
        data["tickets"] = [Ticket(**t) for t in data["tickets"]]
        return data

    def health_check(self) -> Dict[str, Any]:
        resp = self._request("GET", "/health")
        return resp.json()


# ==================== 使用範例 ====================

async def demo_async():
    """非同步使用範例"""
    async with ServiceDeskClient() as client:
        # 健康檢查
        health = await client.health_check()
        print(f"Health: {health}")

        # 建立工單
        ticket = await client.create_ticket(
            title="[監控告警] CPU 使用率超過 90%",
            description="伺服器 web-01 CPU 連續 5 分鐘超過 90%，疑似異常程序佔用資源。\n\n時間：2026-11-25 14:30\n主機：web-01\n當前 CPU：94%\n負載：15.2",
            requester_email="monitoring@xbria.com",
            requester_name="監控系統",
            priority=Priority.HIGH,
            category=Category.HARDWARE,
            tags=["monitoring", "cpu", "auto-generated"],
            metadata={"host": "web-01", "metric": "cpu_usage", "value": 94}
        )
        print(f"建立工單: {ticket.ticket_number} - {ticket.title}")

        # 更新狀態
        updated = await client.update_ticket(
            ticket.id,
            status=Status.IN_PROGRESS,
            assignee_email="ops@xbria.com"
        )
        print(f"更新狀態: {updated.status}")

        # 新增備註
        await client.add_comment(
            ticket.id,
            "已登入伺服器排查，發現 java 進程佔用 85% CPU，正在分析 heap dump",
            "ops@xbria.com"
        )

        # 查詢列表
        result = await client.list_tickets(
            status=Status.OPEN,
            priority=Priority.HIGH,
            page=1,
            page_size=10
        )
        print(f"高優先級待處理工單: {result['total']} 筆")
        for t in result["tickets"]:
            print(f"  - {t.ticket_number}: {t.title}")


def demo_sync():
    """同步使用範例（適合腳本、cron job）"""
    with SyncServiceDeskClient() as client:
        # 從郵件解析建單（範例）
        email_subject = "無法登入 VPN"
        email_body = "使用者回報無法連接公司 VPN，錯誤碼 800。\nIP: 203.x.x.x\n帳號: user123"
        email_from = "user123@xbria.com"

        ticket = client.create_ticket(
            title=f"[郵件轉單] {email_subject}",
            description=f"來源：郵件轉單\n寄件者：{email_from}\n\n內容：\n{email_body}",
            requester_email=email_from,
            priority=Priority.MEDIUM,
            category=Category.NETWORK,
            tags=["email", "vpn", "auto-generated"]
        )
        print(f"郵件轉單建立: {ticket.ticket_number}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "sync":
        demo_sync()
    else:
        asyncio.run(demo_async())