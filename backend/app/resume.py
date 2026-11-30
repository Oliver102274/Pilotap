"""Deterministic resume parsing, truthful tailoring, and ATS-readable PDF output."""

import base64
import copy
import hashlib
import json
import re
import uuid
from pathlib import Path
from xml.sax.saxutils import escape

import fitz
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from .resume_templates import TEMPLATES, recommend_template

RESUME_DIR = Path(__file__).resolve().parent / "generated_resumes"
PROFILE_KEYS = [
    "full_name", "email", "phone", "location", "university", "degree", "major", "gpa",
    "graduation_date", "skills_technical", "skills_soft", "work_experience", "projects",
    "hackathons", "awards", "certifications", "coursework", "github", "linkedin", "portfolio",
    "career_interests", "preferred_locations", "work_type_preference", "preferred_industries",
    "graduation_eligibility", "internship_seasons", "confirmed",
]
LIST_FIELDS = {
    "skills_technical", "skills_soft", "work_experience", "projects", "hackathons", "awards",
    "certifications", "coursework", "career_interests", "preferred_locations", "preferred_industries",
    "internship_seasons",
}


def _empty_profile():
    return {key: ([] if key in LIST_FIELDS else (False if key == "confirmed" else "")) for key in PROFILE_KEYS}


def _first(pattern, text, default=""):
    match = re.search(pattern, text, re.I | re.M)
    return match.group(1).strip() if match else default


def _section(text, names):
    all_names = ["education", "experience", "employment", "work experience", "projects", "technical skills",
                 "skills", "awards", "honors", "certifications", "coursework", "hackathons", "summary"]
    name_pattern = "|".join(re.escape(name) for name in all_names)
    match = re.search(rf"(?im)^\s*(?:{'|'.join(map(re.escape, names))})\s*:?[ \t]*$", text)
    if not match:
        return ""
    tail = text[match.end():]
    end = re.search(rf"(?im)^\s*(?:{name_pattern})\s*:?[ \t]*$", tail)
    return tail[:end.start()] if end else tail


def _items(section):
    if not section:
        return []
    return [re.sub(r"^\s*[•▪*\-]\s*", "", line).strip(" \t") for line in section.splitlines() if line.strip(" \t•▪*-")]


