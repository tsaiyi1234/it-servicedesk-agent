# API 參考文檔

## 基礎資訊

| 項目 | 說明 |
|------|------|
| Base URL (Local) | `http://localhost:8080` |
| Base URL (Vertex AI) | `https://{region}-aiplatform.googleapis.com/v1/projects/{project}/locations/{region}/reasoningEngines/{engine_id}` |
| 認證方式 | Bearer Token (OAuth 2.0 / Service Account) |
| 內容類型 | `application/json` |
| 字元編碼 | UTF-8 |

---

## 會話管理

### 建立會話
```http
POST /sessions
Content-Type: application/json
Authorization: Bearer <token>

{
  "user_id": "user@company.com",
  "initial_message": "你好"
}
```

**回應**：
```json
{
  "session_id": "uuid-v4-string",
  "user_id": "user@company.com",
  "created_at": "2025-01-15T10:30:00Z",
  "status": "active"
}
```

### 發送訊息 (Streaming)
```http
POST /sessions/{session_id}/stream
Content-Type: application/json
Authorization: Bearer <token>

{
  "message": "我想建立一個工單",
  "context": {}
}
```

**回應** (Server-Sent Events)：
```
event: message
data: {"type": "text", "content": "沒問題，我來協助您建立工單。\n\n請提供以下資訊：\n1. **標題** (5-200字)\n2. **詳細描述** (10-10000字)\n3. **請求者信箱**\n4. **優先級** (低/中/高/緊急，預設：中)\n5. **類別** (硬體/軟體/網路/存取/郵件/安全/帳號/一般/其他，預設：一般)\n\n選填：\n- 請求者姓名\n- 指派人信箱\n- 標籤"}

event: tool_call
data: {"tool": "create_session_tool", "args": {"user_email": "user@company.com"}}

event: tool_result
data: {"success": true, "data": {"session_id": "..."}}

event: end
data: {"session_id": "..."}
```

### 發送訊息 (Non-streaming)
```http
POST /sessions/{session_id}/message
Content-Type: application/json
Authorization: Bearer <token>

{
  "message": "查詢工單 INC-2025001234",
  "context": {}
}
```

**回應**：
```json
{
  "session_id": "uuid",
  "response": "工單 INC-2025001234 狀態為「處理中」...",
  "tool_calls": [
    {"tool": "get_ticket_tool", "args": {"ticket_id": "INC-2025001234"}, "result": {...}}
  ],
  "suggestions": ["更新工單狀態", "新增備註", "查看歷史"]
}
```

### 取得會話歷史
```http
GET /sessions/{session_id}/history?limit=20
Authorization: Bearer <token>
```

**回應**：
```json
{
  "session_id": "uuid",
  "messages": [
    {"role": "user", "content": "你好", "timestamp": "2025-01-15T10:30:00Z"},
    {"role": "assistant", "content": "你好！我是 IT ServiceDesk 助手...", "timestamp": "2025-01-15T10:30:01Z"}
  ],
  "total": 2
}
```

### 結束會話
```http
DELETE /sessions/{session_id}
Authorization: Bearer <token>
```

**回應**：
```json
{"success": true, "message": "Session ended"}
```

---

## 工單管理 API (內部工具介面)

> 以下為 Agent 內部呼叫的工具函數簽名，非直接 REST API。

### create_ticket_tool
```python
async def create_ticket_tool(
    title: str,
    description: str,
    requester_email: str,
    priority: str = "medium",
    category: str = "general",
    requester_name: str | None = None,
    assignee_email: str | None = None,
    tags: list[str] | None = None,
) -> dict
```

**參數驗證**：
| 參數 | 必填 | 類型 | 限制 |
|------|------|------|------|
| title | ✅ | string | 5-200 字元 |
| description | ✅ | string | 10-10000 字元 |
| requester_email | ✅ | string | Email 格式 |
| priority | ❌ | enum | low, medium, high, critical |
| category | ❌ | enum | hardware, software, network, access, email, security, account, general, other |
| requester_name | ❌ | string | 最長 100 字元 |
| assignee_email | ❌ | string | Email 格式 |
| tags | ❌ | array[string] | - |

