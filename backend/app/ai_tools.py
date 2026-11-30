"""Gemini-backed application tools with stable, profile-grounded fallbacks."""

import hashlib
import json
import logging
import os
import re

logger = logging.getLogger(__name__)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")


def _call_gemini(prompt: str) -> str:
    """Call Gemini once, returning None on missing credentials or any API failure."""
    if not GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY not set — using deterministic fallback")
        return None
    try:
        import urllib.request
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1024}}
        request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read())
        return result.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
    except Exception as exc:
        logger.error("Gemini API error: %s", exc)
        return None


def _role_context(job_description):
    company = re.search(r"(?:Company|Employer)\s*:\s*([^\n|]+)", job_description or "", re.I)
    title = re.search(r"(?:Title|Position|Role)\s*:\s*([^\n|]+)", job_description or "", re.I)
    return (company.group(1).strip() if company else "your team", title.group(1).strip() if title else "this internship")


def generate_application_answer(question: str, job_description: str = "", profile: dict = None) -> str:
    """Return answer text, preserving the original public API."""
    return generate_answer_detailed(question, job_description, profile)["answer"]


def generate_answer_detailed(question: str, job_description: str = "", profile: dict = None) -> dict:
    """Generate a concise answer and report whether Gemini supplied it."""
    profile = profile or {}
    name = profile.get("full_name") or "the applicant"
    major = profile.get("major") or "Not provided"
    university = profile.get("university") or "Not provided"
    skills = ", ".join(map(str, (profile.get("skills_technical") or [])[:8])) or "Not provided"
    projects_text = "\n".join(f"- {p.get('name', 'Project')}: {p.get('description', '')}; technologies: {', '.join(map(str, p.get('tech') or []))}" for p in (profile.get("projects") or [])[:3]) or "None supplied"
    exp_text = "\n".join(f"- {e.get('role', '')} at {e.get('company', '')}: {e.get('description', '')} {' '.join(e.get('bullets') or [])}" for e in (profile.get("work_experience") or [])[:3]) or "None supplied"
    prompt = f"""You are ApplyPilot AI. Answer this internship application question in 2-4 natural sentences.
Use ONLY facts explicitly supplied below. Never invent employers, achievements, metrics, technologies, qualifications, interests in company products, or reasons specific to an employer that are not supplied.
If a fact is missing, write a general truthful statement instead.

Applicant: {name}
Major: {major}
University: {university}
Technical skills: {skills}
Projects:
{projects_text}
Experience:
{exp_text}
Job description (role context only, not applicant experience):
{(job_description or 'Not provided')[:1500]}
Question: {question}
Output only the answer."""
    response = _call_gemini(prompt)
    if response and response.strip():
        return {"answer": response.strip(), "source": "gemini"}
    return {"answer": _fallback_answer(question, profile, job_description), "source": "deterministic"}


