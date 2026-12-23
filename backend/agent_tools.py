"""Tools and LLM/DB operations used by LangGraph workflow nodes."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from backend.agent_state import ClassificationOutput
from backend.config import get_settings
from backend.db import db

logger = logging.getLogger("hostel_complaints.agent_tools")

DEPARTMENT_MAP: dict[str, str] = {
    "Plumbing": "Plumbing & Water Supply Department",
    "Electrical": "Electrical Maintenance Department",
    "Mess": "Mess & Catering Committee",
    "Wi-Fi": "IT & Network Operations",
    "Housekeeping": "Housekeeping & Sanitation Team",
    "Safety": "Campus Security & Chief Warden Office",
}

PRIORITY_SLA_HOURS: dict[str, int] = {
    "High": 4,
    "Medium": 24,
    "Low": 48,
}

SENSITIVE_KEYWORDS = (
    "harass",
    "harassment",
    "ragging",
    "bully",
    "bullying",
    "assault",
    "threat",
    "threatening",
    "stalk",
    "stalking",
    "medical",
    "emergency",
    "ambulance",
    "bleeding",
    "unconscious",
    "fainted",
    "chest pain",
    "suicide",
    "self-harm",
    "fire",
    "smoke",
    "gas leak",
    "intruder",
    "weapon",
    "unsafe",
    "security threat",
    "abuse",
    "molest",
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def parse_datetime(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, str):
        cleaned = value.strip().replace("Z", "")
        for fmt in (
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
        ):
            try:
                return datetime.strptime(cleaned, fmt)
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(cleaned).replace(tzinfo=None)
        except ValueError:
            return None
    return None


def _heuristic_classify(description: str) -> dict[str, Any]:
    """Deterministic fallback classifier when no LLM API key is configured."""
    text = description.lower()

    is_sensitive = any(kw in text for kw in SENSITIVE_KEYWORDS)

    if is_sensitive or any(w in text for w in ("security", "guard", "cctv", "lock broken", "stranger")):
        category = "Safety"
    elif any(
        w in text
        for w in (
            "water",
            "pipe",
            "tap",
            "leak",
            "flush",
            "toilet",
            "bathroom",
            "washroom",
            "drain",
            "plumb",
            "geyser",
            "shower",
        )
    ):
        category = "Plumbing"
    elif any(
        w in text
        for w in (
            "electric",
            "power",
            "light",
            "fan",
            "socket",
            "switch",
            "spark",
            "short circuit",
            "ac ",
            "air conditioner",
            "outage",
            "blackout",
            "wiring",
        )
    ):
        category = "Electrical"
    elif any(
        w in text
        for w in (
            "mess",
            "food",
            "breakfast",
            "lunch",
            "dinner",
            "canteen",
            "kitchen",
            "hygiene",
            "stale",
            "cockroach",
            "meal",
        )
    ):
        category = "Mess"
    elif any(
        w in text
        for w in (
            "wi-fi",
            "wifi",
            "internet",
            "network",
            "router",
            "lan",
            "bandwidth",
            "connectivity",
        )
    ):
        category = "Wi-Fi"
    else:
        category = "Housekeeping"

    if is_sensitive or any(
        w in text
        for w in (
            "no water",
            "without water",
            "no power",
            "no electricity",
            "spark",
            "short circuit",
            "flood",
            "urgent",
            "immediately",
            "emergency",
            "severe",
            "broken lock",
            "food poisoning",
        )
    ):
        priority = "High"
    elif any(
        w in text
        for w in ("slow", "minor", "flickering", "dust", "smell", "request", "noise")
    ):
        priority = "Low"
    else:
        priority = "Medium"

    clean_desc = re.sub(r"\s+", " ", description).strip()
    summary = clean_desc[:140] + ("..." if len(clean_desc) > 140 else "")
    return {
        "category": category,
        "priority": priority,
        "summary": summary,
        "is_sensitive": is_sensitive,
    }


def _normalize_classification(raw: dict[str, Any], description: str) -> dict[str, Any]:
    valid_categories = set(DEPARTMENT_MAP.keys())
    valid_priorities = {"Low", "Medium", "High"}

    category = raw.get("category", "Housekeeping")
    if category not in valid_categories:
        category = "Housekeeping"

    priority = raw.get("priority", "Medium")
    if priority not in valid_priorities:
        priority = "Medium"

    summary = str(raw.get("summary") or description[:140]).strip()
    is_sensitive = bool(raw.get("is_sensitive", False))

    # Safety guard: ensure clear sensitive keywords are never missed
    if any(kw in description.lower() for kw in SENSITIVE_KEYWORDS):
        is_sensitive = True
        priority = "High"

    return {
        "category": category,
        "priority": priority,
        "summary": summary,
        "is_sensitive": is_sensitive,
    }


def classify_complaint_with_llm(description: str) -> dict[str, Any]:
    """Classify a hostel complaint via Gemini or OpenAI with structured JSON output."""
    cfg = get_settings()
    prompt = (
        "You are an AI triage agent for a university hostel complaint management system.\n"
        "Analyze the student complaint below and output JSON with:\n"
        "- category: one of [Plumbing, Electrical, Mess, Wi-Fi, Housekeeping, Safety]\n"
        "- priority: one of [Low, Medium, High] (no water/electricity/safety/emergency => High)\n"
        "- summary: concise 1-sentence summary\n"
        "- is_sensitive: true ONLY if it involves harassment, ragging, assault, "
        "medical emergency, self-harm, or serious safety threats.\n\n"
        f"Complaint: {description}"
    )

    if cfg.llm_provider == "gemini" and cfg.gemini_api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=cfg.gemini_api_key)
            response = client.models.generate_content(
                model=cfg.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ClassificationOutput,
                    temperature=0.0,
                ),
            )
            data = json.loads(response.text)
            return _normalize_classification(data, description)
        except Exception as exc:
            logger.warning("Gemini classification failed (%s); falling back.", exc)

    if cfg.llm_provider == "openai" and cfg.openai_api_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=cfg.openai_api_key)
            completion = client.chat.completions.create(
                model=cfg.openai_model,
                temperature=0.0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Return strictly a JSON object with keys: "
                            "category, priority, summary, is_sensitive."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
            )
            content = completion.choices[0].message.content or "{}"
            data = json.loads(content)
            return _normalize_classification(data, description)
        except Exception as exc:
            logger.warning("OpenAI classification failed (%s); falling back.", exc)

    return _heuristic_classify(description)


def log_complaint_action(
    complaint_id: int, actor: str, action: str, details: str = ""
) -> int:
    return db.execute(
        """
        INSERT INTO complaint_logs (complaint_id, actor, action, details)
        VALUES (%s, %s, %s, %s)
        """,
        (complaint_id, actor, action, details),
    )


def fetch_complaint(complaint_id: int) -> Optional[dict[str, Any]]:
    return db.fetch_one(
        """
        SELECT c.*, u.name AS student_name, u.email AS student_email,
               u.hostel_block, u.room_number,
               w.name AS assigned_worker_name, w.email AS assigned_worker_email
        FROM complaints c
        JOIN users u ON u.id = c.student_id
        LEFT JOIN users w ON w.id = c.assigned_worker_id
        WHERE c.id = %s
        """,
        (complaint_id,),
    )


def select_least_loaded_worker(department: str) -> Optional[dict[str, Any]]:
    """Pick the maintenance staff member in `department` with fewest active complaints."""
    rows = db.fetch_all(
        """
        SELECT u.id, u.name, u.email, u.department,
               COUNT(c.id) AS active_count
        FROM users u
        LEFT JOIN complaints c
               ON c.assigned_worker_id = u.id
              AND c.status IN ('Assigned', 'In Progress')
        WHERE u.role = 'staff'
          AND (u.department = %s OR u.hostel_block = %s)
        GROUP BY u.id, u.name, u.email, u.department
        ORDER BY active_count ASC, u.id ASC
        LIMIT 1
        """,
        (department, department),
    )
    return rows[0] if rows else None


def save_classification(
    complaint_id: int,
    category: str,
    priority: str,
    summary: str,
    is_sensitive: bool,
) -> None:
    db.execute(
        """
        UPDATE complaints
        SET category = %s,
            priority = %s,
            summary = %s,
            is_sensitive = %s,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
        """,
        (category, priority, summary, int(is_sensitive), complaint_id),
    )


def set_status_awaiting_approval(complaint_id: int) -> None:
    db.execute(
        """
        UPDATE complaints
        SET status = 'Awaiting Warden Approval',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
        """,
        (complaint_id,),
    )


def assign_complaint(
    complaint_id: int,
    department: str,
    deadline_at: datetime,
    human_approved: bool,
    approved_by: Optional[int],
    assigned_worker_id: Optional[int] = None,
) -> None:
    deadline_str = deadline_at.strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        """
        UPDATE complaints
        SET assigned_department = %s,
            assigned_worker_id = %s,
            deadline_at = %s,
            status = 'Assigned',
            human_approved = %s,
            approved_by = %s,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
        """,
        (
            department,
            assigned_worker_id,
            deadline_str,
            int(human_approved),
            approved_by,
            complaint_id,
        ),
    )


def mark_complaint_rejected(complaint_id: int, warden_id: Optional[int]) -> None:
    db.execute(
        """
        UPDATE complaints
        SET status = 'Resolved',
            human_approved = 0,
            approved_by = %s,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
        """,
        (warden_id, complaint_id),
    )


def escalate_complaint_record(complaint_id: int) -> None:
    db.execute(
        """
        UPDATE complaints
        SET status = 'Escalated',
            escalated_to_warden = 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
        """,
        (complaint_id,),
    )


def compute_deadline(priority: str, base_time: Optional[datetime] = None) -> datetime:
    hours = PRIORITY_SLA_HOURS.get(priority, 24)
    now = base_time or utc_now()
    return now + timedelta(hours=hours)
