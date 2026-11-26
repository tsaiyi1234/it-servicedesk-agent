"""Scheduled Ticket Creator - runs every 10 minutes, creates tickets via API.

Usage:
    uv run python scheduled_ticket_creator.py              # daemon mode (runs forever)
    uv run python scheduled_ticket_creator.py --once      # single run (for Task Scheduler)

Environment variables (in .env):
    SCHEDULER_ENABLED=true
    SCHEDULER_INTERVAL_MINUTES=10
    SCHEDULER_TICKET_TITLE="定期檢查工單"
    SCHEDULER_TICKET_DESCRIPTION="自動產生的定期檢查工單"
    SCHEDULER_REQUESTER_EMAIL="scheduler@xbria.com"
    SCHEDULER_PRIORITY=low
    SCHEDULER_CATEGORY=general
"""

import os
import sys
import asyncio
import signal
from datetime import datetime
from tools.api_bridge import create_ticket_via_api
from config import get_settings

settings = get_settings()

# 從環境讀取配置，提供預設值
ENABLED = os.getenv("SCHEDULER_ENABLED", "true").lower() == "true"
INTERVAL_MINUTES = int(os.getenv("SCHEDULER_INTERVAL_MINUTES", "10"))
TITLE_TEMPLATE = os.getenv("SCHEDULER_TICKET_TITLE", "定期自動檢查工單")
DESCRIPTION_TEMPLATE = os.getenv("SCHEDULER_TICKET_DESCRIPTION", "系統自動產生的定期檢查工單 - {timestamp}")
REQUESTER_EMAIL = os.getenv("SCHEDULER_REQUESTER_EMAIL", "scheduler@xbria.com")
PRIORITY = os.getenv("SCHEDULER_PRIORITY", "low")
CATEGORY = os.getenv("SCHEDULER_CATEGORY", "general")

running = True


async def create_scheduled_ticket():
    """Create a single scheduled ticket."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    title = f"{TITLE_TEMPLATE} - {timestamp}"
    description = DESCRIPTION_TEMPLATE.format(timestamp=timestamp)

    print(f"[{timestamp}] Creating scheduled ticket: {title}")

    result = await create_ticket_via_api(
        title=title,
        description=description,
        requester_email=REQUESTER_EMAIL,
        priority=PRIORITY,
        category=CATEGORY,
        requester_name="Scheduler",
        tags="auto,scheduled",
    )

    if result.get("success"):
        print(f"[{timestamp}] ✅ Ticket created: {result['ticket_number']}")
    else:
        print(f"[{timestamp}] ❌ Failed: {result.get('error')}")

    return result


async def scheduler_loop():
    """Main scheduler loop - runs every INTERVAL_MINUTES."""
    print(f"🚀 Scheduler started: every {INTERVAL_MINUTES} minutes")
    print(f"   Title template: {TITLE_TEMPLATE}")
    print(f"   Requester: {REQUESTER_EMAIL}")
    print(f"   Priority: {PRIORITY}, Category: {CATEGORY}")
    print(f"   Press Ctrl+C to stop\n")

    # Run immediately on start
    await create_scheduled_ticket()

    while running:
        # Wait for interval
        for _ in range(INTERVAL_MINUTES * 60):
            if not running:
                break
            await asyncio.sleep(1)

        if running:
            await create_scheduled_ticket()


def signal_handler(signum, frame):
    global running
    print("\n🛑 Shutdown signal received, stopping...")
    running = False


if __name__ == "__main__":
    if not ENABLED:
        print("Scheduler disabled (SCHEDULER_ENABLED=false)")
        exit(0)

    # Check for --once flag
    if "--once" in sys.argv:
        print("🔧 Single run mode (--once)")
        asyncio.run(create_scheduled_ticket())
        exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    asyncio.run(scheduler_loop())