def _fallback_answer(question: str, profile: dict, job_description: str = "") -> str:
    """Select a stable question-specific variant; never borrow job requirements as experience."""
    profile = profile or {}
    q = (question or "").lower()
    company, title = _role_context(job_description)
    major = profile.get("major") or "my field of study"
    university = profile.get("university") or "my university"
    skills = [str(skill) for skill in profile.get("skills_technical") or []]
    projects = profile.get("projects") or []
    experience = profile.get("work_experience") or []
    skill_text = ", ".join(skills[:4]) if skills else "the coursework described in my resume"
    project = projects[0] if projects else {}
    project_name = project.get("name") or "an academic project"
    project_description = project.get("description") or "I applied concepts from my studies"
    exp = experience[0] if experience else {}

    if any(term in q for term in ["teamwork", "team player", "collaborat"]):
        variants = [
            f"I value clear communication and shared ownership. My {major} studies at {university} have given me opportunities to solve problems with others, and I would bring that same dependable, listening-first approach to {company}.",
            f"I collaborate by making expectations explicit, sharing progress, and inviting feedback. I would apply those habits to the {title} while continuing to learn from teammates.",
        ]
    elif any(term in q for term in ["strength", "weakness", "challenge"]):
        variants = [
            f"One of my strengths is breaking an unfamiliar problem into manageable steps. My work on {project_name} reflects that approach: {project_description} I am continuing to strengthen this process by seeking feedback and reviewing what I learn.",
            f"I bring persistence and a willingness to learn. Through my {major} studies and {project_name}, I have practiced working through uncertainty rather than assuming I already have the answer.",
        ]
    elif any(term in q for term in ["goal", "future", "career", "where do you see"]):
        variants = [
            f"My goal is to keep building practical expertise in {major} through work that has a clear purpose. The {title} appeals to me as a place to apply my current foundation, learn from experienced colleagues, and understand the next direction for my development.",
            f"I want to grow from my academic foundation at {university} into a thoughtful practitioner in {major}. This internship is a logical next step because it would let me contribute while learning how a professional team operates.",
        ]
    elif any(term in q for term in ["project", "technical", "built", "developed"]):
        variants = [
            f"A relevant example is {project_name}, where {project_description}. It gave me a concrete opportunity to apply {skill_text}, and I would bring the same careful, iterative approach to the {title}.",
            f"I would highlight {project_name}. {project_description.capitalize()}. Beyond the implementation, the project taught me to connect technical choices to the problem I was trying to solve.",
        ]
    elif any(term in q for term in ["experience", "background", "qualif"]):
        if exp:
            exp_text = f"As {exp.get('role', 'an intern')} at {exp.get('company', 'my previous organization')}, {exp.get('description') or '; '.join(exp.get('bullets') or []) or 'I gained the experience described in my resume'}."
        else:
            exp_text = f"My experience is centered on my {major} studies at {university} and projects such as {project_name}."
        variants = [
            f"{exp_text} I have also developed skills in {skill_text}, which I am ready to apply and deepen in the {title}.",
            f"My background combines {major} coursework at {university} with hands-on work such as {project_name}. {exp_text} I am looking for an opportunity to build on that foundation responsibly.",
        ]
    elif any(term in q for term in ["why us", "why this company", "why our", "interested", "why do you want", "why are you"]):
        variants = [
            f"I am interested in the {title} because it offers an opportunity to apply my {major} background in a professional setting. My experience with {skill_text} and projects such as {project_name} has prepared me to contribute thoughtfully while learning from {company}.",
            f"The {title} aligns with the direction I am pursuing through my {major} studies at {university}. I am excited by the chance to bring my project experience to {company}, receive feedback, and develop a deeper understanding of the work.",
            f"I see the {title} as a strong next step after my work on {project_name}. I would value the opportunity to apply what I have learned at {university}, contribute my existing skills, and grow through mentorship at {company}.",
        ]
    else:
        variants = [
            f"My background in {major} at {university}, together with my work on {project_name}, gives me a foundation I am eager to build on. I would approach the {title} with curiosity, preparation, and a commitment to learning from feedback.",
            f"I bring hands-on project experience and skills in {skill_text}. I am interested in applying those verified experiences to the {title} while continuing to develop through the team's guidance.",
        ]
    index = int(hashlib.sha256((question or "").encode()).hexdigest()[:8], 16) % len(variants)
    return variants[index]


def analyze_application_fields(fields: list, profile: dict = None) -> dict:
    """Map common application controls to canonical profile keys."""
    profile = profile or {}
    mappings, unmapped = {}, {}
    unmapped = []
    field_map = {
        "full_name": ["name", "full name", "first name", "last name"], "email": ["email", "e-mail"],
        "phone": ["phone", "mobile", "telephone"], "university": ["university", "college", "school", "institution"],
        "major": ["major", "field of study", "degree program", "concentration"], "degree": ["degree", "education level"],
        "graduation_date": ["graduation", "expected graduation", "grad date"], "gpa": ["gpa", "grade point"],
        "linkedin": ["linkedin", "linked in"], "github": ["github"], "portfolio": ["portfolio", "website", "personal site"],
        "resume": ["resume", "cv", "curriculum vitae"],
    }
    for field in fields:
        label = field.get("label", "")
        search_text = f"{label} {field.get('placeholder', '')}".lower()
        mapped_key = next((key for key, words in field_map.items() if any(word in search_text for word in words)), None)
        field_id = field.get("id", label.lower())
        if mapped_key:
            value = profile.get(mapped_key, "")
            if isinstance(value, list):
                value = ", ".join(map(str, value))
            mappings[field_id] = {"field_id": field.get("id"), "label": label, "type": field.get("type", ""), "mapped_to": mapped_key,
                                  "suggested_value": value, "confidence": ("high" if label and value else "low") if value else "low"}
            if not value:
                mappings[field_id]["note"] = "No profile data available"
        else:
            unmapped.append({"field_id": field.get("id"), "label": label, "type": field.get("type", "")})
    questions = [{"field_id": f.get("id"), "label": f.get("label", ""), "type": "question"} for f in fields
                 if f.get("type") == "textarea" and not any(m.get("label") == f.get("label", "") for m in mappings.values())]
    return {"mappings": mappings, "unmapped_fields": unmapped, "detected_questions": questions,
            "total_fields": len(fields), "mappable_count": len(mappings)}


