"""IT ServiceDesk Frontend - 用戶端 Web UI"""

import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import httpx

# 專案根目錄
BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


# 後端 API 設定
BACKEND_URL = os.getenv("TICKETING_API_BASE_URL", "http://localhost:8083")
API_KEY = os.getenv("TICKETING_API_KEY", "test-api-key")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 啟動時建立共用 HTTP client
    app.state.http_client = httpx.AsyncClient(
        base_url=BACKEND_URL,
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        timeout=30.0,
    )
    yield
    # 關閉時清理
    await app.state.http_client.aclose()


app = FastAPI(title="IT ServiceDesk", lifespan=lifespan)

# 靜態檔案與模板
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# 使用 Jinja2 直接渲染，避免 Starlette 的 TemplateResponse 快取問題
from jinja2 import Environment, FileSystemLoader, select_autoescape

_jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(['html', 'xml']),
    cache_size=0,  # 禁用快取
    enable_async=False,
)

# 添加內建函數到模板全域
_jinja_env.globals['max'] = max
_jinja_env.globals['min'] = min

def render_template(template_name: str, **context) -> HTMLResponse:
    """直接渲染模板並返回 HTMLResponse"""
    template = _jinja_env.get_template(template_name)
    html = template.render(**context)
    return HTMLResponse(content=html)

# ===== Jinja2 Custom Filters =====
# 暫時註解掉過濾器測試
# _status_classes = {...}
# templates.env.filters["status_badge"] = status_badge
# ...

# ===== Helper Functions =====
async def api_get(path: str, params: dict = None):
    resp = await app.state.http_client.get(path, params=params)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def api_post(path: str, data: dict):
    resp = await app.state.http_client.post(path, json=data)
    resp.raise_for_status()
    return resp.json()


async def api_patch(path: str, data: dict):
    resp = await app.state.http_client.patch(path, json=data)
    resp.raise_for_status()
    return resp.json()


# ===== Routes =====
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """儀表板：顯示工單列表與統計"""
    # 取得查詢參數
    page = int(request.query_params.get("page", 1))
    page_size = int(request.query_params.get("page_size", 10))
    status = request.query_params.get("status", "")
    priority = request.query_params.get("priority", "")
    category = request.query_params.get("category", "")
    search = request.query_params.get("search", "")

    params = {"page": page, "page_size": page_size}
    if status:
        params["status"] = status
    if priority:
        params["priority"] = priority
    if category:
        params["category"] = category
    if search:
        params["search_query"] = search

    try:
        data = await api_get("/api/v1/tickets", params)
        tickets = data.get("tickets", []) if data else []
        total = data.get("total", 0) if data else 0
        total_pages = (total + page_size - 1) // page_size
        print(f"[DEBUG] Dashboard: tickets={len(tickets)}, total={total}")
    except Exception as e:
        print(f"[DEBUG] Dashboard ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        tickets = []
        total = 0
        total_pages = 0

    # 統計數據
    stats = {"open": 0, "in_progress": 0, "resolved": 0, "closed": 0}
    for t in tickets:
        s = t.get("status", "open")
        if s in stats:
            stats[s] += 1

    filters = {"status": status, "priority": priority, "category": category, "search": search}

    return render_template(
            "index.html",
            request=request,
            tickets=tickets,
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
            filters=filters,
            stats=stats,
        )


@app.get("/tickets/new", response_class=HTMLResponse)
async def new_ticket_form(request: Request):
    """建立工單表單"""
    return render_template("create_ticket.html", request=request, errors={}, form_data={})


@app.post("/tickets/new")
async def create_ticket(request: Request):
    """處理建立工單"""
    form = await request.form()
    data = {
        "title": form.get("title", "").strip(),
        "description": form.get("description", "").strip(),
        "requester_email": form.get("requester_email", "").strip(),
        "requester_name": form.get("requester_name", "").strip() or None,
        "assignee_email": form.get("assignee_email", "").strip() or None,
        "priority": form.get("priority", "medium"),
        "category": form.get("category", "general"),
        "tags": [t.strip() for t in form.get("tags", "").split(",") if t.strip()],
        "source": "WEB_PORTAL",
    }

    # 驗證必填
    errors = {}
    if len(data["title"]) < 5:
        errors["title"] = "標題至少 5 字元"
    if len(data["description"]) < 10:
        errors["description"] = "詳細描述至少 10 字元"
    if not data["requester_email"] or "@" not in data["requester_email"]:
        errors["requester_email"] = "請輸入有效的公司信箱"

    if errors:
        return render_template("create_ticket.html", request=request, errors=errors, form_data=data)

    try:
        result = await api_post("/api/v1/tickets", data)
        return RedirectResponse(url=f"/tickets/{result['id']}?created=1", status_code=303)
    except httpx.HTTPStatusError as e:
        error_msg = e.response.json().get("detail", str(e))
        resp = render_template("create_ticket.html", request=request, errors={"api": error_msg}, form_data=data)
        resp.status_code = 400
        return resp


@app.get("/tickets/{ticket_id}", response_class=HTMLResponse)
async def ticket_detail(request: Request, ticket_id: str):
    """工單詳細頁"""
    try:
        ticket = await api_get(f"/api/v1/tickets/{ticket_id}")
        if not ticket:
            raise HTTPException(404, "工單不存在")

        # 取得歷程
        history = await api_get(f"/api/v1/tickets/{ticket_id}/history")

        # 取得留言
        comments = await api_get(f"/api/v1/tickets/{ticket_id}/comments")

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(404, "工單不存在")
        raise

    return render_template(
        "ticket_detail.html",
        request=request,
        ticket=ticket,
        history=history if history else [],
        comments=comments if comments else [],
        created=request.query_params.get("created") == "1",
    )


@app.post("/tickets/{ticket_id}/status")
async def update_ticket_status(request: Request, ticket_id: str):
    """更新工單狀態 (AJAX)"""
    form = await request.form()
    data = {"status": form.get("status")}
    if form.get("resolution"):
        data["resolution"] = form.get("resolution")

    try:
        await api_patch(f"/api/v1/tickets/{ticket_id}", data)
        return {"success": True}
    except httpx.HTTPStatusError as e:
        return {"success": False, "error": e.response.json().get("detail", str(e))}


@app.post("/tickets/{ticket_id}/comments")
async def add_comment(request: Request, ticket_id: str):
    """新增留言 (AJAX)"""
    form = await request.form()
    data = {
        "comment": form.get("comment", "").strip(),
        "author_email": form.get("author_email", "").strip(),
        "internal": form.get("internal") == "true",
    }
    if not data["comment"] or not data["author_email"]:
        return {"success": False, "error": "留言與信箱為必填"}

    try:
        result = await api_post(f"/api/v1/tickets/{ticket_id}/comments", data)
        return {"success": True, "comment": result}
    except httpx.HTTPStatusError as e:
        return {"success": False, "error": e.response.json().get("detail", str(e))}


@app.get("/health")
async def health():
    return {"status": "ok", "backend": BACKEND_URL}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)