**回應範例**：
```json
{
  "success": true,
  "data": {
    "id": "ticket-uuid",
    "ticket_number": "INC-2025001234",
    "title": "Outlook 無法發送郵件",
    "description": "詳細描述...",
    "status": "open",
    "priority": "high",
    "category": "software",
    "requester_email": "user@company.com",
    "requester_name": "王小明",
    "assignee_email": "it-support@company.com",
    "tags": ["outlook", "email"],
    "created_at": "2025-01-15T10:30:00Z",
    "updated_at": "2025-01-15T10:30:00Z",
    "sla_due_at": "2025-01-16T10:30:00Z"
  }
}
```

### get_ticket_tool
```python
async def get_ticket_tool(ticket_id: str) -> dict
```

### update_ticket_tool
```python
async def update_ticket_tool(
    ticket_id: str,
    status: str | None = None,
    priority: str | None = None,
    category: str | None = None,
    assignee_email: str | None = None,
    resolution: str | None = None,
    tags: list[str] | None = None,
) -> dict
```

**狀態流轉規則**：
```
open → in_progress → pending_user/pending_vendor → resolved → closed
                    ↓
                 cancelled
```

### list_tickets_tool
```python
async def list_tickets_tool(
    page: int = 1,
    page_size: int = 20,
    status: list[str] | None = None,
    priority: list[str] | None = None,
    category: list[str] | None = None,
    assignee_email: str | None = None,
    requester_email: str | None = None,
    search_query: str | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> dict
```

### get_ticket_history_tool
```python
async def get_ticket_history_tool(ticket_id: str) -> dict
```

### add_ticket_comment_tool
```python
async def add_ticket_comment_tool(
    ticket_id: str,
    comment: str,
    author_email: str,
    internal: bool = False,
) -> dict
```

---

## 知識庫 API (內部工具介面)

### search_knowledge_tool
```python
async def search_knowledge_tool(
    query: str,
    category: str | None = None,
    subcategory: str | None = None,
    tags: list[str] | None = None,
    top_k: int = 5,
    similarity_threshold: float = 0.7,
) -> dict
```

**回應範例**：
```json
{
  "success": true,
  "data": {
    "results": [
      {
        "document": {
          "id": "doc-uuid",
          "title": "Outlook 常見問題與解決方案",
          "content": "錯誤代碼 0x80040115：離線模式或網路連線問題...",
          "category": "軟體",
          "subcategory": "郵件",
          "tags": ["outlook", "error-code", "sync"],
          "source_type": "faq"
        },
        "score": 0.92,
        "matched_chunks": ["錯誤代碼 0x80040115：離線模式或網路連線問題..."]
      }
    ],
    "total_found": 3,
    "query": "Outlook 0x80040115",
    "search_time_ms": 45.2
  }
}
```

### get_knowledge_document_tool
```python
async def get_knowledge_document_tool(doc_id: str) -> dict
```

### list_knowledge_categories_tool
```python
async def list_knowledge_categories_tool() -> dict
```

**回應範例**：
```json
{
  "success": true,
  "data": {
    "categories": ["硬體", "軟體", "網路", "存取", "郵件", "安全", "帳號", "一般"],
    "subcategories": ["筆電", "桌機", "印表機", "Outlook", "VPN", "WiFi", "帳號權限", "郵件規則"]
  }
}
```

---

## 會話管理 API (內部工具介面)

### create_session_tool
```python
async def create_session_tool(user_email: str, user_name: str | None = None) -> dict
```

### get_session_tool
```python
async def get_session_tool(session_id: str) -> dict
```

### update_session_context_tool
```python
async def update_session_context_tool(
    session_id: str,
    active_ticket_id: str | None = None,
    active_ticket_number: str | None = None,
    entities: dict | None = None,
    intent: str | None = None,
) -> dict
```

