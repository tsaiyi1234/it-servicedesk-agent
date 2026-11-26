# 疑難排解指南

## 常見問題快速查詢

| 症狀 | 可能原因 | 快速解決 |
|------|----------|----------|
| Agent 無回應 | Vertex AI 配額/冷啟動 | 重試、檢查 Cloud Monitoring |
| 工具調用失敗 | API Key 過期/權限不足 | 更新 Secret Manager |
| 知識搜尋無結果 | 向量庫為空/切塊問題 | 執行 `knowledge.ingest --reset` |
| 會話遺失 | TTL 過期/儲存後端問題 | 檢查 Session 設定、改用 Firestore |
| 本地無法啟動 | 依賴缺失/環境變數錯誤 | `uv sync --dev`、檢查 `.env` |
| Docker 建置失敗 | 網路/基底映像問題 | 檢查 Dockerfile、嘗試 `--no-cache` |

---

## 1. Vertex AI Agent Engine 部署問題

### 問題：`PERMISSION_DENIED: The caller does not have permission`
**原因**：Service Agent 缺少必要 IAM 角色
**解決**：
```bash
gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:agent-engine-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/aiplatform.user"

gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:agent-engine-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"
```

### 問題：`QUOTA_EXCEEDED: Quota 'CREATE_AGENT_ENGINE' exceeded`
**原因**：專案配額不足
**解決**：
1. Cloud Console → IAM & Admin → Quotas
2. 搜尋 `Vertex AI` → `Create Agent Engine requests per day`
3. 點擊 `EDIT QUOTAS` 申請增加

### 問題：部署逾時 / 映像建置失敗
**原因**：依賴安裝時間過長、映像過大
**解決**：
```dockerfile
# Dockerfile 優化
# 1. 使用多階段建置
# 2. 利用 uv 快取
# 3. 僅複製必要檔案
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
```

### 問題：Agent 建立後無法測試
**原因**：Agent Engine 尚未就緒 (冷啟動)
**解決**：
```bash
# 等待 2-3 分鐘後再測試
# 或使用暖機機制：定期發送心跳請求
```

---

## 2. Ticketing API 整合問題

### 問題：`401 Unauthorized` / `403 Forbidden`
**原因**：API Key 過期、權限不足、IP 白名單
**排查**：
```bash
# 1. 驗證 API Key
curl -H "Authorization: Bearer $TICKETING_API_KEY" \
  $TICKETING_API_BASE_URL/health

# 2. 檢查 Secret Manager 中的 Key 是否最新
gcloud secrets versions access latest --secret=ticketing-api-key

# 3. 確認 Ticketing 系統 IP 白名單包含 Vertex AI 出口 IP
```

### 問題：`500 Internal Server Error` / `502 Bad Gateway`
**原因**：Ticketing 系統端點異常
**排查**：
1. 確認 Ticketing API 服務狀態
2. 檢查請求 payload 格式 (參考 `config/schemas.py`)
3. 查看 Ticketing 系統日誌

### 問題：工單建立成功但回傳格式異常
**原因**：API 版本不一致、回應 schema 變更
**解決**：
```python
# tools/ticketing.py 中更新 _handle_response 方法
# 增加相容性處理
```

---

## 3. 知識庫 / RAG 問題

### 問題：搜尋無結果 / 結果不相關
**原因**：
- 向量庫為空
- 切塊策略不當 (過大/過小)
- 嵌入模型與查詢語言不匹配
- 相似度閾值過高

**解決**：
```bash
# 1. 檢查向量庫統計
uv run python -c "
from knowledge import get_vector_store
import asyncio
s = get_vector_store()
await s.initialize()
print(asyncio.run(s.get_stats()))
"

# 2. 重建索引 (強制重置)
uv run python -m knowledge.ingest --reset

# 3. 調整參數 (config/settings.py)
KNOWLEDGE_CHUNK_SIZE=800      # 減小切塊
KNOWLEDGE_CHUNK_OVERLAP=150   # 增加重疊
KNOWLEDGE_SIMILARITY_THRESHOLD=0.6  # 降低閾值
```

### 問題：文檔攝取失敗 / 記憶體不足
**原因**：大檔案處理、批次大小過大
**解決**：
```bash
# 減小批次大小
KNOWLEDGE_BATCH_SIZE=50

# 分批處理大型 PDF
# 使用 PyMuPDF (fitz) 替代 pypdf 獲得更好效能
```