def explain_job_match(internship: dict, ranking_details: dict) -> str:
    """Explain the match, including every supplied scoring component."""
    internship = internship or {}
    ranking_details = ranking_details or {}
    score = ranking_details.get("score", 0) or 0
    company = internship.get("company") or "this company"
    title = internship.get("title") or "this position"
    parts = [f"This **{title}** role at **{company}** scores **{score}/100** on compatibility."]
    status = ranking_details.get("company_status") or ""
    if status == "Dream":
        parts.append(f"🎯 **{company}** is one of your dream companies — this is a top-priority match.")
    elif status == "Interest":
        parts.append(f"📌 **{company}** is on your interest list.")
    breakdown = ranking_details.get("breakdown") or {}
    if isinstance(breakdown, dict) and breakdown:
        lines = [f"- {key.replace('_', ' ').title()}: {value}%" for key, value in breakdown.items()]
        parts.append("**Score breakdown:**\n" + "\n".join(lines))
    matches = ranking_details.get("matching_qualifications") or []
    if matches:
        parts.append(f"✅ **Matches:** {'; '.join(map(str, matches[:3]))}")
    projects = ranking_details.get("relevant_projects") or []
    if projects:
        names = [p.get("name", "Project") if isinstance(p, dict) else str(p) for p in projects[:2]]
        parts.append(f"🔬 **Relevant projects:** {', '.join(names)}")
    warnings = ranking_details.get("warnings") or []
    if warnings:
        parts.append(f"⚠️ **Note:** {'; '.join(map(str, warnings[:2]))}")
    return "\n\n".join(parts)


def identify_skill_gaps(internship: dict, profile: dict) -> dict:
    """Compare required skills with exact or token-overlapping verified skills."""
    internship, profile = internship or {}, profile or {}
    required = internship.get("skills_required") or []
    if isinstance(required, str):
        try:
            required = json.loads(required)
        except (TypeError, ValueError):
            required = [required]
    required = [str(skill) for skill in required]
    corpus = json.dumps({key: profile.get(key) for key in ["skills_technical", "projects", "work_experience", "coursework"]}, default=str).lower()
    matched = [skill for skill in required if skill.lower() in corpus]
    missing = [skill for skill in required if skill not in matched]
    score = round(len(matched) / len(required) * 100, 1) if required else 0.0
    return {"matched": matched, "missing": missing, "score": score}


def recommend_next_action(application: dict, profile: dict, goals: dict) -> dict:
    """Recommend one safe tracking or preparation action from current state."""
    application, profile, goals = application or {}, profile or {}, goals or {}
    status = str(application.get("status") or "discovered").lower()
    if status in {"applied", "interview", "offer", "rejected"}:
        actions = {"applied": ("Follow up thoughtfully", "The application is marked applied; review the employer's timeline before following up."),
                   "interview": ("Prepare for the interview", "Review your verified projects and experience against the role."),
                   "offer": ("Review the offer", "Confirm the role details and response deadline with the employer."),
                   "rejected": ("Continue with other matches", "This application is closed; focus on other suitable opportunities.")}
        action, reason = actions[status]
    elif not profile.get("confirmed"):
        action, reason = "Confirm your profile", "Review extracted details before tailoring materials or filling an application."
    elif status in {"ready_to_apply", "preparing", "in_progress"}:
        action, reason = "Review and submit manually", "Your application is in preparation; check every answer and submit it yourself when ready."
    else:
        action, reason = "Tailor your resume", "Select this role to prepare a truthful, role-specific resume before applying."
    return {"action": action, "reason": reason}
