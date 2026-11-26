"""Mock Ticketing API Server with SQLite persistence for local development."""

import uuid
from datetime import datetime
from typing import Optional
from enum import Enum
import sqlite3
import json
import os

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from uvicorn import run as uvicorn_run


# ===== Enums =====
class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TicketCategory(str, Enum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    NETWORK = "network"
    ACCESS = "access"
    EMAIL = "email"
    SECURITY = "security"
    ACCOUNT = "account"
    GENERAL = "general"
    OTHER = "other"


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING_USER = "pending_user"
    PENDING_VENDOR = "pending_vendor"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class TicketSource(str, Enum):
    CHAT_AGENT = "chat_agent"
    EMAIL = "email"
    PHONE = "phone"
    PORTAL = "portal"
    WALK_IN = "walk_in"


# ===== Request/Response Models =====
class TicketCreateRequest(BaseModel):
    title: str = Field(..., min_length=5, max_length=200)
    description: str = Field(..., min_length=10, max_length=10000)
    requester_email: EmailStr
    requester_name: Optional[str] = None
    priority: TicketPriority = TicketPriority.MEDIUM
    category: TicketCategory = TicketCategory.GENERAL
    source: TicketSource = TicketSource.CHAT_AGENT
    tags: list[str] = Field(default_factory=list)
    assignee_email: Optional[EmailStr] = None


class TicketUpdateRequest(BaseModel):
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    category: Optional[TicketCategory] = None
    assignee_email: Optional[EmailStr] = None
    resolution: Optional[str] = None
    tags: Optional[list[str]] = None


class TicketResponse(BaseModel):
    id: str
    ticket_number: str
    title: str
    description: str
    status: TicketStatus
    priority: TicketPriority
    category: TicketCategory
    source: TicketSource
    requester_email: str
    requester_name: Optional[str] = None
    assignee_email: Optional[str] = None
    tags: list[str] = []
    metadata: dict = {}
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    sla_due_at: Optional[datetime] = None


class TicketHistoryEntry(BaseModel):
    id: str
    ticket_id: str
    changed_field: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    changed_by: str
    changed_at: datetime


class CommentCreateRequest(BaseModel):
    comment: str
    author_email: EmailStr
    internal: bool = False


class TicketComment(BaseModel):
    id: str
    ticket_id: str
    comment: str
    author_email: str
    author_name: Optional[str] = None
    internal: bool = False
    created_at: datetime


class TicketListResponse(BaseModel):
    tickets: list[TicketResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# ===== Database Setup =====
DB_PATH = os.getenv("MOCK_API_DB", "mock_tickets.db")


def get_db_connection():
    """Get a database connection with row factory."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize database schema."""
    with get_db_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tickets (
                id TEXT PRIMARY KEY,
                ticket_number TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                priority TEXT NOT NULL DEFAULT 'medium',
                category TEXT NOT NULL DEFAULT 'general',
                source TEXT NOT NULL DEFAULT 'chat_agent',
                requester_email TEXT NOT NULL,
                requester_name TEXT,
                assignee_email TEXT,
                tags TEXT NOT NULL DEFAULT '[]',
                metadata TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                resolved_at TEXT,
                closed_at TEXT,
                sla_due_at TEXT
            );

            CREATE TABLE IF NOT EXISTS ticket_history (
                id TEXT PRIMARY KEY,
                ticket_id TEXT NOT NULL,
                changed_field TEXT NOT NULL,
                old_value TEXT,
                new_value TEXT,
                changed_by TEXT NOT NULL,
                changed_at TEXT NOT NULL,
                FOREIGN KEY (ticket_id) REFERENCES tickets(id)
            );

            CREATE TABLE IF NOT EXISTS ticket_comments (
                id TEXT PRIMARY KEY,
                ticket_id TEXT NOT NULL,
                comment TEXT NOT NULL,
                author_email TEXT NOT NULL,
                author_name TEXT,
                internal BOOLEAN NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (ticket_id) REFERENCES tickets(id)
            );

            CREATE INDEX IF NOT EXISTS idx_tickets_number ON tickets(ticket_number);
            CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
            CREATE INDEX IF NOT EXISTS idx_tickets_priority ON tickets(priority);
            CREATE INDEX IF NOT EXISTS idx_tickets_category ON tickets(category);
            CREATE INDEX IF NOT EXISTS idx_tickets_requester ON tickets(requester_email);
            CREATE INDEX IF NOT EXISTS idx_history_ticket ON ticket_history(ticket_id);
            CREATE INDEX IF NOT EXISTS idx_comments_ticket ON ticket_comments(ticket_id);

            CREATE TABLE IF NOT EXISTS counters (
                name TEXT PRIMARY KEY,
                value INTEGER NOT NULL DEFAULT 0
            );
            INSERT OR IGNORE INTO counters (name, value) VALUES ('ticket_counter', 0);
        """)
        conn.commit()


def _row_to_ticket(row: sqlite3.Row) -> TicketResponse:
    """Convert database row to TicketResponse."""
    return TicketResponse(
        id=row["id"],
        ticket_number=row["ticket_number"],
        title=row["title"],
        description=row["description"],
        status=TicketStatus(row["status"]),
        priority=TicketPriority(row["priority"]),
        category=TicketCategory(row["category"]),
        source=TicketSource(row["source"]),
        requester_email=row["requester_email"],
        requester_name=row["requester_name"],
        assignee_email=row["assignee_email"],
        tags=json.loads(row["tags"]) if row["tags"] else [],
        metadata=json.loads(row["metadata"]) if row["metadata"] else {},
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
        resolved_at=datetime.fromisoformat(row["resolved_at"]) if row["resolved_at"] else None,
        closed_at=datetime.fromisoformat(row["closed_at"]) if row["closed_at"] else None,
        sla_due_at=datetime.fromisoformat(row["sla_due_at"]) if row["sla_due_at"] else None,
    )


def _row_to_history(row: sqlite3.Row) -> TicketHistoryEntry:
    return TicketHistoryEntry(
        id=row["id"],
        ticket_id=row["ticket_id"],
        changed_field=row["changed_field"],
        old_value=row["old_value"],
        new_value=row["new_value"],
        changed_by=row["changed_by"],
        changed_at=datetime.fromisoformat(row["changed_at"]),
    )


def _row_to_comment(row: sqlite3.Row) -> TicketComment:
    return TicketComment(
        id=row["id"],
        ticket_id=row["ticket_id"],
        comment=row["comment"],
        author_email=row["author_email"],
        author_name=row["author_name"],
        internal=bool(row["internal"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _generate_ticket_number(conn: sqlite3.Connection) -> str:
    """Generate sequential ticket number: INC-YYYYMMDDNNNN"""
    today = datetime.now().strftime("%Y%m%d")
    # Find the highest existing ticket number for today (last 4 digits)
    cursor = conn.execute(
        "SELECT MAX(CAST(SUBSTR(ticket_number, -4) AS INTEGER)) FROM tickets WHERE ticket_number LIKE ?",
        (f"INC-{today}%",)
    )
    row = cursor.fetchone()
    max_num = row[0] if row and row[0] else 0
    next_num = max_num + 1
    
    # Update counter with just the sequence number (last 4 digits)
    conn.execute(
        "UPDATE counters SET value = ? WHERE name = 'ticket_counter'",
        (next_num,)
    )
    return f"INC-{today}{next_num:04d}"


def _add_history(conn: sqlite3.Connection, ticket_id: str, field: str,
                 old: Optional[str], new: Optional[str], by: str):
    """Add history entry."""
    conn.execute(
        """INSERT INTO ticket_history (id, ticket_id, changed_field, old_value, new_value, changed_by, changed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (str(uuid.uuid4()), ticket_id, field, old, new, by, datetime.utcnow().isoformat())
    )


# ===== FastAPI App =====
app = FastAPI(
    title="Mock Ticketing API",
    description="Local development mock for IT ServiceDesk ticketing system with SQLite persistence",
    version="0.1.0",
)

# Initialize database on startup
init_db()


@app.get("/health")
async def health():
    return {"status": "ok", "service": "mock-ticketing-api", "db": DB_PATH}


@app.post("/api/v1/tickets", response_model=TicketResponse, status_code=201)
async def create_ticket(request: TicketCreateRequest):
    ticket_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    with get_db_connection() as conn:
        ticket_number = _generate_ticket_number(conn)

        conn.execute(
            """INSERT INTO tickets
               (id, ticket_number, title, description, status, priority, category, source,
                requester_email, requester_name, assignee_email, tags, metadata,
                created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (ticket_id, ticket_number, request.title, request.description,
             TicketStatus.OPEN.value, request.priority.value, request.category.value,
             request.source.value, request.requester_email, request.requester_name,
             request.assignee_email, json.dumps(request.tags), json.dumps({}),
             now, now)
        )

        _add_history(conn, ticket_id, "status", None, "open", "system")
        _add_history(conn, ticket_id, "priority", None, request.priority.value, "system")
        _add_history(conn, ticket_id, "category", None, request.category.value, "system")

        conn.commit()

    return await get_ticket(ticket_id)


@app.get("/api/v1/tickets/{ticket_id}", response_model=TicketResponse)
async def get_ticket(ticket_id: str):
    with get_db_connection() as conn:
        cursor = conn.execute(
            "SELECT * FROM tickets WHERE id = ? OR ticket_number = ?",
            (ticket_id, ticket_id)
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
        return _row_to_ticket(row)


@app.patch("/api/v1/tickets/{ticket_id}", response_model=TicketResponse)
async def update_ticket(ticket_id: str, request: TicketUpdateRequest):
    now = datetime.utcnow().isoformat()

    with get_db_connection() as conn:
        # Check exists
        cursor = conn.execute("SELECT * FROM tickets WHERE id = ? OR ticket_number = ?", (ticket_id, ticket_id))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")

        ticket = _row_to_ticket(row)
        actual_id = ticket.id
        changes = request.model_dump(exclude_unset=True)

        if not changes:
            return ticket

        # Build update query
        set_clauses = []
        params = []

        for field, new_value in changes.items():
            if field == "status":
                old = ticket.status.value
                set_clauses.append("status = ?")
                params.append(new_value.value)
                if new_value == TicketStatus.RESOLVED:
                    set_clauses.append("resolved_at = ?")
                    params.append(now)
                elif new_value == TicketStatus.CLOSED:
                    set_clauses.append("closed_at = ?")
                    params.append(now)
                _add_history(conn, actual_id, "status", old, new_value.value, "api")
            elif field == "priority":
                old = ticket.priority.value
                set_clauses.append("priority = ?")
                params.append(new_value.value)
                _add_history(conn, actual_id, "priority", old, new_value.value, "api")
            elif field == "category":
                old = ticket.category.value
                set_clauses.append("category = ?")
                params.append(new_value.value)
                _add_history(conn, actual_id, "category", old, new_value.value, "api")
            elif field == "assignee_email":
                old = ticket.assignee_email or ""
                set_clauses.append("assignee_email = ?")
                params.append(new_value)
                _add_history(conn, actual_id, "assignee_email", old, new_value or "", "api")
            elif field == "resolution":
                _add_history(conn, actual_id, "resolution", None, new_value, "api")
            elif field == "tags":
                old = ",".join(ticket.tags)
                set_clauses.append("tags = ?")
                params.append(json.dumps(new_value or []))
                _add_history(conn, actual_id, "tags", old, ",".join(new_value or []), "api")

        if set_clauses:
            set_clauses.append("updated_at = ?")
            params.append(now)
            params.append(actual_id)

            conn.execute(f"UPDATE tickets SET {', '.join(set_clauses)} WHERE id = ?", params)
            conn.commit()

    return await get_ticket(actual_id)


@app.get("/api/v1/tickets", response_model=TicketListResponse)
async def list_tickets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[list[TicketStatus]] = Query(None),
    priority: Optional[list[TicketPriority]] = Query(None),
    category: Optional[list[TicketCategory]] = Query(None),
    assignee_email: Optional[str] = Query(None),
    requester_email: Optional[str] = Query(None),
    search_query: Optional[str] = Query(None),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
):
    with get_db_connection() as conn:
        # Build WHERE clause
        where_clauses = []
        params = []

        if status:
            placeholders = ",".join(["?" for _ in status])
            where_clauses.append(f"status IN ({placeholders})")
            params.extend([s.value for s in status])
        if priority:
            placeholders = ",".join(["?" for _ in priority])
            where_clauses.append(f"priority IN ({placeholders})")
            params.extend([p.value for p in priority])
        if category:
            placeholders = ",".join(["?" for _ in category])
            where_clauses.append(f"category IN ({placeholders})")
            params.extend([c.value for c in category])
        if assignee_email:
            where_clauses.append("assignee_email = ?")
            params.append(assignee_email)
        if requester_email:
            where_clauses.append("requester_email = ?")
            params.append(requester_email)
        if search_query:
            where_clauses.append("(title LIKE ? OR description LIKE ?)")
            params.extend([f"%{search_query}%", f"%{search_query}%"])

        where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

        # Count total
        count_sql = f"SELECT COUNT(*) as total FROM tickets {where_sql}"
        cursor = conn.execute(count_sql, params)
        total = cursor.fetchone()["total"]

        # Sort
        sort_map = {
            "created_at": "created_at",
            "updated_at": "updated_at",
            "priority": "CASE priority WHEN 'critical' THEN 4 WHEN 'high' THEN 3 WHEN 'medium' THEN 2 WHEN 'low' THEN 1 ELSE 0 END",
            "status": "status",
        }
        sort_col = sort_map.get(sort_by, "created_at")
        order = "DESC" if sort_order == "desc" else "ASC"

        # Pagination
        offset = (page - 1) * page_size
        select_sql = f"SELECT * FROM tickets {where_sql} ORDER BY {sort_col} {order} LIMIT ? OFFSET ?"
        params.extend([page_size, offset])

        cursor = conn.execute(select_sql, params)
        rows = cursor.fetchall()

        tickets = [_row_to_ticket(row) for row in rows]

        total_pages = (total + page_size - 1) // page_size

        return TicketListResponse(
            tickets=tickets,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )


@app.get("/api/v1/tickets/{ticket_id}/history", response_model=list[TicketHistoryEntry])
async def get_ticket_history(ticket_id: str):
    with get_db_connection() as conn:
        # Resolve ticket_id from ticket_number if needed
        cursor = conn.execute(
            "SELECT id FROM tickets WHERE id = ? OR ticket_number = ?",
            (ticket_id, ticket_id)
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
        actual_id = row["id"]

        cursor = conn.execute(
            "SELECT * FROM ticket_history WHERE ticket_id = ? ORDER BY changed_at",
            (actual_id,)
        )
        rows = cursor.fetchall()
        return [_row_to_history(row) for row in rows]


@app.post("/api/v1/tickets/{ticket_id}/comments", response_model=TicketComment, status_code=201)
async def add_comment(ticket_id: str, request: CommentCreateRequest):
    with get_db_connection() as conn:
        cursor = conn.execute(
            "SELECT id FROM tickets WHERE id = ? OR ticket_number = ?",
            (ticket_id, ticket_id)
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")

        actual_id = row["id"]
        comment_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()

        conn.execute(
            """INSERT INTO ticket_comments (id, ticket_id, comment, author_email, author_name, internal, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (comment_id, actual_id, request.comment, request.author_email, None, request.internal, now)
        )
        conn.commit()

    return await get_comment(comment_id)


async def get_comment(comment_id: str) -> TicketComment:
    with get_db_connection() as conn:
        cursor = conn.execute("SELECT * FROM ticket_comments WHERE id = ?", (comment_id,))
        row = cursor.fetchone()
        return _row_to_comment(row)


@app.get("/api/v1/tickets/{ticket_id}/comments", response_model=list[TicketComment])
async def get_comments(ticket_id: str, include_internal: bool = False):
    with get_db_connection() as conn:
        cursor = conn.execute(
            "SELECT id FROM tickets WHERE id = ? OR ticket_number = ?",
            (ticket_id, ticket_id)
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")

        actual_id = row["id"]
        query = "SELECT * FROM ticket_comments WHERE ticket_id = ?"
        params = [actual_id]
        if not include_internal:
            query += " AND internal = 0"
        query += " ORDER BY created_at"

        cursor = conn.execute(query, params)
        rows = cursor.fetchall()
        return [_row_to_comment(row) for row in rows]


if __name__ == "__main__":
    uvicorn_run(app, host="0.0.0.0", port=8083)