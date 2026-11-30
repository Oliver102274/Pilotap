"""
ApplyPilot AI - Shared Database Access
Single source of truth for the SQLite schema and connection handling.
"""

import json
import os
import sqlite3
import threading
from pathlib import Path
from datetime import datetime

APP_DIR = Path(__file__).parent
BACKEND_DIR = APP_DIR.parent
PROJECT_ROOT = BACKEND_DIR.parent

# Database lives beside the app package. Overridable for tests via APPLYPILOT_DB.
DB_PATH = Path(os.environ.get("APPLYPILOT_DB", APP_DIR / "applypilot.db"))

RESUME_DIR = APP_DIR / "generated_resumes"

_write_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS company_preferences (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    dream_companies TEXT NOT NULL DEFAULT '[]',
    interest_companies TEXT NOT NULL DEFAULT '[]',
    excluded_companies TEXT NOT NULL DEFAULT '[]',
    allow_recommendations INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS career_goals (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    daily_goal INTEGER NOT NULL DEFAULT 5,
    weekly_goal INTEGER NOT NULL DEFAULT 25,
    min_compatibility REAL NOT NULL DEFAULT 60.0,
    discovery_frequency_min INTEGER NOT NULL DEFAULT 30,
    agent_enabled INTEGER NOT NULL DEFAULT 1,
    notifications_enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS internships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    company TEXT NOT NULL,
    title TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    skills_required TEXT NOT NULL DEFAULT '[]',
    raw_data TEXT NOT NULL DEFAULT '{}',
    discovered_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'discovered'
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    internship_id INTEGER,
    source_id TEXT,
    company TEXT NOT NULL,
    position TEXT NOT NULL,
    job_description TEXT NOT NULL DEFAULT '',
    job_url TEXT NOT NULL DEFAULT '',
    compatibility_score REAL NOT NULL DEFAULT 0.0,
    tailored_resume_url TEXT,
    tailored_resume_id TEXT,
    application_answers TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'discovered',
    applied_at TEXT,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (internship_id) REFERENCES internships(id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'info',
    read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '{}',
    timestamp TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_search TEXT,
    next_search TEXT,
    is_demo_data INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_internships_status ON internships(status);
CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);
"""


def get_db() -> sqlite3.Connection:
    """Return a connection with row access by name."""
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create the schema and seed the singleton rows."""
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    try:
        conn.executescript(SCHEMA)
        now = datetime.utcnow().isoformat()
        conn.execute(
            "INSERT OR IGNORE INTO profiles (id, data, updated_at) VALUES (1, '{}', ?)", (now,)
        )
        conn.execute(
            """INSERT OR IGNORE INTO company_preferences
               (id, dream_companies, interest_companies, excluded_companies, allow_recommendations, updated_at)
               VALUES (1, '[]', '[]', '[]', 1, ?)""",
            (now,),
        )
        conn.execute(
            """INSERT OR IGNORE INTO career_goals
               (id, daily_goal, weekly_goal, min_compatibility, discovery_frequency_min, agent_enabled, notifications_enabled, updated_at)
               VALUES (1, 5, 25, 60.0, 30, 1, 1, ?)""",
            (now,),
        )
        conn.execute(
            "INSERT OR IGNORE INTO agent_state (id, last_search, next_search, is_demo_data) VALUES (1, NULL, NULL, 1)"
        )
        conn.commit()
    finally:
        conn.close()


def json_loads(value, default=None):
    """Tolerant JSON decode for values stored as TEXT columns."""
    if value is None:
        return default if default is not None else {}
    if isinstance(value, (dict, list)):
        return value
    try:
        parsed = json.loads(value)
    except (ValueError, TypeError):
        return default if default is not None else {}
    return parsed


def row_to_dict(row) -> dict:
    """sqlite3.Row -> plain dict."""
    return dict(row) if row is not None else {}


def get_profile() -> dict:
    conn = get_db()
    try:
        row = conn.execute("SELECT data FROM profiles WHERE id = 1").fetchone()
        return json_loads(row["data"], {}) if row else {}
    finally:
        conn.close()


def save_profile(profile: dict) -> None:
    conn = get_db()
    try:
        conn.execute(
            "UPDATE profiles SET data = ?, updated_at = ? WHERE id = 1",
            (json.dumps(profile), datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def get_company_prefs() -> dict:
    conn = get_db()
    try:
        row = conn.execute(
            """SELECT dream_companies, interest_companies, excluded_companies, allow_recommendations
               FROM company_preferences WHERE id = 1"""
        ).fetchone()
        if not row:
            return {"dream": [], "interest": [], "excluded": [], "allow_others": True}
        return {
            "dream": json_loads(row["dream_companies"], []),
            "interest": json_loads(row["interest_companies"], []),
            "excluded": json_loads(row["excluded_companies"], []),
            "allow_others": bool(row["allow_recommendations"]),
        }
    finally:
        conn.close()


def save_company_prefs(data: dict) -> None:
    conn = get_db()
    try:
        conn.execute(
            """UPDATE company_preferences
               SET dream_companies = ?, interest_companies = ?, excluded_companies = ?,
                   allow_recommendations = ?, updated_at = ?
               WHERE id = 1""",
            (
                json.dumps(data.get("dream_companies", []) or []),
                json.dumps(data.get("interest_companies", []) or []),
                json.dumps(data.get("excluded_companies", []) or []),
                1 if data.get("allow_recommendations", True) else 0,
                datetime.utcnow().isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_goals() -> dict:
    conn = get_db()
    try:
        row = conn.execute(
            """SELECT daily_goal, weekly_goal, min_compatibility, discovery_frequency_min,
                      agent_enabled, notifications_enabled
               FROM career_goals WHERE id = 1"""
        ).fetchone()
        if not row:
            return {
                "daily_goal": 5, "weekly_goal": 25, "min_compatibility": 60.0,
                "discovery_frequency_min": 30, "agent_enabled": 1, "notifications_enabled": 1,
            }
        goals = row_to_dict(row)
        goals["agent_enabled"] = bool(goals["agent_enabled"])
        goals["notifications_enabled"] = bool(goals["notifications_enabled"])
        return goals
    finally:
        conn.close()


def save_goals(data: dict) -> None:
    current = get_goals()
    conn = get_db()
    try:
        conn.execute(
            """UPDATE career_goals
               SET daily_goal = ?, weekly_goal = ?, min_compatibility = ?,
                   discovery_frequency_min = ?, agent_enabled = ?, notifications_enabled = ?,
                   updated_at = ?
               WHERE id = 1""",
            (
                int(data.get("daily_goal", current["daily_goal"])),
                int(data.get("weekly_goal", current["weekly_goal"])),
                float(data.get("min_compatibility", current["min_compatibility"])),
                int(data.get("discovery_frequency_min", current["discovery_frequency_min"])),
                1 if data.get("agent_enabled", current["agent_enabled"]) else 0,
                1 if data.get("notifications_enabled", current["notifications_enabled"]) else 0,
                datetime.utcnow().isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def log_activity(action: str, details: dict = None) -> None:
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO agent_activity (action, details, timestamp) VALUES (?, ?, ?)",
            (action, json.dumps(details or {}), datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def add_notification(message: str, type_: str = "info") -> None:
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO notifications (message, type, read, created_at) VALUES (?, ?, 0, ?)",
            (message, type_, datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def get_agent_state() -> dict:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT last_search, next_search, is_demo_data FROM agent_state WHERE id = 1"
        ).fetchone()
        if not row:
            return {"last_search": None, "next_search": None, "is_demo_data": True}
        state = row_to_dict(row)
        state["is_demo_data"] = bool(state["is_demo_data"])
        return state
    finally:
        conn.close()


def set_agent_state(last_search=None, next_search=None, is_demo_data=None) -> None:
    current = get_agent_state()
    conn = get_db()
    try:
        conn.execute(
            "UPDATE agent_state SET last_search = ?, next_search = ?, is_demo_data = ? WHERE id = 1",
            (
                last_search if last_search is not None else current.get("last_search"),
                next_search if next_search is not None else current.get("next_search"),
                (1 if is_demo_data else 0) if is_demo_data is not None else (1 if current.get("is_demo_data") else 0),
            ),
        )
        conn.commit()
    finally:
        conn.close()
