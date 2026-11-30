"""
ApplyPilot AI - Internship Discovery Service
Fetches published internships from public job board APIs (Greenhouse, Lever, Ashby).
Falls back to clearly labelled demonstration data when the network is unavailable.
"""

import json
import logging
from datetime import datetime, timedelta

from . import db
from .db import get_db

logger = logging.getLogger(__name__)

HTTP_TIMEOUT = 12  # seconds - keep the demo responsive even on a slow network

# ---------------------------------------------------------------------------
# Demonstration dataset - clearly labelled as demo data in the UI.
# ---------------------------------------------------------------------------
DEMO_INTERNSHIPS = [
    {
        "source_id": "demo-google-ai-001",
        "source": "demo",
        "company": "Google",
        "title": "AI/ML Research Intern",
        "location": "Mountain View, CA / Remote",
        "description": "Join Google Research to work on cutting-edge machine learning projects. You'll contribute to research in large language models, computer vision, or reinforcement learning. Strong Python and ML fundamentals required.",
        "url": "https://careers.google.com/jobs/example",
        "skills_required": ["Python", "Machine Learning", "TensorFlow", "PyTorch", "Research"],
    },
    {
        "source_id": "demo-msft-data-002",
        "source": "demo",
        "company": "Microsoft",
        "title": "Data Science Intern",
        "location": "Redmond, WA / Hybrid",
        "description": "Work with the Azure AI team on data-driven product improvements. Analyze large datasets, build predictive models, and collaborate with cross-functional teams to ship features that impact millions of users.",
        "url": "https://careers.microsoft.com/jobs/example",
        "skills_required": ["Python", "SQL", "Data Analysis", "Statistics", "Azure"],
    },
    {
        "source_id": "demo-nvidia-ml-003",
        "source": "demo",
        "company": "NVIDIA",
        "title": "Deep Learning Software Engineer Intern",
        "location": "Santa Clara, CA",
        "description": "Contribute to CUDA deep learning libraries and optimize neural network performance. Work on GPU-accelerated ML infrastructure used by researchers worldwide.",
        "url": "https://nvidia.careers/jobs/example",
        "skills_required": ["C++", "CUDA", "Python", "Deep Learning", "GPU Computing"],
    },
    {
        "source_id": "demo-meta-004",
        "source": "demo",
        "company": "Meta",
        "title": "Software Engineering Intern - AI Infrastructure",
        "location": "Menlo Park, CA / Remote",
        "description": "Build the infrastructure that powers Meta's AI systems at scale. Work on distributed training frameworks, model serving, and MLOps tooling.",
        "url": "https://metacareers.com/jobs/example",
        "skills_required": ["Python", "Distributed Systems", "PyTorch", "Linux", "Kubernetes"],
    },
    {
        "source_id": "demo-openai-005",
        "source": "demo",
        "company": "OpenAI",
        "title": "Research Engineering Intern",
        "location": "San Francisco, CA",
        "description": "Contribute to frontier AI research and engineering. Work on alignment research, model evaluation, or novel architecture development.",
        "url": "https://openai.com/careers/example",
        "skills_required": ["Python", "Machine Learning", "Research", "NLP", "PyTorch"],
    },
    {
        "source_id": "demo-amazon-006",
        "source": "demo",
        "company": "Amazon",
        "title": "Applied Science Intern - AWS AI",
        "location": "Seattle, WA / Remote",
        "description": "Apply machine learning to solve real-world AWS customer problems. Develop models for demand forecasting, recommendation systems, or natural language understanding.",
        "url": "https://amazon.jobs/example",
        "skills_required": ["Python", "Machine Learning", "AWS", "Statistics", "Data Visualization"],
    },
    {
        "source_id": "demo-ibm-007",
        "source": "demo",
        "company": "IBM",
        "title": "Data Analytics Intern - WatsonX",
        "location": "Armonk, NY / Hybrid",
        "description": "Help enterprise customers leverage WatsonX for AI-powered insights. Build dashboards, develop analytical pipelines, and create machine learning solutions.",
        "url": "https://ibm.com/careers/example",
        "skills_required": ["Python", "SQL", "Data Visualization", "Machine Learning", "Cloud"],
    },
    {
        "source_id": "demo-tesla-008",
        "source": "demo",
        "company": "Tesla",
        "title": "Autopilot AI Intern",
        "location": "Palo Alto, CA",
        "description": "Work on perception, prediction, or planning algorithms for Tesla's Full Self-Driving stack. Process real-world driving data to improve autonomous vehicle capabilities.",
        "url": "https://tesla.com/careers/example",
        "skills_required": ["Python", "C++", "Computer Vision", "Deep Learning", "ROS"],
    },
    {
        "source_id": "demo-apple-009",
        "source": "demo",
        "company": "Apple",
        "title": "Machine Learning Intern - Siri",
        "location": "Cupertino, CA",
        "description": "Improve Siri's natural language understanding and speech recognition. Work on on-device machine learning, conversational AI, or voice technology.",
        "url": "https://apple.com/careers/example",
        "skills_required": ["Python", "Swift", "NLP", "Speech Processing", "CoreML"],
    },
    {
        "source_id": "demo-carnival-010",
        "source": "demo",
        "company": "Carnival Corporation",
        "title": "Business Intelligence & Data Science Intern",
        "location": "Miami, FL / Hybrid",
        "description": "Leverage data science to optimize cruise operations and enhance guest experience. Build forecasting models, analyze booking patterns, and create executive dashboards.",
        "url": "https://carnivalcareers.com/jobs/example",
        "skills_required": ["Python", "SQL", "Tableau", "Statistics", "Business Acumen"],
    },
    {
        "source_id": "demo-carnival-fin-011",
        "source": "demo",
        "company": "Carnival Corporation",
        "title": "Quantitative Finance Intern",
        "location": "Miami, FL",
        "description": "Support the finance team with revenue forecasting and scenario analysis for cruise operations. Build models in Python and Excel and present findings to senior leadership.",
        "url": "https://carnivalcareers.com/jobs/example",
        "skills_required": ["Python", "SQL", "Finance", "Forecasting", "Excel"],
    },
    {
        "source_id": "demo-university-reu-012",
        "source": "demo",
        "company": "University Research Program",
        "title": "Undergraduate Research Assistant (REU)",
        "location": "Remote",
        "description": "Join a faculty research group studying statistical learning for sensor data. Work on literature review, experiment design, and reproducible analysis for a summer research experience.",
        "url": "https://example.edu/research/example",
        "skills_required": ["Python", "Statistics", "Research", "R", "Publication"],
    },
]

