"""
ApplyPilot AI - FastAPI Backend
Career copilot API server: discovery, ranking, resume intelligence, and tracking.
"""

import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from . import db
from .db import get_db, json_loads


# --- Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    from .discovery import start_discovery_scheduler, stop_discovery_scheduler
    start_discovery_scheduler()
    yield
    stop_discovery_scheduler()


app = FastAPI(
    title="ApplyPilot AI",
    description="Autonomous Career Copilot API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:8080", "http://127.0.0.1:8080",
        "http://localhost:8000", "http://127.0.0.1:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# Profile
# ============================================================================
@app.get("/api/profile")
def get_profile():
    return db.get_profile()


@app.put("/api/profile")
def update_profile(data: dict):
    db.save_profile(data)
    return {"status": "ok"}


# ============================================================================
# Company preferences
# ============================================================================
@app.get("/api/preferences/companies")
def get_company_preferences():
    prefs = db.get_company_prefs()
    return {
        "dream_companies": prefs["dream"],
        "interest_companies": prefs["interest"],
        "excluded_companies": prefs["excluded"],
        "allow_recommendations": prefs["allow_others"],
    }


@app.put("/api/preferences/companies")
def update_company_preferences(data: dict):
    db.save_company_prefs(data)
    return {"status": "ok"}


# ============================================================================
# Goals
# ============================================================================
@app.get("/api/goals")
def get_goals():
    return db.get_goals()


@app.put("/api/goals")
def update_goals(data: dict):
    db.save_goals(data)
    return {"status": "ok"}


# ============================================================================
# Internships, discovery and ranking
# ============================================================================
def _serialize_internship(row, ranking=None):
    intern = dict(row)
    intern["skills_required"] = json_loads(intern.get("skills_required"), [])
    intern["raw_data"] = json_loads(intern.get("raw_data"), {})
    if ranking is not None:
        intern["compatibility_score"] = ranking["score"]
        intern["ranking_details"] = ranking
    return intern


def _ranked_internships(status: str = "all", limit: int = 50):
    """Return internships scored against the current profile, best first."""
    from .ranking import score_internship

    profile = db.get_profile()
    prefs = db.get_company_prefs()

    conn = get_db()
    try:
        if status and status != "all":
            rows = conn.execute(
                "SELECT * FROM internships WHERE status = ? ORDER BY discovered_at DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM internships ORDER BY discovered_at DESC LIMIT ?", (limit,)
            ).fetchall()
    finally:
        conn.close()

    scored = []
    for row in rows:
        intern = dict(row)
        intern["skills_required"] = json_loads(intern.get("skills_required"), [])
        ranking = score_internship(intern, profile, prefs)
        scored.append(_serialize_internship(row, ranking))

    scored.sort(key=lambda x: x.get("compatibility_score", 0), reverse=True)
    return scored


@app.get("/api/internships")
def list_internships(status: str = Query("all"), limit: int = Query(50)):
    return _ranked_internships(status, limit)


@app.post("/api/discover/trigger")
def trigger_discovery():
    """Manually trigger the discovery agent."""
    from .discovery import run_discovery_once
    result = run_discovery_once()
    return {
        "status": "ok",
        "internships_found": result.get("new_found", 0),
        "is_demo_data": result.get("is_demo_data", True),
    }


@app.post("/api/rank")
def rank_internships():
    """Re-rank all discovered internships against the current profile."""
    from .ranking import rank_all_internships
    results = rank_all_internships()
    return {"status": "ok", "ranked": len(results)}


@app.patch("/api/internships/{internship_id}")
def update_internship(internship_id: int, data: dict):
    status = data.get("status")
    if not status:
        raise HTTPException(status_code=400, detail="status is required")
    conn = get_db()
    try:
        conn.execute("UPDATE internships SET status = ? WHERE id = ?", (status, internship_id))
        conn.commit()
    finally:
        conn.close()
    return {"status": "ok"}


# ============================================================================
# Agent status
# ============================================================================
@app.get("/api/agent/status")
def agent_status():
    goals = db.get_goals()
    state = db.get_agent_state()

    conn = get_db()
    try:
        total = conn.execute("SELECT COUNT(*) AS c FROM internships").fetchone()["c"]
        new_matches = conn.execute(
            "SELECT COUNT(*) AS c FROM internships WHERE status = 'discovered'"
        ).fetchone()["c"]
        activity = conn.execute(
            "SELECT * FROM agent_activity ORDER BY timestamp DESC LIMIT 10"
        ).fetchall()
    finally:
        conn.close()

    enabled = bool(goals.get("agent_enabled", True))
    return {
        "enabled": enabled,
        "status": "active" if enabled else "paused",
        "last_search": state.get("last_search"),
        "next_search": state.get("next_search"),
        "total_discovered": total,
        "new_matches": new_matches,
        "is_demo_data": state.get("is_demo_data", True),
        "recent_activity": [dict(a) for a in activity],
    }


@app.post("/api/agent/toggle")
def toggle_agent(data: dict):
    enabled = bool(data.get("enabled", True))
    goals = db.get_goals()
    goals["agent_enabled"] = enabled
    db.save_goals(goals)
    db.log_activity("agent_toggle", {"enabled": enabled})
    return {"status": "ok", "enabled": enabled}


# ============================================================================
# Applications
# ============================================================================
@app.get("/api/applications")
def list_applications():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM applications ORDER BY created_at DESC").fetchall()
    finally:
        conn.close()

    apps = []
    for row in rows:
        app = dict(row)
        app["application_answers"] = json_loads(app.get("application_answers"), {})
        apps.append(app)
    return apps


@app.post("/api/applications")
def create_application(data: dict):
    """Track an internship as an application."""
    internship_id = data.get("internship_id")
    source_id = data.get("source_id")
    company = data.get("company", "")
    position = data.get("position", "")
    description = data.get("job_description", "")
    url = data.get("job_url", "")

    # Fill gaps from the stored internship when only an id was supplied.
    if internship_id is not None and (not company or not position or not description):
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT * FROM internships WHERE id = ?", (internship_id,)
            ).fetchone()
        finally:
            conn.close()
        if row:
            company = company or row["company"]
            position = position or row["title"]
            description = description or row["description"]
            url = url or row["url"]
            source_id = source_id or row["source_id"]

    if not company and not position:
        raise HTTPException(status_code=400, detail="company and position are required")

    status = data.get("status", "saved")
    conn = get_db()
    try:
        app_id = conn.execute(
            """INSERT INTO applications
               (internship_id, source_id, company, position, job_description, job_url,
                compatibility_score, tailored_resume_url, tailored_resume_id,
                application_answers, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                internship_id, source_id, company, position, description, url,
                float(data.get("compatibility_score", 0) or 0),
                data.get("tailored_resume_url"),
                data.get("tailored_resume_id"),
                json.dumps(data.get("application_answers", {}) or {}),
                status,
                datetime.utcnow().isoformat(),
            ),
        ).lastrowid
        conn.commit()
    finally:
        conn.close()

    db.log_activity("application_created", {"company": company, "position": position})
    return {"id": app_id, "status": "created"}


@app.patch("/api/applications/{app_id}")
def update_application(app_id: int, data: dict):
    """Update a tracked application. `status: "applied"` stamps applied_at."""
    allowed = {
        "status", "notes", "tailored_resume_url", "tailored_resume_id",
        "application_answers", "compatibility_score", "job_description", "job_url",
    }
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        raise HTTPException(status_code=400, detail="no updatable fields supplied")

    sets = []
    vals = []
    for key, value in updates.items():
        if key == "application_answers":
            sets.append("application_answers = ?")
            vals.append(json.dumps(value or {}))
        elif key == "compatibility_score":
            sets.append("compatibility_score = ?")
            vals.append(float(value or 0))
        elif key == "status" and value == "applied":
            sets.append("status = ?")
            vals.append(value)
            sets.append("applied_at = ?")
            vals.append(datetime.utcnow().isoformat())
        else:
            sets.append(f"{key} = ?")
            vals.append(value)

    vals.append(app_id)
    conn = get_db()
    try:
        conn.execute(f"UPDATE applications SET {', '.join(sets)} WHERE id = ?", vals)
        conn.commit()
    finally:
        conn.close()

    if "status" in updates:
        db.log_activity("application_status", {"id": app_id, "status": updates["status"]})
    return {"status": "ok"}


@app.get("/api/applications/summary")
def applications_summary():
    """Goal progress and status counts for the tracker."""
    goals = db.get_goals()
    conn = get_db()
    try:
        by_status = {
            row["status"]: row["c"]
            for row in conn.execute(
                "SELECT status, COUNT(*) AS c FROM applications GROUP BY status"
            ).fetchall()
        }
        today = conn.execute(
            """SELECT COUNT(*) AS c FROM applications
               WHERE status IN ('applied','interview','offer') AND applied_at >= date('now')"""
        ).fetchone()["c"]
        week = conn.execute(
            """SELECT COUNT(*) AS c FROM applications
               WHERE status IN ('applied','interview','offer') AND applied_at >= date('now','-7 days')"""
        ).fetchone()["c"]
        streak = _application_streak(conn)
    finally:
        conn.close()

    daily_goal = max(int(goals.get("daily_goal", 5) or 5), 1)
    weekly_goal = max(int(goals.get("weekly_goal", 25) or 25), 1)
    return {
        "total": sum(by_status.values()),
        "by_status": by_status,
        "today": today,
        "this_week": week,
        "streak_days": streak,
        "daily_goal": daily_goal,
        "weekly_goal": weekly_goal,
        "daily_progress": round(min(today / daily_goal * 100, 100), 1),
        "weekly_progress": round(min(week / weekly_goal * 100, 100), 1),
    }


def _application_streak(conn) -> int:
    """Count consecutive days (ending today or yesterday) with a recorded application."""
    rows = conn.execute(
        """SELECT DISTINCT date(applied_at) AS day FROM applications
           WHERE applied_at IS NOT NULL ORDER BY day DESC LIMIT 400"""
    ).fetchall()
    days = {r["day"] for r in rows}
    if not days:
        return 0

    today = datetime.utcnow().date()
    streak = 0
    cursor = today
    # Allow the streak to start yesterday when nothing was logged yet today.
    if cursor.isoformat() not in days:
        cursor = today - timedelta(days=1)
    while cursor.isoformat() in days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


# ============================================================================
# Dashboard
# ============================================================================
@app.get("/api/dashboard/stats")
def dashboard_stats():
    profile = db.get_profile()
    goals = db.get_goals()

    conn = get_db()
    try:
        completed_statuses = ("applied", "interview", "offer")
        placeholders = ",".join("?" * len(completed_statuses))
        total_apps = conn.execute(
            f"SELECT COUNT(*) AS c FROM applications WHERE status IN ({placeholders})",
            completed_statuses,
        ).fetchone()["c"]
        today_apps = conn.execute(
            f"""SELECT COUNT(*) AS c FROM applications
                WHERE status IN ({placeholders}) AND applied_at >= date('now')""",
            completed_statuses,
        ).fetchone()["c"]
        week_apps = conn.execute(
            f"""SELECT COUNT(*) AS c FROM applications
                WHERE status IN ({placeholders}) AND applied_at >= date('now','-7 days')""",
            completed_statuses,
        ).fetchone()["c"]
        in_progress = conn.execute(
            """SELECT COUNT(*) AS c FROM applications
               WHERE status IN ('saved','preparing','ready_to_apply','in_progress')"""
        ).fetchone()["c"]
        avg_compat = conn.execute(
            "SELECT AVG(compatibility_score) AS a FROM applications"
        ).fetchone()["a"] or 0.0
        total_internships = conn.execute("SELECT COUNT(*) AS c FROM internships").fetchone()["c"]
        new_matches = conn.execute(
            "SELECT COUNT(*) AS c FROM internships WHERE status = 'discovered'"
        ).fetchone()["c"]
        activity = conn.execute(
            "SELECT * FROM agent_activity ORDER BY timestamp DESC LIMIT 10"
        ).fetchall()
        notifications = conn.execute(
            "SELECT * FROM notifications ORDER BY created_at DESC LIMIT 10"
        ).fetchall()
    finally:
        conn.close()

    ranked = _ranked_internships("all", 50)
    prefs = db.get_company_prefs()
    dream_set = set(prefs["dream"])
    dream_matches = sum(1 for i in ranked if i.get("company") in dream_set)
    agent_state = db.get_agent_state()

    daily_goal = max(int(goals.get("daily_goal", 5) or 5), 1)
    weekly_goal = max(int(goals.get("weekly_goal", 25) or 25), 1)

    return {
        "profile": profile,
        "goals": goals,
        "applications": {
            "total": total_apps,
            "today": today_apps,
            "this_week": week_apps,
            "daily_goal": daily_goal,
            "weekly_goal": weekly_goal,
            "daily_progress": round(min(today_apps / daily_goal * 100, 100), 1),
            "weekly_progress": round(min(week_apps / weekly_goal * 100, 100), 1),
            "streak_days": _streak_days(),
            "in_progress": in_progress,
            "completed": total_apps,
        },
        "internships": {
            "total": total_internships,
            "new_matches": new_matches,
            "avg_compatibility": round(float(avg_compat), 1),
            "dream_company_matches": dream_matches,
            "top_matches": ranked[:3],
        },
        "activity": [dict(a) for a in activity],
        "agent": {
            "status": "active" if goals.get("agent_enabled", True) else "paused",
            "last_search": agent_state.get("last_search"),
            "next_search": agent_state.get("next_search"),
            "is_demo_data": agent_state.get("is_demo_data", True),
        },
        "notifications": [dict(n) for n in notifications],
    }


def _streak_days() -> int:
    conn = get_db()
    try:
        return _application_streak(conn)
    finally:
        conn.close()


# ============================================================================
# Resume Studio
# ============================================================================
@app.get("/api/resume/templates")
def resume_templates():
    from .resume_templates import TEMPLATE_LIST
    return {"templates": TEMPLATE_LIST}


@app.post("/api/resume/parse")
def parse_resume(file_data: dict):
    """Parse an uploaded PDF resume and extract structured profile data."""
    from .resume import parse_resume_pdf
    try:
        result = parse_resume_pdf(file_data.get("content_b64", ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # pragma: no cover - defensive
        raise HTTPException(status_code=400, detail=f"Could not parse resume: {exc}")
    return result


@app.post("/api/resume/tailor")
def tailor_resume(data: dict):
    """Generate a tailored resume for a specific internship."""
    from .resume import generate_tailored_resume
    try:
        result = generate_tailored_resume(
            profile=data.get("profile") or db.get_profile(),
            internship=data.get("internship") or {},
            template=data.get("template", "") or "",
            custom_content=data.get("custom_content"),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Resume tailoring failed: {exc}")

    # Remember the tailored resume against the tracked application, if any.
    app_id = data.get("application_id")
    if app_id and result.get("resume_id"):
        conn = get_db()
        try:
            conn.execute(
                """UPDATE applications SET tailored_resume_url = ?, tailored_resume_id = ?,
                   compatibility_score = COALESCE(NULLIF(?, 0), compatibility_score)
                   WHERE id = ?""",
                (
                    result.get("pdf_url", ""),
                    result.get("resume_id"),
                    float((data.get("internship") or {}).get("compatibility_score") or 0),
                    app_id,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    return result


@app.get("/api/resume/download/{resume_id}")
def download_resume(resume_id: str):
    """Serve a generated tailored resume PDF."""
    safe_id = "".join(ch for ch in resume_id if ch.isalnum() or ch in "-_")
    pdf_path = db.RESUME_DIR / f"{safe_id}.pdf"
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Resume not found")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"tailored_resume_{safe_id}.pdf",
    )


# ============================================================================
# AI answers
# ============================================================================
@app.post("/api/ai/answer")
def generate_answer(data: dict):
    """Generate a personalized answer for an application question."""
    from .ai_tools import generate_answer_detailed
    try:
        return generate_answer_detailed(
            question=data.get("question", ""),
            job_description=data.get("job_description", ""),
            profile=data.get("profile") or db.get_profile(),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Answer generation failed: {exc}")


# ============================================================================
# Extension-facing
# ============================================================================
@app.get("/api/ext/profile")
def ext_get_profile():
    """Profile subset the browser extension may use for autofill."""
    profile = db.get_profile()
    return {
        "full_name": profile.get("full_name", ""),
        "email": profile.get("email", ""),
        "phone": profile.get("phone", ""),
        "location": profile.get("location", ""),
        "university": profile.get("university", ""),
        "degree": profile.get("degree", ""),
        "major": profile.get("major", ""),
        "gpa": profile.get("gpa", ""),
        "graduation_date": profile.get("graduation_date", ""),
        "linkedin": profile.get("linkedin", ""),
        "github": profile.get("github", ""),
        "portfolio": profile.get("portfolio", ""),
        "skills_technical": profile.get("skills_technical", []),
        "work_experience": profile.get("work_experience", []),
        "projects": profile.get("projects", []),
    }


@app.post("/api/ext/analyze-fields")
def ext_analyze_fields(data: dict):
    """Map detected form fields onto verified profile data."""
    from .ai_tools import analyze_application_fields
    try:
        return analyze_application_fields(
            fields=data.get("fields", []),
            profile=data.get("profile") or db.get_profile(),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Field analysis failed: {exc}")


@app.post("/api/ext/answer")
def ext_answer(data: dict):
    """Generate a personalized answer for a detected application question."""
    from .ai_tools import generate_answer_detailed
    try:
        return generate_answer_detailed(
            question=data.get("question", ""),
            job_description=data.get("job_description", ""),
            profile=data.get("profile") or db.get_profile(),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Answer generation failed: {exc}")


@app.get("/api/ext/job-context")
def ext_job_context(source_id: str = Query(...)):
    """Job details for the posting the extension is currently viewing."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM internships WHERE source_id = ?", (source_id,)
        ).fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Posting not found")

    job = dict(row)
    job["skills_required"] = json_loads(job.get("skills_required"), [])
    job.pop("raw_data", None)
    return job


