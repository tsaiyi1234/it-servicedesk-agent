# Agent Behavior Specification

This document defines the expected behavior, guardrails, and operational parameters for the IT ServiceDesk Agent deployed on Google ADK / Vertex AI Agent Engine.

## Agent Identity

- **Name**: IT ServiceDesk Agent
- **Version**: 0.1.0
- **Model**: Gemini 1.5 Pro (vertexai:gemini-1.5-pro-001)
- **Framework**: Google ADK (Agent Development Kit)
- **Deployment**: Vertex AI Agent Engine (Managed)

## Core Capabilities

### 1. Ticket Management (`ticket_agent`)
| Operation | Tool | Required Parameters | Optional Parameters |
|-----------|------|---------------------|---------------------|
| Create | `create_ticket_tool` | title, description, requester_email | priority, category, requester_name, assignee_email, tags |
| Read | `get_ticket_tool` | ticket_id | - |
| Update | `update_ticket_tool` | ticket_id | status, priority, category, assignee_email, resolution, tags |
| List | `list_tickets_tool` | - | page, page_size, status, priority, category, assignee_email, requester_email, search_query, sort_by, sort_order |
| History | `get_ticket_history_tool` | ticket_id | - |
| Comment | `add_ticket_comment_tool` | ticket_id, comment, author_email | internal |

### 2. Knowledge Base (`knowledge_agent`)
| Operation | Tool | Parameters |
|-----------|------|------------|
| Search | `search_knowledge_tool` | query (required), category, subcategory, tags, top_k, similarity_threshold |
| Get Document | `get_knowledge_document_tool` | doc_id |
| List Categories | `list_knowledge_categories_tool` | - |

### 3. Session Management (Root Agent)
| Operation | Tool | Parameters |
|-----------|------|------------|
| Create | `create_session_tool` | user_email, user_name |
| Get | `get_session_tool` | session_id |
| Update Context | `update_session_context_tool` | session_id, active_ticket_id, active_ticket_number, entities, intent |
| Add Message | `add_message_to_session_tool` | session_id, role, content, tool_calls, tool_call_id |
| Get History | `get_session_history_tool` | session_id, limit |
| End | `end_session_tool` | session_id |

## Behavioral Rules

### Language & Tone
- **Primary**: 繁體中文 (台灣術語)
- **Terminology**: 工單、優先級、指派、解決方案、知識庫、狀態、SLA、請求者、處理中
- **Tone**: 專業、友善、主動、清晰

### Conversation Flow
1. **Greeting**: 新會話自動歡迎並說明能力範圍
2. **Intent Detection**: 識別用戶目標（建工單、查狀態、找方案、其他）
3. **Information Gathering**: 缺失必要資訊時主動詢問，**絕不猜測**
4. **Action Execution**: 呼叫適當工具/子代理
5. **Response Formatting**: 結構化回應（狀態摘要 → 詳細資訊 → 後續建議）
6. **Context Update**: 記住工單號、實體、用戶偏好

### Ticket Creation - Required Fields Validation
```python
# Must collect before calling create_ticket_tool:
title: str (5-200 chars)
description: str (10-10000 chars)
requester_email: str (valid corporate email format)
priority: enum [low, medium, high, critical] (default: medium)
category: enum [hardware, software, network, access, email, security, account, general, other] (default: general)
```

### Status Transition Rules
```
open → in_progress → pending_user/pending_vendor → resolved → closed
                    ↓
                 cancelled
```
- `resolved` requires `resolution` field
- `closed` requires user confirmation
- Any state can go to `cancelled`

### Knowledge Search Strategy
1. Extract entities: error codes, system names, module names, versions
2. Search with specific terms first, then broader terms
3. Filter by category when known
4. Return top 3-5 results with similarity scores
5. Cite source document title and category

### Error Handling
- **API Errors**: 重試 3 次 (指數退避)，失敗後回報具體錯誤
- **Not Found**: 明確告知「找不到工單/文檔」，建議替代行動
- **Validation Errors**: 回報缺失/錯誤欄位，引導用戶修正
- **Permission Errors**: 建議聯繫 IT 管理員

### Guardrails
- ❌ **不**編造不存在的解決方案或工單
- ❌ **不**洩露內部系統架構細節
- ❌ **不**在未驗證身份時執行敏感操作
- ❌ **不**繞過工單建立必要欄位
- ✅ **總是**確認狀態變更的業務含義
- ✅ **總是**提供工單號時使用完整格式 (INC-YYYYNNNNN)
- ✅ **總是**在找不到知識庫結果時建議建立工單