def parse_resume_pdf(content_b64: str) -> dict:
    """Extract canonical profile fields from a base64-encoded text PDF."""
    try:
        if not isinstance(content_b64, str) or not content_b64.strip():
            raise ValueError
        pdf_bytes = base64.b64decode(content_b64, validate=True)
        with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
            raw_text = "\n".join(page.get_text() for page in document)
        if not raw_text.strip():
            raise ValueError
    except Exception as exc:
        raise ValueError("Could not parse PDF") from exc

    profile = _empty_profile()
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    profile["email"] = _first(r"([\w.+-]+@[\w.-]+\.[A-Za-z]{2,})", raw_text)
    phone_match = re.search(r"(?<!\w)(\+?\d[\d\s().-]{8,}\d)(?!\w)", raw_text)
    profile["phone"] = phone_match.group(1).strip() if phone_match else ""
    for key, pattern in {
        "github": r"(https?://(?:www\.)?github\.com/[^\s|]+)",
        "linkedin": r"(https?://(?:www\.)?linkedin\.com/[^\s|]+)",
        "portfolio": r"(https?://(?![^\s]*(?:github|linkedin)\.com)[^\s|]+)",
    }.items():
        profile[key] = _first(pattern, raw_text).rstrip(".,)")

    # PDF headings and contact links are excluded when choosing a candidate name.
    for line in lines[:8]:
        if ("@" not in line and "http" not in line.lower() and not re.search(r"\d{3}", line)
                and re.fullmatch(r"[A-Za-z][A-Za-z .'-]{2,70}", line)
                and line.lower() not in {"resume", "curriculum vitae", "education", "summary"}):
            profile["full_name"] = line
            break
    profile["university"] = _first(r"^([^\n@]*(?:University|College|Institute of Technology)[^\n@]*)$", raw_text)
    profile["university"] = re.split(r"\s{2,}|\s\|\s", profile["university"])[0].strip(" ,|")
    degree_match = re.search(r"\b(B\.?S\.?|B\.?A\.?|Bachelor of (?:Science|Arts)|Master of (?:Science|Arts)|Ph\.?D\.?)\b(?:\s+in\s+([^\n,|]+))?", raw_text, re.I)
    if degree_match:
        degree = degree_match.group(1)
        profile["degree"] = {"b.s.": "Bachelor of Science", "bs": "Bachelor of Science", "b.a.": "Bachelor of Arts", "ba": "Bachelor of Arts"}.get(degree.lower(), degree)
        profile["major"] = (degree_match.group(2) or "").strip()
    if not profile["major"]:
        profile["major"] = _first(r"(?:Major|Field of Study)\s*:\s*([^\n]+)", raw_text)
    profile["gpa"] = _first(r"\bGPA\s*[:\-]?\s*(\d\.\d{1,2}(?:\s*/\s*4(?:\.0)?)?)", raw_text)
    profile["graduation_date"] = _first(r"(?:Expected Graduation|Graduation|Expected)\s*[:\-]?\s*([^\n,|]+)", raw_text)
    profile["location"] = _first(r"(?:Location)\s*:\s*([^\n]+)", raw_text)

    skills_text = _section(raw_text, ["technical skills", "skills"])
    skills = []
    for line in _items(skills_text):
        if re.match(r"(?i)^soft skills\s*:", line):
            continue
        line = re.sub(r"(?i)^(?:technical skills|languages|frameworks|tools)\s*:\s*", "", line)
        skills.extend(item.strip() for item in re.split(r"[,;|]", line) if item.strip())
    profile["skills_technical"] = list(dict.fromkeys(skills))
    soft_match = re.search(r"(?im)^soft skills\s*:\s*([^\n]+)", raw_text)
    if soft_match:
        profile["skills_soft"] = [item.strip() for item in re.split(r"[,;|]", soft_match.group(1)) if item.strip()]

    for key, headings in {
        "awards": ["awards", "honors"], "certifications": ["certifications"],
        "coursework": ["coursework"], "hackathons": ["hackathons"],
    }.items():
        values = _items(_section(raw_text, headings))
        profile[key] = ([{"name": value} for value in values] if key == "hackathons" else values)

    exp_text = _section(raw_text, ["experience", "employment", "work experience"])
    entries = re.split(r"\n(?=\S.*(?:\|| - ).*(?:19|20)\d{2}|\n(?=\S.* at .+))", exp_text) if exp_text else []
    for entry in entries:
        lines_exp = _items(entry)
        if not lines_exp:
            continue
        heading = lines_exp[0]
        role_company = re.split(r"\s+at\s+|\s*\|\s*", heading, maxsplit=1, flags=re.I)
        dates = re.findall(r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+)?(?:19|20)\d{2}|Present", heading, re.I)
        bullets = [line for line in lines_exp[1:] if line != heading]
        profile["work_experience"].append({
            "role": role_company[0].strip(), "company": role_company[1].strip() if len(role_company) > 1 else "",
            "location": "", "start_date": dates[0] if dates else "", "end_date": dates[1] if len(dates) > 1 else "",
            "description": bullets[0] if bullets else "", "bullets": bullets,
        })

    project_text = _section(raw_text, ["projects"])
    blocks = re.split(r"\n(?=\S[^\n]*(?:\|| - ))", project_text) if project_text else []
    for block in blocks:
        project_lines = _items(block)
        if not project_lines:
            continue
        heading = project_lines[0]
        name = re.split(r"\s*\|\s*|\s+-\s+", heading, maxsplit=1)[0].strip()
        tech_match = re.search(r"(?:Technologies|Tech)\s*:\s*([^\n]+)", block, re.I)
        profile["projects"].append({
            "name": name, "description": " ".join(project_lines[1:]),
            "tech": [item.strip() for item in re.split(r"[,;]", tech_match.group(1))] if tech_match else [], "link": "",
        })

    extracted_fields = sum(bool(value) for value in profile.values())
    return {"status": "ok", "source": "pdf", "profile": profile, "raw_text": raw_text, "extracted_fields": extracted_fields}


