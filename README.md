# IT ServiceDesk Agent

> 公司內部 IT 服務台智能代理 — 基於 Google ADK，部署於 Vertex AI Agent Engine

## 🎯 專案目標

- **自然語言工單管理**：建立/查詢/更新工單
- **知識庫 RAG**：歷史工單、FAQ、運行手冊語義檢索
- **多輪對話**：上下文記憶、意圖澄清、狀態追蹤
- **企業級部署**：Vertex AI Agent Engine + GitHub CI/CD

## 🏗️ 架構概覽

```
┌─────────────────────────────────────────────────────────────┐
│                    Vertex AI Agent Engine                    │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                  ADK Agent Runtime                   │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐          │    │
│  │  │  Root    │──│  Ticket  │──│ Knowledge│          │    │
│  │  │  Agent   │  │  Agent   │  │  Agent   │          │    │
│  │  └──────────┘  └──────────┘  └──────────┘          │    │
│  │       │            │            │                   │    │
│  │  ┌────┴────┐  ┌────┴────┐  ┌────┴────┐             │    │
│  │  │ Session │  │  Tools  │  │  Tools  │             │    │
│  │  │ Memory  │  │ (REST)  │  │ (RAG)   │             │    │
│  │  └─────────┘  └─────────┘  └─────────┘             │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│  Ticketing    │    │  Vector DB    │    │  Auth/Config  │
│  REST API     │    │  (ChromaDB)   │    │  (Secret Mgr) │
└───────────────┘    └───────────────┘    └───────────────┘
```

## 🚀 快速開始

### 前置需求

```bash
# Google Cloud SDK
gcloud components install beta

# Python 3.11+
# uv (推薦)
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 本地開發

```bash
# 1. 複製環境變數模板
cp .env.example .env
# 編輯 .env 填入實際值

# 2. 安裝依賴
uv sync

# 3. 初始化知識庫（首次）
uv run python -m knowledge.ingest

# 4. 本地運行 ADK 開發伺服器
uv run adk api_server --port 8080
# 或使用 Web UI
uv run adk web
```

### 部署到 Vertex AI Agent Engine

```bash
# 1. 設置 GCP 專案
gcloud config set PROJECT your-project-id

# 2. 啟用 API
gcloud services enable aiplatform.googleapis.com

