#!/usr/bin/env python3
"""
IT ServiceDesk Agent - 完整 Use Case 演示腳本

這個腳本展示完整流程：
1. 載入知識庫文件
2. 語意搜尋相關解決方案
3. 建立工單
4. 更新工單狀態
5. 關閉工單

無需外部 API，使用模擬資料即可執行。
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

# 將專案根目錄加入路徑
sys.path.insert(0, str(Path(__file__).parent))

from config import get_settings
from config.schemas import (
    TicketCreate, TicketPriority, TicketCategory, TicketStatus,
    KnowledgeSearchParams, ChatMessage, SessionContext
)
from tools.knowledge import KnowledgeBase
from tools.session import SessionManager
from tools.ticketing import TicketingClient, ToolResult, TicketResponse


# ============================================================
# 模擬 Ticketing Client (不需真實 API)
# ============================================================

class MockTicketingClient(TicketingClient):
    """模擬工單系統 - 記憶體內儲存"""
    
    def __init__(self):
        # 不呼叫父類別 __init__，避免需求設定檔
        self._tickets: dict[str, TicketResponse] = {}
        self._counter = 0
    
    async def create_ticket(self, ticket: TicketCreate) -> ToolResult:
        self._counter += 1
        ticket_id = str(uuid4())
        ticket_number = f"INC-{datetime.now().strftime('%Y%m%d')}{self._counter:04d}"
        
        response = TicketResponse(
            id=ticket_id,
            ticket_number=ticket_number,
            title=ticket.title,
            description=ticket.description,
            status=TicketStatus.OPEN,
            priority=ticket.priority,
            category=ticket.category,
            source=ticket.source,
            requester_email=ticket.requester_email,
            requester_name=ticket.requester_name,
            assignee_email=None,
            tags=ticket.tags or [],
            metadata={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            resolved_at=None,
            closed_at=None,
            sla_due_at=None,
        )
        self._tickets[ticket_id] = response
        self._tickets[ticket_number] = response
        
        print(f"✅ [模擬] 工單已建立: {ticket_number} | {ticket.title}")
        return ToolResult(success=True, data=response.model_dump(mode="json"))
    
    async def get_ticket(self, ticket_id: str) -> ToolResult:
        ticket = self._tickets.get(ticket_id)
        if not ticket:
            return ToolResult(success=False, error=f"Ticket {ticket_id} not found")
        return ToolResult(success=True, data=ticket.model_dump(mode="json"))
    
    async def update_ticket(self, ticket_id: str, update) -> ToolResult:
        ticket = self._tickets.get(ticket_id)
        if not ticket:
            return ToolResult(success=False, error=f"Ticket {ticket_id} not found")
        
        update_data = update.model_dump(mode="json", exclude_unset=True)
        for field, value in update_data.items():
            if hasattr(ticket, field) and value is not None:
                setattr(ticket, field, value)
        
        ticket.updated_at = datetime.utcnow()
        if update_data.get("status") == TicketStatus.RESOLVED.value:
            ticket.resolved_at = datetime.utcnow()
        if update_data.get("status") == TicketStatus.CLOSED.value:
            ticket.closed_at = datetime.utcnow()
        
        print(f"🔄 [模擬] 工單已更新: {ticket.ticket_number} | 狀態: {ticket.status}")
        return ToolResult(success=True, data=ticket.model_dump(mode="json"))
    
    async def list_tickets(self, params) -> ToolResult:
        tickets = list(self._tickets.values())
        # 簡單過濾
        if params.status:
            status_values = [s.value if hasattr(s, "value") else s for s in params.status]
            tickets = [t for t in tickets if t.status.value in status_values]
        if params.priority:
            priority_values = [p.value if hasattr(p, "value") else p for p in params.priority]
            tickets = [t for t in tickets if t.priority.value in priority_values]
        
        return ToolResult(
            success=True,
            data={
                "tickets": [t.model_dump(mode="json") for t in tickets],
                "total": len(tickets),
                "page": params.page,
                "page_size": params.page_size,
                "total_pages": 1,
            }
        )
    
    async def close(self):
        pass


# ============================================================
# Demo 執行函數
# ============================================================

async def run_demo():
    print("=" * 70)
    print("🎯 IT ServiceDesk Agent - 完整 Use Case 演示")
    print("=" * 70)
    
    # 初始化設定 (載入 .env)
    settings = get_settings()
    print(f"\n📋 環境: {settings.environment}")
    print(f"📚 知識庫路徑: {settings.knowledge.source_paths}")
    
    # ---------------------------------------------------------
    # 步驟 1: 初始化知識庫並建立索引
    # ---------------------------------------------------------
    print("\n" + "─" * 70)
    print("📚 步驟 1: 初始化知識庫並建立向量索引")
    print("─" * 70)
    
    kb = KnowledgeBase()
    kb.initialize()
    
    # 讀取知識來源並建立索引
    source_dir = Path(settings.knowledge.source_paths[0])
    if source_dir.exists():
        doc_count = 0
        for md_file in source_dir.rglob("*.md"):
            content = md_file.read_text(encoding="utf-8")
            # 簡單切分：以 ## 為界
            sections = content.split("\n## ")
            for i, section in enumerate(sections):
                if not section.strip():
                    continue
                lines = section.strip().split("\n")
                title = lines[0].replace("# ", "").strip()
                body = "\n".join(lines[1:]).strip()
                
                # 提取類別/標籤 (簡單解析)
                category = "general"
                tags = []
                for line in lines:
                    if line.strip().startswith("**類別**:"):
                        category = line.split(":")[1].strip().replace(">", " > ").strip()
                    if line.strip().startswith("**標籤**:"):
                        tags = [t.strip() for t in line.split(":")[1].split(",") if t.strip()]
                
                if not tags:
                    tags = ["general"]
                
                # ChromaDB metadata requires simple types, convert tags to string
                tags_str = ", ".join(tags)
                
                doc = {
                    "id": f"{md_file.stem}-{i}",
                    "title": title,
                    "content": body[:2000],
                    "category": category,
                    "tags": tags_str,
                    "source_type": "manual",
                }
                result = kb.add_documents([doc])
                if result.success:
                    doc_count += 1
        
        print(f"✅ 已索引 {doc_count} 個知識文件片段")
    else:
        print(f"⚠️ 知識來源目錄不存在: {source_dir}")
    
    # ---------------------------------------------------------
    # 步驟 2: 使用者詢問問題 - 語意搜尋知識庫
    # ---------------------------------------------------------
    print("\n" + "─" * 70)
    print("🔍 步驟 2: 使用者詢問 - Outlook 錯誤 0x80040115")
    print("─" * 70)
    
    search_params = KnowledgeSearchParams(
        query="Outlook 錯誤 0x80040115 無法發送郵件 離線模式",
        top_k=3,
        similarity_threshold=0.5,
    )
    
    search_result = kb.search(search_params)
    
    if search_result.results:
        print(f"📊 找到 {search_result.total_found} 筆相關文件 (耗時 {search_result.search_time_ms:.1f}ms)\n")
        for i, result in enumerate(search_result.results, 1):
            doc = result.document
            score = result.score
            print(f"  {i}. [{score:.0%}] {doc.title}")
            print(f"     類別: {doc.category} | 標籤: {', '.join(doc.tags[:3])}")
            print(f"     片段: {result.matched_chunks[0][:150]}...")
            print()
    else:
        print("❌ 找不到相關文件")
    
    # ---------------------------------------------------------
    # 步驟 3: 建立會話上下文
    # ---------------------------------------------------------
    print("─" * 70)
    print("💬 步驟 3: 建立會話上下文")
    print("─" * 70)
    
    session_mgr = SessionManager()
    session = session_mgr.create_session(
        user_email="user@company.com",
        user_name="測試用戶 張三"
    )
    print(f"✅ 會話已建立: {session.session_id[:8]}... | 使用者: {session.user_name}")
    
    # 記錄使用者意圖與實體
    session.entities = {"system": "Outlook", "error_code": "0x80040115"}
    session.intent = "create_ticket"
    session_mgr.update_session(session)
    print(f"📝 已記錄實體: Outlook, 0x80040115 | 意圖: create_ticket")
    
    # ---------------------------------------------------------
    # 步驟 4: 建立工單 (使用模擬客戶端)
    # ---------------------------------------------------------
    print("\n" + "─" * 70)
    print("🎫 步驟 4: 建立工單 - 根據搜尋結果無法自行解決")
    print("─" * 70)
    
    # 取代模擬客戶端
    import tools.ticketing as ticketing_module
    original_get_client = ticketing_module.get_ticketing_client
    mock_client = MockTicketingClient()
    ticketing_module._ticketing_client = mock_client
    ticketing_module.get_ticketing_client = lambda: mock_client
    
    from tools.ticketing import create_ticket_tool
    
    ticket_result = await create_ticket_tool(
        title="Outlook 2019 無法發送郵件 - 錯誤 0x80040115",
        description=(
            "用戶反映 Outlook 2019 突然無法發送郵件，顯示錯誤代碼 0x80040115。\n"
            "已嘗試：重新啟動 Outlook、檢查網路連線、修復 Office、切換線上/離線模式。\n"
            "知識庫搜尋到對應解決方案但嘗試後仍無效，需進一步協助。\n\n"
            "環境：Windows 10 21H2, Outlook 2019 (16.0.14326), 加入網域"
        ),
        requester_email="user@company.com",
        requester_name="測試用戶 張三",
        priority="high",
        category="software",
        tags="outlook,email,error-0x80040115,offline-mode",
    )
    
    if ticket_result["success"]:
        ticket_data = ticket_result["data"]
        ticket_id = ticket_data["id"]
        ticket_number = ticket_data["ticket_number"]
        print(f"✅ 工單建立成功: {ticket_number}")
        print(f"   ID: {ticket_id}")
        print(f"   優先級: {ticket_data['priority']}")
        print(f"   狀態: {ticket_data['status']}")
        print(f"   SLA 到期: {ticket_data.get('sla_due_at', 'N/A')}")
    else:
        print(f"❌ 建立失敗: {ticket_result.get('error')}")
        return
    
    # ---------------------------------------------------------
    # 步驟 5: 處理工單 - 指派給工程師
    # ---------------------------------------------------------
    print("\n" + "─" * 70)
    print("👨‍💻 步驟 5: 工程師接單處理 - 狀態更新")
    print("─" * 70)
    
    from tools.ticketing import update_ticket_tool, get_ticket_tool
    
    # 指派給工程師並開始處理
    update_result = await update_ticket_tool(
        ticket_id=ticket_number,
        status="in_progress",
        assignee_email="engineer@company.com",
    )
    print(f"✅ 狀態更新: {update_result['data']['status']} | 指派: {update_result['data']['assignee_email']}")
    
    # 工程師嘗試知識庫方案 1: 清除快取
    update_result = await update_ticket_tool(
        ticket_id=ticket_number,
        resolution="已嘗試知識庫方案：\n1. 關閉快取 Exchange 模式 → 重啟 → 重新開啟\n2. 重建 OST 檔案\n3. 檢查防火牆/防毒軟體排除 Outlook\n\n結果：問題持續，懷疑 Exchange Server 端連線限制或用戶端憑證問題。\n\n下一步：要求網路團隊檢查 Exchange 連線日誌、確認用戶端憑證有效性。",
    )
    print(f"📝 已記錄處理進度")
    
    # ---------------------------------------------------------
    # 步驟 6: 解決並關閉工單
    # ---------------------------------------------------------
    print("\n" + "─" * 70)
    print("✅ 步驟 6: 根因發現 - 解決並關閉工單")
    print("─" * 70)
    
    # 根因：用戶端電腦時間偏差 5 分鐘導致 Kerberos 認證失敗
    update_result = await update_ticket_tool(
        ticket_id=ticket_number,
        status="resolved",
        resolution=(
            "【根因分析】\n"
            "用戶端電腦系統時間與網域控制器時間偏差 5 分鐘，導致 Kerberos 認證失敗，\n"
            "Outlook 無法取得有效的 Kerberos 票證連線 Exchange，顯示 0x80040115。\n\n"
            "【解決方案】\n"
            "1. 確認用戶端時間同步服務 (w32time) 異常停止\n"
            "2. 重新啟動時間服務：`net stop w32time && net start w32time`\n"
            "3. 強制同步：`w32tm /resync /rediscover`\n"
            "4. 確認時間同步正常後，Outlook 自動恢復連線\n\n"
            "【預防措施】\n"
            "- 群組原則強制啟用 w32time 服務並設定自動啟動\n"
            "- 監控系統時間偏差超過 2 分鐘即告警\n"
            "- 將此案例加入知識庫標籤：time-sync, kerberos, 0x80040115"
        ),
    )
    print(f"✅ 工單已解決: {update_result['data']['status']}")
    print(f"   解決時間: {update_result['data']['resolved_at']}")
    print(f"   根因: 系統時間偏差導致 Kerberos 認證失敗")
    
    # 使用者確認關閉
    update_result = await update_ticket_tool(
        ticket_id=ticket_number,
        status="closed",
    )
    print(f"🔒 工單已關閉: {update_result['data']['status']}")
    print(f"   關閉時間: {update_result['data']['closed_at']}")
    
    # ---------------------------------------------------------
    # 步驟 7: 查詢工單歷程
    # ---------------------------------------------------------
    print("\n" + "─" * 70)
    print("📜 步驟 7: 查詢工單完整歷程")
    print("─" * 70)
    
    get_result = await get_ticket_tool(ticket_id=ticket_number)
    if get_result["success"]:
        ticket = get_result["data"]
        print(f"工單號: {ticket['ticket_number']}")
        print(f"標題: {ticket['title']}")
        print(f"狀態: {ticket['status']} | 優先級: {ticket['priority']}")
        print(f"建立: {ticket['created_at']}")
        print(f"解決: {ticket['resolved_at']}")
        print(f"關閉: {ticket['closed_at']}")
        print(f"處理人: {ticket['assignee_email']}")
        print(f"標籤: {', '.join(ticket['tags'])}")
        print(f"\n解決方案:\n{ticket['resolution'][:300]}...")
    
    # ---------------------------------------------------------
    # 步驟 8: 會話結束
    # ---------------------------------------------------------
    print("\n" + "─" * 70)
    print("👋 步驟 8: 會話結束")
    print("─" * 70)
    
    session_mgr.delete_session(session.session_id)
    print(f"✅ 會話已結束: {session.session_id[:8]}...")
    
    print("\n" + "=" * 70)
    print("🎉 完整 Use Case 演示完成！")
    print("=" * 70)
    
    print("""
📋 流程總結:
  1. 使用者詢問 → 語意搜尋知識庫 (向量相似度)
  2. 知識庫無法完全解決 → 建立工單 (自動帶入實體/意圖)
  3. 工程師接單 → 更新狀態 in_progress
  4. 記錄處理過程 → 發現根因 (時間同步問題)
  5. 解決工單 → 記錄根因、解決方案、預防措施
  6. 使用者確認 → 關閉工單
  7. 完整稽核軌跡可追溯

🔑 關鍵特點:
  ✅ 知識庫 RAG (ChromaDB + sentence-transformers)
  ✅ 會話上下文管理 (實體萃取、意圖識別)
  ✅ 工單生命週期 (建立→處理→解決→關閉)
  ✅ 狀態機驗證 (防止非法狀態轉換)
  ✅ 模擬模式可離線開發測試
""")


if __name__ == "__main__":
    asyncio.run(run_demo())