# ============================================================================
# Notifications
# ============================================================================
@app.get("/api/notifications")
def list_notifications():
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM notifications ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


@app.post("/api/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int):
    conn = get_db()
    try:
        conn.execute("UPDATE notifications SET read = 1 WHERE id = ?", (notification_id,))
        conn.commit()
    finally:
        conn.close()
    return {"status": "ok"}


# ============================================================================
# Demo mode
# ============================================================================
@app.get("/api/demo/profile")
def demo_profile():
    """Fictional student profile for the hackathon demonstration."""
    from .demo_data import DEMO_PROFILE
    return DEMO_PROFILE


@app.post("/api/demo/reset")
def demo_reset():
    """Reset demo data to a clean, known state.

    Internships are intentionally NOT seeded here: the demonstration flow has the
    user press "Search Now" so the discovery agent visibly finds opportunities.
    """
    from .demo_data import DEMO_PROFILE, DEMO_COMPANY_PREFS, DEMO_GOALS

    conn = get_db()
    try:
        conn.execute("DELETE FROM applications")
        conn.execute("DELETE FROM notifications")
        conn.execute("DELETE FROM agent_activity")
        conn.execute("DELETE FROM internships")
        conn.commit()
    finally:
        conn.close()

    db.save_profile(DEMO_PROFILE)
    db.save_company_prefs(DEMO_COMPANY_PREFS)
    db.save_goals(DEMO_GOALS)
    db.set_agent_state(last_search=None, next_search=None, is_demo_data=True)
    db.log_activity("demo_reset", {"source": "demo"})

    return {"status": "ok", "internships_found": 0, "note": "Press Search Now to run discovery."}


# ============================================================================
# Health
# ============================================================================
@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "applypilot-api",
        "version": "0.2.0",
    }