### 問題：中文搜尋效果差
**原因**：嵌入模型對中文支援有限
**解決**：
- 使用 `text-embedding-004` (支援多語言)
- 或微調中文嵌入模型
- 查詢前增加同義詞擴展

---

## 4. 會話 / 上下文問題

### 問題：會話過快過期 / 上下文遺失
**原因**：TTL 設定過短、記憶體儲存不持久化
**解決**：
```bash
# 增加 TTL
SESSION_TTL_HOURS=48

# 生產環境建議使用 Firestore
SESSION_STORAGE_BACKEND=firestore
SESSION_FIRESTORE_COLLECTION=agent_sessions
```

### 問題：多輪對話實體未記住
**原因**：實體提取邏輯缺失、Session Context 未正確更新
**排查**：
```python
# 確認 Root Agent 有呼叫 update_session_context_tool
# 檢查 tools/session.py 中的 entities 更新邏輯
```

---

## 5. 本地開發環境問題

### 問題：`ModuleNotFoundError: No module named 'google.adk'`
**原因**：ADK 未安裝或版本不相容
**解決**：
```bash
uv sync --dev
# 或手動安裝
uv pip install google-adk>=0.2.0
```

### 問題：`adk: command not found`
**原因**：ADK CLI 未在 PATH 中
**解決**：
```bash
# 使用 uv run
uv run adk api_server --port 8080

# 或安裝到 user site
uv pip install --user google-adk
```

### 問題：ChromaDB 初始化失敗 / 權限錯誤
**原因**：資料目錄權限、磁碟空間不足
**解決**：
```bash
# 檢查權限
ls -la data/chromadb
chmod -R 755 data/chromadb

# 清理並重建
rm -rf data/chromadb
uv run python -m knowledge.ingest --reset
```

### 問題：SentenceTransformers 模型下載失敗
**原因**：網路封鎖 Hugging Face
**解決**：
```bash
# 設定鏡像站
export HF_ENDPOINT=https://hf-mirror.com

# 或預先下載模型
uv run python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('text-embedding-004')"
```

---

## 6. Docker / 容器問題

### 問題：容器啟動後立即退出
**原因**：啟動指令錯誤、環境變數缺失
**排查**：
```bash
# 查看日誌
docker logs <container_id>

# 互動式進入除錯
docker run -it --entrypoint /bin/bash it-servicedesk-agent:latest
```

### 問題：容器記憶體超限 (OOMKilled)
**原因**：ChromaDB + Embedding 模型佔用過多記憶體
**解決**：
```dockerfile
# 限制記憶體並啟用 swap
# docker run --memory=2g --memory-swap=4g ...

# 或使用較小嵌入模型
# all-MiniLM-L6-v2 (22MB) 替代 text-embedding-004
```

---

## 7. 監控 / 可觀測性問題

### 問題：Cloud Monitoring 無自訂指標
**原因**：Monitoring API 未啟用、Service Account 缺少權限
**解決**：
```bash
gcloud services enable monitoring.googleapis.com
gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:agent-engine-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/monitoring.metricWriter"
```

### 問題：日誌查不到 Agent 相關記錄
**原因**：Log Level 設定、Log Router 配置
**解決**：
```bash
# 確認 LOG_LEVEL=INFO 或 DEBUG
# Cloud Logging → Log Router → 建立 Sink 導向 BigQuery/Cloud Storage
```

---

## 8. 效能調優清單

| 層面 | 檢查項目 | 目標 |
|------|----------|------|
| **首包延遲** | 冷啟動時間、模型載入 | < 5 秒 |
| **工具延遲** | Ticket API 回應、RAG 搜尋 | < 3 秒 |
| **並發處理** | Session 管理、連線池 | 支援 100+ 並發 |
| **記憶體** | ChromaDB、Embedding 模型 | < 2GB |
| **成本** | Token 用量、API 呼叫次數 | 監控並設定預算告警 |

---

## 緊急聯繫

| 問題類型 | 聯繫方式 | SLA |
|----------|----------|-----|
| 生產環境全線故障 | #it-emergency Slack / 電話值班 | 15 分鐘回應 |
| Vertex AI 配額/服務異常 | Google Cloud Support (付費方案) | 依方案 |
| Ticketing 系統異常 | 內部系統團隊 | 30 分鐘 |
| 安全性事件 | 資安團隊 / CISO | 立即 |

---

## 版本記錄
| 版本 | 日期 | 更新內容 |
|------|------|----------|
| 1.0 | 2025-01-15 | 初版建立 |