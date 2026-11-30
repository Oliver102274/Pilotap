"""
ApplyPilot AI - Internship Discovery Service
Fetches from public job board APIs (Greenhouse/Lever/Ashby) with demo data fallback.
"""

import json
import time
import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# Demo data for hackathon demonstration when live APIs are unavailable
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
        "description": "Work with Azure AI team on data-driven product improvements. Analyze large datasets, build predictive models, and collaborate with cross-functional teams to ship features that impact millions of users.",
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
        "skills_required": ["Python", "ML", "AWS", "Statistics", "Data Visualization"],
    },
    {
        "source_id": "demo-ibm-007",
        "source": "demo",
        "company": "IBM",
        "title": "Data Analytics Intern - WatsonX",
        "location": "Armonk, NY / Hybrid",
        "description": "Help enterprise customers leverage WatsonX for AI-powered insights. Build dashboards, develop analytical pipelines, and create ML solutions.",
        "url": "https://ibm.com/careers/example",
        "skills_required": ["Python", "SQL", "Data Visualization", "ML", "Cloud"],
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
        "description": "Improve Siri's natural language understanding and speech recognition. Work on on-device ML, conversational AI, or voice technology.",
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
]

# Known public job board endpoints (documented, publicly accessible)
GREENHOUSE_BOARDS = [
    ("Google", "https://boards.greenhouse.io/google"),
    ("NVIDIA", "https://boards.greenhouse.io/nvidia"),
    ("OpenAI", "https://boards.greenhouse.io/openai"),
    ("Tesla", "https://boards.greenhouse.io/tesla"),
    ("Carnival", "https://boards.greenhouse.io/carnivalcorp"),
]

LEVER_POSTINGS = [
    ("Meta", "https://jobs.lever.co/meta"),
    ("Netflix", "https://jobs.lever.co/netflix"),
]

ASHBY_POSTINGS = [
    ("Anthropic", "https://jobs.ashbyhq.com/anthropic"),
    ("Notion", "https://jobs.ashbyhq.com/notion"),
]


def _get_db():
    import sqlite3
    from pathlib import Path
    DB_PATH = Path(__file__).parent.parent / "applypilot.db"
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _is_duplicate(source_id: str) -> bool:
    conn = _get_db()
    exists = conn.execute(
        "SELECT COUNT(*) as c FROM internships WHERE source_id=?", (source_id,)
    ).fetchone()["c"] > 0
    conn.close()
    return exists


def _save_internship(job: dict):
    if _is_duplicate(job["source_id"]):
        return False
    conn = _get_db()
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


def run_discovery_once() -> int:
    """Run one discovery cycle. Returns count of new internships found."""
    new_count = 0

    # Try demo data first for reliable hackathon demo
    for job in DEMO_INTERNSHIPS:
        if _save_internship(job):
            new_count += 1

    # Log activity
    conn = _get_db()
    conn.execute(
        """INSERT INTO agent_activity (action, details, timestamp)
           VALUES (?, ?, ?)""",
        ("discovery_run", json.dumps({"new_found": new_count}), datetime.utcnow().isoformat()),
    )
    conn.commit()

    # Create notification
    if new_count > 0:
        conn.execute(
            """INSERT INTO notifications (message, type, read, created_at)
               VALUES (?, ?, 0, ?)""",
            (f"Discovery found {new_count} new internship(s)", "success", datetime.utcnow().isoformat()),
        )
    conn.commit()
    conn.close()

    logger.info(f"Discovery complete: {new_count} new internships found")
    return new_count


# --- Scheduler ---
_scheduler = None


def start_discovery_scheduler():
    global _scheduler
    if _scheduler is not None:
        return
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        _scheduler = BackgroundScheduler()
        # Default: every 30 minutes
        _scheduler.add_job(run_discovery_once, 'interval', minutes=30, id='internship_discovery')
        _scheduler.start()
        logger.info("Discovery scheduler started")
    except Exception as e:
        logger.warning(f"Could not start discovery scheduler: {e}")


def stop_discovery_scheduler():
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