# ---------------------------------------------------------------------------
# Live public job board endpoints
# ---------------------------------------------------------------------------
GREENHOUSE_BOARDS = [
    ("Google", "google"),
    ("NVIDIA", "nvidia"),
    ("OpenAI", "openai"),
    ("Tesla", "tesla"),
    ("Datadog", "datadog"),
    ("ENFOS", "enfos"),
    ("DoorDash USA", "doordashusa"),
]

LEVER_BOARDS = [
    ("Meta", "meta"),
    ("Netflix", "netflix"),
    ("Airbnb", "airbnb"),
]

ASHBY_BOARDS = [
    ("Anthropic", "anthropic"),
    ("Notion", "notion"),
    ("Ramp", "ramp"),
]

INTERNSHIP_KEYWORDS = ("intern", "internship", "co-op", "coop", "intern/")

SKILL_HINTS = [
    "python", "sql", "javascript", "typescript", "java", "c++", "go", "rust", "c#",
    "machine learning", "deep learning", "ml", "ai", "nlp", "computer vision",
    "data science", "data analysis", "analytics", "statistics", "tensorflow",
    "pytorch", "pandas", "numpy", "spark", "aws", "azure", "gcp", "kubernetes",
    "docker", "react", "node", "django", "flask", "figma", "excel", "tableau",
]


