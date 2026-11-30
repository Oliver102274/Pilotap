"""
ApplyPilot AI - FastAPI Backend
Career copilot API server with discovery, ranking, resume intelligence, and tracking.
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import sqlite3
import json
import os
from datetime import datetime
from pathlib import Path

# --- Database setup ---
DB_PATH = Path(__file__).parent / "applypilot.db"


def get_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    # Profiles table
    c.executescript("""
        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            data TEXT NOT NULL DEFAULT '{}',
            updated_at TEXT NOT NULL
        );
        INSERT OR IGNORE INTO profiles (id, data, updated_at) VALUES (1, '{}', datetime('now'));

        CREATE TABLE IF NOT EXISTS company_preferences (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            dream_companies TEXT NOT NULL DEFAULT '[]',
            interest_companies TEXT NOT NULL DEFAULT '[]',
            excluded_companies TEXT NOT NULL DEFAULT '[]',
            allow_recommendations INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL
        );
        INSERT OR IGNORE INTO company_preferences (id, id, dream_companies, interest_companies, excluded_companies, allow_recommendations, updated_at)
        VALUES (1, 1, '[]', '[]', '[]', 1, datetime('now'));

        CREATE TABLE IF NOT EXISTS career_goals (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            daily_goal INTEGER NOT NULL DEFAULT 5,
            weekly_goal INTEGER NOT NULL DEFAULT 25,
            min_compatibility REAL NOT NULL DEFAULT 60.0,
            discovery_frequency_min INTEGER NOT NULL DEFAULT 30,
            agent_enabled INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL
        );
        INSERT OR IGNORE INTO career_goals (id, id, daily_goal, weekly_goal, min_compatibility, discovery_frequency_min, agent_enabled, updated_at)
        VALUES (1, 1, 5, 25, 60.0, 30, 1, datetime('now'));

        CREATE TABLE IF NOT EXISTS internships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id TEXT NOT NULL UNIQUE,
            source TEXT NOT NULL,
            company TEXT NOT NULL,
            title TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            url TEXT NOT NULL DEFAULT '',
            skills_required TEXT NOT NULL DEFAULT '[]',
            raw_data TEXT NOT NULL DEFAULT '{}',
            discovered_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'discovered'
        );

        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            internship_id INTEGER NOT NULL,
            company TEXT NOT NULL,
            position TEXT NOT NULL,
            compatibility_score REAL NOT NULL DEFAULT 0.0,
            tailored_resume_url TEXT,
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
    """)
    conn.commit()
    conn.close()


# --- Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Start discovery scheduler if enabled
    from .discovery import start_discovery_scheduler, stop_discovery_scheduler
    start_discovery_scheduler()
    yield
    stop_discovery_scheduler()


app = FastAPI(
    title="ApplyPilot AI",
    description="Autonomous Career Copilot API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Profile endpoints ---
@app.get("/api/profile")
def get_profile():
    conn = get_db()
    row = conn.execute("SELECT data FROM profiles WHERE id=1").fetchone()
    conn.close()
    return json.loads(row["data"])


@app.put("/api/profile")
def update_profile(data: dict):
    conn = get_db()
    conn.execute(
        "UPDATE profiles SET data=?, updated_at=datetime('now') WHERE id=1",
        (json.dumps(data),),
    )
    conn.commit()
    conn.close()
    return {"status": "ok"}


# --- Company preferences ---
@app.get("/api/preferences/companies")
def get_company_preferences():
    conn = get_db()
    row = conn.execute("SELECT * FROM company_preferences WHERE id=1").fetchone()
    conn.close()
    return dict(row)


@app.put("/api/preferences/companies")
def update_company_preferences(data: dict):
    conn = get_db()
    conn.execute(
        """UPDATE company_preferences SET
           dream_companies=?, interest_companies=?, excluded_companies=?,
           allow_recommendations=?, updated_at=datetime('now') WHERE id=1""",
        (
            json.dumps(data.get("dream_companies", [])),
            json.dumps(data.get("interest_companies", [])),
            json.dumps(data.get("excluded_companies", [])),
            int(data.get("allow_recommendations", True)),
        ),
    )
    conn.commit()
    conn.close()
    return {"status": "ok"}


# --- Career goals ---
@app.get("/api/goals")
def get_goals():
    conn = get_db()
    row = conn.execute("SELECT * FROM career_goals WHERE id=1").fetchone()
    conn.close()
    return dict(row)


@app.put("/api/goals")
def update_goals(data: dict):
    conn = get_db()
    conn.execute(
        """UPDATE career_goals SET
           daily_goal=?, weekly_goal=?, min_compatibility=?,
           discovery_frequency_min=?, agent_enabled=?, updated_at=datetime('now')
           WHERE id=1""",
        (
            data.get("daily_goal", 5),
            data.get("weekly_goal", 25),
            data.get("min_compatibility", 60.0),
            data.get("discovery_frequency_min", 30),
            int(data.get("agent_enabled", True)),
        ),
    )
    conn.commit()
    conn.close()
    return {"status": "ok"}


# --- Internship discovery & ranking ---
@app.get("/api/internships")
def list_internships(
    status: str = Query("all"),
    limit: int = Query(50),
):
    conn = get_db()
    if status == "all":
        rows = conn.execute(
            "SELECT * FROM internships ORDER BY discovered_at DESC LIMIT ?", (limit,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM internships WHERE status=? ORDER BY discovered_at DESC LIMIT ?",
            (status, limit),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/discover/trigger")
def trigger_discovery():
    """Manually trigger the discovery agent."""
    from .discovery import run_discovery_once
    count = run_discovery_once()
    return {"status": "ok", "internships_found": count}


@app.post("/api/rank")
def rank_internships():
    """Re-rank all discovered internships against current profile."""
    from .ranking import rank_all_internships
    results = rank_all_internships()
    return {"status": "ok", "ranked": len(results)}


# --- Applications / Tracking ---
@app.get("/api/applications")
def list_applications():
    conn = get_db()
    rows = conn.execute("SELECT * FROM applications ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/applications")
def create_application(data: dict):
    conn = get_db()
    app_id = conn.execute(
        """INSERT INTO applications
           (internship_id, company, position, compatibility_score, status, created_at)
           VALUES (?, ?, ?, ?, 'saved', datetime('now'))""",
        (data.get("internship_id"), data.get("company"), data.get("position"), data.get("compatibility_score", 0)),
    ).lastrowid
    conn.commit()
    conn.close()
    return {"id": app_id, "status": "created"}


@app.patch("/api/applications/{app_id}")
def update_application(app_id: int, data: dict):
    conn = get_db()
    sets = []
    vals = []
    for k, v in data.items():
        if k == "status" and v == "applied":
            sets.append("status=?, applied_at=datetime('now')")
        else:
            sets.append(f"{k}=?")
        vals.append(v)
    vals.append(app_id)
    conn.execute(f"UPDATE applications SET {','.join(sets)} WHERE id=?", vals)
    conn.commit()
    conn.close()
    return {"status": "ok"}


# --- Dashboard stats ---
@app.get("/api/dashboard/stats")
def dashboard_stats():
    conn = get_db()
    profile = json.loads(conn.execute("SELECT data FROM profiles WHERE id=1").fetchone()["data"])
    goals = dict(conn.execute("SELECT * FROM career_goals WHERE id=1").fetchone())

    total_apps = conn.execute("SELECT COUNT(*) as c FROM applications WHERE status IN ('applied','interview','offer')").fetchone()["c"]
    today_apps = conn.execute(
        "SELECT COUNT(*) as c FROM applications WHERE status='applied' AND applied_at=date('now')"
    ).fetchone()["c"]
    week_apps = conn.execute(
        "SELECT COUNT(*) as c FROM applications WHERE status='applied' AND applied_at >= date('now','-7 days')"
    ).fetchone()["c"]

    total_internships = conn.execute("SELECT COUNT(*) as c FROM internships").fetchone()["c"]
    new_matches = conn.execute(
        "SELECT COUNT(*) as c FROM internships WHERE status='discovered'"
    ).fetchone()["c"]
    avg_compat = conn.execute(
        "SELECT AVG(compatibility_score) as a FROM applications"
    ).fetchone()["a"] or 0

    activity = conn.execute(
        "SELECT * FROM agent_activity ORDER BY timestamp DESC LIMIT 10"
    ).fetchall()

    conn.close()

    return {
        "profile": profile,
        "goals": goals,
        "applications": {
            "total": total_apps,
            "today": today_apps,
            "this_week": week_apps,
            "daily_goal": goals["daily_goal"],
            "weekly_goal": goals["weekly_goal"],
            "daily_progress": min(round(today_apps / max(goals["daily_goal"], 1) * 100, 1), 100),
            "weekly_progress": min(round(week_apps / max(goals["weekly_goal"], 1) * 100, 1), 100),
        },
        "internships": {
            "total": total_internships,
            "new_matches": new_matches,
            "avg_compatibility": round(avg_compat, 1),
        },
        "activity": [dict(a) for a in activity],
    }


# --- Resume Studio ---
@app.post("/api/resume/parse")
def parse_resume(file_data: dict):
    """Parse uploaded PDF resume and extract structured data."""
    from .resume import parse_resume_pdf
    try:
        result = parse_resume_pdf(file_data.get("content_b64", ""))
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/resume/tailor")
def tailor_resume(data: dict):
    """Generate a tailored resume for a specific internship."""
    from .resume import generate_tailored_resume
    try:
        result = generate_tailored_resume(
            profile=data.get("profile", {}),
            internship=data.get("internship", {}),
            template=data.get("template", "technical"),
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/resume/download/{resume_id}")
def download_resume(resume_id: str):
    """Get a generated resume PDF."""
    from pathlib import Path as P
    pdf_path = P(__file__).parent / "generated_resumes" / f"{resume_id}.pdf"
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Resume not found")
    from fastapi.responses import FileResponse
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=f"tailored_resume_{resume_id}.pdf")


# --- AI Application Answers ---
@app.post("/api/ai/answer")
def generate_answer(data: dict):
    """Generate a personalized answer for an application question."""
    from .ai_tools import generate_application_answer
    try:
        answer = generate_application_answer(
            question=data.get("question", ""),
            job_description=data.get("job_description", ""),
            profile=data.get("profile", {}),
        )
        return {"answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --- Extension API (for browser extension) ---
@app.get("/api/ext/profile")
def ext_get_profile():
    """Extension-safe profile endpoint (strips sensitive fields)."""
    conn = get_db()
    profile = json.loads(conn.execute("SELECT data FROM profiles WHERE id=1").fetchone()["data"])
    conn.close()
    # Return only what extension needs for autofill
    safe_fields = {
        "full_name": profile.get("full_name", ""),
        "email": profile.get("email", ""),
        "phone": profile.get("phone", ""),
        "university": profile.get("university", ""),
        "major": profile.get("major", ""),
        "degree": profile.get("degree", ""),
        "gpa": profile.get("gpa", ""),
        "graduation_date": profile.get("graduation_date", ""),
        "linkedin": profile.get("linkedin", ""),
        "github": profile.get("github", ""),
        "portfolio": profile.get("portfolio", ""),
        "skills_technical": profile.get("skills_technical", []),
        "work_experience": profile.get("work_experience", []),
        "projects": profile.get("projects", []),
    }
    return safe_fields


@app.post("/api/ext/analyze-fields")
def ext_analyze_fields(data: dict):
    """AI-powered field analysis for browser extension."""
    from .ai_tools import analyze_application_fields
    try:
        result = analyze_application_fields(fields=data.get("fields", []), profile=data.get("profile", {}))
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}
