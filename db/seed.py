"""Seed script to initialize schema and populate sample accounts and demo records."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.auth import hash_password
from backend.db import db

SAMPLE_USERS = [
    {
        "name": "Aarav Sharma",
        "email": "student@hostel.edu",
        "password": "StudentPassword123!",
        "role": "student",
        "department": None,
        "hostel_block": "Block A",
        "room_number": "A-104",
        "phone": "+919876543210",
        "telegram_chat_id": "tg_student_104",
    },
    {
        "name": "Priya Nair",
        "email": "priya.nair@hostel.edu",
        "password": "StudentPassword123!",
        "role": "student",
        "department": None,
        "hostel_block": "Block B",
        "room_number": "B-204",
        "phone": "+919876543211",
        "telegram_chat_id": "tg_student_204",
    },
    {
        "name": "Rohan Verma",
        "email": "rohan.verma@hostel.edu",
        "password": "StudentPassword123!",
        "role": "student",
        "department": None,
        "hostel_block": "Block C",
        "room_number": "C-312",
        "phone": "+919876543212",
        "telegram_chat_id": "tg_student_312",
    },
    {
        "name": "Sneha Kulkarni",
        "email": "sneha.k@hostel.edu",
        "password": "StudentPassword123!",
        "role": "student",
        "department": None,
        "hostel_block": "Block A",
        "room_number": "A-110",
        "phone": "+919876543213",
        "telegram_chat_id": None,
    },
    {
        "name": "Kabir Mehta",
        "email": "kabir.mehta@hostel.edu",
        "password": "StudentPassword123!",
        "role": "student",
        "department": None,
        "hostel_block": "Block C",
        "room_number": "C-208",
        "phone": "+919876543214",
        "telegram_chat_id": None,
    },
    {
        "name": "Dr. Meera Nair (Chief Warden)",
        "email": "warden@hostel.edu",
        "password": "WardenPassword123!",
        "role": "warden",
        "department": "Hostel Administration",
        "hostel_block": "Admin Block",
        "room_number": "W-101",
        "phone": "+919876500001",
        "telegram_chat_id": "tg_chief_warden",
    },
    {
        "name": "Prof. Vikram Rao (Block B Warden)",
        "email": "blockb.warden@hostel.edu",
        "password": "WardenPassword123!",
        "role": "warden",
        "department": "Hostel Administration",
        "hostel_block": "Block B",
        "room_number": "W-B01",
        "phone": "+919876500002",
        "telegram_chat_id": "tg_blockb_warden",
    },
    # Maintenance Staff (1+ per department across all 6 complaint categories)
    {
        "name": "Ramesh Yadav",
        "email": "plumbing.staff@hostel.edu",
        "password": "StaffPassword123!",
        "role": "staff",
        "department": "Plumbing & Water Supply Department",
        "hostel_block": "Plumbing & Water Supply Department",
        "room_number": "STAFF-PLUMB",
        "phone": "+919876511001",
        "telegram_chat_id": None,
    },
    {
        "name": "Suresh Patel",
        "email": "electrical.staff@hostel.edu",
        "password": "StaffPassword123!",
        "role": "staff",
        "department": "Electrical Maintenance Department",
        "hostel_block": "Electrical Maintenance Department",
        "room_number": "STAFF-ELEC",
        "phone": "+919876511002",
        "telegram_chat_id": None,
    },
    {
        "name": "Anita Deshmukh",
        "email": "mess.staff@hostel.edu",
        "password": "StaffPassword123!",
        "role": "staff",
        "department": "Mess & Catering Committee",
        "hostel_block": "Mess & Catering Committee",
        "room_number": "STAFF-MESS",
        "phone": "+919876511003",
        "telegram_chat_id": None,
    },
    {
        "name": "Karthik Iyer",
        "email": "wifi.staff@hostel.edu",
        "password": "StaffPassword123!",
        "role": "staff",
        "department": "IT & Network Operations",
        "hostel_block": "IT & Network Operations",
        "room_number": "STAFF-WIFI",
        "phone": "+919876511004",
        "telegram_chat_id": None,
    },
    {
        "name": "Lakshmi Devi",
        "email": "housekeeping.staff@hostel.edu",
        "password": "StaffPassword123!",
        "role": "staff",
        "department": "Housekeeping & Sanitation Team",
        "hostel_block": "Housekeeping & Sanitation Team",
        "room_number": "STAFF-HK",
        "phone": "+919876511005",
        "telegram_chat_id": None,
    },
    {
        "name": "Inspector Rajesh Singh",
        "email": "safety.staff@hostel.edu",
        "password": "StaffPassword123!",
        "role": "staff",
        "department": "Campus Security & Chief Warden Office",
        "hostel_block": "Campus Security & Chief Warden Office",
        "room_number": "STAFF-SEC",
        "phone": "+919876511006",
        "telegram_chat_id": None,
    },
]


def _ts(offset_hours: float = 0.0) -> str:
    dt = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=offset_hours)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _insert_users(users: list[dict]) -> None:
    for user in users:
        existing = db.fetch_one(
            "SELECT id, email, role, department FROM users WHERE email = %s",
            (user["email"],),
        )
        if existing:
            if user["department"] and not existing.get("department"):
                db.execute(
                    "UPDATE users SET department = %s WHERE id = %s",
                    (user["department"], existing["id"]),
                )
            print(f"[seed] User already exists: {existing['email']} ({existing['role']})")
            continue
        user_id = db.execute(
            """
            INSERT INTO users
                (name, email, password_hash, role, department, hostel_block, room_number, phone, telegram_chat_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user["name"],
                user["email"],
                hash_password(user["password"]),
                user["role"],
                user["department"],
                user["hostel_block"],
                user["room_number"],
                user["phone"],
                user["telegram_chat_id"],
            ),
        )
        print(
            f"[seed] Created {user['role']} account: {user['email']} "
            f"(id={user_id}, dept={user['department'] or '-'})"
        )