# 3. 部署（透過 GitHub Actions 自動化，或手動）
uv run python deployment/deploy.py
```

## 📁 專案結構

```
it-servicedesk-agent/
├── agent/                      # ADK Agent 定義
│   ├── __init__.py
│   ├── root_agent.py           # 根代理（路由/協調）
│   ├── ticket_agent.py         # 工單子代理
│   ├── knowledge_agent.py      # 知識庫子代理
│   └── prompts/                # 系統提示詞
│       ├── root_agent.md
│       ├── ticket_agent.md
│       └── knowledge_agent.md
├── tools/                      # 工具實作（ADK FunctionTool）
│   ├── __init__.py
│   ├── ticketing.py            # 工單 REST API 封裝
│   ├── knowledge.py            # RAG 檢索工具
│   └── session.py              # 會話/上下文管理
├── knowledge/                  # 知識庫管道
│   ├── __init__.py
│   ├── ingest.py               # 文檔攝取（PDF/MD/HTML/API）
│   ├── chunker.py              # 智能切塊
│   ├── embedder.py             # 向量化
│   └── vector_store.py         # ChromaDB 封裝
├── config/                     # 配置管理
│   ├── __init__.py
│   ├── settings.py             # Pydantic Settings
│   └── schemas.py              # 請求/回應 Schema
├── tests/                      # 測試
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── deployment/                 # 部署腳本
│   ├── __init__.py
│   ├── deploy.py               # Vertex AI 部署
│   ├── Dockerfile              # 容器映像
│   └── requirements.txt        # 部署依賴
├── docs/                       # 文檔
│   ├── architecture.md
│   ├── api_reference.md
│   ├── deployment_guide.md
│   └── troubleshooting.md
├── .github/
│   └── workflows/
│       ├── ci.yml              # CI: 測試/型別檢查
│       ├── cd.yml              # CD: 部署到 Vertex AI
│       └── knowledge_sync.yml  # 定期同步知識庫
├── .env.example                # 環境變數範本
├── pyproject.toml              # 專案元數據/依賴
├── uv.lock
├── README.md
└── AGENTS.md                   # Agent 行為規範
```

## ⚙️ 環境變數

| 變數 | 說明 | 必填 |
|------|------|------|
| `GOOGLE_CLOUD_PROJECT` | GCP 專案 ID | ✅ |
| `GOOGLE_CLOUD_LOCATION` | 區域 (如 `us-central1`) | ✅ |
| `TICKETING_API_BASE_URL` | 工單系統 REST API 基礎 URL | ✅ |
| `TICKETING_API_KEY` | 工單系統 API Key | ✅ |
| `VERTEX_AI_INDEX_ENDPOINT` | Vector Search 端點 (可選) | |
| `CHROMA_DB_PATH` | 本地 ChromaDB 路徑 | ✅ (本地) |
| `EMBEDDING_MODEL` | 嵌入模型名稱 | `text-embedding-004` |
| `GEMINI_MODEL` | 生成模型 | `gemini-1.5-pro` |
| `SESSION_TTL_HOURS` | 會話過期時間 | `24` |
| `LOG_LEVEL` | 日誌等級 | `INFO` |

## 🔧 核心功能

### 1. 工單管理

| 操作 | 工具 | 說明 |
|------|------|------|
| 建立工單 | `create_ticket` | 標題、描述、優先級、類別、請求者 |
| 查詢工單 | `get_ticket` | 依 ID/狀態/請求者/關鍵字 |
| 更新工單 | `update_ticket` | 狀態、指派人、備註、優先級 |
| 列出工單 | `list_tickets` | 分頁、篩選、排序 |
| 獲取歷史 | `get_ticket_history` | 狀態變更、評論記錄 |

### 2. 知識庫 RAG

| 操作 | 工具 | 說明 |
|------|------|------|
| 語義搜尋 | `search_knowledge` | 自然語言查詢，返回相關文檔片段 |
| 獲取文檔 | `get_document` | 依 ID 獲取完整文檔 |
| 列出分類 | `list_categories` | 知識庫分類瀏覽 |

### 3. 會話管理

- **多輪上下文**：自動維護對話歷史
- **實體記憶**：記住提到的工單號、系統名、用戶資訊
- **意圖追蹤**：識別用戶目標（建工單、查狀態、找方案）

## 🧪 測試

```bash
# 單元測試
uv run pytest tests/unit -v

# 整合測試（需配置測試環境）
uv run pytest tests/integration -v

# 型別檢查
uv run mypy agent tools knowledge config

# 代碼風格
uv run ruff check .
```

## 📦 CI/CD 流程

### GitHub Actions

| Workflow | 觸發條件 | 動作 |
|----------|----------|------|
| `ci.yml` | PR / push to main | 型別檢查、測試、安全掃描 |
| `cd.yml` | tag `v*` / main 合併 | 建置映像、部署到 Vertex AI |
| `knowledge_sync.yml` | 每日 / 手動 | 重新攝取知識庫、更新向量索引 |

### 部署策略

- **藍綠部署**：新版本驗證後切換流量
- **金鑰管理**：Secret Manager 存儲 API Key
- **監控告警**：Cloud Monitoring + Alerting

## 🔐 安全性

- **最小權限**：Service Account 僅具備必要 IAM 角色
- **輸入驗證**：Pydantic 模型嚴格驗證所有輸入
- **審計日誌**：所有工單操作記錄到 Cloud Logging
- **資料加密**：靜態/傳輸加密（GCP 預設）

## 📚 文檔

- [架構設計](docs/architecture.md)
- [API 參考](docs/api_reference.md)
- [部署指南](docs/deployment_guide.md)
- [疑難排解](docs/troubleshooting.md)

## 🤝 貢獻指南

1. Fork 專案
2. 建立功能分支：`git checkout -b feature/xxx`
3. 提交變更：`git commit -m "feat: xxx"`
4. 推送分支：`git push origin feature/xxx`
5. 開啟 Pull Request

## 📄 授權

內部專案 — 保留所有權利"# it-servicedesk-agent" 
