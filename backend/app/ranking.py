"""
ApplyPilot AI - Internship Ranking Algorithm
Explainable, deterministic compatibility scoring with configurable weights.
"""

import json
from datetime import datetime

from . import db
from .db import get_db

# Default weights (configurable). They sum to 1.0.
DEFAULT_WEIGHTS = {
    "technical_skills": 0.30,
    "qualifications": 0.25,
    "career_interests": 0.20,
    "company_preference": 0.15,
    "location_preferences": 0.05,
    "experience_projects": 0.05,
}

WEIGHT_LABELS = {
    "technical_skills": "Technical skills match",
    "qualifications": "Required qualifications",
    "career_interests": "Career interests",
    "company_preference": "Company preferences",
    "location_preferences": "Location and work preferences",
    "experience_projects": "Relevant experience and projects",
}

# Career interest -> keywords that signal a matching internship.
INTEREST_KEYWORDS = {
    "data science": ["data science", "data scientist", "data analyst", "analytics", "business intelligence"],
    "artificial intelligence": ["artificial intelligence", "machine learning", "deep learning", "nlp", "computer vision"],
    "machine learning": ["machine learning", "deep learning", "pytorch", "tensorflow", "model training"],
    "data analytics": ["data analyst", "analytics", "business intelligence", "reporting", "dashboards"],
    "software engineering": ["software engineer", "software engineering", "swe", "developer", "backend", "frontend", "full stack", "systems engineer"],
    "cybersecurity": ["cyber security", "cybersecurity", "information security", "security engineer", "appsec"],
    "finance": ["finance", "quantitative", "trading", "accounting", "investment", "valuation"],
    "business intelligence": ["business intelligence", "analytics", "data warehouse", "dashboards", "reporting"],
    "research": ["research", "scientist", "phd", "postdoc", "research assistant", "publication"],
}

# Keyword -> skills that make a project or role count as relevant.
PROJECT_RELEVANCE_HINTS = [
    "machine learning", "deep learning", "artificial intelligence", "nlp", "computer vision",
    "data science", "analytics", "statistics", "sql", "python", "model", "prediction",
    "forecast", "dashboard", "visualization", "data pipeline", "etl", "pandas",
    "tensorflow", "pytorch", "scikit", "time series", "classifier",
]

SKILL_ALIASES = {
    "ml": "machine learning",
    "ai": "artificial intelligence",
    "dl": "deep learning",
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "bi": "business intelligence",
    "ds": "data science",
    "nlp": "natural language processing",
    "cv": "computer vision",
    "gcp": "google cloud",
    "aws": "amazon web services",
    "llm": "large language model",
    "llms": "large language model",
}


def _normalize_skill(skill: str) -> str:
    lowered = str(skill).strip().lower()
    return SKILL_ALIASES.get(lowered, lowered)


def _skill_set(values) -> set:
    return {_normalize_skill(v) for v in (values or []) if str(v).strip()}


