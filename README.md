# Hostel Complaint Management System Using Agentic AI

A full-stack, role-based **Hostel Complaint Management System** powered by **LangGraph**, **Gemini / OpenAI LLMs**, **FastAPI**, **MySQL** (with automatic SQLite fallback), and an interactive **3D Glassmorphic HTML/CSS/JavaScript** frontend.

## Key Capabilities

- **Agentic AI Triage (LangGraph `StateGraph`):** Understands complaints via structured LLM output (`category`, `priority`, `summary`, `is_sensitive`) with persistent SQLite checkpointing (`langgraph_thread_id`).
- **Human-in-the-Loop (HITL) Safety Gate:** Automatically pauses sensitive complaints (harassment, ragging, medical emergencies, safety threats) via LangGraph `interrupt(...)` until a Warden approves and routes them.
- **Automatic Least-Loaded Worker Assignment:** Routes complaints to the target department (`Plumbing`, `Electrical`, `Mess`, `Wi-Fi`, `Housekeeping`, `Safety`), sets SLA deadlines (`High` = 4h, `Medium` = 24h, `Low` = 48h), and assigns the maintenance staff member with the fewest active tickets.
- **Instant Warden Alerts & Real-Time Sync:** Immediately alerts wardens on every newly registered complaint (`notifications` table + Telegram/WhatsApp hooks) and pushes live UI updates across browser windows via Server-Sent Events (`/events`).
- **Autonomous SLA Escalation:** `APScheduler` monitors overdue unresolved complaints every 60 seconds and triggers the LangGraph escalation node automatically.
- **3D Glassmorphic Dashboards:** Three.js 3D agentic node-network background, 3D mouse-tilt cards, 6-step live status pipeline, and pulsing unread alert indicators.

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, APScheduler
- **Agentic AI:** LangGraph, Google GenAI (`google-genai`) / OpenAI (`openai`)
- **Database:** MySQL (`mysql-connector-python` with connection pooling) + SQLite fallback
- **Security:** JWT (`python-jose`), bcrypt (`passlib`), `WARDEN_INVITE_CODE`, `X-Webhook-Secret`
- **Frontend:** HTML5, CSS3 (glassmorphism & 3D transforms), Vanilla JS, Three.js

## Project Structure

```text
├── db/
│   ├── schema.sql              # MySQL schema (users, complaints, complaint_logs, notifications)
│   ├── seed.sql                # Rich idempotent MySQL demo dataset
│   └── seed.py                 # Seeds student, warden, staff per dept (and --demo dataset)
├── backend/
│   ├── config.py               # Environment settings loader
│   ├── db.py                   # MySQL pooled client + SQLite fallback & migrations
│   ├── auth.py                 # JWT auth (/auth/login, /auth/register, /auth/me) & RBAC
│   ├── agent_state.py          # LangGraph ComplaintState & structured ClassificationOutput
│   ├── agent_tools.py          # LLM triage, least-loaded worker selection, SLA & DB helpers
│   ├── agent.py                # Stateful LangGraph StateGraph with persistent checkpointing & HITL
│   ├── notifications.py        # Telegram / WhatsApp API hooks with console & DB fallback
│   └── main.py                 # FastAPI endpoints, SSE stream, APScheduler, static serving
├── frontend/
│   ├── login.html              # Role-based sign-in & registration page
│   ├── student_dashboard.html  # Complaint form, 6-step 3D status pipeline, notifications
│   ├── warden_dashboard.html   # KPI cards, live alerts, filters, Approve & Route, Demo escalation
│   ├── styles.css              # Dark glassmorphism & 3D animations
│   ├── bg3d.js                 # Three.js interactive 3D node network background
│   └── app.js                  # API client, 3D tilt, SSE live sync, audit modals
├── tests/
│   └── test_e2e.py             # End-to-end automated pytest suite
├── demo_start.py               # One-command demo launcher with SQLite fallback & seeding
├── run_demo.ps1                # PowerShell wrapper for demo_start.py
├── requirements.txt
├── .env.example
└── .gitignore
```

## Quick Start

1. **Create your environment file**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your MySQL credentials, `JWT_SECRET_KEY`, `WARDEN_INVITE_CODE`, `WEBHOOK_SECRET`, and `GEMINI_API_KEY` (or `OPENAI_API_KEY` with `LLM_PROVIDER=openai`).

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Initialize MySQL database & seed data**
   ```bash
   mysql -u root -p < db/schema.sql
   python db/seed.py --demo
   ```
   *(Or load `db/seed.sql` directly into MySQL.)*

4. **Start the FastAPI server**
   ```bash
   uvicorn backend.main:app --reload
   ```
   *(Or run `python demo_start.py` for automatic `.env` creation, SQLite fallback if MySQL is stopped, and demo seeding.)*

   Open **http://127.0.0.1:8000** in your browser.

   - **Student Demo Account:** `student@hostel.edu` / `StudentPassword123!`
   - **Warden Demo Account:** `warden@hostel.edu` / `WardenPassword123!`

5. **Run End-to-End Tests**
   ```bash
   pytest -v tests/test_e2e.py
   ```