def get_resume_path(resume_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{8}", str(resume_id)):
        raise ValueError("Invalid resume ID")
    return RESUME_DIR / f"{resume_id}.pdf"


def _skills_required(internship):
    value = internship.get("skills_required") or []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            value = [value]
    return [str(skill) for skill in value] if isinstance(value, list) else []


def _tokens(value):
    return set(re.findall(r"[a-zA-Z][a-zA-Z0-9+#.]*", str(value).lower()))


def _relevance(item, target_tokens):
    item_tokens = _tokens(json.dumps(item, default=str))
    return len(item_tokens & target_tokens)


def generate_tailored_resume(profile: dict, internship: dict, template: str = "", custom_content: dict = None) -> dict:
    """Tailor only by selecting, ordering, and trimming verified profile content."""
    profile = profile or {}
    internship = internship or {}
    recommendation = recommend_template(internship, profile)
    template_id = recommendation["template"] if not template or template == "auto" else template
    if template_id not in TEMPLATES:
        raise ValueError(f"Unknown resume template: {template_id}")
    required = _skills_required(internship)
    target = _tokens(" ".join(required + [str(internship.get("title") or ""), str(internship.get("description") or "")]))
    changes = [{"type": "reordered_section", "detail": f"Sections follow the {template_id} template order: {', '.join(TEMPLATES[template_id]['section_order'])}."}]
    dropped = []

    projects = copy.deepcopy(profile.get("projects") or [])
    scored_projects = sorted(enumerate(projects), key=lambda pair: (-_relevance(pair[1], target), pair[0]))
    selected_projects = [copy.deepcopy(project) for _, project in scored_projects if _relevance(project, target) > 0][:3]
    selected_ids = {id(project) for project in selected_projects}
    for project in projects:
        if not any(project.get("name") == selected.get("name") for selected in selected_projects):
            dropped.append({"section": "projects", "name": project.get("name", "Unnamed project"), "reason": "No keyword overlap with this role or outside the top three relevant projects."})
    for project in selected_projects:
        changes.append({"type": "project_selected", "detail": f"Selected {project.get('name', 'project')} for verified overlap with the role."})

    experience = copy.deepcopy(profile.get("work_experience") or [])
    experience.sort(key=lambda item: -_relevance(item, target))
    technical = [str(skill) for skill in profile.get("skills_technical") or []]
    required_tokens = _tokens(" ".join(required))
    original_order = {skill: index for index, skill in enumerate(technical)}
    technical.sort(key=lambda skill: (0 if _tokens(skill) & required_tokens else 1, original_order[skill]))
    matched_skills = [skill for skill in technical if _tokens(skill) & required_tokens]
    if matched_skills:
        changes.append({"type": "skill_emphasis", "detail": f"Moved verified matching skills first: {', '.join(matched_skills)}."})

    sections = {
        "header": {key: profile.get(key, "") for key in ["full_name", "email", "phone", "location", "github", "linkedin", "portfolio"]},
        "education": [{key: profile.get(key, "") for key in ["university", "degree", "major", "gpa", "graduation_date", "location"]}] if any(profile.get(key) for key in ["university", "degree", "major", "gpa", "graduation_date"]) else [],
        "experience": experience,
        "projects": selected_projects,
        "skills": {"technical": technical, "soft": list(profile.get("skills_soft") or [])},
        "awards": list(profile.get("awards") or []),
        "certifications": list(profile.get("certifications") or []),
        "coursework": list(profile.get("coursework") or []),
        "hackathons": copy.deepcopy(profile.get("hackathons") or []),
    }
    if custom_content:
        for key, value in custom_content.items():
            sections[key] = copy.deepcopy(value)
        changes.append({"type": "user_edit", "detail": f"Applied user edits to: {', '.join(custom_content)}."})

    profile_corpus = json.dumps(profile, default=str).lower()
    keywords = [skill for skill in required if skill.lower() in profile_corpus]
    resume_id = uuid.uuid4().hex[:8]
    generate_resume_pdf(resume_id, sections, template_id)
    return {
        "status": "ok", "resume_id": resume_id, "template": template_id,
        "template_reason": recommendation["reason"] if template_id == recommendation["template"] else f"The {template_id} template was explicitly selected.",
        "template_confidence": recommendation["confidence"], "sections": sections, "changes": changes,
        "keywords_added": keywords, "dropped_items": dropped, "source": "deterministic",
        "pdf_url": f"/api/resume/download/{resume_id}",
        "notes": "Tailoring only reorders and selects verified profile facts; no qualifications or achievements were added.",
    }


def _para(text, style):
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)