def _http_get_json(url: str):
    """GET JSON with a short timeout. Returns None on any failure."""
    try:
        import urllib.request

        req = urllib.request.Request(
            url, headers={"User-Agent": "ApplyPilot-AI/0.2 (hackathon demo)", "Accept": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except Exception as exc:
        logger.info("Live fetch failed for %s: %s", url, exc)
        return None


def _strip_html(html: str) -> str:
    """Very small HTML-to-text conversion for job descriptions."""
    if not html:
        return ""
    import re

    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    text = re.sub(r"</p>", "\n\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = (
        text.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
    )
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_skills(text: str, limit: int = 8) -> list:
    """Pull known skill keywords out of a job description."""
    lowered = text.lower()
    found = []
    for hint in SKILL_HINTS:
        if hint in lowered:
            label = hint
            for canonical in ("Machine Learning", "Deep Learning", "Data Science", "Computer Vision"):
                if canonical.lower() == hint:
                    label = canonical
                    break
            if label not in found:
                found.append(label)
        if len(found) >= limit:
            break
    return found


def _is_internship(title: str) -> bool:
    lowered = title.lower()
    return any(keyword in lowered for keyword in INTERNSHIP_KEYWORDS)


def _normalize_location(raw: str) -> str:
    if not raw:
        return "Not specified"
    parts = [raw.get("name", "")] if isinstance(raw, dict) else [str(raw)]
    if isinstance(raw, dict) and raw.get("location"):
        parts.append(str(raw["location"]))
    return " / ".join([p for p in parts if p]) or "Not specified"


def _fetch_greenhouse(company: str, board: str) -> list:
    """Greenhouse public job board API: /v1/boards/{board}/jobs?content=true"""
    payload = _http_get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
    if not isinstance(payload, dict):
        return []
    results = []
    for job in payload.get("jobs", []):
        title = job.get("title", "")
        if not _is_internship(title):
            continue
        description = _strip_html(job.get("content", ""))
        location = _normalize_location(job.get("location"))
        results.append({
            "source_id": f"greenhouse-{board}-{job.get('id', '')}",
            "source": "greenhouse",
            "company": company,
            "title": title,
            "location": location,
            "description": description[:4000],
            "url": job.get("absolute_url", ""),
            "skills_required": _extract_skills(f"{title} {description}"),
        })
    return results


def _fetch_lever(company: str, board: str) -> list:
    """Lever public postings API: /postings/{board}?mode=json"""
    payload = _http_get_json(f"https://jobs.lever.co/{board}?mode=json")
    if not isinstance(payload, list):
        return []
    results = []
    for job in payload:
        title = job.get("text", "")
        if not _is_internship(title):
            continue
        categories = job.get("categories") or {}
        description = _strip_html(job.get("descriptionPlain") or job.get("description", ""))
        extra = _strip_html(job.get("additionalPlain") or "")
        full_text = f"{description}\n{extra}"
        results.append({
            "source_id": f"lever-{board}-{job.get('id', '')}",
            "source": "lever",
            "company": company,
            "title": title,
            "location": categories.get("location") or "Not specified",
            "description": full_text[:4000],
            "url": job.get("hostedUrl", ""),
            "skills_required": _extract_skills(f"{title} {full_text}"),
        })
    return results


def _fetch_ashby(company: str, board: str) -> list:
    """Ashby public postings API: /posting-api/job-board/{board}"""
    payload = _http_get_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    if not isinstance(payload, dict):
        return []
    jobs = payload.get("jobs") or []
    results = []
    for job in jobs:
        title = job.get("title", "")
        if not _is_internship(title):
            continue
        description = _strip_html(job.get("descriptionHtml") or job.get("descriptionPlain") or "")
        location = job.get("location") or "Not specified"
        if isinstance(location, dict):
            location = location.get("name", "Not specified")
        results.append({
            "source_id": f"ashby-{board}-{job.get('id', '')}",
            "source": "ashby",
            "company": company,
            "title": title,
            "location": str(location),
            "description": description[:4000],
            "url": job.get("jobUrl", ""),
            "skills_required": _extract_skills(f"{title} {description}"),
        })
    return results


def fetch_live_internships() -> list:
    """Try every configured public board. Returns [] when the network is down."""
    live = []
    for company, board in GREENHOUSE_BOARDS:
        live.extend(_fetch_greenhouse(company, board))
    for company, board in LEVER_BOARDS:
        live.extend(_fetch_lever(company, board))
    for company, board in ASHBY_BOARDS:
        live.extend(_fetch_ashby(company, board))
    return live


def _is_duplicate(source_id: str) -> bool:
    conn = get_db()
    try:
        exists = conn.execute(
            "SELECT COUNT(*) AS c FROM internships WHERE source_id = ?", (source_id,)
        ).fetchone()["c"] > 0
    finally:
        conn.close()
    return exists


def _save_internship(job: dict) -> bool:
    """Insert one internship. Returns False when it is a duplicate."""
    if _is_duplicate(job["source_id"]):
        return False
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO internships
               (source_id, source, company, title, location, description, url,
                skills_required, raw_data, discovered_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                job["source_id"], job.get("source", "unknown"), job["company"],
                job["title"], job["location"], job.get("description", ""),
                job.get("url", ""), json.dumps(job.get("skills_required", [])),
                json.dumps(job), datetime.utcnow().isoformat(),
            ),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def run_discovery_once() -> dict:
    """
    Run one discovery cycle.

    Attempts live public job boards first. When they are unreachable the clearly
    labelled demonstration dataset is used so the hackathon demo always works.
    """
    live_jobs = []
    try:
        live_jobs = fetch_live_internships()
    except Exception as exc:  # pragma: no cover - defensive
        logger.info("Live discovery failed: %s", exc)

    used_demo = False
    jobs = live_jobs
    if not jobs:
        jobs = DEMO_INTERNSHIPS
        used_demo = True

    new_count = 0
    for job in jobs:
        if _save_internship(job):
            new_count += 1

    now = datetime.utcnow()
    db.set_agent_state(
        last_search=now.isoformat(),
        next_search=(now + timedelta(minutes=_discovery_interval())).isoformat(),
        is_demo_data=used_demo,
    )
    db.log_activity(
        "discovery_run",
        {
            "new_found": new_count,
            "total_seen": len(jobs),
            "source": "demo" if used_demo else "live",
        },
    )
    if new_count > 0:
        label = "demonstration data" if used_demo else "live postings"
        db.add_notification(f"Discovery found {new_count} new internship(s) from {label}.", "success")

    logger.info("Discovery complete: %d new internships (demo=%s)", new_count, used_demo)
    return {"new_found": new_count, "total_seen": len(jobs), "is_demo_data": used_demo}


def _discovery_interval() -> int:
    return max(int(db.get_goals().get("discovery_frequency_min", 30) or 30), 1)


# --- Scheduler ---
_scheduler = None


def start_discovery_scheduler():
    """Start the background discovery loop. Runs independently of the frontend."""
    global _scheduler
    if _scheduler is not None:
        return
    try:
        from apscheduler.schedulers.background import BackgroundScheduler

        _scheduler = BackgroundScheduler()
        _scheduler.add_job(
            run_discovery_once,
            "interval",
            minutes=_discovery_interval(),
            id="internship_discovery",
            replace_existing=True,
        )
        _scheduler.start()
        logger.info("Discovery scheduler started")
    except Exception as exc:
        logger.warning("Could not start discovery scheduler: %s", exc)


def stop_discovery_scheduler():
    global _scheduler
    if _scheduler is not None:
        try:
            _scheduler.shutdown(wait=False)
        except Exception:
            pass
        _scheduler = None
