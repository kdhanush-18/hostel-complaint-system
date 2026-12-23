"""End-to-end tests covering auth, LangGraph triage, escalation, and HITL approval."""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


@pytest.fixture(scope="module")
def test_app():
    """Configure an isolated SQLite DB + checkpoint DB (unless MYSQL_TEST=1)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        if os.getenv("MYSQL_TEST") != "1":
            os.environ["DB_BACKEND"] = "sqlite"
            os.environ["SQLITE_DB_PATH"] = str(tmp_path / "test_hostel.db")
        os.environ["LANGGRAPH_CHECKPOINT_DB"] = str(tmp_path / "test_checkpoints.db")
        os.environ["LLM_PROVIDER"] = os.getenv("LLM_PROVIDER", "mock")
        os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-for-e2e"
        os.environ["WARDEN_INVITE_CODE"] = "test-warden-invite-secret"
        os.environ["WEBHOOK_SECRET"] = "test-webhook-secret"

        # Rebuild graph with the isolated checkpoint DB before importing app
        import backend.agent as agent_mod
        from backend.db import db
        from db.seed import seed_database

        agent_mod.complaint_graph = agent_mod.build_complaint_graph()
        db.init_schema()
        seed_database()

        from backend.main import app, check_and_escalate_overdue_complaints

        with TestClient(app) as client:
            yield client, db, check_and_escalate_overdue_complaints

        agent_mod.close_checkpointer()


def _login(client: TestClient, email: str, password: str) -> dict:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_e2e_water_complaint_classification_and_rbac(test_app):
    client, _, _ = test_app

    # 1. Student login
    student_auth = _login(client, "student@hostel.edu", "StudentPassword123!")
    assert student_auth["user"]["role"] == "student"
    student_headers = {"Authorization": f"Bearer {student_auth['access_token']}"}

    # 2. Submit water complaint
    resp = client.post(
        "/complaints",
        headers=student_headers,
        json={"description": "There is no water in my hostel bathroom."},
    )
    assert resp.status_code == 201, resp.text
    complaint = resp.json()

    assert complaint["category"] == "Plumbing"
    assert complaint["priority"] == "High"
    assert complaint["is_sensitive"] is False
    assert complaint["status"] == "Assigned"
    assert complaint["assigned_department"] == "Plumbing & Water Supply Department"
    assert complaint["assigned_worker_id"] is not None
    assert complaint["assigned_worker_name"] == "Ramesh Yadav"
    assert complaint["deadline_at"] is not None
    assert complaint["langgraph_thread_id"] is not None

    # 3. Verify RBAC: student cannot approve or update status
    forbidden_approve = client.post(
        f"/complaints/{complaint['id']}/approve", headers=student_headers
    )
    assert forbidden_approve.status_code == 403

    forbidden_status = client.patch(
        f"/complaints/{complaint['id']}/status",
        headers=student_headers,
        json={"status": "Resolved"},
    )
    assert forbidden_status.status_code == 403

    # 4. Student can view own complaints & audit logs
    mine = client.get("/complaints", headers=student_headers)
    assert mine.status_code == 200
    assert any(c["id"] == complaint["id"] for c in mine.json())

    logs_resp = client.get(f"/complaints/{complaint['id']}/logs", headers=student_headers)
    assert logs_resp.status_code == 200
    actions = [entry["action"] for entry in logs_resp.json()]
    assert "Submitted" in actions
    assert "Classified" in actions
    assert "Assigned" in actions


def test_e2e_missed_deadline_auto_escalation(test_app):
    client, db, escalate_job = test_app

    student_auth = _login(client, "student@hostel.edu", "StudentPassword123!")
    student_headers = {"Authorization": f"Bearer {student_auth['access_token']}"}

    resp = client.post(
        "/complaints",
        headers=student_headers,
        json={"description": "Wi-Fi router in Block A second floor keeps disconnecting."},
    )
    assert resp.status_code == 201, resp.text
    complaint = resp.json()
    assert complaint["status"] == "Assigned"

    # Simulate a missed SLA deadline by backdating deadline_at in DB
    past_deadline = (
        datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=2)
    ).strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        "UPDATE complaints SET deadline_at = %s WHERE id = %s",
        (past_deadline, complaint["id"]),
    )

    escalated_count = escalate_job()
    assert escalated_count >= 1

    warden_auth = _login(client, "warden@hostel.edu", "WardenPassword123!")
    warden_headers = {"Authorization": f"Bearer {warden_auth['access_token']}"}

    updated = client.get(f"/complaints/{complaint['id']}", headers=warden_headers).json()
    assert updated["status"] == "Escalated"
    assert updated["escalated_to_warden"] is True

    logs = client.get(f"/complaints/{complaint['id']}/logs", headers=warden_headers).json()
    assert any(entry["action"] == "Escalated" for entry in logs)


def test_e2e_sensitive_complaint_hitl_pause_and_warden_approve(test_app):
    client, _, _ = test_app

    student_auth = _login(client, "student@hostel.edu", "StudentPassword123!")
    student_headers = {"Authorization": f"Bearer {student_auth['access_token']}"}

    # Submit sensitive safety / ragging complaint
    resp = client.post(
        "/complaints",
        headers=student_headers,
        json={
            "description": (
                "Senior students are ragging and threatening freshers in the corridor tonight."
            )
        },
    )
    assert resp.status_code == 201, resp.text
    complaint = resp.json()

    # Workflow must pause at Human-in-the-Loop Gate
    assert complaint["is_sensitive"] is True
    assert complaint["human_approved"] is False
    assert complaint["status"] == "Awaiting Warden Approval"
    assert complaint["assigned_department"] is None

    # Warden logs in and approves via POST /complaints/{id}/approve
    warden_auth = _login(client, "warden@hostel.edu", "WardenPassword123!")
    warden_headers = {"Authorization": f"Bearer {warden_auth['access_token']}"}

    approve_resp = client.post(
        f"/complaints/{complaint['id']}/approve",
        headers=warden_headers,
        json={"approved": True},
    )
    assert approve_resp.status_code == 200, approve_resp.text
    resumed = approve_resp.json()

    assert resumed["human_approved"] is True
    assert resumed["status"] == "Assigned"
    assert resumed["assigned_department"] == "Campus Security & Chief Warden Office"
    assert resumed["assigned_worker_name"] == "Inspector Rajesh Singh"
    assert resumed["deadline_at"] is not None

    # Verify audit logs capture the full HITL lifecycle without duplicates
    logs = client.get(f"/complaints/{complaint['id']}/logs", headers=warden_headers).json()
    actions = [entry["action"] for entry in logs]
    assert actions.count("Awaiting Warden Approval") == 1
    assert "Warden Approved" in actions
    assert "Assigned" in actions

    # Verify static frontend pages are served cleanly
    for page in ("/login.html", "/student_dashboard.html", "/warden_dashboard.html", "/styles.css", "/app.js", "/bg3d.js"):
        page_resp = client.get(page)
        assert page_resp.status_code == 200, f"Failed to serve {page}"

    # Warden resolves the complaint
    resolve_resp = client.patch(
        f"/complaints/{complaint['id']}/status",
        headers=warden_headers,
        json={"status": "Resolved", "notes": "Security team intervened and resolved."},
    )
    assert resolve_resp.status_code == 200
    assert resolve_resp.json()["status"] == "Resolved"

    # Verify KPI summary stats
    stats_resp = client.get("/complaints/stats", headers=warden_headers)
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total"] >= 3
    assert stats["escalated"] >= 1
    assert stats["resolved"] >= 1


def test_e2e_warden_invite_and_webhook_security(test_app):
    client, _, _ = test_app

    # 1. Warden registration without/with invalid invite code is blocked (403)
    bad_warden = client.post(
        "/auth/register",
        json={
            "name": "Fake Warden",
            "email": "fake.warden@hostel.edu",
            "password": "Password123!",
            "role": "warden",
            "invite_code": "wrong-code",
        },
    )
    assert bad_warden.status_code == 403

    # 2. Warden registration with valid invite code succeeds (201)
    good_warden = client.post(
        "/auth/register",
        json={
            "name": "Assistant Warden",
            "email": "assistant.warden@hostel.edu",
            "password": "Password123!",
            "role": "warden",
            "invite_code": "test-warden-invite-secret",
        },
    )
    assert good_warden.status_code == 201, good_warden.text
    assert good_warden.json()["user"]["role"] == "warden"

    # 3. Spoofed Telegram webhook without X-Webhook-Secret is rejected (401)
    spoofed = client.post(
        "/complaints",
        json={
            "description": "Mess drinking water filter is broken.",
            "source": "telegram",
            "student_email": "student@hostel.edu",
        },
    )
    assert spoofed.status_code == 401

    # 4. Authenticated webhook with valid X-Webhook-Secret succeeds (201)
    valid_webhook = client.post(
        "/complaints",
        headers={"X-Webhook-Secret": "test-webhook-secret"},
        json={
            "description": "Mess drinking water filter is broken.",
            "source": "telegram",
            "student_email": "student@hostel.edu",
        },
    )
    assert valid_webhook.status_code == 201, valid_webhook.text
    assert valid_webhook.json()["source"] == "telegram"
    assert valid_webhook.json()["status"] == "Assigned"


def test_e2e_instant_warden_alert_and_least_loaded_worker(test_app):
    client, db, _ = test_app
    from backend.auth import hash_password

    # Add a second Plumbing staff worker with 0 active tickets
    second_plumber_id = db.execute(
        """
        INSERT INTO users (name, email, password_hash, role, department, hostel_block, room_number)
        VALUES (%s, %s, %s, 'staff', %s, %s, %s)
        """,
        (
            "Vikram Plumber",
            "plumbing2.staff@hostel.edu",
            hash_password("StaffPassword123!"),
            "Plumbing & Water Supply Department",
            "Plumbing & Water Supply Department",
            "STAFF-PLUMB-2",
        ),
    )

    student_auth = _login(client, "student@hostel.edu", "StudentPassword123!")
    student_headers = {"Authorization": f"Bearer {student_auth['access_token']}"}
    warden_auth = _login(client, "warden@hostel.edu", "WardenPassword123!")
    warden_headers = {"Authorization": f"Bearer {warden_auth['access_token']}"}

    # Clear prior unread notifications to test instant notification cleanly
    client.post("/notifications/read-all", headers=warden_headers)

    # Submit another Plumbing complaint; Ramesh Yadav already has >=1 active Plumbing ticket,
    # so least-loaded assignment must pick Vikram Plumber (0 active tickets).
    resp = client.post(
        "/complaints",
        headers=student_headers,
        json={"description": "Tap leaking continuously in Block A bathroom."},
    )
    assert resp.status_code == 201, resp.text
    created = resp.json()
    assert created["category"] == "Plumbing"
    assert created["assigned_worker_id"] == second_plumber_id
    assert created["assigned_worker_name"] == "Vikram Plumber"

    # Warden immediately has an unread notification for this newly registered complaint
    notifs = client.get("/notifications", headers=warden_headers).json()
    matching = [
        n for n in notifs
        if n["complaint_id"] == created["id"] and not n["is_read"]
    ]
    assert len(matching) >= 1
    assert f"New Complaint #{created['id']} Registered" in matching[0]["title"]

    # Mark that notification as read
    read_resp = client.patch(
        f"/notifications/{matching[0]['id']}/read",
        headers=warden_headers,
    )
    assert read_resp.status_code == 200
    assert read_resp.json()["is_read"] is True

    # Student cannot trigger demo escalation (403)
    forbidden_demo = client.post("/demo/trigger-escalation", headers=student_headers)
    assert forbidden_demo.status_code == 403

    # Warden can trigger demo overdue escalation on an active ticket
    demo_esc = client.post(
        "/demo/trigger-escalation",
        headers=warden_headers,
        json={"complaint_id": created["id"]},
    )
    assert demo_esc.status_code == 200, demo_esc.text
    assert demo_esc.json()["status"] == "Escalated"
    assert demo_esc.json()["escalated_to_warden"] is True

    # SSE endpoint rejects invalid JWT
    bad_sse = client.get("/events?token=invalid-jwt-token")
    assert bad_sse.status_code == 401
