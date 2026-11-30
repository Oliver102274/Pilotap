"""ATS-friendly resume templates and explainable template recommendations."""

TEMPLATES = {
    "technical": {
        "id": "technical",
        "name": "Technical (Jake's Resume-inspired)",
        "description": "A compact, project-forward layout for engineering and data roles.",
        "best_for": ["Software Engineering", "AI", "Data Science"],
        "section_order": ["education", "skills", "experience", "projects", "awards", "certifications", "coursework"],
        "style": {"font": "Helvetica", "body_size": 9.5, "heading_size": 11, "name_size": 18, "margin": 42, "spacing": 3},
        "heading_style": "bold_uppercase_rule",
        "bullet_style": "compact_dot",
    },
    "professional": {
        "id": "professional",
        "name": "Professional",
        "description": "A spacious, experience-led layout for business and client-facing roles.",
        "best_for": ["Finance", "Consulting", "Business", "Marketing", "Operations"],
        "section_order": ["education", "experience", "projects", "skills", "leadership", "awards", "certifications"],
        "style": {"font": "Times", "body_size": 10.5, "heading_size": 12, "name_size": 20, "margin": 54, "spacing": 5},
        "heading_style": "serif_bold",
        "bullet_style": "classic_dot",
    },
    "academic": {
        "id": "academic",
        "name": "Academic & Research",
        "description": "An education- and research-forward layout for laboratories and academic programs.",
        "best_for": ["Research", "REU", "Graduate Study", "Laboratories", "Publications"],
        "section_order": ["education", "coursework", "experience", "projects", "publications", "skills", "awards", "certifications"],
        "style": {"font": "Times", "body_size": 10, "heading_size": 12, "name_size": 19, "margin": 48, "spacing": 4},
        "heading_style": "academic_small_caps",
        "bullet_style": "academic_dot",
    },
}

TEMPLATE_LIST = [
    {key: template[key] for key in ("id", "name", "description", "best_for")}
    for template in TEMPLATES.values()
]

_CATEGORY_TERMS = {
    "technical": [
        "software", "engineer", "developer", "programming", "python", "java", "javascript",
        "machine learning", "artificial intelligence", " ai/", "ai/ml", "data science", "data scientist",
        "pytorch", "tensorflow", "cloud", "backend", "frontend", "full stack", "cybersecurity",
    ],
    "professional": [
        "finance", "financial", "analyst", "consulting", "consultant", "business", "marketing",
        "operations", "accounting", "investment", "strategy", "sales", "product management",
    ],
    "academic": [
        "research assistant", "reu", "phd", "laboratory", " lab ", "publication", "academic",
        "undergraduate research", "faculty", "thesis", "research program",
    ],
}


def recommend_template(internship: dict, profile: dict) -> dict:
    """Choose a template from role language, with research taking precedence over AI tooling."""
    internship = internship or {}
    skills = internship.get("skills_required") or []
    if isinstance(skills, str):
        try:
            import json
            skills = json.loads(skills)
        except (TypeError, ValueError):
            skills = [skills]
    title = str(internship.get("title") or "this role")
    company = str(internship.get("company") or "").strip()
    role = f"{title} at {company}" if company else title
    haystack = " " + " ".join([
        title,
        str(internship.get("description") or ""),
        " ".join(map(str, skills if isinstance(skills, list) else [])),
        " ".join(map(str, (profile or {}).get("career_interests") or [])),
    ]).lower() + " "

    scores = {}
    signals = {}
    for category, terms in _CATEGORY_TERMS.items():
        matched = [term.strip() for term in terms if term in haystack]
        signals[category] = matched
        scores[category] = len(matched)

    # "AI/ML Research Intern" is primarily a technical resume; explicit research
    # assistant, REU and academic-program roles use the academic structure.
    if scores["academic"] and any(term in signals["academic"] for term in ["research assistant", "reu", "phd", "publication", "academic", "undergraduate research", "faculty", "thesis", "research program"]):
        selected = "academic"
    elif scores["academic"] and not scores["technical"]:
        selected = "academic"
    else:
        selected = max(("technical", "professional", "academic"), key=lambda key: (scores[key], -list(TEMPLATES).index(key)))
    matched = signals[selected]
    if selected == "technical" and "research" in haystack:
        matched = matched + ["research"]
    label = {"technical": "software/AI/data", "professional": "business/professional", "academic": "research/academic"}[selected]
    if matched:
        quoted = ", ".join(f"'{signal}'" for signal in matched[:5])
        reason = f"{role} is a {label} role (matched: {quoted}), so I selected the {selected} template."
    else:
        reason = f"No strong role-specific signals were found for {role}, so I selected the versatile {selected} template."
    confidence = "high" if scores[selected] >= 2 or (selected == "technical" and "research" in matched) else "medium"
    return {"template": selected, "reason": reason, "confidence": confidence, "signals": matched}
