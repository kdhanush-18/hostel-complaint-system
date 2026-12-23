"""One-command classroom/panel demo launcher with automatic SQLite fallback & seeding."""

from __future__ import annotations

import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def ensure_env_file() -> None:
    """Create .env from .env.example if missing, using safe demo defaults."""
    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        return

    example_path = ROOT_DIR / ".env.example"
    raw = example_path.read_text(encoding="utf-8") if example_path.exists() else ""
    lines: list[str] = []
    jwt_secret = secrets.token_urlsafe(32)
    webhook_secret = secrets.token_urlsafe(24)

    for line in raw.splitlines():
        if line.startswith("DB_BACKEND="):
            lines.append("DB_BACKEND=sqlite")
        elif line.startswith("JWT_SECRET_KEY="):
            lines.append(f"JWT_SECRET_KEY={jwt_secret}")
        elif line.startswith("WEBHOOK_SECRET="):
            lines.append(f"WEBHOOK_SECRET={webhook_secret}")
        else:
            lines.append(line)

    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("[demo] Created .env from .env.example (SQLite demo defaults).")


def is_mysql_reachable(host: str, port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1.5)
    try:
        sock.connect((host, port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def prepare_database() -> str:
    """Select MySQL if reachable, else fall back cleanly to SQLite, and seed idempotently."""
    vals = dotenv_values(ROOT_DIR / ".env")
    backend = (os.getenv("DB_BACKEND") or vals.get("DB_BACKEND") or "sqlite").lower()
    mysql_host = os.getenv("MYSQL_HOST") or vals.get("MYSQL_HOST") or "127.0.0.1"
    mysql_port = int(os.getenv("MYSQL_PORT") or vals.get("MYSQL_PORT") or 3306)

    if backend == "mysql" and not is_mysql_reachable(mysql_host, mysql_port):
        print(
            f"[demo] MySQL not reachable at {mysql_host}:{mysql_port}; "
            "switching to SQLite fallback (DB_BACKEND=sqlite)."
        )
        os.environ["DB_BACKEND"] = "sqlite"
        backend = "sqlite"

    from db.seed import seed_demo_dataset

    seed_demo_dataset()
    return backend


def main() -> None:
    ensure_env_file()
    active_backend = prepare_database()
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = os.getenv("APP_PORT", "8000")

    print("\n============================================================")
    print(" Hostel Complaint Management System (Agentic AI) — LIVE DEMO")
    print("============================================================")
    print(f" URL            : http://{host}:{port}")
    print(f" Database       : {active_backend.upper()}")
    print(" Student Login  : student@hostel.edu / StudentPassword123!")
    print(" Warden Login   : warden@hostel.edu  / WardenPassword123!")
    print("============================================================\n")

    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.main:app",
        "--host",
        host,
        "--port",
        str(port),
        "--reload",
    ]
    subprocess.run(cmd, cwd=str(ROOT_DIR), check=False)


if __name__ == "__main__":
    main()
