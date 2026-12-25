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

    CREATE TABLE IF NOT EXISTS journal_reminders (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        journal_id       INTEGER,
        content          TEXT    NOT NULL,
        created_at       TEXT    NOT NULL,
        last_reminded_at TEXT    NOT NULL,
        next_remind_at   TEXT    NOT NULL,
        interval_minutes INTEGER NOT NULL DEFAULT 60,
        remind_count     INTEGER NOT NULL DEFAULT 0,
        status           TEXT    NOT NULL DEFAULT 'Active'
    );

    CREATE TABLE IF NOT EXISTS metrics_cache (
        metric_key   TEXT PRIMARY KEY,
        value        REAL NOT NULL,
        last_updated TEXT NOT NULL,
        next_update  TEXT NOT NULL,
        metadata     TEXT DEFAULT ''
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
        # Migration: add pid column to telemetry_logs if missing
        try:
            conn.execute("ALTER TABLE telemetry_logs ADD COLUMN pid INTEGER NULL")
        except sqlite3.OperationalError:
            pass
        # Migration: add system_cpu and system_ram columns to telemetry_logs if missing
        try:
            conn.execute("ALTER TABLE telemetry_logs ADD COLUMN system_cpu REAL DEFAULT 0.0")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE telemetry_logs ADD COLUMN system_ram REAL DEFAULT 0.0")
        except sqlite3.OperationalError:
            pass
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
    """Insert a journal entry, return its id, and schedule recurring 60-min reminder."""
    from datetime import timedelta
    now = datetime.now()
    now_iso = now.isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO journal_entries (content, timestamp) VALUES (?, ?)",
            (content.strip(), now_iso),
        )
        journal_id = cur.lastrowid
        
        # Schedule 60-min recurring check-in reminder
        next_remind = (now + timedelta(minutes=60)).isoformat()
        conn.execute(
            """INSERT INTO journal_reminders 
               (journal_id, content, created_at, last_reminded_at, next_remind_at, interval_minutes, remind_count, status)
               VALUES (?, ?, ?, ?, ?, 60, 0, 'Active')""",
            (journal_id, content.strip(), now_iso, now_iso, next_remind),
        )
        
        # Also register a notification log
        conn.execute(
            "INSERT INTO notifications (timestamp, message, level, read) VALUES (?, ?, 'info', 0)",
            (now_iso, f"Journal recorded. 60-min recurring reminder activated: '{content.strip()[:35]}...'"),
        )
    logger.info("Journal entry saved (id=%d) with 60-min reminder scheduled", journal_id)
    return journal_id


def get_journal_entries(limit: Optional[int] = None) -> list[dict]:
    """Return journal entries newest-first, optionally limited."""
    sql = "SELECT * FROM journal_entries ORDER BY timestamp DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    with get_connection() as conn:
        rows = conn.execute(sql).fetchall()
    return [dict(r) for r in rows]


# ─── Journal Reminders CRUD ──────────────────────────────────────────────────

def add_journal_reminder(journal_id: int, content: str, interval_minutes: int = 60) -> int:
    """Add a journal reminder manually."""
    from datetime import timedelta
    now = datetime.now()
    now_iso = now.isoformat()
    next_remind = (now + timedelta(minutes=interval_minutes)).isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO journal_reminders 
               (journal_id, content, created_at, last_reminded_at, next_remind_at, interval_minutes, remind_count, status)
               VALUES (?, ?, ?, ?, ?, ?, 0, 'Active')""",
            (journal_id, content.strip(), now_iso, now_iso, next_remind, interval_minutes),
        )
        return cur.lastrowid


def get_active_journal_reminders() -> list[dict]:
    """Return all active journal reminders ordered by next_remind_at asc."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM journal_reminders WHERE status = 'Active' ORDER BY next_remind_at ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_journal_reminders() -> list[dict]:
    """Return all journal reminders ordered by created_at desc."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM journal_reminders ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def update_journal_reminder_sent(reminder_id: int, next_remind_at: str) -> None:
    """Record that a reminder was dispatched and update the next schedule."""
    now_iso = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute(
            """UPDATE journal_reminders 
               SET last_reminded_at = ?, next_remind_at = ?, remind_count = remind_count + 1 
               WHERE id = ?""",
            (now_iso, next_remind_at, reminder_id),
        )


def complete_journal_reminder(reminder_id: int) -> None:
    """Mark a journal reminder as completed (stops future 60-min recurring alerts)."""
    with get_connection() as conn:
        conn.execute("UPDATE journal_reminders SET status = 'Completed' WHERE id = ?", (reminder_id,))
    logger.info("Journal reminder %d completed", reminder_id)


def dismiss_journal_reminder(reminder_id: int) -> None:
    """Dismiss a journal reminder."""
    with get_connection() as conn:
        conn.execute("UPDATE journal_reminders SET status = 'Dismissed' WHERE id = ?", (reminder_id,))
    logger.info("Journal reminder %d dismissed", reminder_id)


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


# ─── Metrics Cache (Scheduled Refresh) ───────────────────────────────────────

def get_cached_metric(metric_key: str) -> dict | None:
    """Return the cached metric row or None if not found."""
    try:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM metrics_cache WHERE metric_key = ?", (metric_key,)).fetchone()
            return dict(row) if row else None
    except sqlite3.OperationalError:
        init_db()
        return None


def set_cached_metric(metric_key: str, value: float, last_updated: str, next_update: str, metadata: str = "") -> None:
    """Store or update a cached metric with its validity window."""
    try:
        with get_connection() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO metrics_cache (metric_key, value, last_updated, next_update, metadata)
                   VALUES (?, ?, ?, ?, ?)""",
                (metric_key, value, last_updated, next_update, metadata),
            )
    except sqlite3.OperationalError:
        init_db()
        with get_connection() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO metrics_cache (metric_key, value, last_updated, next_update, metadata)
                   VALUES (?, ?, ?, ?, ?)""",
                (metric_key, value, last_updated, next_update, metadata),
            )


def clear_metrics_cache() -> None:
    """Clear all cached metrics to force an immediate refresh on next sample."""
    try:
        with get_connection() as conn:
            conn.execute("DELETE FROM metrics_cache")
    except sqlite3.OperationalError:
        init_db()


# ─── Telemetry CRUD ──────────────────────────────────────────────────────────

def save_telemetry_log(
    keystrokes: int,
    idle_time: float,
    active_app: str,
    pid: int | None = None,
    system_cpu: float = 0.0,
    system_ram: float = 0.0,
) -> None:
    """Save a telemetry log entry, including process ID and real system CPU & RAM."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO telemetry_logs (timestamp, keystrokes, idle_time, active_app, pid, system_cpu, system_ram)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (now, keystrokes, round(idle_time, 2), active_app, pid, round(system_cpu, 2), round(system_ram, 2)),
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

