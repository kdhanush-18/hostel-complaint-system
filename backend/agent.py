"""LangGraph stateful agentic workflow with persistent checkpointing and HITL gate."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any, Optional

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from backend.agent_state import ComplaintState
from backend.agent_tools import (
    DEPARTMENT_MAP,
    assign_complaint,
    classify_complaint_with_llm,
    compute_deadline,
    escalate_complaint_record,
    fetch_complaint,
    log_complaint_action,
    mark_complaint_rejected,
    parse_datetime,
    save_classification,
    select_least_loaded_worker,
    set_status_awaiting_approval,
    utc_now,
)
from backend.config import get_settings
from backend.notifications import notify_student, notify_warden

logger = logging.getLogger("hostel_complaints.agent")


_checkpointer_conn: Optional[sqlite3.Connection] = None


def close_checkpointer() -> None:
    """Close the active SQLite checkpointer connection if open."""
    global _checkpointer_conn
    if _checkpointer_conn is not None:
        try:
            _checkpointer_conn.close()
        except Exception:
            pass
        _checkpointer_conn = None


def _create_checkpointer():
    """Create a persistent SQLite checkpointer, falling back to MemorySaver if unavailable."""
    global _checkpointer_conn
    close_checkpointer()
    cfg = get_settings()
    db_path = Path(cfg.langgraph_checkpoint_db)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver

        _checkpointer_conn = sqlite3.connect(str(db_path), check_same_thread=False)
        return SqliteSaver(_checkpointer_conn)
    except Exception as exc:
        logger.warning("SqliteSaver unavailable (%s); using MemorySaver.", exc)
        from langgraph.checkpoint.memory import MemorySaver

        return MemorySaver()


def understand_and_classify_node(state: ComplaintState) -> dict[str, Any]:
    """Node 1: LLM classifies category, priority, summary, and sensitivity."""
    complaint_id = state["complaint_id"]
    result = classify_complaint_with_llm(state["description"])

    save_classification(
        complaint_id=complaint_id,
        category=result["category"],
        priority=result["priority"],
        summary=result["summary"],
        is_sensitive=result["is_sensitive"],
    )
    log_complaint_action(
        complaint_id=complaint_id,
        actor="agent",
        action="Classified",
        details=(
            f"Category={result['category']}, Priority={result['priority']}, "
            f"Sensitive={result['is_sensitive']} | {result['summary']}"
        ),
    )

    return {
        "category": result["category"],
        "priority": result["priority"],
        "summary": result["summary"],
        "is_sensitive": result["is_sensitive"],
    }


def human_in_the_loop_gate_node(state: ComplaintState) -> dict[str, Any]:
    """Node 2: Pause sensitive complaints until the warden approves via resume."""
    complaint_id = state["complaint_id"]
    is_sensitive = bool(state.get("is_sensitive", False))
    human_approved = bool(state.get("human_approved", False))

    if is_sensitive and not human_approved:
        current_row = fetch_complaint(complaint_id)
        if not current_row or current_row["status"] != "Awaiting Warden Approval":
            set_status_awaiting_approval(complaint_id)
            log_complaint_action(
                complaint_id=complaint_id,
                actor="agent",
                action="Awaiting Warden Approval",
                details="Sensitive complaint paused at Human-in-the-Loop gate.",
            )
            notify_warden(
                complaint_id=complaint_id,
                title=f"[ACTION REQUIRED] Sensitive Complaint #{complaint_id}",
                message=(
                    f"Category: {state.get('category')} | Priority: {state.get('priority')}\n"
                    f"Summary: {state.get('summary')}\n"
                    "Please review and approve in the Warden Dashboard to route this ticket."
                ),
            )

        # Pause LangGraph execution and persist checkpoint until warden resumes it
        resume_payload = interrupt(
            {
                "complaint_id": complaint_id,
                "category": state.get("category"),
                "priority": state.get("priority"),
                "summary": state.get("summary"),
                "message": "Awaiting warden approval for sensitive complaint.",
            }
        )

        approved = True
        warden_id: Optional[int] = None
        if isinstance(resume_payload, dict):
            approved = bool(resume_payload.get("approved", True))
            warden_id = resume_payload.get("warden_id")

        if approved:
            log_complaint_action(
                complaint_id=complaint_id,
                actor=f"warden:{warden_id}" if warden_id else "warden",
                action="Warden Approved",
                details="Sensitive complaint approved for department routing.",
            )
            return {
                "human_approved": True,
                "approved_by": warden_id,
                "status": "Approved",
                "decision_notes": "Approved by warden.",
            }

        mark_complaint_rejected(complaint_id, warden_id)
        log_complaint_action(
            complaint_id=complaint_id,
            actor=f"warden:{warden_id}" if warden_id else "warden",
            action="Warden Closed",
            details="Sensitive complaint handled directly/closed by warden.",
        )
        return {
            "human_approved": False,
            "approved_by": warden_id,
            "status": "Resolved",
            "decision_notes": "Closed by warden at approval gate.",
        }

    return {"human_approved": True}


def decision_and_routing_node(state: ComplaintState) -> dict[str, Any]:
    """Node 3: Map category to department, pick least-loaded staff, set SLA, notify student."""
    complaint_id = state["complaint_id"]
    category = state.get("category") or "Housekeeping"
    priority = state.get("priority") or "Medium"
    department = DEPARTMENT_MAP.get(category, "Housekeeping & Sanitation Team")
    worker = select_least_loaded_worker(department)
    worker_id: Optional[int] = int(worker["id"]) if worker else None
    worker_name: str = worker["name"] if worker else "Unassigned (Department Queue)"

    deadline_dt = compute_deadline(priority)
    deadline_iso = deadline_dt.strftime("%Y-%m-%d %H:%M:%S")

    assign_complaint(
        complaint_id=complaint_id,
        department=department,
        deadline_at=deadline_dt,
        human_approved=bool(state.get("human_approved", True)),
        approved_by=state.get("approved_by"),
        assigned_worker_id=worker_id,
    )
    log_complaint_action(
        complaint_id=complaint_id,
        actor="agent",
        action="Assigned",
        details=(
            f"Assigned to {worker_name} ({department}) with {priority} priority "
            f"(SLA deadline: {deadline_iso} UTC)."
        ),
    )
    notify_student(
        student_id=state["student_id"],
        complaint_id=complaint_id,
        title=f"Complaint #{complaint_id} Assigned ({category} / {priority})",
        message=(
            f"Your complaint has been routed to {department} "
            f"and assigned to {worker_name}. "
            f"Target resolution deadline: {deadline_iso} UTC."
        ),
    )

    return {
        "assigned_department": department,
        "assigned_worker_id": worker_id,
        "assigned_worker_name": worker_name,
        "deadline_at": deadline_iso,
        "status": "Assigned",
    }


def monitor_and_escalate_node(state: ComplaintState) -> dict[str, Any]:
    """Node 4: Check status vs. deadline_at and escalate overdue unresolved complaints."""
    complaint_id = state["complaint_id"]
    row = fetch_complaint(complaint_id)
    if not row:
        return {"decision_notes": "Complaint not found during monitoring."}

    status = row["status"]
    deadline_dt = parse_datetime(row.get("deadline_at"))

    if (
        status not in ("Resolved", "Escalated", "Awaiting Warden Approval")
        and deadline_dt is not None
        and utc_now() > deadline_dt
    ):
        escalate_complaint_record(complaint_id)
        log_complaint_action(
            complaint_id=complaint_id,
            actor="agent:monitor",
            action="Escalated",
            details=(
                f"SLA deadline ({deadline_dt.strftime('%Y-%m-%d %H:%M:%S')} UTC) missed "
                f"while status was '{status}'. Escalated to Warden."
            ),
        )
        notify_warden(
            complaint_id=complaint_id,
            title=f"[URGENT ESCALATION] Complaint #{complaint_id} Overdue",
            message=(
                f"Category: {row.get('category')} | Priority: {row.get('priority')}\n"
                f"Department: {row.get('assigned_department')}\n"
                f"Deadline passed at {deadline_dt.strftime('%Y-%m-%d %H:%M:%S')} UTC."
            ),
        )
        notify_student(
            student_id=int(row["student_id"]),
            complaint_id=complaint_id,
            title=f"Complaint #{complaint_id} Escalated to Warden",
            message=(
                "Your complaint exceeded its target resolution time and has been "
                "escalated to the Hostel Warden for urgent attention."
            ),
        )
        return {
            "status": "Escalated",
            "escalated_to_warden": True,
        }

    return {
        "status": status,
        "escalated_to_warden": bool(row.get("escalated_to_warden", False)),
    }


def _route_entry(state: ComplaintState) -> str:
    if state.get("action_mode") == "monitor":
        return "monitor_and_escalate"
    return "understand_and_classify"


def _route_after_hitl(state: ComplaintState) -> str:
    if state.get("status") == "Resolved" and not state.get("human_approved"):
        return END
    return "decision_and_routing"


def build_complaint_graph():
    builder = StateGraph(ComplaintState)
    builder.add_node("understand_and_classify", understand_and_classify_node)
    builder.add_node("human_in_the_loop_gate", human_in_the_loop_gate_node)
    builder.add_node("decision_and_routing", decision_and_routing_node)
    builder.add_node("monitor_and_escalate", monitor_and_escalate_node)

    builder.add_conditional_edges(
        START,
        _route_entry,
        {
            "understand_and_classify": "understand_and_classify",
            "monitor_and_escalate": "monitor_and_escalate",
        },
    )
    builder.add_edge("understand_and_classify", "human_in_the_loop_gate")
    builder.add_conditional_edges(
        "human_in_the_loop_gate",
        _route_after_hitl,
        {
            "decision_and_routing": "decision_and_routing",
            END: END,
        },
    )
    builder.add_edge("decision_and_routing", END)
    builder.add_edge("monitor_and_escalate", END)

    checkpointer = _create_checkpointer()
    return builder.compile(checkpointer=checkpointer)


complaint_graph = build_complaint_graph()


def run_complaint_workflow(complaint_id: int) -> dict[str, Any]:
    """Run the LangGraph intake workflow for a newly created complaint."""
    row = fetch_complaint(complaint_id)
    if not row:
        raise ValueError(f"Complaint {complaint_id} not found")

    thread_id = row["langgraph_thread_id"] or f"complaint-{complaint_id}"
    config = {"configurable": {"thread_id": thread_id}}
    initial_state: ComplaintState = {
        "complaint_id": complaint_id,
        "student_id": int(row["student_id"]),
        "description": row["description"],
        "source": row.get("source", "web"),
        "langgraph_thread_id": thread_id,
        "action_mode": "intake",
        "human_approved": bool(row.get("human_approved", False)),
        "escalated_to_warden": bool(row.get("escalated_to_warden", False)),
    }
    return complaint_graph.invoke(initial_state, config=config)


def approve_and_resume_complaint(
    complaint_id: int, warden_id: int, approved: bool = True
) -> dict[str, Any]:
    """Resume a paused sensitive complaint LangGraph thread after warden approval."""
    row = fetch_complaint(complaint_id)
    if not row:
        raise ValueError(f"Complaint {complaint_id} not found")

    thread_id = row["langgraph_thread_id"] or f"complaint-{complaint_id}"
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = complaint_graph.get_state(config)

    if snapshot and snapshot.next:
        return complaint_graph.invoke(
            Command(resume={"approved": approved, "warden_id": warden_id}),
            config=config,
        )

    # Defensive fallback if process restarted without persistent sqlite checkpoint
    if approved:
        state: ComplaintState = {
            "complaint_id": complaint_id,
            "student_id": int(row["student_id"]),
            "description": row["description"],
            "category": row.get("category") or "Safety",
            "priority": row.get("priority") or "High",
            "summary": row.get("summary") or row["description"][:140],
            "is_sensitive": True,
            "human_approved": True,
            "approved_by": warden_id,
            "langgraph_thread_id": thread_id,
            "action_mode": "intake",
        }
        log_complaint_action(
            complaint_id=complaint_id,
            actor=f"warden:{warden_id}",
            action="Warden Approved",
            details="Sensitive complaint approved for department routing.",
        )
        return decision_and_routing_node(state)

    mark_complaint_rejected(complaint_id, warden_id)
    return {"status": "Resolved", "human_approved": False}


def run_escalation_monitor(complaint_id: int) -> dict[str, Any]:
    """Invoke the LangGraph Monitor & Escalate node on an existing complaint."""
    row = fetch_complaint(complaint_id)
    if not row:
        raise ValueError(f"Complaint {complaint_id} not found")

    base_thread = row["langgraph_thread_id"] or f"complaint-{complaint_id}"
    config = {"configurable": {"thread_id": f"{base_thread}:monitor"}}
    state: ComplaintState = {
        "complaint_id": complaint_id,
        "student_id": int(row["student_id"]),
        "description": row["description"],
        "langgraph_thread_id": base_thread,
        "action_mode": "monitor",
    }
    return complaint_graph.invoke(state, config=config)
