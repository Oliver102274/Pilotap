"""
ApplyPilot AI - Unit tests for the ranking algorithm and duplicate detection.
Runs against a temporary database so the demo database is never touched.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

# Point the database at a throwaway file before app.db is imported.
_TMP_DB = Path(tempfile.gettempdir()) / "applypilot_pytest.db"
os.environ["APPLYPILOT_DB"] = str(_TMP_DB)

from app import db  # noqa: E402
from app.ranking import DEFAULT_WEIGHTS, score_internship  # noqa: E402


PROFILE = {
    "full_name": "Test Student",
    "email": "test@example.edu",
    "university": "State University",
    "degree": "Bachelor of Science",
    "major": "Data Science",
    "gpa": "3.9",
    "graduation_date": "2027-05-15",
    "skills_technical": ["Python", "SQL", "Machine Learning", "Pandas", "PyTorch"],
    "skills_soft": ["Communication"],
    "work_experience": [{"role": "Data Analyst Intern", "company": "Example Co"}],
    "projects": [{"name": "VisionProject", "description": "Image classification with PyTorch", "tech": ["Python"]}],
    "career_interests": ["Data Science", "Machine Learning"],
    "preferred_locations": ["Remote"],
    "work_type_preference": "Remote",
}

AI_INTERNSHIP = {
    "company": "Google",
    "title": "AI/ML Research Intern",
    "location": "Remote",
    "description": "Work on machine learning research using Python and PyTorch. Bachelor's degree required.",
    "skills_required": ["Python", "Machine Learning", "PyTorch"],
}

FINANCE_INTERNSHIP = {
    "company": "Walmart",
    "title": "Finance Analyst Intern",
    "location": "Bentonville, AR",
    "description": "Support corporate finance: forecasting, valuation and reporting to leadership.",
    "skills_required": ["Excel", "Finance"],
}


def _prefs(dream=None, interest=None, excluded=None, allow=True):
    return {
        "dream": dream or [],
        "interest": interest or [],
        "excluded": excluded or [],
        "allow_others": allow,
    }


def test_weights_sum_to_one():
    assert abs(sum(DEFAULT_WEIGHTS.values()) - 1.0) < 1e-9


def test_score_within_range():
    result = score_internship(AI_INTERNSHIP, PROFILE, _prefs())
    assert 0 <= result["score"] <= 100
    assert len(result["breakdown"]) == 6


def test_dream_company_outranks_other():
    dream = score_internship(AI_INTERNSHIP, PROFILE, _prefs(dream=["Google"]))
    other = score_internship(AI_INTERNSHIP, PROFILE, _prefs())
    assert dream["score"] > other["score"]
    assert dream["breakdown"]["company_preference"] == 100.0


def test_excluded_company_scores_zero_on_company_factor():
    result = score_internship(AI_INTERNSHIP, PROFILE, _prefs(excluded=["Google"]))
    assert result["breakdown"]["company_preference"] == 0.0
    assert result["company_status"] == "Excluded"
    assert any("exclusion" in w.lower() for w in result["warnings"])


def test_deterministic():
    first = score_internship(AI_INTERNSHIP, PROFILE, _prefs(dream=["Google"]))
    second = score_internship(AI_INTERNSHIP, PROFILE, _prefs(dream=["Google"]))
    assert first["score"] == second["score"]
    assert first["explanation"] == second["explanation"]


def test_explanation_is_not_a_hiring_probability():
    result = score_internship(AI_INTERNSHIP, PROFILE, _prefs())
    assert "hiring probability" in result["explanation"].lower()


def test_career_interest_lifts_score():
    with_interest = score_internship(AI_INTERNSHIP, PROFILE, _prefs())
    without = score_internship(
        AI_INTERNSHIP, {**PROFILE, "career_interests": []}, _prefs()
    )
    assert with_interest["breakdown"]["career_interests"] > without["breakdown"]["career_interests"]


def test_duplicate_detection():
    """The same source_id must never be stored twice."""
    db.DB_PATH = _TMP_DB
    db.init_db()
    conn = db.get_db()
    try:
        conn.execute("DELETE FROM internships")
        conn.commit()

        row = {
            "source_id": "test-duplicate-1",
            "source": "demo",
            "company": "Example",
            "title": "Data Intern",
            "location": "Remote",
            "description": "Test posting",
            "url": "https://example.test/job",
            "skills_required": json.dumps(["Python"]),
        }
        conn.execute(
            """INSERT INTO internships
               (source_id, source, company, title, location, description, url,
                skills_required, raw_data, discovered_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, '{}', '2026-01-01T00:00:00')""",
            (
                row["source_id"], row["source"], row["company"], row["title"],
                row["location"], row["description"], row["url"], row["skills_required"],
            ),
        )
        conn.commit()
        count = conn.execute(
            "SELECT COUNT(*) AS c FROM internships WHERE source_id = ?", (row["source_id"],)
        ).fetchone()["c"]
        assert count == 1

        # A second insert with the same source_id must be rejected by the UNIQUE index.
        failed = False
        try:
            conn.execute(
                """INSERT INTO internships
                   (source_id, source, company, title, location, description, url,
                    skills_required, raw_data, discovered_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, '{}', '2026-01-01T00:00:00')""",
                (
                    row["source_id"], row["source"], row["company"], row["title"],
                    row["location"], row["description"], row["url"], row["skills_required"],
                ),
            )
            conn.commit()
        except Exception:
            failed = True
        assert failed, "duplicate source_id should violate the UNIQUE constraint"
    finally:
        conn.close()
        if _TMP_DB.exists():
            _TMP_DB.unlink()
