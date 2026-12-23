"""State definitions and structured classification schema for the LangGraph workflow."""

from __future__ import annotations

from typing import Literal, Optional, TypedDict

from pydantic import BaseModel, Field

CategoryType = Literal[
    "Plumbing",
    "Electrical",
    "Mess",
    "Wi-Fi",
    "Housekeeping",
    "Safety",
]
PriorityType = Literal["Low", "Medium", "High"]


class ClassificationOutput(BaseModel):
    """Structured JSON schema returned by the LLM classifier."""

    category: CategoryType = Field(
        description="Complaint category among Plumbing, Electrical, Mess, Wi-Fi, Housekeeping, Safety"
    )
    priority: PriorityType = Field(
        description="Urgency level: Low, Medium, or High"
    )
    summary: str = Field(
        description="Concise 1-sentence summary of the complaint"
    )
    is_sensitive: bool = Field(
        description=(
            "True if the complaint involves harassment, ragging, assault, "
            "medical emergencies, self-harm, or immediate safety threats"
        )
    )


class ComplaintState(TypedDict, total=False):
    """Persistent state flowing through the LangGraph StateGraph."""

    complaint_id: int
    student_id: int
    description: str
    source: str
    langgraph_thread_id: str
    action_mode: Literal["intake", "monitor"]

    # Classification fields
    category: str
    priority: str
    summary: str
    is_sensitive: bool

    # Human-in-the-loop approval fields
    human_approved: bool
    approved_by: Optional[int]

    # Routing & escalation fields
    assigned_department: str
    assigned_worker_id: Optional[int]
    assigned_worker_name: Optional[str]
    status: str
    deadline_at: Optional[str]
    escalated_to_warden: bool
    decision_notes: str
