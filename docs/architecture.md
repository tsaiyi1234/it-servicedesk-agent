# 架構設計文檔

## 整體架構

```
┌─────────────────────────────────────────────────────────────────┐
│                      Vertex AI Agent Engine                      │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                    ADK Runtime                             │    │
│  │  ┌──────────┐    ┌──────────┐    ┌──────────┐           │    │
│  │  │  Root    │───▶│  Ticket  │    │ Knowledge│           │    │
│  │  │  Agent   │    │  Agent   │    │  Agent   │           │    │
│  │  └──────────┘    └──────────┘    └──────────┘           │    │
│  │       │              │              │                    │    │
│  │  ┌────┴────┐    ┌────┴────┐    ┌────┴────┐             │    │
│  │  │ Session │    │  Tools  │    │  Tools  │             │    │
│  │  │ Memory  │    │ (REST)  │    │ (RAG)   │             │    │
│  │  └─────────┘    └─────────┘    └─────────┘             │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│  Ticketing    │    │  ChromaDB     │    │  Secret       │
│  REST API     │    │  (Vector DB)  │    │  Manager      │
└───────────────┘    └───────────────┘    └───────────────┘
```

## 元件說明

### 1. Root Agent (`agent/root_agent.py`)
- **職責**: 入口點、意圖路由、會話管理、子代理協調
- **模型**: Gemini 1.5 Pro
- **工具**: Session 工具 (建立/查詢/更新會話)
- **子代理**: Ticket Agent, Knowledge Agent

### 2. Ticket Agent (`agent/ticket_agent.py`)
- **職責**: 工單全生命週期管理
- **工具**: 6 個 Ticketing API 封裝工具
- **狀態機**: 強制執行狀態流轉規則

### 3. Knowledge Agent (`agent/knowledge_agent.py`)
- **職責**: 語義搜尋、文檔檢索、分類瀏覽
- **工具**: 3 個 RAG 搜尋工具
- **向量庫**: ChromaDB + Sentence Transformers

### 4. Tools Layer (`tools/`)
| 模組 | 功能 | 關鍵類別 |
|------|------|----------|
| `ticketing.py` | Ticketing REST Client | `TicketingClient`, ADK FunctionTools |
| `knowledge.py` | RAG 搜尋介面 | `KnowledgeBase`, ADK FunctionTools |
| `session.py` | 會話記憶管理 | `SessionManager`, ADK FunctionTools |

### 5. Knowledge Pipeline (`knowledge/`)
| 模組 | 功能 |
|------|------|
| `chunker.py` | 文檔切塊 (Recursive/Markdown/Code) |
| `embedder.py` | 向量化 (Vertex AI / SentenceTransformers) |
| `vector_store.py` | ChromaDB 封裝 |
| `ingest.py` | 端到端攝取管線 |

### 6. Config Layer (`config/`)
- `settings.py`: Pydantic Settings (環境變數驅動)
- `schemas.py`: Pydantic Models (請求/回應驗證)

## 資料流

### 工單建立流程
```
User Message
    │
    ▼
Root Agent (意圖識別: 建工單)
    │
    ▼
Ticket Agent (收集必要資訊)
    │
    ▼
create_ticket_tool → TicketingClient.create_ticket()
    │
    ▼
Ticketing REST API
    │
    ▼
回應工單號 → 更新 Session Context → 回覆用戶
```

### 知識查詢流程
```
User Message
    │
    ▼
Root Agent (意圖識別: 找方案)
    │
    ▼
Knowledge Agent
    │
    ▼
search_knowledge_tool → KnowledgeBase.search()
    │
    ▼
ChromaDB 向量搜尋
    │
    ▼
回傳文檔片段 → 整合回應 → 回覆用戶
```

## 部署架構

### Vertex AI Agent Engine
- **Managed Service**: 無需管理基礎設施
- **Auto-scaling**: 根據流量自動縮放
- **Built-in**: Session 管理、Streaming 回應、Observability

### CI/CD Pipeline
```
Push Tag (v*) → GitHub Actions CI → Build Docker → Deploy to Vertex AI
                                      ↓
                              Integration Tests
                                      ↓
                              Smoke Test
                                      ↓
                              Production (Manual Approval)
```

### Secrets Management
- GitHub Actions: `GCP_SA_KEY_STAGING/PROD`, `TICKETING_API_KEY`
- Vertex AI: 透過 Service Account 存取 Secret Manager
- Local: `.env` 檔案 (不提交)

## 擴展性設計

### 新增子代理
1. 建立 `agent/new_agent.py` 繼承 `Agent`
2. 定義專用工具在 `tools/new_tools.py`
3. 在 `root_agent.py` 註冊為 `sub_agents`

### 新增知識來源
1. 將文件放入 `knowledge_sources/` 對應分類資料夾
2. 執行 `uv run python -m knowledge.ingest`
3. 或觸發 `knowledge_sync.yml` Workflow

### 切換向量庫
- 修改 `knowledge/vector_store.py` 實作新介面
- 更新 `config/settings.py` ChromaDBConfig
- 無需修改 Agent/Tools 代碼

## 監控指標

| 指標 | 類型 | 說明 |
|------|------|------|
| `agent_requests_total` | Counter | 總請求數 |
| `agent_request_duration_seconds` | Histogram | 端到端延遲 |
| `agent_tool_calls_total` | Counter | 各工具調用計數 |
| `agent_tool_errors_total` | Counter | 工具錯誤計數 |
| `agent_active_sessions` | Gauge | 活躍會話數 |
| `agent_tickets_created` | Counter | 建立工單數 |
| `agent_knowledge_searches` | Counter | 知識搜尋數 |

## 故障排除

### 常見問題
| 現象 | 可能原因 | 解決方案 |
|------|----------|----------|
| Agent 無回應 | Vertex AI 配額不足 | 檢查配額、申請增加 |
| 工具調用失敗 | API Key 過期/權限不足 | 更新 Secret Manager 中的 Key |
| 知識搜尋無結果 | 向量庫為空/切塊問題 | 執行 `knowledge.ingest` 重建索引 |
| 會話遺失 | TTL 過期/存儲後端問題 | 檢查 Session 設定、改用 Firestore |

### 除錯指令
```bash
# 本地測試 Agent
uv run adk api_server --port 8080

# 檢查向量庫統計
uv run python -c "from knowledge import get_vector_store; import asyncio; s=get_vector_store(); asyncio.run(s.initialize()); print(asyncio.run(s.get_stats()))"

# 測試工單 API
uv run python -c "from tools import get_ticketing_client; import asyncio; c=get_ticketing_client(); print(asyncio.run(c.list_tickets()))"
```