"""
ApplyPilot AI - AI Tools & Gemini Integration
Structured tool calling for application answers, field analysis, and explanations.
"""

import json
import os
import logging

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")


def _call_gemini(prompt: str) -> str:
    """Call Gemini API with a prompt and return the text response."""
    if not GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY not set — using deterministic fallback")
        return None

    try:
        import urllib.request
        import urllib.error

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 1024,
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            return (
                result.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
    except Exception as e:
        logger.error(f"Gemini API error: {e}")
        return None


def generate_application_answer(question: str, job_description: str = "", profile: dict = None) -> str:
    """
    Generate a personalized answer for an application question.
    Uses Gemini when available; falls back to deterministic template-based answers.
    """
    if profile is None:
        profile = {}

    # Build context from profile
    name = profile.get("full_name", "the applicant")
    major = profile.get("major", "Computer Science")
    university = profile.get("university", "")
    skills = ", ".join(profile.get("skills_technical", [])[:6])
    projects_text = ""
    for proj in (profile.get("projects") or [])[:2]:
        projects_text += f"- {proj.get('name', 'Project')}: {proj.get('description', '')}\n"
    exp_text = ""
    for exp in (profile.get("work_experience") or [])[:1]:
        exp_text += f"- {exp.get('role', '')} at {exp.get('company', '')}: {exp.get('description', '')}\n"

    prompt = f"""You are ApplyPilot AI, a career assistant. Generate a personalized, professional answer to this internship application question.

The applicant's profile:
- Name: {name}
- Major: {major}
- University: {university}
- Technical Skills: {skills}

Projects:
{projects_text}

Experience:
{exp_text}

Job Description:
{job_description[:1500] if job_description else 'Not provided'}

Application Question:
{question}

Requirements:
- Write a concise, authentic answer (2-4 sentences)
- Reference specific relevant experience or skills truthfully
- Use a professional but natural tone
- Do NOT invent achievements or qualifications not listed above
- Output ONLY the answer text, no preamble or explanation"""

    ai_response = _call_gemini(prompt)

    if ai_response:
        return ai_response.strip()

    # Deterministic fallback when Gemini unavailable
    return _fallback_answer(question, profile)


def _fallback_answer(question: str, profile: dict) -> str:
    """Template-based fallback answers when AI is unavailable."""
    q_lower = question.lower()
    major = profile.get("major", "my field of study")
    uni = profile.get("university", "university")
    skills = profile.get("skills_technical", [])
    projects = profile.get("projects", [])

    if any(w in q_lower for w in ["interested", "why", "want"]):
        return (
            f"I'm passionate about applying {major.lower()} concepts to solve real-world problems, "
            f"and this internship offers exactly that opportunity. My coursework at {uni} has given me "
            f"a strong foundation in {', '.join(skills[:3]) if skills else 'core technical areas'}, "
            f"and I'm eager to contribute those skills while learning from your team."
        )

    if any(w in q_lower for w in ["project", "technical", "describe", "experience"]):
        if projects:
            p = projects[0]
            return (
                f"One of my most relevant projects was {p.get('name', 'a technical project')}, "
                f"where I {p.get('description', 'developed a solution using modern technologies')}. "
                f"This experience taught me valuable lessons about {'problem-solving and collaboration'}."
            )
        return (
            f"Through my academic work in {major}, I've developed strong technical skills in "
            f"{', '.join(skills[:4]) if skills else 'software development and data analysis'}. "
            f"I enjoy tackling complex problems and building practical solutions."
        )

    if any(w in q_lower for w in ["strength", "weakness", "challenge"]):
        return (
            "One of my key strengths is my ability to quickly learn new technologies and apply them "
            "to real problems. I thrive in collaborative environments where I can both contribute "
            "and learn from experienced team members."
        )

    if any(w in q_lower for w in ["goal", "future", "career", "where"]):
        return (
            f"My goal is to become a skilled {major.split()[0] if major else 'professional'} who can "
            f"make meaningful contributions through technology. This internship aligns perfectly with "
            f"that goal by offering hands-on experience with industry-leading tools and mentorship."
        )

    # Generic fallback
    return (
        f"I believe my background in {major}, combined with my technical skills and enthusiasm "
        f"for learning, makes me a strong candidate. I'm excited about the opportunity to contribute "
        f"to your team while growing as a professional."
    )


def analyze_application_fields(fields: list, profile: dict = None) -> dict:
    """
    Analyze detected form fields and map them to profile data.
    Returns field mappings and suggestions.
    """
    if profile is None:
        profile = {}

    mappings = {}
    unmapped = []

    field_map = {
        "name": ["name", "full name", "first name", "last name"],
        "email": ["email", "e-mail"],
        "phone": ["phone", "mobile", "telephone"],
        "university": ["university", "college", "school", "institution"],
        "major": ["major", "field of study", "degree program", "concentration"],
        "degree": ["degree", "education level"],
        "graduation_date": ["graduation", "expected graduation", "grad date"],
        "gpa": ["gpa", "grade point"],
        "linkedin": ["linkedin", "linked in"],
        "github": ["github"],
        "portfolio": ["portfolio", "website", "personal site"],
        "resume": ["resume", "cv", "curriculum vitae"],
    }

    for field in fields:
        label = field.get("label", "").lower()
        field_type = field.get("type", "")
        placeholder = field.get("placeholder", "").lower()

        search_text = f"{label} {placeholder}"

        mapped_key = None
        for key, keywords in field_map.items():
            if any(kw in search_text for kw in keywords):
                mapped_key = key
                break

        if mapped_key and profile.get(mapped_key):
            value = profile[mapped_key]
            # Format lists as strings
            if isinstance(value, list):
                value = ", ".join(str(v) for v in value)
            mappings[field.get("id", label)] = {
                "field_id": field.get("id"),
                "label": field.get("label"),
                "type": field_type,
                "mapped_to": mapped_key,
                "suggested_value": value,
                "confidence": "high" if label else "medium",
            }
        elif mapped_key:
            mappings[field.get("id", label)] = {
                "field_id": field.get("id"),
                "label": field.get("label"),
                "type": field_type,
                "mapped_to": mapped_key,
                "suggested_value": "",
                "confidence": "low",
                "note": "No profile data available",
            }
        else:
            unmapped.append({
                "field_id": field.get("id"),
                "label": field.get("label"),
                "type": field_type,
            })

    # Identify potential questions (textareas without clear mapping)
    questions = []
    for field in fields:
        if field.get("type") == "textarea":
            label = field.get("label", "")
            if not any(m.get("label") == label for m in mappings.values()):
                questions.append({
                    "field_id": field.get("id"),
                    "label": label,
                    "type": "question",
                })

    return {
        "mappings": mappings,
        "unmapped_fields": unmapped,
        "detected_questions": questions,
        "total_fields": len(fields),
        "mappable_count": len(mappings),
    }


def explain_job_match(internship: dict, ranking_details: dict) -> str:
    """Generate an explanation of why an internship is recommended."""
    score = ranking_details.get("score", 0)
    company = internship.get("company", "this company")
    title = internship.get("title", "this position")
    matches = ranking_details.get("matching_qualifications", [])
    projects = ranking_details.get("relevant_projects", [])
    status = ranking_details.get("company_status", "")

    parts = []
    parts.append(f"This **{title}** role at **{company}** scores **{score}/100** on compatibility.")

    if status == "Dream":
        parts.append(f"🎯 **{company}** is one of your dream companies — this is a top-priority match.")
    elif status == "Interest":
        parts.append(f"📌 **{company}** is on your interest list.")

    if matches:
        parts.append(f"✅ **Matches:** {'; '.join(matches[:3])}")

    if projects:
        proj_names = [p.get("name", "Project") for p in projects[:2]]
        parts.append(f"🔬 **Relevant projects:** {', '.join(proj_names)}")

    warnings = ranking_details.get("warnings", [])
    if warnings:
        parts.append(f"⚠️ **Note:** {'; '.join(warnings[:2])}")

    return "\n\n".join(parts)
