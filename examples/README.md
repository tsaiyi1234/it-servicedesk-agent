# IT ServiceDesk API 整合範例

提供多語言客戶端，供外部系統（監控、郵件、CI/CD、腳本）自動化建單/查詢/更新。

## 目錄結構

```
examples/
├── python_client.py      # Python 3.8+ (async + sync)
├── go_client.go          # Go 1.21+
├── node_client.ts        # Node.js 18+ / TypeScript
├── ServiceDeskClient.ps1 # PowerShell 5.1+ / 7+
├── curl_examples.sh      # cURL 指令集
└── README.md             # 本檔案
```

## 快速開始

### 1. 確認 API 服務運行
```bash
# 健康檢查
curl http://localhost:8083/health
```

### 2. 選擇語言

| 語言 | 適用場景 | 執行方式 |
|------|----------|----------|
| **Python** | 監控腳本、資料分析、自動化 | `python python_client.py` |
| **Go** | 高效能服務、CLI 工具 | `go run go_client.go` |
| **Node.js** | Web 服務、前端整合 | `npx ts-node node_client.ts` |
| **PowerShell** | Windows 排程、管理腳本 | `.\ServiceDeskClient.ps1` |
| **cURL** | 快速測試、CI/CD、文檔 | `bash curl_examples.sh` |

## 安裝依賴

### Python
```bash
pip install httpx
```

### Go
```bash
go mod init servicedesk-client
go mod tidy
```

### Node.js
```bash
npm install axios
# 或
yarn add axios
```

### PowerShell
無額外依賴 (內建 `Invoke-RestMethod`)

## 通用配置

所有客戶端支援以下配置：

| 參數 | 預設值 | 說明 |
|------|--------|------|
| `base_url` | `http://localhost:8083` | API 服務位址 |
| `api_key` | `test-api-key` | 認證金鑰 |

## 核心功能對照

| 功能 | Python | Go | Node.js | PowerShell | cURL |
|------|--------|----|---------|------------|------|
| 建立工單 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 查詢工單 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 更新工單 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 列表/篩選 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 新增備註 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 歷史/審計 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 非同步支援 | ✅ | ✅ | ✅ | - | - |
| 同步支援 | ✅ | ✅ | - | ✅ | ✅ |
| 型別安全 | ✅ | ✅ | ✅ | - | - |

## 常用整合場景

### 1. 監控系統告警自動建單
```python
# Python 範例
await create_monitoring_ticket(client, {
    "title": "CPU 使用率超過 90%",
    "host": "web-01",
    "metric": "cpu_usage",
    "value": 94,
    "severity": "critical"
})
```

### 2. 郵件轉單
```powershell
# PowerShell 範例
New-EmailTicket -Subject "無法登入 VPN" -Body "錯誤碼 800..." -From "user@xbria.com"
```

### 3. CI/CD 部署失敗建單
```bash
# cURL 在 GitHub Actions / GitLab CI 中
curl -X POST "$API_URL/api/v1/tickets" \
  -H "Authorization: Bearer $API_KEY" \
  -d "{\"title\":\"[CI/CD] 部署失敗: $PROJECT\",\"description\":\"Pipeline $BUILD_URL 失敗\",\"requester_email\":\"ci@xbria.com\",\"priority\":\"high\",\"category\":\"software\"}"
```

### 4. 定期報表
```python
# 每日匯出開啟工單
result = await client.list_tickets(status=Status.OPEN, page_size=1000)
# 輸出 CSV/Excel
```

## 錯誤處理

所有客戶端均會拋出例外/錯誤，HTTP 狀態碼對照：

| 狀態碼 | 說明 | 處理建議 |
|--------|------|----------|
| 200/201 | 成功 | - |
| 400 | 參數錯誤 | 檢查必填欄位、Enum 值 |
| 401 | 認證失效 | 確認 API Key |
| 404 | 找不到工單 | 確認 ID/工單號 |
| 422 | 驗證失敗 | 檢查格式 (Email、長度) |
| 500 | 伺服器錯誤 | 重試、檢查服務狀態 |

## Enum 值參考

```python
# Priority
"low" | "medium" | "high" | "critical"

# Category
"hardware" | "software" | "network" | "access" | "email" | "security" | "account" | "general" | "other"

# Status
"open" | "in_progress" | "pending_user" | "pending_vendor" | "resolved" | "closed" | "cancelled"
```

**⚠️ 呼叫 API 時必須使用英文值**，前端顯示時才轉中文。

## 測試建議

```bash
# 1. 先用 cURL 測試 API 連線
curl -H "Authorization: Bearer test-api-key" http://localhost:8083/health

# 2. 建立測試工單
curl -X POST http://localhost:8083/api/v1/tickets \
  -H "Authorization: Bearer test-api-key" \
  -H "Content-Type: application/json" \
  -d '{"title":"測試","description":"測試","requester_email":"test@xbria.com","priority":"medium","category":"general"}'

# 3. 確認工單出現在前端
# http://localhost:8080/
```

## 擴充建議

1. **重試機制**: 加入指數退避重試
2. **快取**: 查詢類 API 加入本地快取
3. **批次操作**: 實作批次建單/更新
4. **Webhook**: 訂閱工單變更事件
5. **指標收集**: 整合 Prometheus metrics