def score_internship(internship: dict, profile: dict, prefs: dict) -> dict:
    """
    Score one internship against the user's verified profile.

    Fully deterministic: the same profile and posting always produce the same
    score, so the number can be explained and audited.
    """
    scores = {}

    user_skills = _skill_set(profile.get("skills_technical", []))
    required_skills = internship.get("skills_required") or []
    if isinstance(required_skills, str):
        try:
            required_skills = json.loads(required_skills)
        except ValueError:
            required_skills = []
    req_skill_set = _skill_set(required_skills)

    description = internship.get("description", "") or ""
    title = internship.get("title", "") or ""
    haystack = f"{title} {description}".lower()

    # --- 1. Technical skills match (30%) ---------------------------------
    if req_skill_set:
        matched_skills = sorted(user_skills & req_skill_set)
        scores["technical_skills"] = (len(matched_skills) / len(req_skill_set)) * 100
    else:
        # Fall back to skills named in the description when none are structured.
        desc_skills = {h for h in PROJECT_RELEVANCE_HINTS if h in haystack}
        if desc_skills:
            matched_skills = sorted(user_skills & desc_skills)
            scores["technical_skills"] = (len(matched_skills) / len(desc_skills)) * 100
        else:
            matched_skills = []
            scores["technical_skills"] = 50.0  # neutral when nothing is specified

    # --- 2. Required qualifications (25%) --------------------------------
    qual_score = 50.0
    missing_quals = []
    matching_quals = []

    degree = (profile.get("degree") or "").lower()
    university = profile.get("university") or ""

    if any(word in haystack for word in ["bachelor", "b.s.", "undergraduate", "pursuing a"]):
        if degree or university:
            qual_score += 15
            matching_quals.append("Meets the stated education requirement")
        else:
            missing_quals.append("Education details are not in your profile yet")

    if any(word in haystack for word in ["python", "programming", "coding", "software development"]):
        if any(s in user_skills for s in ["python", "java", "javascript", "c++", "c", "go", "rust", "sql"]):
            qual_score += 10
            matching_quals.append("Has a relevant programming language")

    if "gpa" in haystack and profile.get("gpa"):
        try:
            gpa_value = float(str(profile["gpa"]).strip())
            if gpa_value >= 3.5:
                qual_score += 10
                matching_quals.append(f"Strong GPA ({gpa_value})")
            elif gpa_value >= 3.0:
                qual_score += 5
                matching_quals.append(f"GPA meets the typical requirement ({gpa_value})")
            else:
                missing_quals.append(f"Your GPA ({gpa_value}) may fall below the stated preference")
        except ValueError:
            pass

    if any(word in haystack for word in ["graduat", "enrolled in", "pursuing"]) and profile.get("graduation_date"):
        qual_score += 10
        matching_quals.append("Enrolled student with a recorded graduation date")

    if any(word in haystack for word in ["experience", "work experience", "previous"]):
        if profile.get("work_experience"):
            qual_score += 10
            matching_quals.append("Has documented work experience")

    scores["qualifications"] = min(qual_score, 100)

    # --- 3. Career interests (20%) ---------------------------------------
    user_interests = [str(i).strip().lower() for i in (profile.get("career_interests") or [])]
    interest_score = 20.0
    matched_interests = []

    if user_interests:
        for interest in user_interests:
            keywords = INTEREST_KEYWORDS.get(interest, [interest])
            if any(keyword.strip() in haystack for keyword in keywords):
                interest_score += 60
                matched_interests.append(interest)
                break
    else:
        interest_score += 40  # neutral when the user has not chosen interests yet

    scores["career_interests"] = min(interest_score, 100)

    # --- 4. Company preference (15%) -------------------------------------
    company = internship.get("company", "")
    dream = set(prefs.get("dream", []))
    interest = set(prefs.get("interest", []))
    excluded = set(prefs.get("excluded", []))

    if company in excluded:
        company_score = 0.0
        company_status = "Excluded"
    elif company in dream:
        company_score = 100.0
        company_status = "Dream"
    elif company in interest:
        company_score = 75.0
        company_status = "Interest"
    elif prefs.get("allow_others", True):
        company_score = 50.0
        company_status = "Other"
    else:
        company_score = 10.0
        company_status = "Other"

    scores["company_preference"] = company_score

    # --- 5. Location and work preferences (5%) ---------------------------
    preferred_locations = [str(loc).strip().lower() for loc in (profile.get("preferred_locations") or [])]
    work_type = str(profile.get("work_type_preference") or "").lower()
    location = (internship.get("location") or "").lower()

    location_score = 50.0
    if preferred_locations and any(pref in location for pref in preferred_locations):
        location_score += 40
    if work_type == "remote" and "remote" in location:
        location_score += 30
    elif work_type == "hybrid" and "hybrid" in location:
        location_score += 20
    elif work_type == "on-site" and "remote" not in location and "hybrid" not in location:
        location_score += 20
    scores["location_preferences"] = min(location_score, 100)

    # --- 6. Relevant experience and projects (5%) -------------------------
    experience_score = 30.0
    if profile.get("work_experience"):
        experience_score += 35
    if profile.get("projects"):
        experience_score += 35
    scores["experience_projects"] = min(experience_score, 100)

    # --- Weighted total ---------------------------------------------------
    total_score = sum(scores[key] * DEFAULT_WEIGHTS[key] for key in DEFAULT_WEIGHTS)

    # --- Warnings ---------------------------------------------------------
    warnings = []
    if company_status == "Excluded":
        warnings.append("This company is on your exclusion list")
    if scores["technical_skills"] < 30:
        warnings.append("Low technical skill overlap - review the required skills")
    if not profile.get("university"):
        warnings.append("Education information has not been confirmed in your profile")
    if any(word in haystack for word in ["ph.d", "phd", "doctorate", "graduate student", "postdoc"]):
        warnings.append("This posting may target graduate students - confirm your eligibility")

    # --- Relevant projects -------------------------------------------------
    relevant_projects = []
    for project in (profile.get("projects") or []):
        project_text = " ".join([
            str(project.get("name", "")),
            str(project.get("description", "")),
            " ".join(project.get("tech", []) or []),
        ]).lower()
        hits = {hint for hint in PROJECT_RELEVANCE_HINTS if hint in project_text}
        role_hits = {hint for hint in PROJECT_RELEVANCE_HINTS if hint in haystack}
        if hits and role_hits:
            relevant_projects.append({"project": project, "overlap": sorted(hits & role_hits)})

    relevant_projects.sort(key=lambda item: len(item["overlap"]), reverse=True)
    top_projects = [
        {
            "name": item["project"].get("name", ""),
            "description": item["project"].get("description", ""),
            "tech": item["project"].get("tech", []),
            "relevance": item["overlap"],
        }
        for item in relevant_projects[:3]
    ]

    breakdown = {key: round(value, 1) for key, value in scores.items()}

    return {
        "score": round(total_score, 1),
        "breakdown": breakdown,
        "weights": dict(DEFAULT_WEIGHTS),
        "matched_skills": matched_skills,
        "matching_qualifications": matching_quals,
        "missing_qualifications": missing_quals,
        "relevant_projects": top_projects,
        "matched_interests": matched_interests,
        "warnings": warnings,
        "company_status": company_status,
        "explanation": _build_explanation(internship, scores, matched_skills, matching_quals,
                                          missing_quals, top_projects, company_status, warnings),
    }


