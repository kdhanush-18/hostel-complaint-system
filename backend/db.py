"""Database abstraction layer supporting MySQL (primary) and SQLite fallback."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator, Iterable, Optional

from backend.config import get_settings

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'warden', 'staff')),
    department TEXT NULL,
    hostel_block TEXT NULL,
    room_number TEXT NULL,
    phone TEXT NULL,
    telegram_chat_id TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    title TEXT NULL,
    description TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'web',
    category TEXT NULL,
    priority TEXT NULL CHECK (priority IS NULL OR priority IN ('Low', 'Medium', 'High')),
    summary TEXT NULL,
    is_sensitive INTEGER NOT NULL DEFAULT 0,
    human_approved INTEGER NOT NULL DEFAULT 0,
    approved_by INTEGER NULL,
    assigned_department TEXT NULL,
    assigned_worker_id INTEGER NULL,
    status TEXT NOT NULL DEFAULT 'Submitted',
    escalated_to_warden INTEGER NOT NULL DEFAULT 0,
    deadline_at DATETIME NULL,
    langgraph_thread_id TEXT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_worker_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS complaint_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NULL,
    complaint_id INTEGER NULL,
    channel TEXT NOT NULL DEFAULT 'console',
    recipient TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    delivered INTEGER NOT NULL DEFAULT 1,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
);
"""