def generate_resume_pdf(resume_id: str, sections: dict, template: str) -> str:
    """Render flowing, single-column text without layout tables, images, or text boxes."""
    if template not in TEMPLATES:
        raise ValueError(f"Unknown resume template: {template}")
    path = get_resume_path(resume_id)
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    config = TEMPLATES[template]["style"]
    font = config["font"]
    body = ParagraphStyle("Body", fontName=font, fontSize=config["body_size"], leading=config["body_size"] + 3, spaceAfter=config["spacing"])
    heading = ParagraphStyle("Heading", parent=body, fontName=f"{font}-Bold", fontSize=config["heading_size"], spaceBefore=8, spaceAfter=4)
    name_style = ParagraphStyle("Name", parent=body, fontName=f"{font}-Bold", fontSize=config["name_size"], leading=config["name_size"] + 3, spaceAfter=5)
    bullet = ParagraphStyle("Bullet", parent=body, leftIndent=12, firstLineIndent=-8)
    story = []
    header = sections.get("header") or {}
    if header.get("full_name"):
        story.append(_para(header["full_name"], name_style))
    contact = [header.get(key, "") for key in ["email", "phone", "location"]]
    links = [header.get(key, "") for key in ["github", "linkedin", "portfolio"]]
    if any(contact):
        story.append(_para(" | ".join(filter(None, contact)), body))
    if any(links):
        story.append(_para(" | ".join(filter(None, links)), body))

    def add_bullets(values):
        for value in values or []:
            if value:
                story.append(_para(f"• {value}", bullet))

    for section in TEMPLATES[template]["section_order"]:
        data = sections.get(section)
        if not data:
            continue
        story.append(_para(section.replace("_", " ").upper(), heading))
        if template == "technical":
            story.append(HRFlowable(width="100%", thickness=0.6, spaceAfter=4))
        if section == "education":
            for item in data if isinstance(data, list) else [data]:
                story.append(_para(item.get("university", ""), body))
                details = " in ".join(filter(None, [item.get("degree", ""), item.get("major", "")]))
                extras = [f"GPA: {item['gpa']}" if item.get("gpa") else "", item.get("graduation_date", "")]
                story.append(_para(" | ".join(filter(None, [details] + extras)), body))
        elif section == "experience":
            for item in data:
                story.append(_para(" | ".join(filter(None, [item.get("role", ""), item.get("company", ""), item.get("location", "")])), body))
                dates = " – ".join(filter(None, [item.get("start_date", ""), item.get("end_date", "")]))
                if dates:
                    story.append(_para(dates, body))
                add_bullets(item.get("bullets") or ([item.get("description")] if item.get("description") else []))
        elif section == "projects":
            for item in data:
                story.append(_para(item.get("name", ""), body))
                if item.get("description"):
                    story.append(_para(item["description"], body))
                if item.get("tech"):
                    story.append(_para("Technologies: " + ", ".join(map(str, item["tech"])), body))
        elif section == "skills":
            for label, key in [("Technical", "technical"), ("Soft", "soft")]:
                values = data.get(key) or []
                if values:
                    story.append(_para(f"{label}: {', '.join(map(str, values))}", body))
        else:
            add_bullets([item.get("name", "") if isinstance(item, dict) else item for item in data] if isinstance(data, list) else [data])
        story.append(Spacer(1, 2))
    document = SimpleDocTemplate(str(path), pagesize=letter, leftMargin=config["margin"], rightMargin=config["margin"], topMargin=config["margin"], bottomMargin=config["margin"], title=header.get("full_name", "Tailored Resume"), author=header.get("full_name", ""))
    document.build(story or [_para("Resume", body)])
    return str(path.resolve())


def generate_cover_letter(profile: dict, internship: dict, sections: dict = None) -> str:
    """Write a cover letter using only supplied profile and selected-resume facts."""
    profile = profile or {}
    internship = internship or {}
    name = profile.get("full_name") or "Applicant"
    company = internship.get("company") or "your organization"
    title = internship.get("title") or "the internship"
    education = " ".join(filter(None, [profile.get("degree", ""), profile.get("major", "")]))
    university = profile.get("university") or ""
    skills = ", ".join(map(str, (profile.get("skills_technical") or [])[:5]))
    projects = (sections or {}).get("projects") or profile.get("projects") or []
    project_sentence = ""
    if projects:
        project = projects[0]
        project_sentence = f" In {project.get('name', 'my project')}, {project.get('description', 'I applied the skills listed in my profile.')}"
    background = f"I am pursuing {education} at {university}" if education and university else "My background is described in the attached resume"
    skill_sentence = f" My verified technical skills include {skills}." if skills else ""
    return (f"Dear {company} Hiring Team,\n\nI am writing to apply for the {title} position. {background}.{skill_sentence}"
            f"{project_sentence}\n\nI would welcome the opportunity to contribute these experiences to {company} while learning from your team.\n\nSincerely,\n{name}")