def _build_explanation(internship, scores, matched_skills, matching_quals,
                       missing_quals, projects, company_status, warnings) -> str:
    """Build the plain-text explanation shown on an internship card."""
    company = internship.get("company", "this company")
    title = internship.get("title", "this position")
    total = sum(scores[k] * DEFAULT_WEIGHTS[k] for k in DEFAULT_WEIGHTS)
    lines = [
        f"{title} at {company} scores {round(total, 1)}/100 on profile compatibility."
    ]

    if company_status == "Dream":
        lines.append(f"{company} is one of your dream companies, so this opportunity is prioritised.")
    elif company_status == "Interest":
        lines.append(f"{company} is on your interest list.")
    elif company_status == "Excluded":
        lines.append(f"{company} is on your exclusion list - this match is shown for completeness only.")

    if matched_skills:
        lines.append(f"Your skills match: {', '.join(matched_skills[:6])}.")
    if matching_quals:
        lines.append(f"Qualifications met: {'; '.join(matching_quals[:3])}.")
    if missing_quals:
        lines.append(f"Still to confirm: {'; '.join(missing_quals[:2])}.")
    if projects:
        lines.append(
            "Most relevant project: "
            + ", ".join(p.get("name", "") for p in projects[:2])
            + "."
        )
    if warnings:
        lines.append("Note: " + "; ".join(warnings[:2]) + ".")

    top_factor = max(scores, key=lambda k: scores[k] * DEFAULT_WEIGHTS[k]).replace("_", " ")
    lines.append(
        f"This is a profile-compatibility score, not a hiring probability. Top factor: {top_factor}."
    )
    return " ".join(lines)


def rank_all_internships() -> list:
    """Re-rank every stored internship and return the ranked list."""
    profile = db.get_profile()
    prefs = db.get_company_prefs()

    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM internships").fetchall()
    finally:
        conn.close()

    results = []
    for row in rows:
        intern = dict(row)
        try:
            intern["skills_required"] = json.loads(intern.get("skills_required") or "[]")
        except ValueError:
            intern["skills_required"] = []
        ranking = score_internship(intern, profile, prefs)
        results.append({**intern, "compatibility_score": ranking["score"], "ranking_details": ranking})

    results.sort(key=lambda item: item.get("compatibility_score", 0), reverse=True)

    db.log_activity("ranking_run", {"ranked": len(results)})
    return results
