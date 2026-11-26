# 部署指南

## 前置需求

### 1. Google Cloud 專案設定
```bash
# 設定專案
gcloud config set PROJECT your-project-id

# 啟用必要 API
gcloud services enable \
  aiplatform.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  run.googleapis.com \
  secretmanager.googleapis.com \
  monitoring.googleapis.com \
  logging.googleapis.com
```

### 2. 建立 Service Account
```bash
# Agent Engine 執行用 SA
gcloud iam service-accounts create agent-engine-sa \
  --display-name="Agent Engine Service Account"

# 賦予權限
gcloud projects add-iam-policy-binding your-project-id \
  --member="serviceAccount:agent-engine-sa@your-project-id.iam.gserviceaccount.com" \
  --role="roles/aiplatform.user"

gcloud projects add-iam-policy-binding your-project-id \
  --member="serviceAccount:agent-engine-sa@your-project-id.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

gcloud projects add-iam-policy-binding your-project-id \
  --member="serviceAccount:agent-engine-sa@your-project-id.iam.gserviceaccount.com" \
  --role="roles/logging.logWriter"

gcloud projects add-iam-policy-binding your-project-id \
  --member="serviceAccount:agent-engine-sa@your-project-id.iam.gserviceaccount.com" \
  --role="roles/monitoring.metricWriter"
```

### 3. 建立 Staging Bucket
```bash
gsutil mb -l us-central1 gs://your-project-id-agent-staging
gsutil uniformbucketlevelaccess set on gs://your-project-id-agent-staging
```

### 4. 存儲 Secrets
```bash
# Ticketing API Key
echo -n "your-api-key" | gcloud secrets create ticketing-api-key --data-file=-

# 授權 SA 讀取
gcloud secrets add-iam-policy-binding ticketing-api-key \
  --member="serviceAccount:agent-engine-sa@your-project-id.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"
```

## 本地開發

### 1. 環境準備
```bash
# 安裝 uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# 克隆專案
git clone <repo-url>
cd it-servicedesk-agent

# 複製環境變數
cp .env.example .env
# 編輯 .env 填入實際值
```

### 2. 安裝依賴
```bash
uv sync --dev
```

### 3. 初始化知識庫
```bash
# 準備知識來源文件
mkdir -p knowledge_sources/{hardware,software,network,access,email,security,account,general}

# 放入 Markdown/PDF/DOCX 文件
# 例如：knowledge_sources/email/outlook_common_issues.md

# 執行攝取
uv run python -m knowledge.ingest --reset
```

### 4. 啟動開發伺服器
```bash
# API Server 模式
uv run adk api_server --host 0.0.0.0 --port 8080

# 或 Web UI 模式
uv run adk web
```

### 5. 測試
```bash
# 健康檢查
curl http://localhost:8080/health

# 建立會話
curl -X POST http://localhost:8080/sessions \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test-user"}'

# 發送訊息
curl -X POST http://localhost:8080/sessions/{session_id}/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "你好，我想建立一個工單"}'
```

## 部署到 Vertex AI Agent Engine

### 方式一：自動化部署 (GitHub Actions) - 推薦

#### 1. 設定 GitHub Repository Secrets
```
GCP_PROJECT_ID_STAGING=your-staging-project
GCP_PROJECT_ID_PROD=your-prod-project
GCP_REGION=us-central1
GCP_STAGING_BUCKET=gs://your-staging-bucket
GCP_SA_KEY_STAGING=<base64 encoded service account key>
GCP_SA_KEY_PROD=<base64 encoded service account key>
GCP_AGENT_SA_STAGING=agent-engine-sa@staging-project.iam.gserviceaccount.com
GCP_AGENT_SA_PROD=agent-engine-sa@prod-project.iam.gserviceaccount.com
TICKETING_API_BASE_URL=https://api.yourcompany.com/ticketing/v1
TICKETING_API_KEY=your-api-key
```

#### 2. 推送 Tag 觸發部署
```bash
git tag v0.1.0
git push origin v0.1.0
```

#### 3. 手動部署到 Production
在 GitHub Actions 頁面手動執行 `CD - Deploy to Vertex AI Agent Engine` workflow，選擇 `production` 環境。

### 方式二：手動部署腳本
```bash
# 部署到 Staging
uv run python deployment/deploy.py \
  --project your-staging-project \
  --region us-central1 \
  --staging-bucket gs://your-staging-bucket \
  --service-account agent-engine-sa@staging-project.iam.gserviceaccount.com

# 部署到 Production (更新現有 Agent)
uv run python deployment/deploy.py \
  --project your-prod-project \
  --region us-central1 \
  --staging-bucket gs://your-staging-bucket \
  --service-account agent-engine-sa@prod-project.iam.gserviceaccount.com \
  --update <agent-engine-id>
```