### add_message_to_session_tool
```python
async def add_message_to_session_tool(
    session_id: str,
    role: str,
    content: str,
    tool_calls: list[dict] | None = None,
    tool_call_id: str | None = None,
) -> dict
```

### get_session_history_tool
```python
async def get_session_history_tool(session_id: str, limit: int = 20) -> dict
```

### end_session_tool
```python
async def end_session_tool(session_id: str) -> dict
```

---

## 錯誤代碼對照

| HTTP 狀態 | 錯誤代碼 | 說明 | 處理建議 |
|-----------|----------|------|----------|
| 400 | `VALIDATION_ERROR` | 參數驗證失敗 | 檢查請求參數格式 |
| 401 | `UNAUTHORIZED` | 認證失效/Token 過期 | 重新取得 Access Token |
| 403 | `FORBIDDEN` | 權限不足 | 確認 Service Account 權限 |
| 404 | `NOT_FOUND` | 資源不存在 (工單/會話/文檔) | 確認 ID 正確性 |
| 409 | `CONFLICT` | 狀態衝突 (如重複建立) | 檢查業務邏輯 |
| 422 | `UNPROCESSABLE_ENTITY` | 業務規則驗證失敗 (如狀態流轉錯誤) | 依規則調整操作 |
| 429 | `RATE_LIMITED` | 請求過於頻繁 | 實施指數退避重試 |
| 500 | `INTERNAL_ERROR` | 伺服器內部錯誤 | 記錄錯誤、聯繫支援 |
| 502 | `BAD_GATEWAY` | 上游服務異常 (Ticketing API) | 檢查上游服務狀態 |
| 503 | `SERVICE_UNAVAILABLE` | 服務暫時不可用 (維護中) | 稍後重試 |
| 504 | `GATEWAY_TIMEOUT` | 上游服務回應逾時 | 調整 Timeout、重試 |

---

## 速率限制

| 端點 | 限制 | 視窗 |
|------|------|------|
| Session 建立 | 100 req/min | 每用戶 |
| 訊息發送 | 60 req/min | 每會話 |
| 工單查詢 | 200 req/min | 每 IP |
| 知識搜尋 | 100 req/min | 每 IP |

超過限制回傳 `429 Too Many Requests`，包含 `Retry-After` 標頭。

---

## 版本控制

| 版本 | 發布日期 | 變更內容 | 相容性 |
|------|----------|----------|--------|
| v1.0 | 2025-01-15 | 初始版本 | - |
| v1.1 | 計畫中 | 新增 Webhook 通知、批次操作 | 向後相容 |

---

## SDK / 客戶端範例

### Python
```python
import httpx
import asyncio


class ServiceDeskClient:
    def __init__(self, base_url: str, token: str):
        self.client = httpx.AsyncClient(
            base_url=base_url, headers={"Authorization": f"Bearer {token}"}, timeout=30.0
        )

    async def create_session(self, user_email: str) -> dict:
        resp = await self.client.post("/sessions", json={"user_id": user_email})
        resp.raise_for_status()
        return resp.json()

    async def send_message(self, session_id: str, message: str) -> dict:
        resp = await self.client.post(f"/sessions/{session_id}/message", json={"message": message})
        resp.raise_for_status()
        return resp.json()


# 使用範例
async def main():
    client = ServiceDeskClient("http://localhost:8080", "your-token")
    session = await client.create_session("user@company.com")
    response = await client.send_message(session["session_id"], "建立工單測試")
    print(response)


asyncio.run(main())
```

### cURL
```bash
# 建立會話
curl -X POST http://localhost:8080/sessions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "user@company.com"}'

# 發送訊息
curl -X POST http://localhost:8080/sessions/$SESSION_ID/message \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "查詢工單 INC-2025001234"}'
```

---

## 更新記錄
| 版本 | 日期 | 更新內容 |
|------|------|----------|
| 1.0 | 2025-01-15 | 初版建立 |