def seed_database() -> None:
    """Initialize tables and insert core student, warden, and 1 staff per department."""
    db.init_schema()
    core_emails = {"student@hostel.edu", "warden@hostel.edu"}
    core_users = [
        u for u in SAMPLE_USERS if u["email"] in core_emails or u["role"] == "staff"
    ]
    _insert_users(core_users)


def seed_demo_dataset() -> None:
    """Populate full demo dataset (13 users, 13 complaints with assigned workers, logs, alerts)."""
    db.init_schema()
    _insert_users(SAMPLE_USERS)

    user_ids = {
        row["email"]: int(row["id"])
        for row in db.fetch_all("SELECT id, email FROM users")
    }
    s1 = user_ids["student@hostel.edu"]
    s2 = user_ids["priya.nair@hostel.edu"]
    s3 = user_ids["rohan.verma@hostel.edu"]
    s4 = user_ids["sneha.k@hostel.edu"]
    s5 = user_ids["kabir.mehta@hostel.edu"]
    w1 = user_ids["warden@hostel.edu"]

    st_plumb = user_ids["plumbing.staff@hostel.edu"]
    st_elec = user_ids["electrical.staff@hostel.edu"]
    st_mess = user_ids["mess.staff@hostel.edu"]
    st_wifi = user_ids["wifi.staff@hostel.edu"]
    st_hk = user_ids["housekeeping.staff@hostel.edu"]
    st_sec = user_ids["safety.staff@hostel.edu"]

    demo_complaints = [
        (
            s1, "No water in Block A bathroom",
            "There is no water in my hostel bathroom since morning.",
            "web", "Plumbing", "High",
            "Complete water supply outage in Block A Room A-104 bathroom since morning.",
            0, 1, None, "Plumbing & Water Supply Department", st_plumb, "Assigned", 0, _ts(4), "complaint-seed-001",
            [("Student", "Submitted", "Submitted via web by Aarav Sharma (A-104)."),
             ("LangGraph_Agent", "Classified", "Category=Plumbing, Priority=High, Sensitive=False"),
             ("LangGraph_Agent", "Assigned", "Assigned to Ramesh Yadav (Plumbing & Water Supply Department, 4h SLA).")],
        ),
        (
            s2, "Power failure & sparking switchboard",
            "Complete power failure and sparking switchboard in Block B Room 204.",
            "whatsapp", "Electrical", "High",
            "Hazardous sparking switchboard and complete power blackout in Block B Room 204.",
            0, 1, None, "Electrical Maintenance Department", st_elec, "Escalated", 1, _ts(-3), "complaint-seed-002",
            [("Student", "Submitted", "Submitted via whatsapp by Priya Nair (B-204)."),
             ("LangGraph_Agent", "Classified", "Category=Electrical, Priority=High, Sensitive=False"),
             ("LangGraph_Agent", "Assigned", "Assigned to Suresh Patel (Electrical Maintenance Department, 4h SLA)."),
             ("LangGraph_Agent", "Escalated", "SLA deadline missed; urgent alert sent to Warden.")],
        ),
        (
            s1, "Frequent Wi-Fi disconnections on Block A 2nd floor",
            "Wi-Fi router on Block A 2nd floor disconnects every 10 minutes.",
            "web", "Wi-Fi", "Medium",
            "Block A 2nd floor Wi-Fi access point drops connections every 10 minutes.",
            0, 1, None, "IT & Network Operations", st_wifi, "In Progress", 0, _ts(18), "complaint-seed-003",
            [("Student", "Submitted", "Submitted via web by Aarav Sharma (A-104)."),
             ("LangGraph_Agent", "Classified", "Category=Wi-Fi, Priority=Medium, Sensitive=False"),
             ("LangGraph_Agent", "Assigned", "Assigned to Karthik Iyer (IT & Network Operations, 24h SLA)."),
             ("Maintenance_Staff", "Status -> In Progress", "Karthik Iyer inspecting Block A 2nd floor AP.")],
        ),
        (
            s4, "Leaking drinking water cooler near mess hall",
            "Drinking water cooler near the mess hall is leaking and smells.",
            "telegram", "Mess", "Medium",
            "Water cooler near main mess hall has active leakage and foul odor.",
            0, 1, None, "Mess & Catering Committee", st_mess, "Assigned", 0, _ts(22), "complaint-seed-004",
            [("Student", "Submitted", "Submitted via telegram by Sneha Kulkarni (A-110)."),
             ("LangGraph_Agent", "Classified", "Category=Mess, Priority=Medium, Sensitive=False"),
             ("LangGraph_Agent", "Assigned", "Assigned to Anita Deshmukh (Mess & Catering Committee, 24h SLA).")],
        ),
        (
            s4, "Corridor lights and dustbins near Room 110",
            "Corridor lights and dustbins near Room 110 need cleaning.",
            "web", "Housekeeping", "Low",
            "Dusty corridor fixtures and overflowing dustbins outside Block A Room 110.",
            0, 1, None, "Housekeeping & Sanitation Team", st_hk, "Resolved", 0, _ts(36), "complaint-seed-005",
            [("Student", "Submitted", "Submitted via web by Sneha Kulkarni (A-110)."),
             ("LangGraph_Agent", "Classified", "Category=Housekeeping, Priority=Low, Sensitive=False"),
             ("LangGraph_Agent", "Assigned", "Assigned to Lakshmi Devi (Housekeeping & Sanitation Team, 48h SLA)."),
             ("Warden", "Status -> Resolved", "Corridor lights cleaned and dustbins cleared.")],
        ),
        (
            s3, "Harassment near Block C staircase",
            "Senior students are harassing first-year residents near the Block C staircase.",
            "web", "Safety", "High",
            "Sensitive report of senior students harassing first-year residents at Block C staircase.",
            1, 0, None, None, None, "Awaiting Warden Approval", 0, None, "complaint-seed-006",
            [("Student", "Submitted", "Submitted via web by Rohan Verma (C-312)."),
             ("LangGraph_Agent", "Classified", "Category=Safety, Priority=High, Sensitive=True"),
             ("LangGraph_Agent", "Awaiting Warden Approval", "Paused at Human-in-the-Loop gate; Warden alerted.")],
        ),
        (
            s5, "Urgent medical transport needed for roommate",
            "Roommate has a high fever and needs urgent medical transport.",
            "telegram", "Safety", "High",
            "Medical emergency: student in Block C Room 208 has high fever requiring urgent transport.",
            1, 0, None, None, None, "Awaiting Warden Approval", 0, None, "complaint-seed-007",
            [("Student", "Submitted", "Submitted via telegram by Kabir Mehta (C-208)."),
             ("LangGraph_Agent", "Classified", "Category=Safety, Priority=High, Sensitive=True"),
             ("LangGraph_Agent", "Awaiting Warden Approval", "Medical emergency paused at HITL gate; Chief Warden notified.")],
        ),
        (
            s3, "Wobbling ceiling fan in Block C Room 312",
            "Ceiling fan in Block C Room 312 makes a loud grinding noise and wobbles.",
            "web", "Electrical", "Medium",
            "Ceiling fan bearing issue causing loud grinding noise and wobbling in Room C-312.",
            0, 1, None, "Electrical Maintenance Department", st_elec, "Assigned", 0, _ts(20), "complaint-seed-008",
            [("Student", "Submitted", "Submitted via web by Rohan Verma (C-312)."),
             ("LangGraph_Agent", "Assigned", "Assigned to Suresh Patel (Electrical Maintenance Department, 24h SLA).")],
        ),
        (
            s4, "Choked washbasin drain overflowing",
            "Choked washbasin drain overflowing onto bathroom floor in Block A Room 110.",
            "web", "Plumbing", "Medium",
            "Blocked washbasin drain causing greywater overflow in Block A Room 110.",
            0, 1, None, "Plumbing & Water Supply Department", st_plumb, "Escalated", 1, _ts(-5), "complaint-seed-009",
            [("Student", "Submitted", "Submitted via web by Sneha Kulkarni (A-110)."),
             ("LangGraph_Agent", "Assigned", "Assigned to Ramesh Yadav (Plumbing & Water Supply Department, 24h SLA)."),
             ("LangGraph_Agent", "Escalated", "24h SLA deadline exceeded; escalated to Warden.")],
        ),
        (
            s2, "Late-night noise & trash outside Block B common room",
            "Late-night noise and uncollected trash bags outside Block B common room.",
            "web", "Housekeeping", "Low",
            "Uncollected garbage bags and late-night disturbance near Block B common room.",
            0, 0, None, None, None, "Submitted", 0, None, "complaint-seed-010",
            [("Student", "Submitted", "Submitted via web by Priya Nair (B-204).")],
        ),
        (
            s5, "Spoiled food served in dinner mess",
            "Spoiled paneer curry served in dinner mess causing stomach upset among students.",
            "whatsapp", "Mess", "High",
            "Suspected food quality issue with spoiled paneer curry at dinner mess.",
            0, 1, None, "Mess & Catering Committee", st_mess, "In Progress", 0, _ts(3), "complaint-seed-011",
            [("Student", "Submitted", "Submitted via whatsapp by Kabir Mehta (C-208)."),
             ("LangGraph_Agent", "Assigned", "Assigned to Anita Deshmukh (Mess & Catering Committee, 4h SLA)."),
             ("Maintenance_Staff", "Status -> In Progress", "Anita Deshmukh initiated kitchen hygiene audit.")],
        ),
        (
            s5, "Broken window latch in Block C Room 208",
            "Window latch in Block C Room 208 is broken and will not stay closed.",
            "web", "Housekeeping", "Low",
            "Damaged window latch requiring minor carpentry repair in Room C-208.",
            0, 1, None, "Housekeeping & Sanitation Team", st_hk, "Assigned", 0, _ts(44), "complaint-seed-012",
            [("Student", "Submitted", "Submitted via web by Kabir Mehta (C-208)."),
             ("LangGraph_Agent", "Assigned", "Assigned to Lakshmi Devi (Housekeeping & Sanitation Team, 48h SLA).")],
        ),
        (
            s2, "Broken side gate lock at Block B",
            "Main hostel side gate lock broken at night leaving corridor unsecured.",
            "web", "Safety", "High",
            "Sensitive security issue: Block B side gate lock damaged overnight.",
            1, 1, w1, "Campus Security & Chief Warden Office", st_sec, "Resolved", 0, _ts(2), "complaint-seed-013",
            [("Student", "Submitted", "Submitted via web by Priya Nair (B-204)."),
             ("LangGraph_Agent", "Awaiting Warden Approval", "Paused at HITL gate awaiting Chief Warden review."),
             ("Warden", "Warden Approved", "Dr. Meera Nair approved immediate security routing."),
             ("LangGraph_Agent", "Assigned", "Assigned to Inspector Rajesh Singh (Campus Security & Chief Warden Office)."),
             ("Warden", "Status -> Resolved", "Padlock replaced and night guard posted.")],
        ),
    ]

    inserted_complaints = 0
    for item in demo_complaints:
        (
            student_id, title, desc, source, category, priority, summary,
            is_sensitive, human_approved, approved_by, dept, worker_id, status_val,
            escalated, deadline_at, thread_id, logs,
        ) = item
        existing = db.fetch_one(
            "SELECT id, assigned_worker_id FROM complaints WHERE langgraph_thread_id = %s",
            (thread_id,),
        )
        if existing:
            if worker_id and not existing.get("assigned_worker_id"):
                db.execute(
                    "UPDATE complaints SET assigned_worker_id = %s WHERE id = %s",
                    (worker_id, existing["id"]),
                )
            continue
        cid = db.execute(
            """
            INSERT INTO complaints
                (student_id, title, description, source, category, priority, summary,
                 is_sensitive, human_approved, approved_by, assigned_department,
                 assigned_worker_id, status, escalated_to_warden, deadline_at, langgraph_thread_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                student_id, title, desc, source, category, priority, summary,
                is_sensitive, human_approved, approved_by, dept, worker_id, status_val,
                escalated, deadline_at, thread_id,
            ),
        )
        inserted_complaints += 1
        for actor, action, details in logs:
            db.execute(
                "INSERT INTO complaint_logs (complaint_id, actor, action, details) VALUES (%s, %s, %s, %s)",
                (cid, actor, action, details),
            )

    existing_notifs = db.fetch_one("SELECT COUNT(*) AS cnt FROM notifications")
    if not existing_notifs or int(existing_notifs["cnt"]) == 0:
        sample_notifs = [
            (s1, None, "console", "student@hostel.edu", "Complaint Assigned (Plumbing / High)",
             "Assigned to Ramesh Yadav (Plumbing & Water Supply Department, 4h SLA)."),
            (s2, None, "whatsapp", "priya.nair@hostel.edu", "Electrical Complaint Escalated",
             "Your sparking switchboard complaint missed its 4h target time and was escalated to the Warden."),
            (w1, None, "telegram", "warden@hostel.edu", "[URGENT ESCALATION] Block B Room 204",
             "Sparking switchboard in Block B Room 204 missed its 4h SLA deadline."),
            (w1, None, "telegram", "warden@hostel.edu", "[ACTION REQUIRED] Harassment Report (Block C)",
             "Sensitive safety report near Block C staircase is paused awaiting your approval."),
            (w1, None, "telegram", "warden@hostel.edu", "[ACTION REQUIRED] Medical Emergency (C-208)",
             "Urgent medical transport request from Block C Room 208 awaits your approval."),
        ]
        for uid, cid, channel, recipient, title, msg in sample_notifs:
            db.execute(
                """
                INSERT INTO notifications (user_id, complaint_id, channel, recipient, title, message, delivered, is_read)
                VALUES (%s, %s, %s, %s, %s, %s, 1, 0)
                """,
                (uid, cid, channel, recipient, title, msg),
            )

    print(f"[seed] Demo dataset ready (new complaints inserted: {inserted_complaints}).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed Hostel Complaint DB")
    parser.add_argument("--demo", action="store_true", help="Populate full 13-complaint demo dataset")
    args = parser.parse_args()
    if args.demo:
        seed_demo_dataset()
    else:
        seed_database()