def _normalize_row(row: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    normalized = dict(row)
    for bool_col in ("is_sensitive", "human_approved", "escalated_to_warden", "delivered", "is_read"):
        if bool_col in normalized and normalized[bool_col] is not None:
            normalized[bool_col] = bool(normalized[bool_col])
    return normalized


class DatabaseClient:
    """Thin wrapper unifying MySQL (`mysql-connector-python`) and SQLite queries."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._pool_lock = threading.Lock()
        self._mysql_pool: Any = None
        self._mysql_pool_key: Optional[tuple[str, int, str, str]] = None

    @property
    def backend(self) -> str:
        return get_settings().db_backend

    def _get_mysql_pool(self):
        from mysql.connector import pooling

        cfg = get_settings()
        key = (cfg.mysql_host, cfg.mysql_port, cfg.mysql_user, cfg.mysql_database)
        with self._pool_lock:
            if self._mysql_pool is None or self._mysql_pool_key != key:
                self._mysql_pool = pooling.MySQLConnectionPool(
                    pool_name="hostel_pool",
                    pool_size=10,
                    pool_reset_session=True,
                    host=cfg.mysql_host,
                    port=cfg.mysql_port,
                    user=cfg.mysql_user,
                    password=cfg.mysql_password,
                    database=cfg.mysql_database,
                    autocommit=False,
                )
                self._mysql_pool_key = key
        return self._mysql_pool

    def _connect_mysql(self, use_database: bool = True):
        if use_database:
            return self._get_mysql_pool().get_connection()

        import mysql.connector

        cfg = get_settings()
        return mysql.connector.connect(
            host=cfg.mysql_host,
            port=cfg.mysql_port,
            user=cfg.mysql_user,
            password=cfg.mysql_password,
            autocommit=False,
        )

    def _connect_sqlite(self) -> sqlite3.Connection:
        cfg = get_settings()
        db_path = Path(cfg.sqlite_db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_schema(self) -> None:
        """Ensure all required tables exist in the configured database."""
        cfg = get_settings()
        if cfg.db_backend == "sqlite":
            with self._connect_sqlite() as conn:
                conn.executescript(SQLITE_SCHEMA)
                self._migrate_sqlite(conn)
                conn.commit()
            return

        # MySQL initialization
        schema_file = Path(__file__).resolve().parent.parent / "db" / "schema.sql"
        conn = self._connect_mysql(use_database=False)
        try:
            cursor = conn.cursor()
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{cfg.mysql_database}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{cfg.mysql_database}`")
            raw_sql = schema_file.read_text(encoding="utf-8")
            # Strip full-line SQL comments before splitting statements so commented
            # blocks do not swallow subsequent DDL statements.
            cleaned_lines = [
                line for line in raw_sql.splitlines() if not line.lstrip().startswith("--")
            ]
            cleaned_sql = "\n".join(cleaned_lines)
            statements = [
                stmt.strip()
                for stmt in cleaned_sql.split(";")
                if stmt.strip()
                and not stmt.strip().upper().startswith("CREATE DATABASE")
                and not stmt.strip().upper().startswith("USE ")
            ]
            for stmt in statements:
                cursor.execute(stmt)
            self._migrate_mysql(cursor, cfg.mysql_database)
            conn.commit()
            cursor.close()
        finally:
            conn.close()

    @staticmethod
    def _migrate_sqlite(conn: sqlite3.Connection) -> None:
        migrations = {
            "users": [("department", "ALTER TABLE users ADD COLUMN department TEXT NULL")],
            "complaints": [
                (
                    "assigned_worker_id",
                    "ALTER TABLE complaints ADD COLUMN assigned_worker_id INTEGER NULL REFERENCES users(id)",
                )
            ],
            "notifications": [
                (
                    "is_read",
                    "ALTER TABLE notifications ADD COLUMN is_read INTEGER NOT NULL DEFAULT 0",
                )
            ],
        }
        for table, cols in migrations.items():
            existing = {
                row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            for col_name, alter_sql in cols:
                if col_name not in existing:
                    conn.execute(alter_sql)

    @staticmethod
    def _migrate_mysql(cursor: Any, database_name: str) -> None:
        migrations = [
            ("users", "department", "ALTER TABLE users ADD COLUMN department VARCHAR(100) NULL"),
            (
                "complaints",
                "assigned_worker_id",
                "ALTER TABLE complaints ADD COLUMN assigned_worker_id INT NULL",
            ),
            (
                "notifications",
                "is_read",
                "ALTER TABLE notifications ADD COLUMN is_read BOOLEAN NOT NULL DEFAULT FALSE",
            ),
        ]
        for table, col_name, alter_sql in migrations:
            cursor.execute(
                """
                SELECT COUNT(*) FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
                """,
                (database_name, table, col_name),
            )
            if cursor.fetchone()[0] == 0:
                cursor.execute(alter_sql)

    @contextmanager
    def connection(self) -> Generator[Any, None, None]:
        if self.backend == "sqlite":
            conn = self._connect_sqlite()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        else:
            conn = self._connect_mysql(use_database=True)
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _prepare_query(self, query: str) -> str:
        if self.backend == "sqlite":
            # Convert MySQL %s placeholders to SQLite ? placeholders
            return query.replace("%s", "?")
        return query

    def fetch_one(
        self, query: str, params: Iterable[Any] = ()
    ) -> Optional[dict[str, Any]]:
        q = self._prepare_query(query)
        with self.connection() as conn:
            if self.backend == "sqlite":
                cur = conn.execute(q, tuple(params))
                row = cur.fetchone()
                return _normalize_row(dict(row)) if row else None
            cur = conn.cursor(dictionary=True)
            try:
                cur.execute(q, tuple(params))
                row = cur.fetchone()
                return _normalize_row(row)
            finally:
                cur.close()

    def fetch_all(
        self, query: str, params: Iterable[Any] = ()
    ) -> list[dict[str, Any]]:
        q = self._prepare_query(query)
        with self.connection() as conn:
            if self.backend == "sqlite":
                cur = conn.execute(q, tuple(params))
                rows = cur.fetchall()
                return [_normalize_row(dict(r)) for r in rows]  # type: ignore[misc]
            cur = conn.cursor(dictionary=True)
            try:
                cur.execute(q, tuple(params))
                rows = cur.fetchall()
                return [_normalize_row(r) for r in rows]  # type: ignore[misc]
            finally:
                cur.close()

    def execute(self, query: str, params: Iterable[Any] = ()) -> int:
        """Execute INSERT/UPDATE/DELETE and return lastrowid (or rowcount for updates)."""
        q = self._prepare_query(query)
        with self.connection() as conn:
            if self.backend == "sqlite":
                cur = conn.execute(q, tuple(params))
                return cur.lastrowid or cur.rowcount
            cur = conn.cursor()
            try:
                cur.execute(q, tuple(params))
                return cur.lastrowid or cur.rowcount
            finally:
                cur.close()


db = DatabaseClient()