### 方式三：Docker 部署到 Cloud Run (替代方案)
```bash
# 建置映像
docker build -f deployment/Dockerfile -t gcr.io/your-project/it-servicedesk-agent:v0.1.0 .

# 推送映像
docker push gcr.io/your-project/it-servicedesk-agent:v0.1.0

# 部署到 Cloud Run
gcloud run deploy it-servicedesk-agent \
  --image gcr.io/your-project/it-servicedesk-agent:v0.1.0 \
  --platform managed \
  --region us-central1 \
  --service-account agent-engine-sa@your-project.iam.gserviceaccount.com \
  --set-env-vars="GOOGLE_CLOUD_PROJECT=your-project,GOOGLE_CLOUD_LOCATION=us-central1,TICKETING_API_BASE_URL=...,TICKETING_API_KEY=..." \
  --allow-unauthenticated
```

## 知識庫同步

### 手動觸發
```bash
# 完整重建
uv run python -m knowledge.ingest --reset

# 增量更新 (新增檔案)
uv run python -m knowledge.ingest
```

### 自動排程
GitHub Actions `knowledge_sync.yml` 每日 02:00 自動執行。

### 手動觸發 Workflow
在 GitHub Actions 頁面執行 `Knowledge Base Sync` workflow，可選擇：
- `force_reset`: 強制重建向量索引
- `source_paths`: 指定來源路徑 (逗號分隔)

## 環境變數對照表

| 環境 | GOOGLE_CLOUD_PROJECT | TICKETING_API_BASE_URL | CHROMA_DB_PATH |
|------|---------------------|------------------------|----------------|
| Local | your-project | http://localhost:8080/api | ./data/chromadb |
| Staging | staging-project | https://staging-api.company.com | /tmp/chromadb |
| Production | prod-project | https://api.company.com | /tmp/chromadb |

## 驗證部署

### 1. Vertex AI Console
- 進入 Vertex AI > Agent Engine
- 確認 Agent 狀態為 `ACTIVE`
- 點擊 `Test` 進行互動測試

### 2. API 測試
```bash
# 取得 Agent Resource Name
AGENT_RESOURCE="projects/your-project/locations/us-central1/reasoningEngines/xxxxxx"

# 建立會話
curl -X POST "https://us-central1-aiplatform.googleapis.com/v1/${AGENT_RESOURCE}:streamQuery" \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test", "message": "你好"}'
```

### 3. 監控檢查
- Cloud Monitoring > Metrics Explorer
- 搜尋 `agent_` 開頭的自訂指標
- 確認請求量、延遲、錯誤率正常

## 回滾程序

### Vertex AI Agent Engine
```bash
# 列出版本
gcloud ai reasoning-engines list --region=us-central1 --project=your-project

# 回滾到特定版本 (透過重新部署舊 tag)
git checkout v0.0.9
git tag -f v0.1.0-rollback
git push origin v0.1.0-rollback
# GitHub Actions 會自動部署
```

### 或手動更新
```bash
uv run python deployment/deploy.py \
  --project your-project \
  --region us-central1 \
  --staging-bucket gs://your-bucket \
  --service-account agent-engine-sa@your-project.iam.gserviceaccount.com \
  --update <previous-agent-id>
```

## 故障排除

| 問題 | 解決方案 |
|------|----------|
| `PERMISSION_DENIED` | 檢查 Service Account 權限、Secret Manager 存取權 |
| `QUOTA_EXCEEDED` | 申請 Vertex AI 配額增加 |
| `Agent creation timeout` | 檢查 Docker 映像大小、依賴安裝時間 |
| `Knowledge search empty` | 執行 `knowledge.ingest --reset` 重建索引 |
| `Ticket API 401/403` | 更新 Secret Manager 中的 API Key |
| `Session lost` | 檢查 TTL 設定、考慮改用 Firestore 存儲 |

## 生產環境檢查清單

- [ ] 所有 Secrets 存放於 Secret Manager
- [ ] Service Account 最小權限原則
- [ ] VPC Service Controls 已啟用 (如需要)
- [ ] Cloud Monitoring 告警已設定 (錯誤率 > 5%, 延遲 > 10s)
- [ ] Cloud Logging 日誌保留策略已配置
- [ ] 備份/災難恢復計畫已文檔化
- [ ] 負載測試完成 (目標 QPS)
- [ ] 安全掃描通過 (Trivy, 依賴檢查)
- [ ] 文檔已更新 (架構圖、API 規格、操作手冊)