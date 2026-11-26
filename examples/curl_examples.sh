# IT ServiceDesk Mock API - cURL 範例集
# 適用於快速測試、腳本、CI/CD、文檔

BASE_URL="http://localhost:8083"
API_KEY="test-api-key"

# ==================== 通用 Header ====================
HDR_AUTH="Authorization: Bearer $API_KEY"
HDR_JSON="Content-Type: application/json"

# ==================== 健康檢查 ====================
curl -s -H "$HDR_AUTH" "$BASE_URL/health" | jq .

# ==================== 建立工單 ====================

# 1. 基本建單
curl -s -X POST "$BASE_URL/api/v1/tickets" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{
    "title": "Outlook 無法發送郵件",
    "description": "使用者回報 Outlook 發送郵件時出現 0x80040115 錯誤，收件匣正常。\n重現步驟：\n1. 開啟 Outlook\n2. 撰寫新郵件\n3. 點擊傳送\n4. 出現錯誤訊息",
    "requester_email": "user1@xbria.com",
    "requester_name": "張三",
    "priority": "high",
    "category": "software"
  }' | jq .

# 2. 監控告警自動建單
curl -s -X POST "$BASE_URL/api/v1/tickets" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{
    "title": "[監控告警] CPU 使用率超過 90%",
    "description": "伺服器 web-01 CPU 連續 5 分鐘超過 90%\n時間: 2026-11-25 14:30\n當前 CPU: 94%\n負載: 15.2",
    "requester_email": "monitoring@xbria.com",
    "requester_name": "監控系統",
    "priority": "critical",
    "category": "hardware",
    "tags": ["monitoring", "cpu", "auto-generated", "critical"],
    "metadata": {
      "host": "web-01",
      "metric": "cpu_usage",
      "value": 94,
      "severity": "critical"
    }
  }' | jq .

# 3. 郵件轉單
curl -s -X POST "$BASE_URL/api/v1/tickets" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{
    "title": "[郵件轉單] 無法連接 VPN",
    "description": "來源：郵件轉單\n寄件者：user2@xbria.com\n\n內容：\n使用者回報無法連接公司 VPN，錯誤碼 800。\nIP: 203.x.x.x\n帳號: user2\n已嘗試重新安裝客戶端無效。",
    "requester_email": "user2@xbria.com",
    "priority": "medium",
    "category": "network",
    "tags": ["email", "vpn", "auto-generated"],
    "metadata": {
      "source": "email",
      "original_subject": "無法連接 VPN"
    }
  }' | jq .

# ==================== 查詢工單 ====================

# 依 ID 查詢
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets/<TICKET_UUID>" | jq .

# 依工單號查詢
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets/number/INC-202611250001" | jq .

# ==================== 列出工單 ====================

# 全部 (預設第 1 頁，20 筆)
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets" | jq .

# 篩選：高優先級 + 待處理
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?status=open&priority=high&page=1&page_size=10" | jq .

# 篩選：特定請求者
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?requester_email=user1@xbria.com" | jq .

# 篩選：特定指派人
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?assignee_email=it@xbria.com&status=in_progress" | jq .

# 全文搜尋
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?search_query=VPN" | jq .

# 排序：最新更新優先
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?sort_by=updated_at&sort_order=desc" | jq .

# ==================== 更新工單 ====================

# 更新狀態為處理中
curl -s -X PATCH "$BASE_URL/api/v1/tickets/<TICKET_UUID>" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{
    "status": "in_progress",
    "assignee_email": "it@xbria.com"
  }' | jq .

# 更新優先級
curl -s -X PATCH "$BASE_URL/api/v1/tickets/<TICKET_UUID>" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{"priority": "critical"}' | jq .

# 解決工單 (需填寫解決方案)
curl -s -X PATCH "$BASE_URL/api/v1/tickets/<TICKET_UUID>" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{
    "status": "resolved",
    "resolution": "重置 Outlook 設定檔，問題解決。已指導使用者重新設定帳號。"
  }' | jq .

# 關閉工單
curl -s -X PATCH "$BASE_URL/api/v1/tickets/<TICKET_UUID>" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{"status": "closed"}' | jq .

# 批次更新標籤
curl -s -X PATCH "$BASE_URL/api/v1/tickets/<TICKET_UUID>" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{"tags": ["urgent", "vip-user", "follow-up"]}' | jq .

# ==================== 備註操作 ====================

# 新增公開備註
curl -s -X POST "$BASE_URL/api/v1/tickets/<TICKET_UUID>/comments" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{
    "comment": "已聯繫使用者確認問題，準備遠端協助",
    "author_email": "it@xbria.com",
    "internal": false
  }' | jq .

# 新增內部備註 (僅 IT 可見)
curl -s -X POST "$BASE_URL/api/v1/tickets/<TICKET_UUID>/comments" \
  -H "$HDR_AUTH" -H "$HDR_JSON" \
  -d '{
    "comment": "懷疑是防火牆規則擋住，需請網路團隊協助",
    "author_email": "it@xbria.com",
    "internal": true
  }' | jq .

# 查看備註
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets/<TICKET_UUID>/comments" | jq .

# ==================== 歷史/審計 ====================

# 查看工單歷史
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets/<TICKET_UUID>/history" | jq .

# ==================== 實用腳本範例 ====================

# 1. 批次建單 (從 CSV)
# 假設 tickets.csv: title,description,email,priority,category
# while IFS=',' read -r title desc email priority category; do
#   curl -s -X POST "$BASE_URL/api/v1/tickets" \
#     -H "$HDR_AUTH" -H "$HDR_JSON" \
#     -d "{\"title\":\"$title\",\"description\":\"$desc\",\"requester_email\":\"$email\",\"priority\":\"$priority\",\"category\":\"$category\"}"
# done < tickets.csv

# 2. 取得所有開啟工單並匯出 CSV
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?status=open&page_size=1000" | \
  jq -r '.tickets[] | [.ticket_number, .title, .requester_email, .priority, .category, .status, .created_at] | @csv' > open_tickets.csv

# 3. 檢查 SLA 逾期 (假設 4 小時 SLA)
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?status=open&page_size=1000" | \
  jq -r '.tickets[] | select(.priority=="critical" or .priority=="high") | select(now - (.created_at | fromdateiso8601) > 14400) | "\(.ticket_number) \(.title) \(.priority) 逾期 \(floor((now - (.created_at | fromdateiso8601))/3600))小時"'

# 4. 統計各狀態數量
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?page_size=1000" | \
  jq '.tickets | group_by(.status) | map({status: .[0].status, count: length})'

# 5. 統計各優先級數量
curl -s -H "$HDR_AUTH" "$BASE_URL/api/v1/tickets?page_size=1000" | \
  jq '.tickets | group_by(.priority) | map({priority: .[0].priority, count: length})'

# ==================== 環境變數版 (方便 CI/CD) ====================
# export SERVICEDESK_URL="http://localhost:8083"
# export SERVICEDESK_KEY="test-api-key"
# 
# curl -H "Authorization: Bearer $SERVICEDESK_KEY" "$SERVICEDESK_URL/health"