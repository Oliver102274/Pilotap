"""
ApplyPilot AI - Internship Ranking Algorithm
Explainable compatibility scoring with configurable weights.
"""

import json
import sqlite3
from pathlib import Path

# Default weights (configurable)
DEFAULT_WEIGHTS = {
    "technical_skills": 0.30,
    "qualifications": 0.25,
    "career_interests": 0.20,
    "company_preference": 0.15,
    "location_preferences": 0.05,
    "experience_projects": 0.05,
}


def _get_db():
    DB_PATH = Path(__file__).parent.parent / "applypilot.db"
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _get_profile() -> dict:
    conn = _get_db()
    row = conn.execute("SELECT data FROM profiles WHERE id=1").fetchone()
    conn.close()
    return json.loads(row["data"])


def _get_company_prefs() -> dict:
    conn = _get_db()
    row = conn.execute(
        "SELECT dream_companies, interest_companies, excluded_companies, allow_recommendations FROM company_preferences WHERE id=1"
    ).fetchone()
    return {
        "dream": json.loads(row["dream_companies"]),
        "interest": json.loads(row["interest_companies"]),
        "excluded": json.loads(row["excluded_companies"]),
        "allow_others": bool(row["allow_recommendations"]),
    }


def score_internship(internship: dict, profile: dict, prefs: dict) -> dict:
    """
    Score a single internship against the user's profile.
    Returns dict with score, breakdown, and explanation.
    """
    scores = {}
    weights = DEFAULT_WEIGHTS.copy()

    # 1. Technical skills match (30%)
    user_skills = set(s.lower() for s in profile.get("skills_technical", []))
    required_skills = internship.get("skills_required", [])
    if isinstance(required_skills, str):
        required_skills = json.loads(required_skills)
    req_skill_set = set(s.lower() for s in required_skills)

    if req_skill_set:
        matched = len(user_skills & req_skill_set)
        scores["technical_skills"] = (matched / len(req_skill_set)) * 100
    else:
        scores["technical_skills"] = 50.0  # neutral when no skills listed

    # 2. Required qualifications (25%)
    qual_score = 50.0
    missing_quals = []
    matching_quals = []

    # Check education level
    degree = profile.get("degree", "").lower()
    major = profile.get("major", "").lower()
    desc_lower = internship.get("description", "").lower()

    if any(w in desc_lower for w in ["bachelor", "bs", "ba", "undergraduate"]):
        if degree or profile.get("university"):
            qual_score += 15
            matching_quals.append("Meets education requirement")
        else:
            missing_quals.append("Education requirement unclear")

    if any(w in desc_lower for w in ["python", "programming", "coding"]):
        if any(s in user_skills for s in ["python", "java", "javascript", "c++", "sql"]):
            qual_score += 10
            matching_quals.append("Has relevant programming skills")

    if "gpa" in desc_lower.lower() and profile.get("gpa"):
        try:
            gpa_val = float(profile["gpa"])
            if gpa_val >= 3.5:
                qual_score += 10
                matching_quals.append(f"Strong GPA ({gpa_val})")
        except (ValueError, TypeError):
            pass

    scores["qualifications"] = min(qual_score, 100)

    # 3. Career interests alignment (20%)
    user_interests = [i.lower() for i in profile.get("career_interests", [])]
    title_lower = internship["title"].lower()
    desc_lower = internship.get("description", "").lower()

    interest_score = 20.0  # base
    interest_map = {
        "data science": ["data science", "data analyst", "analytics"],
        "artificial intelligence": ["ai", "machine learning", "ml", "deep learning", "artificial intelligence"],
        "software engineering": ["software engineer", "developer", "sde", "backend", "frontend"],
        "cybersecurity": ["cyber security", "security", "information security"],
        "research": ["research", "scientist"],
        "finance": ["finance", "quantitative", "trading"],
    }

    if not user_interests:
        interest_score += 40  # neutral when no preferences set
    else:
        for interest, keywords in interest_map.items():
            if interest in user_interests:
                if any(kw in title_lower or kw in desc_lower for kw in keywords):
                    interest_score += 60
                    break

    scores["career_interests"] = min(interest_score, 100)

    # 4. Company preference (15%)
    company = internship["company"]
    if company in prefs.get("excluded", []):
        scores["company_preference"] = 0.0
    elif company in prefs.get("dream", []):
        scores["company_preference"] = 100.0
    elif company in prefs.get("interest", []):
        scores["company_preference"] = 75.0
    elif prefs.get("allow_others", True):
        scores["company_preference"] = 50.0
    else:
        scores["company_preference"] = 10.0

    # 5. Location preference (5%)
    preferred_locations = [l.lower() for l in profile.get("preferred_locations", [])]
    work_type = profile.get("work_type_preference", "").lower()
    location = internship.get("location", "").lower()

    loc_score = 50.0
    if any(pl in location for pl in preferred_locations):
        loc_score += 40
    if "remote" in work_type and "remote" in location:
        loc_score += 30
    elif "hybrid" in work_type and "hybrid" in location:
        loc_score += 20
    scores["location_preferences"] = min(loc_score, 100)

    # 6. Experience & projects (5%)
    exp_score = 30.0
    has_exp = bool(profile.get("work_experience"))
    has_projects = bool(profile.get("projects"))

    if has_exp:
        exp_score += 35
    if has_projects:
        exp_score += 35
    scores["experience_projects"] = min(exp_score, 100)

    # Calculate weighted total
    total_score = sum(scores[k] * weights[k] for k in weights)

    # Determine eligibility warnings
    warnings = []
    if company in prefs.get("excluded", []):
        warnings.append("Company is on your exclusion list")
    if scores["technical_skills"] < 30:
        warnings.append("Low technical skill match")
    if not profile.get("university"):
        warnings.append("Education information not verified")

    # Find relevant projects
    relevant_projects = []
    for proj in profile.get("projects", []):
        proj_name = proj.get("name", "").lower()
        proj_desc = proj.get("description", "").lower()
        proj_text = f"{proj_name} {proj_desc}"
        if any(kw in proj_text for kw in list(req_skill_set)[:3]) or any(kw in proj_text for kw in title_lower.split()[:3]):
            relevant_projects.append(proj)

    return {
        "score": round(total_score, 1),
        "breakdown": {k: round(v, 1) for k, v in scores.items()},
        "matching_qualifications": matching_quals,
        "missing_qualifications": missing_quals,
        "relevant_projects": relevant_projects[:3],
        "warnings": warnings,
        "company_status": (
            "Dream" if company in prefs.get("dream", [])
            else "Interest" if company in prefs.get("interest", [])
            else "Excluded" if company in prefs.get("excluded", [])
            else "Other"
        ),
    }


def rank_all_internships() -> list:
    """Re-rank all discovered internships and update their scores."""
    conn = _get_db()
    internships = conn.execute("SELECT * FROM internships").fetchall()
    profile = _get_profile()
    prefs = _get_company_prefs()

    results = []
    for internship in internships:
        intern_dict = dict(internship)
        ranking = score_internship(intern_dict, profile, prefs)
        results.append({
            **intern_dict,
            "compatibility_score": ranking["score"],
            "ranking_details": ranking,
        })

    # Sort by score descending
    results.sort(key=lambda x: x.get("compatibility_score", 0), reverse=True)

    # Log activity
    from datetime import datetime
    conn.execute(
        """INSERT INTO agent_activity (action, details, timestamp)
           VALUES (?, ?, ?)""",
        ("ranking_run", json.dumps({"ranked": len(results)}), datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()

    return results
