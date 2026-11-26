#!/usr/bin/env python3
"""Daily Machine Room Check Script - integrated with it-servicedesk-agent.

This is a framework for real sensor/API integrations.
Replace the check_* functions with actual implementations.

Usage:
    uv run python machine_room_check.py              # single run
    uv run python machine_room_check.py --once      # single run (explicit)
"""

import os
import sys
import json
import asyncio
from datetime import datetime
from typing import Dict, List, Any

from tools.api_bridge import create_ticket_via_api
from config import get_settings

settings = get_settings()

# 類別映射：將內部類別對應到 API 允許的 enum 值
CATEGORY_MAP = {
    "environment": "hardware",      # 環境問題歸為 hardware
    "power": "hardware",            # 電源問題歸為 hardware
    "fire_safety": "security",      # 消防歸為 security
    "security": "security",         # 門禁歸為 security
    "backup": "general",            # 備份歸為 general
    "hardware": "hardware",         # 硬體保持 hardware
}

def map_category(internal_cat: str) -> str:
    return CATEGORY_MAP.get(internal_cat, "general")

def get_timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# ============================================================
# 以下檢查函數請替換為真實的感測器/API 整合
# ============================================================

def check_temperature_humidity() -> List[Dict]:
    """檢查溫濕度 - 請接入真實感測器 API"""
    issues = []
    # TODO: 替換為真實感測器讀取
    # temp = read_temperature_sensor()
    # humidity = read_humidity_sensor()
    # if temp > 27: issues.append(...)
    return issues

def check_ups() -> List[Dict]:
    """檢查 UPS 狀態 - 請接入真實 UPS 管理 API"""
    issues = []
    # TODO: 替換為真實 UPS 讀取 (SNMP/Modbus/API)
    # battery = read_ups_battery()
    # load = read_ups_load()
    return issues

def check_fire_safety() -> List[Dict]:
    """檢查消防設備 - 請接入真實消防系統"""
    issues = []
    # TODO: 替換為真實消防系統查詢
    return issues

def check_access_control() -> List[Dict]:
    """檢查門禁系統 - 請接入真實門禁 API"""
    issues = []
    # TODO: 替換為真實門禁系統查詢
    return issues

def check_backup_status() -> List[Dict]:
    """檢查備份狀態 - 請接入真實備份系統 API"""
    issues = []
    # TODO: 替換為真實備份系統查詢
    return issues

def check_server_leds() -> List[Dict]:
    """檢查伺服器指示燈 - 請接入 IPMI/Redfish/iDRAC"""
    issues = []
    # TODO: 替換為真實硬體監控查詢
    return issues

def check_flammable_materials() -> List[Dict]:
    """檢查易燃物品 - 人工巡檢項目"""
    issues = []
    # TODO: 若有 RFID/掃描系統可整合
    return issues

# ============================================================
# 自訂檢查項目範例 - 請在此新增您的實際檢查
# ============================================================

def check_custom_example() -> List[Dict]:
    """自訂檢查範例 - 請複製並修改"""
    issues = []
    # 範例：檢查特定服務狀態
    # if not service_is_healthy("critical-db"):
    #     issues.append({
    #         "item": "核心資料庫異常",
    #         "value": "連線失敗",
    #         "threshold": "正常回應 < 100ms",
    #         "severity": "critical",
    #         "category": "hardware",
    #         "suggestion": "檢查資料庫服務、磁碟空間、連線池"
    #     })
    return issues

# 註冊所有檢查項目 - 請根據實際需求啟用/停用
ALL_CHECKS = [
    # ("環境溫濕度", check_temperature_humidity),
    # ("UPS 電源", check_ups),
    # ("消防設備", check_fire_safety),
    # ("門禁系統", check_access_control),
    # ("備份狀態", check_backup_status),
    # ("伺服器指示燈", check_server_leds),
    # ("易燃物品", check_flammable_materials),
    # 自訂檢查項目（取消註解並修改）：
    # ("核心服務", check_custom_example),
]

async def run_checks_and_create_tickets():
    """執行所有檢查並為異常建立工單"""
    timestamp = get_timestamp()
    print(f"[{timestamp}] 開始機房巡檢...")
    
    all_issues = []
    for check_name, check_func in ALL_CHECKS:
        try:
            issues = check_func()
            if issues:
                print(f"  ⚠️ {check_name}: 發現 {len(issues)} 項異常")
                all_issues.extend(issues)
            else:
                print(f"  ✅ {check_name}: 正常")
        except Exception as e:
            print(f"  ❌ {check_name}: 檢查失敗 - {e}")
    
    # 為每個異常建立工單
    created_tickets = []
    for issue in all_issues:
        title = f"[機房巡檢] {issue['item']}"
        description = (
            f"巡檢時間: {timestamp}\n"
            f"檢查項目: {issue.get('item', 'N/A')}\n"
            f"目前數值: {issue.get('value', 'N/A')}\n"
            f"標準閾值: {issue.get('threshold', 'N/A')}\n"
            f"建議處理: {issue.get('suggestion', 'N/A')}\n"
            f"嚴重度: {issue.get('severity', 'medium')}"
        )
        priority = issue.get("severity", "medium")
        category = map_category(issue.get("category", "general"))
        tags = ["machine-room", "auto-check", issue.get("category", "general")]
        
        result = await create_ticket_via_api(
            title=title,
            description=description,
            requester_email="machine-room-monitor@xbria.com",
            priority=priority,
            category=category,
            requester_name="機房監控系統",
            tags=",".join(tags),
        )
        if result.get("success"):
            created_tickets.append(result["ticket_number"])
            print(f"    ✅ 已建立工單: {result['ticket_number']} ({priority})")
        else:
            print(f"    ❌ 建單失敗: {result.get('error')}")
    
    # 總結
    print(f"\n[{timestamp}] 巡檢完成")
    print(f"  總異常數: {len(all_issues)}")
    print(f"  已建工單: {len(created_tickets)}")
    if created_tickets:
        print(f"  工單號: {', '.join(created_tickets)}")
    
    return {
        "timestamp": timestamp,
        "total_issues": len(all_issues),
        "tickets_created": created_tickets,
        "issues_detail": all_issues
    }

if __name__ == "__main__":
    result = asyncio.run(run_checks_and_create_tickets())
    # 輸出 JSON 供 cron 記錄
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0)