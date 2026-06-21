"""
HAIOS – Demo Data Seeder
Run once to populate the DB with realistic sample data for testing.

Usage:  python seed_demo_data.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from datetime import datetime, timedelta
import sqlite3
import config
import database as db

def seed():
    db.init_db()

    # ── Tasks (varied ages & priorities) ─────────────────────────────────────
    tasks = [
        ("Complete Q3 Product Roadmap",        "Critical",  -2, 45, "Drafted goals and resource projections"),
        ("Prepare Interview Presentation",      "High",      -1, 80, "Slides finished, rehearsing presentation"),
        ("Review Pull Requests",                "High",      -3, 0, ""),
        ("Team Performance Reviews",            "High",      -9, 30, "Awaiting manager input questionnaires"),
        ("Refactor Authentication Module",      "Medium",   -12, 60, "Migrated hash algorithm to Argon2id"),
        ("Write Unit Tests for API Layer",      "Medium",    -5, 15, "Wrote mocks for DB layer"),
        ("Update Project Documentation",        "Low",      -15, 90, "Final review of API specs pending"),
        ("Fix Dashboard Bug #2871",             "Critical",  -0, 0, ""),
        ("Sprint Planning Meeting",             "Medium",    -1, 0, ""),
        ("Design System Update",                "Low",       -6, 0, ""),
        ("Client Proposal Draft",               "High",      -4, 0, ""),
        ("Performance Optimization Research",   "Medium",    -8, 0, ""),
    ]

    with sqlite3.connect(config.DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        for title, priority, days_offset, progress, latest_update in tasks:
            created = (datetime.now() + timedelta(days=days_offset)).isoformat()
            conn.execute(
                "INSERT OR IGNORE INTO tasks (title, priority, status, created_at, progress, latest_update) VALUES (?, ?, 'Active', ?, ?, ?)",
                (title, priority, created, progress, latest_update),
            )

        # A couple of completed tasks
        completed_tasks = [
            ("Setup CI/CD Pipeline",       "High",   -10, -8, 100, "Pipeline green on all branches"),
            ("Initial Database Schema",    "Medium", -14, -12, 100, "SQLite schema validated"),
            ("Logo Design Feedback",       "Low",    -7,  -6, 100, "Collected comments from team"),
        ]
        for title, priority, create_offset, complete_offset, progress, latest_update in completed_tasks:
            created   = (datetime.now() + timedelta(days=create_offset)).isoformat()
            completed = (datetime.now() + timedelta(days=complete_offset)).isoformat()
            conn.execute(
                "INSERT OR IGNORE INTO tasks (title, priority, status, created_at, completed_at, progress, latest_update) VALUES (?, ?, 'Completed', ?, ?, ?, ?)",
                (title, priority, created, completed, progress, latest_update),
            )
        conn.commit()

    print(f"[OK] {len(tasks)} active tasks + 3 completed tasks inserted")

    # ── Journal Entries (with deliberate repeated phrases for memory leaks) ──
    entries = [
        (
            "Feeling overwhelmed with the roadmap deadline approaching. "
            "Not sure if the team has enough bandwidth. The feature backlog keeps growing "
            "and I keep worrying about the deadline. Need to focus better.",
            -6,
        ),
        (
            "Had a tough stand-up today. The authentication bug is taking longer than expected. "
            "Feeling overwhelmed with competing priorities. The deadline pressure is real. "
            "Need to prioritise more ruthlessly.",
            -5,
        ),
        (
            "Made some progress on the PR reviews. Still worried about the deadline. "
            "The feature backlog is growing faster than we can clear it. "
            "The team seems stressed too.",
            -4,
        ),
        (
            "Another day of context-switching between tasks. Hard to stay focused. "
            "Feeling overwhelmed again — too many things at once. "
            "Should block out deep work time tomorrow.",
            -3,
        ),
        (
            "Client call went well. But the deadline pressure continues. "
            "The feature backlog never seems to shrink. Trying to stay positive. "
            "Remember: one thing at a time.",
            -2,
        ),
        (
            "Better focus today. Managed to clear two tasks. "
            "Still some lingering anxiety about the roadmap. "
            "The deadline is approaching fast. Must stay disciplined.",
            -1,
        ),
        (
            "Weekly reflection: productivity has been lower than usual. "
            "I keep procrastinating on the performance reviews. "
            "The deadline pressure is affecting sleep. Need to manage stress better.",
            0,
        ),
    ]

    with sqlite3.connect(config.DB_PATH) as conn:
        for content, day_offset in entries:
            ts = (datetime.now() + timedelta(days=day_offset)).isoformat()
            conn.execute(
                "INSERT OR IGNORE INTO journal_entries (content, timestamp) VALUES (?, ?)",
                (content, ts),
            )
        conn.commit()

    print(f"[OK] {len(entries)} journal entries inserted (with memory leak seeds)")
    print("\n[SUCCESS] Demo data ready — run:  streamlit run app.py")


if __name__ == "__main__":
    seed()
