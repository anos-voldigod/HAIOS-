"""
HAIOS – Database Layer
Handles SQLite schema creation, connection management, and all CRUD operations.
"""

import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime
from typing import Optional

import config

logger = logging.getLogger(__name__)


# ─── Connection Helper ───────────────────────────────────────────────────────

@contextmanager
def get_connection():
    """Context manager for SQLite connections with row_factory."""
    conn = sqlite3.connect(config.DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ─── Schema Initialisation ───────────────────────────────────────────────────

def init_db() -> None:
    """Create all tables if they do not already exist."""
    ddl = """
    CREATE TABLE IF NOT EXISTS tasks (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        title        TEXT    NOT NULL,
        priority     TEXT    NOT NULL DEFAULT 'Medium',
        status       TEXT    NOT NULL DEFAULT 'Active',
        created_at   TEXT    NOT NULL,
        completed_at TEXT,
        progress     INTEGER NOT NULL DEFAULT 0,
        latest_update TEXT   NOT NULL DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS journal_entries (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        content   TEXT NOT NULL,
        timestamp TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS metrics (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp    TEXT    NOT NULL,
        cpu_usage    REAL    NOT NULL,
        ram_usage    REAL    NOT NULL,
        burnout_risk REAL    NOT NULL,
        system_health REAL   NOT NULL
    );

    CREATE TABLE IF NOT EXISTS telemetry_logs (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp    TEXT    NOT NULL,
        keystrokes   INTEGER NOT NULL,
        idle_time    REAL    NOT NULL,
        active_app   TEXT    NOT NULL,
        pid          INTEGER NULL
    );

    CREATE TABLE IF NOT EXISTS notifications (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp    TEXT    NOT NULL,
        message      TEXT    NOT NULL,
        level        TEXT    NOT NULL DEFAULT 'info',
        read         INTEGER NOT NULL DEFAULT 0
    );
    """
    with get_connection() as conn:
        conn.executescript(ddl)
        # Apply schema migrations for older/existing DB files:
        try:
            conn.execute("ALTER TABLE tasks ADD COLUMN progress INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass  # progress column already exists
        try:
            conn.execute("ALTER TABLE tasks ADD COLUMN latest_update TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass  # latest_update column already exists
        # New migration: add pid column to telemetry_logs if missing
        try:
            conn.execute("ALTER TABLE telemetry_logs ADD COLUMN pid INTEGER NULL")
        except sqlite3.OperationalError:
            pass  # pid column already exists or telemetry_logs not yet created
    logger.info("Database initialised at %s", config.DB_PATH)


# ─── Task CRUD ───────────────────────────────────────────────────────────────

def add_task(title: str, priority: str = "Medium") -> int:
    """Insert a new task and return its id."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO tasks (title, priority, status, created_at, progress, latest_update) VALUES (?, ?, 'Active', ?, 0, '')",
            (title.strip(), priority, now),
        )
        logger.info("Task added: %s [%s]", title, priority)
        return cur.lastrowid


def complete_task(task_id: int) -> None:
    """Mark a task as completed."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET status='Completed', completed_at=?, progress=100 WHERE id=?",
            (now, task_id),
        )
    logger.info("Task %d marked as completed", task_id)


def update_task_progress(task_id: int, progress: int, latest_update: str) -> None:
    """Update progress and latest update description for a task."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET progress=?, latest_update=? WHERE id=?",
            (progress, latest_update.strip(), task_id),
        )
    logger.info("Task %d progress updated to %d%% with update: %s", task_id, progress, latest_update)


def delete_task(task_id: int) -> None:
    """Permanently delete a task."""
    with get_connection() as conn:
        conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    logger.info("Task %d deleted", task_id)


def get_all_tasks() -> list[dict]:
    """Return all tasks ordered by created_at desc."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_active_tasks() -> list[dict]:
    """Return only active (incomplete) tasks."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks WHERE status='Active' ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


# ─── Journal CRUD ────────────────────────────────────────────────────────────

def add_journal_entry(content: str) -> int:
    """Insert a journal entry and return its id."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO journal_entries (content, timestamp) VALUES (?, ?)",
            (content.strip(), now),
        )
    logger.info("Journal entry saved (len=%d)", len(content))
    return cur.lastrowid


def get_journal_entries(limit: Optional[int] = None) -> list[dict]:
    """Return journal entries newest-first, optionally limited."""
    sql = "SELECT * FROM journal_entries ORDER BY timestamp DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    with get_connection() as conn:
        rows = conn.execute(sql).fetchall()
    return [dict(r) for r in rows]


# ─── Metrics CRUD ────────────────────────────────────────────────────────────

def save_metrics(cpu: float, ram: float, burnout: float, health: float) -> None:
    """Persist a metrics snapshot."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO metrics (timestamp, cpu_usage, ram_usage, burnout_risk, system_health)
               VALUES (?, ?, ?, ?, ?)""",
            (now, round(cpu, 2), round(ram, 2), round(burnout, 2), round(health, 2)),
        )
    logger.debug("Metrics saved: cpu=%.1f ram=%.1f burnout=%.1f health=%.1f", cpu, ram, burnout, health)


def get_metrics_history(limit: int = 50) -> list[dict]:
    """Return the most recent metric snapshots."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM metrics ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows][::-1]  # chronological order


def get_last_metric(metric_name: str) -> float | None:
    """Return the most recent value for the given metric column."""
    with get_connection() as conn:
        row = conn.execute(f"SELECT {metric_name} FROM metrics ORDER BY timestamp DESC LIMIT 1").fetchone()
        return row[metric_name] if row else None


# ─── Telemetry CRUD ──────────────────────────────────────────────────────────

def save_telemetry_log(keystrokes: int, idle_time: float, active_app: str, pid: int | None = None) -> None:
    """Save a telemetry log entry, optionally including process ID."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO telemetry_logs (timestamp, keystrokes, idle_time, active_app, pid)
               VALUES (?, ?, ?, ?, ?)""",
            (now, keystrokes, round(idle_time, 2), active_app, pid),
        )


def get_recent_telemetry(limit: int = 50) -> list[dict]:
    """Get the most recent telemetry logs (newest first)."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM telemetry_logs ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


# ─── Notifications CRUD ──────────────────────────────────────────────────────

def add_notification(message: str, level: str = "info") -> int:
    """Add a new notification."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO notifications (timestamp, message, level, read) VALUES (?, ?, ?, 0)",
            (now, message, level),
        )
        return cur.lastrowid


def get_unread_notifications() -> list[dict]:
    """Get all unread notifications ordered by timestamp desc."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE read = 0 ORDER BY timestamp DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_notifications(limit: int = 20) -> list[dict]:
    """Get recent notifications ordered by timestamp desc."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def mark_all_notifications_read() -> None:
    """Mark all notifications as read."""
    with get_connection() as conn:
        conn.execute("UPDATE notifications SET read = 1 WHERE read = 0")

