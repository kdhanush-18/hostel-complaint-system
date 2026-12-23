"""FastAPI backend, REST endpoints, static frontend serving, and APScheduler monitor."""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.agent import (
    approve_and_resume_complaint,
    close_checkpointer,
    run_complaint_workflow,
    run_escalation_monitor,
)
from backend.agent_tools import fetch_complaint, log_complaint_action, utc_now
from backend.auth import (
    bearer_scheme,
    decode_access_token,
    get_current_user,
    require_warden,
    router as auth_router,
)
from backend.config import get_settings
from backend.db import db
from backend.notifications import notify_student, notify_warden

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("hostel_complaints.main")

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

scheduler = BackgroundScheduler()
_event_subscribers: set[asyncio.Queue[Optional[str]]] = set()
_event_loop: Optional[asyncio.AbstractEventLoop] = None


def _broadcast_event(event_type: str, payload: dict[str, Any]) -> None:
    """Thread-safe broadcast of an SSE event to all connected dashboard clients."""
    if _event_loop is None or not _event_subscribers:
        return
    message = f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"

    def _enqueue() -> None:
        for queue in list(_event_subscribers):
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                pass

    try:
        _event_loop.call_soon_threadsafe(_enqueue)
    except RuntimeError:
        pass


def check_and_escalate_overdue_complaints() -> int:
    """Scan only truly overdue unresolved complaints and run LangGraph monitor node."""
    now_utc_str = utc_now().strftime("%Y-%m-%d %H:%M:%S")
    overdue = db.fetch_all(
        """
        SELECT id
        FROM complaints
        WHERE status NOT IN ('Resolved', 'Escalated', 'Awaiting Warden Approval')
          AND deadline_at IS NOT NULL
          AND deadline_at <= %s
        """,
        (now_utc_str,),
    )
    escalated_count = 0
    for row in overdue:
        try:
            result = run_escalation_monitor(int(row["id"]))
            if result.get("escalated_to_warden"):
                escalated_count += 1
        except Exception as exc:
            logger.exception("Error monitoring complaint %s: %s", row["id"], exc)
    if escalated_count:
        _broadcast_event("complaint_update", {"action": "escalated", "count": escalated_count})
    return escalated_count


@asynccontextmanager
async def lifespan(_: FastAPI):
    global _event_loop
    _event_loop = asyncio.get_running_loop()
    db.init_schema()
    if not scheduler.running:
        scheduler.add_job(
            check_and_escalate_overdue_complaints,
            trigger="interval",
            seconds=60,
            id="overdue_complaint_escalation",
            replace_existing=True,
            coalesce=True,
            max_instances=1,
        )
        scheduler.start()
        logger.info("APScheduler started: checking overdue complaints every 60s.")
    try:
        yield
    finally:
        for queue in list(_event_subscribers):
            try:
                queue.put_nowait(None)
            except asyncio.QueueFull:
                pass
        _event_subscribers.clear()
        _event_loop = None
        if scheduler.running:
            scheduler.shutdown(wait=False)
            logger.info("APScheduler stopped.")
        close_checkpointer()