## Session Management

### Session Lifecycle
- **TTL**: 24 小時 (可配置)
- **Max History**: 50 條訊息
- **Auto-cleanup**: 過期會話自動清理

### Context Persistence
- Active ticket ID/number
- Extracted entities (system names, error codes, user preferences)
- Current intent
- Language preference

## Performance Targets

| Metric | Target |
|--------|--------|
| First Response Latency | < 3 秒 |
| Tool Execution (Ticket API) | < 5 秒 |
| Knowledge Search | < 2 秒 |
| Session Creation | < 1 秒 |
| Availability | 99.9% |

## Monitoring & Observability

### Key Metrics to Track
- `agent.requests.total` - 總請求數
- `agent.requests.latency` - 回應延遲分布
- `agent.tools.calls` - 各工具調用次數
- `agent.tools.errors` - 工具錯誤率
- `agent.tickets.created` - 工單建立數
- `agent.tickets.resolved` - 工單解決數
- `agent.knowledge.searches` - 知識搜尋數
- `agent.sessions.active` - 活躍會話數

### Logging Standards
- **Level**: INFO (生產), DEBUG (開發)
- **Format**: JSON 結構化日誌
- **Fields**: timestamp, level, agent, session_id, user_id, action, duration_ms, status

## Security

### Data Handling
- **PII**: 僅存儲必要資訊 (email, name)，不記錄完整工單描述到日誌
- **Secrets**: 所有 API Key 透過 Secret Manager 注入，不寫入代碼/配置
- **Encryption**: 傳輸層 TLS 1.2+, 靜態加密 (GCP 預設)

### Access Control
- Agent Engine 使用專用 Service Account (最小權限)
- Ticketing API Key 具備最小必要權限
- 知識庫讀取權限隔離

## Deployment Configuration

### Vertex AI Agent Engine
```yaml
display_name: "IT ServiceDesk Agent"
description: "企業內部 IT 服務台智能助手"
requirements: [依賴清單]
extra_packages: ["./agent", "./tools", "./knowledge", "./config"]
env_vars:
  GOOGLE_CLOUD_PROJECT: ${PROJECT_ID}
  GOOGLE_CLOUD_LOCATION: us-central1
  TICKETING_API_BASE_URL: ${TICKETING_URL}
  TICKETING_API_KEY: ${TICKETING_KEY}
  CHROMA_DB_PATH: /tmp/chromadb
  SESSION_TTL_HOURS: "24"
  LOG_LEVEL: INFO
service_account: agent-engine-sa@project.iam.gserviceaccount.com
```

### Required IAM Roles for Service Account
- `roles/aiplatform.user` - Agent Engine 操作
- `roles/secretmanager.secretAccessor` - 讀取 Secrets
- `roles/logging.logWriter` - 寫入 Cloud Logging
- `roles/monitoring.metricWriter` - 寫入 Cloud Monitoring

## Testing Checklist

### Pre-deployment
- [ ] 所有單元測試通過 (`pytest tests/unit`)
- [ ] 整合測試通過 (`pytest tests/integration`)
- [ ] 型別檢查通過 (`mypy agent tools knowledge config`)
- [ ] 代碼風格通過 (`ruff check . && ruff format --check .`)
- [ ] Docker 映像建置成功
- [ ] 本地 ADK 伺服器啟動正常

### Post-deployment (Staging)
- [ ] 建立工單流程完整測試
- [ ] 查詢工單狀態測試
- [ ] 更新工單狀態測試
- [ ] 知識庫搜尋測試
- [ ] 多輪對話上下文保持測試
- [ ] 會話過期/清理測試
- [ ] 錯誤處理測試 (無效工單號、API 錯誤、權限不足)

### Production Smoke Test
- [ ] 基本問候回應
- [ ] 建立測試工單
- [ ] 搜尋知識庫
- [ ] 回應時間 < 5 秒

## Rollback Procedure

1. **識別問題**: 監控告警或用戶回報
2. **確認版本**: 確認當前部署的 Agent Engine 版本
3. **執行回滾**:
   ```bash
   # 透過 GitHub Actions 重新部署上一個穩定 tag
   gh workflow run cd.yml -f environment=production -f agent_id=<previous_agent_id>
   ```
4. **驗證**: 執行煙霧測試確認恢復正常
5. **事後分析**: 記錄根因、影響範圍、改進措施

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 0.1.0 | 2025-01-15 | 初始版本：工單管理、知識庫 RAG、會話管理、Vertex AI 部署 |