app = FastAPI(
    title="Hostel Complaint Management System (Agentic AI)",
    version="1.0.0",
    description="Role-based Hostel Complaint Portal powered by LangGraph, FastAPI, and MySQL.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


class ComplaintCreateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    description: str = Field(..., min_length=5, max_length=4000)
    source: Literal["web", "telegram", "whatsapp"] = "web"
    student_id: Optional[int] = None
    student_email: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    phone: Optional[str] = None


class ApproveRequest(BaseModel):
    approved: bool = True


class StatusUpdateRequest(BaseModel):
    status: Literal["In Progress", "Resolved", "Assigned"]
    notes: Optional[str] = Field(default=None, max_length=1000)


def _resolve_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[dict[str, Any]]:
    if credentials is None or not credentials.credentials:
        return None
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        return None
    return db.fetch_one(
        """
        SELECT id, name, email, role, hostel_block, room_number, phone, telegram_chat_id
        FROM users WHERE id = %s
        """,
        (int(user_id),),
    )


def _resolve_webhook_student(payload: ComplaintCreateRequest) -> Optional[dict[str, Any]]:
    if payload.source not in ("telegram", "whatsapp"):
        return None
    if payload.telegram_chat_id:
        user = db.fetch_one(
            "SELECT * FROM users WHERE telegram_chat_id = %s AND role = 'student'",
            (payload.telegram_chat_id,),
        )
        if user:
            return user
    if payload.phone:
        user = db.fetch_one(
            "SELECT * FROM users WHERE phone = %s AND role = 'student'",
            (payload.phone,),
        )
        if user:
            return user
    if payload.student_email:
        user = db.fetch_one(
            "SELECT * FROM users WHERE email = %s AND role = 'student'",
            (payload.student_email.lower(),),
        )
        if user:
            return user
    return None


def _ensure_complaint_access(complaint_id: int, current_user: dict[str, Any]) -> dict[str, Any]:
    row = fetch_complaint(complaint_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Complaint #{complaint_id} not found",
        )
    if current_user["role"] == "student" and int(row["student_id"]) != int(current_user["id"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students can only access their own complaints",
        )
    return row


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "database": db.backend}


@app.post("/complaints", status_code=status.HTTP_201_CREATED)
def create_complaint(
    payload: ComplaintCreateRequest,
    current_user: Optional[dict[str, Any]] = Depends(_resolve_optional_user),
    x_webhook_secret: Optional[str] = Header(default=None, alias="X-Webhook-Secret"),
) -> dict[str, Any]:
    student_info: Optional[dict[str, Any]] = None
    if current_user is not None:
        if current_user["role"] == "student":
            student_id = int(current_user["id"])
            actor = f"student:{student_id}"
            student_info = current_user
        else:
            # Warden submitting on behalf of a student (or self if student_id omitted)
            student_id = int(payload.student_id or current_user["id"])
            actor = f"warden:{current_user['id']}"
            if student_id == int(current_user["id"]):
                student_info = current_user
    else:
        cfg = get_settings()
        if (
            payload.source in ("telegram", "whatsapp")
            and (
                not cfg.webhook_secret
                or not x_webhook_secret
                or not hmac.compare_digest(x_webhook_secret, cfg.webhook_secret)
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing X-Webhook-Secret header.",
            )
        webhook_student = _resolve_webhook_student(payload)
        if not webhook_student:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required (or provide valid registered webhook sender info).",
            )
        student_id = int(webhook_student["id"])
        actor = f"webhook:{payload.source}:{student_id}"
        student_info = webhook_student

    thread_id = f"complaint-{uuid.uuid4().hex[:12]}"
    title = (payload.title or payload.description.strip()[:80]).strip()

    complaint_id = db.execute(
        """
        INSERT INTO complaints
            (student_id, title, description, source, status, langgraph_thread_id)
        VALUES (%s, %s, %s, %s, 'Submitted', %s)
        """,
        (student_id, title, payload.description.strip(), payload.source, thread_id),
    )

    log_complaint_action(
        complaint_id=complaint_id,
        actor=actor,
        action="Submitted",
        details=f"Complaint submitted via {payload.source}.",
    )

    if student_info is None:
        student_info = db.fetch_one(
            "SELECT name, hostel_block, room_number FROM users WHERE id = %s",
            (student_id,),
        )
    student_label = (
        f"{student_info['name']} ({student_info.get('hostel_block') or ''} {student_info.get('room_number') or ''})".strip()
        if student_info
        else f"Student #{student_id}"
    )
    notify_warden(
        complaint_id=complaint_id,
        title=f"New Complaint #{complaint_id} Registered",
        message=f"{student_label} submitted via {payload.source}: {title}",
    )

    run_complaint_workflow(complaint_id)
    updated = fetch_complaint(complaint_id)
    assert updated is not None
    _broadcast_event("complaint_update", {"action": "created", "complaint_id": complaint_id})
    return updated


@app.get("/complaints/stats")
def get_complaint_stats(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, int]:
    where = ""
    params: tuple[Any, ...] = ()
    if current_user["role"] == "student":
        where = "WHERE student_id = %s"
        params = (int(current_user["id"]),)

    rows = db.fetch_all(
        f"SELECT status, escalated_to_warden, is_sensitive, human_approved FROM complaints {where}",
        params,
    )
    total = len(rows)
    pending_approval = sum(1 for r in rows if r["status"] == "Awaiting Warden Approval")
    escalated = sum(1 for r in rows if r["status"] == "Escalated" or r["escalated_to_warden"])
    resolved = sum(1 for r in rows if r["status"] == "Resolved")
    in_progress = sum(1 for r in rows if r["status"] == "In Progress")
    assigned = sum(1 for r in rows if r["status"] == "Assigned")
    return {
        "total": total,
        "pending_approval": pending_approval,
        "escalated": escalated,
        "resolved": resolved,
        "in_progress": in_progress,
        "assigned": assigned,
    }


@app.get("/complaints")
def list_complaints(
    category: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    complaint_status: Optional[str] = Query(default=None, alias="status"),
    escalated_only: bool = Query(default=False),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if current_user["role"] == "student":
        clauses.append("c.student_id = %s")
        params.append(int(current_user["id"]))
    else:
        if category:
            clauses.append("c.category = %s")
            params.append(category)
        if priority:
            clauses.append("c.priority = %s")
            params.append(priority)
        if complaint_status:
            clauses.append("c.status = %s")
            params.append(complaint_status)
        if escalated_only:
            clauses.append("(c.escalated_to_warden = 1 OR c.status = 'Escalated')")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return db.fetch_all(
        f"""
        SELECT c.*, u.name AS student_name, u.email AS student_email,
               u.hostel_block, u.room_number,
               w.name AS assigned_worker_name, w.email AS assigned_worker_email
        FROM complaints c
        JOIN users u ON u.id = c.student_id
        LEFT JOIN users w ON w.id = c.assigned_worker_id
        {where_sql}
        ORDER BY c.id DESC
        """,
        tuple(params),
    )


@app.get("/complaints/{complaint_id}")
def get_complaint_detail(
    complaint_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return _ensure_complaint_access(complaint_id, current_user)


@app.post("/complaints/{complaint_id}/approve")
def approve_sensitive_complaint(
    complaint_id: int,
    payload: Optional[ApproveRequest] = Body(default=None),
    current_user: dict[str, Any] = Depends(require_warden),
) -> dict[str, Any]:
    row = _ensure_complaint_access(complaint_id, current_user)
    if row["status"] != "Awaiting Warden Approval":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Complaint #{complaint_id} is not awaiting warden approval (current status: {row['status']}).",
        )

    approved = payload.approved if payload is not None else True
    approve_and_resume_complaint(
        complaint_id=complaint_id,
        warden_id=int(current_user["id"]),
        approved=approved,
    )
    updated = fetch_complaint(complaint_id)
    assert updated is not None
    _broadcast_event("complaint_update", {"action": "approved", "complaint_id": complaint_id})
    return updated


@app.patch("/complaints/{complaint_id}/status")
def update_complaint_status(
    complaint_id: int,
    payload: StatusUpdateRequest,
    current_user: dict[str, Any] = Depends(require_warden),
) -> dict[str, Any]:
    row = _ensure_complaint_access(complaint_id, current_user)
    if row["status"] == "Awaiting Warden Approval":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Approve sensitive complaint via POST /complaints/{id}/approve before updating status.",
        )

    db.execute(
        """
        UPDATE complaints
        SET status = %s,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
        """,
        (payload.status, complaint_id),
    )

    detail_note = payload.notes or f"Status updated from '{row['status']}' to '{payload.status}'."
    log_complaint_action(
        complaint_id=complaint_id,
        actor=f"warden:{current_user['id']}",
        action=f"Status -> {payload.status}",
        details=detail_note,
    )

    notify_student(
        student_id=int(row["student_id"]),
        complaint_id=complaint_id,
        title=f"Complaint #{complaint_id} Update: {payload.status}",
        message=detail_note,
    )

    updated = fetch_complaint(complaint_id)
    assert updated is not None
    _broadcast_event("complaint_update", {"action": "status_updated", "complaint_id": complaint_id})
    return updated


@app.get("/complaints/{complaint_id}/logs")
def get_complaint_logs(
    complaint_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    _ensure_complaint_access(complaint_id, current_user)
    return db.fetch_all(
        """
        SELECT id, complaint_id, actor, action, details, created_at
        FROM complaint_logs
        WHERE complaint_id = %s
        ORDER BY id ASC
        """,
        (complaint_id,),
    )


@app.get("/notifications")
def list_notifications(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    if current_user["role"] == "warden":
        return db.fetch_all(
            """
            SELECT id, user_id, complaint_id, channel, recipient, title, message,
                   delivered, is_read, created_at
            FROM notifications
            WHERE user_id = %s OR user_id IS NULL
            ORDER BY id DESC
            LIMIT 50
            """,
            (int(current_user["id"]),),
        )
    return db.fetch_all(
        """
        SELECT id, user_id, complaint_id, channel, recipient, title, message,
               delivered, is_read, created_at
        FROM notifications
        WHERE user_id = %s
        ORDER BY id DESC
        LIMIT 50
        """,
        (int(current_user["id"]),),
    )


@app.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    notif = db.fetch_one("SELECT * FROM notifications WHERE id = %s", (notification_id,))
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    if (
        current_user["role"] != "warden"
        and notif.get("user_id") != int(current_user["id"])
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    if (
        current_user["role"] == "warden"
        and notif.get("user_id") is not None
        and notif.get("user_id") != int(current_user["id"])
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    db.execute("UPDATE notifications SET is_read = 1 WHERE id = %s", (notification_id,))
    updated = db.fetch_one("SELECT * FROM notifications WHERE id = %s", (notification_id,))
    assert updated is not None
    return updated


@app.post("/notifications/read-all")
def mark_all_notifications_read(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    if current_user["role"] == "warden":
        db.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = %s OR user_id IS NULL",
            (int(current_user["id"]),),
        )
    else:
        db.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = %s",
            (int(current_user["id"]),),
        )
    return {"status": "ok"}


class DemoEscalateRequest(BaseModel):
    complaint_id: Optional[int] = None


@app.post("/demo/trigger-escalation")
def demo_trigger_escalation(
    payload: Optional[DemoEscalateRequest] = Body(default=None),
    _: dict[str, Any] = Depends(require_warden),
) -> dict[str, Any]:
    """Simulate a missed SLA deadline and invoke LangGraph monitor escalation immediately."""
    target_id = payload.complaint_id if payload else None
    if target_id is not None:
        row = db.fetch_one(
            """
            SELECT id, status FROM complaints
            WHERE id = %s AND status NOT IN ('Resolved', 'Escalated', 'Awaiting Warden Approval')
            """,
            (target_id,),
        )
    else:
        row = db.fetch_one(
            """
            SELECT id, status FROM complaints
            WHERE status IN ('Assigned', 'In Progress')
            ORDER BY id DESC
            LIMIT 1
            """
        )

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active Assigned or In Progress complaint available to escalate.",
        )

    past_deadline = (utc_now() - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        "UPDATE complaints SET deadline_at = %s WHERE id = %s",
        (past_deadline, int(row["id"])),
    )
    run_escalation_monitor(int(row["id"]))
    updated = fetch_complaint(int(row["id"]))
    assert updated is not None
    _broadcast_event("complaint_update", {"action": "demo_escalated", "complaint_id": int(row["id"])})
    return updated


@app.get("/events")
async def stream_events(token: str = Query(..., min_length=10)):
    """Server-Sent Events stream for instant dashboard updates across browser tabs."""
    decode_access_token(token)
    queue: asyncio.Queue[Optional[str]] = asyncio.Queue(maxsize=32)
    _event_subscribers.add(queue)

    async def event_generator():
        try:
            yield "event: connected\ndata: {\"status\":\"ok\"}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if msg is None:
                    break
                yield msg
        finally:
            _event_subscribers.discard(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/", include_in_schema=False)
def root_redirect():
    return RedirectResponse(url="/login.html")


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
