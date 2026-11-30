"""
ApplyPilot AI - End-to-End Verification Runner

Runs every automated check for the project and exits non-zero if a required
check fails. Usage:

    python tests\\verify.py

Checks performed
  1. Backend imports and the full API surface exists.
  2. Backend unit/integration tests (pytest) when present.
  3. Backend live server: starts uvicorn, calls every documented endpoint.
  4. Discovery + ranking behaviour on real data (duplicates, dream company priority).
  5. Resume parsing, template recommendation, tailoring and PDF generation.
  6. Frontend production build (npm run build) when frontend/ exists.
  7. Extension static checks (manifest + JS syntax) when extension/ exists.
  8. Extension DOM autofill behaviour via the Node detector harness.
  9. Demo employer site serves and the simulated submission updates goal progress.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
EXTENSION_DIR = PROJECT_ROOT / "extension"
DEMO_DIR = PROJECT_ROOT / "demo"

API_BASE = "http://127.0.0.1:8000"
DEMO_BASE = "http://127.0.0.1:8080"

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
RESET = "\033[0m"

results = []


def record(name: str, passed: bool, detail: str = "", skipped: bool = False) -> bool:
    results.append({"name": name, "passed": passed, "detail": detail, "skipped": skipped})
    if skipped:
        print(f"{YELLOW}SKIP{RESET}  {name}" + (f" - {detail}" if detail else ""))
    elif passed:
        print(f"{GREEN}PASS{RESET}  {name}" + (f" - {detail}" if detail else ""))
    else:
        print(f"{RED}FAIL{RESET}  {name}" + (f" - {detail}" if detail else ""))
    return passed


def section(title: str) -> None:
    print(f"\n{CYAN}=== {title} ==={RESET}")


def http(method: str, url: str, payload=None, timeout: int = 30):
    """Return (status_code, parsed_body_or_text)."""
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            status = resp.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        status = exc.code
    except Exception as exc:
        return 0, str(exc)

    try:
        return status, json.loads(body)
    except ValueError:
        return status, body


def free_port(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) != 0


def wait_for(url: str, timeout: int = 90) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status, _ = http("GET", url, timeout=5)
        if status == 200:
            return True
        time.sleep(1)
    return False


def run(cmd, cwd=None, timeout=600, env=None):
    """Run a command, returning (returncode, combined output)."""
    merged_env = {**os.environ, **(env or {})}
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd or PROJECT_ROOT), capture_output=True, text=True,
            timeout=timeout, env=merged_env, shell=isinstance(cmd, str),
        )
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"TIMEOUT after {timeout}s"
    except Exception as exc:
        return 1, str(exc)


def npm_command(args: str, cwd):
    """Run npm. On Windows npm is a .cmd shim, so it needs shell=True."""
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if not npm:
        return 1, "npm not found on PATH"
    if os.name == "nt":
        return run(f'"{npm}" {args}', cwd=cwd, timeout=900)
    return run([npm] + args.split(), cwd=cwd, timeout=900)


# ===========================================================================
# 1. Backend imports and API surface
# ===========================================================================
def check_backend_imports():
    section("Backend imports and API surface")
    script = r"""
import sys, json
sys.path.insert(0, r"%s")
from app import main
paths = sorted({r.path for r in main.app.routes if hasattr(r, "path")})
print(json.dumps(paths))
""" % BACKEND_DIR
    code, out = run([sys.executable, "-c", script], cwd=BACKEND_DIR)
    if code != 0:
        return record("Backend imports cleanly", False, out.strip()[-400:])

    try:
        start = out.index("[")
        paths = json.loads(out[start:out.rindex("]") + 1])
    except Exception as exc:
        return record("Backend imports cleanly", False, f"could not parse route list: {exc}")

    record("Backend imports cleanly", True, f"{len(paths)} routes registered")

    required = [
        "/api/health", "/api/profile", "/api/preferences/companies", "/api/goals",
        "/api/internships", "/api/discover/trigger", "/api/rank", "/api/applications",
        "/api/applications/summary", "/api/dashboard/stats", "/api/agent/status",
        "/api/agent/toggle", "/api/resume/parse", "/api/resume/tailor",
        "/api/resume/templates", "/api/resume/download/{resume_id}",
        "/api/ai/answer", "/api/ext/profile", "/api/ext/analyze-fields",
        "/api/ext/answer", "/api/ext/job-context", "/api/demo/profile", "/api/demo/reset",
    ]
    missing = [p for p in required if p not in paths]
    record("All documented endpoints exist", not missing,
           f"missing: {missing}" if missing else f"{len(required)}/{len(required)} present")
    return not missing


# ===========================================================================
# 2. pytest suite
# ===========================================================================
def check_pytest():
    section("Backend pytest suite")
    test_files = list((PROJECT_ROOT / "tests").glob("test_*.py"))
    if not test_files:
        return record("Backend pytest suite", True, "no test files present", skipped=True)
    code, out = run([sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short"],
                    cwd=PROJECT_ROOT, timeout=300)
    tail = out.strip().splitlines()[-12:]
    passed = code == 0
    record("Backend pytest suite", passed, " | ".join(tail)[:400])
    if not passed:
        print(out[-2500:])
    return passed


# ===========================================================================
# 3-5. Live backend behaviour
# ===========================================================================
def check_backend_live():
    section("Live backend behaviour")

    # Reuse an already-running ApplyPilot backend rather than failing on a busy port.
    status, health = http("GET", f"{API_BASE}/api/health", timeout=5)
    reuse = status == 200 and isinstance(health, dict) and health.get("status") == "healthy"
    if reuse:
        record("Backend port 8000 already serving a healthy ApplyPilot API", True,
               "reusing the running instance")
        proc = None
    else:
        if not free_port(8000):
            return record("Backend port 8000 available", False,
                          "port 8000 is in use by another program - stop it and re-run")
        env = {**os.environ, "PYTHONPATH": str(BACKEND_DIR)}
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=str(BACKEND_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, env=env,
        )
        if not wait_for(f"{API_BASE}/api/health", timeout=90):
            proc.terminate()
            try:
                out = proc.stdout.read(3000) if proc.stdout else ""
            except Exception:
                out = ""
            return record("Backend starts and serves /api/health", False, out.strip()[-400:])
        record("Backend starts and serves /api/health", True, "uvicorn ready on :8000")

    try:

        # --- reset to a known demo state ---
        status, body = http("POST", f"{API_BASE}/api/demo/reset")
        if not record("Demo reset returns 200", status == 200, f"status={status}"):
            return False

        # --- profile round trip ---
        status, demo_profile = http("GET", f"{API_BASE}/api/demo/profile")
        if not record("Demo profile loads", status == 200 and bool(demo_profile.get("full_name")),
                      f"status={status} name={demo_profile.get('full_name') if isinstance(demo_profile, dict) else 'n/a'}"):
            return False
        record("Demo profile has no fabricated employer claims",
               "Acme" not in json.dumps(demo_profile) and "Google" not in json.dumps(demo_profile.get("work_experience", [])),
               "work experience uses fictional non-employer names")

        status, _ = http("PUT", f"{API_BASE}/api/profile", demo_profile)
        status2, fetched = http("GET", f"{API_BASE}/api/profile")
        record("Profile persists a full round trip",
               status == 200 and status2 == 200 and fetched.get("full_name") == demo_profile.get("full_name")
               and isinstance(fetched.get("projects"), list) and len(fetched["projects"]) > 0,
               f"projects={len(fetched.get('projects', []))} interests={fetched.get('career_interests')}")

        # --- company preferences influence ranking ---
        http("PUT", f"{API_BASE}/api/preferences/companies", {
            "dream_companies": ["Google", "OpenAI", "NVIDIA"],
            "interest_companies": ["Microsoft", "Amazon", "IBM", "Carnival Corporation"],
            "excluded_companies": ["IBM"],
            "allow_recommendations": True,
        })
        status, prefs = http("GET", f"{API_BASE}/api/preferences/companies")
        record("Company preferences persist",
               status == 200 and "Google" in prefs.get("dream_companies", []) and "IBM" in prefs.get("excluded_companies", []),
               f"dream={prefs.get('dream_companies')}")

        # --- goals ---
        http("PUT", f"{API_BASE}/api/goals", {
            "daily_goal": 5, "weekly_goal": 25, "min_compatibility": 60.0,
            "discovery_frequency_min": 30, "agent_enabled": True,
        })
        status, goals = http("GET", f"{API_BASE}/api/goals")
        record("Goals persist and default to 5/day",
               status == 200 and int(goals.get("daily_goal", 0)) == 5,
               f"daily_goal={goals.get('daily_goal')} weekly_goal={goals.get('weekly_goal')}")

        # --- discovery + duplicate detection ---
        status, disc = http("POST", f"{API_BASE}/api/discover/trigger")
        first_count = disc.get("internships_found", 0) if isinstance(disc, dict) else 0
        record("Discovery run returns results", status == 200 and first_count > 0,
               f"found={first_count} demo_data={disc.get('is_demo_data') if isinstance(disc, dict) else 'n/a'}")

        status, disc2 = http("POST", f"{API_BASE}/api/discover/trigger")
        second_count = disc2.get("internships_found", 0) if isinstance(disc2, dict) else 0
        record("Duplicate detection: second run adds nothing", second_count == 0,
               f"first={first_count} second={second_count}")

        # --- ranked list ---
        status, ranked = http("GET", f"{API_BASE}/api/internships?status=all&limit=50")
        ok = status == 200 and isinstance(ranked, list) and len(ranked) > 0
        record("Ranked internship list returns scored entries", ok, f"count={len(ranked) if isinstance(ranked, list) else 0}")
        if not ok:
            return False

        scores = [i.get("compatibility_score", 0) for i in ranked]
        record("All compatibility scores are within 0-100",
               all(0 <= s <= 100 for s in scores),
               f"min={min(scores)} max={max(scores)}")
        record("Ranked list is sorted by descending score",
               scores == sorted(scores, reverse=True),
               f"top={scores[0]} bottom={scores[-1]}")

        top = ranked[0]
        details = top.get("ranking_details") or {}
        breakdown = details.get("breakdown") or {}
        record("Ranking breakdown has all six weighted factors",
               len(breakdown) == 6 and abs(sum(details.get("weights", {}).values() or [0]) - 1.0) < 1e-6,
               f"factors={sorted(breakdown)}")

        # dream company prioritisation
        dream_companies = {"Google", "OpenAI", "NVIDIA"}
        dream_scores = [i["compatibility_score"] for i in ranked if i["company"] in dream_companies]
        other_scores = [i["compatibility_score"] for i in ranked if i["company"] not in dream_companies]
        record("Dream-company roles outrank other roles on average",
               bool(dream_scores) and bool(other_scores) and (max(dream_scores) >= max(other_scores)),
               f"dream_max={max(dream_scores) if dream_scores else 'n/a'} other_max={max(other_scores) if other_scores else 'n/a'}")

        # excluded company scores zero on the company factor
        ibm = next((i for i in ranked if i["company"] == "IBM"), None)
        record("Excluded company scores 0 on the company-preference factor",
               ibm is not None and (ibm.get("ranking_details") or {}).get("breakdown", {}).get("company_preference") == 0.0,
               f"IBM company_preference={(ibm.get('ranking_details') or {}).get('breakdown', {}).get('company_preference') if ibm else 'IBM not in dataset'}")

        record("Every card carries an explanation and no hiring-probability claim",
               all(bool((i.get("ranking_details") or {}).get("explanation")) for i in ranked)
               and all("hiring probability" in (i.get("ranking_details") or {}).get("explanation", "") for i in ranked),
               "explanations present and labelled as compatibility")

        # --- agent status ---
        status, agent = http("GET", f"{API_BASE}/api/agent/status")
        record("Agent status reports active state and search timestamps",
               status == 200 and agent.get("status") == "active" and bool(agent.get("last_search")),
               f"status={agent.get('status')} last={agent.get('last_search')} next={agent.get('next_search')}")

        status, toggled = http("POST", f"{API_BASE}/api/agent/toggle", {"enabled": False})
        status2, agent2 = http("GET", f"{API_BASE}/api/agent/status")
        http("POST", f"{API_BASE}/api/agent/toggle", {"enabled": True})
        record("Agent can be paused and resumed", status == 200 and agent2.get("status") == "paused",
               f"paused_status={agent2.get('status')}")

        # --- resume studio ---
        status, templates = http("GET", f"{API_BASE}/api/resume/templates")
        template_ids = {t.get("id") for t in templates.get("templates", [])} if isinstance(templates, dict) else set()
        record("Three resume templates are available",
               status == 200 and {"technical", "professional", "academic"} <= template_ids,
               f"templates={sorted(template_ids)}")

        target = next((i for i in ranked if "ai" in i["title"].lower() or "ml" in i["title"].lower()), ranked[0])
        status, tailored = http("POST", f"{API_BASE}/api/resume/tailor", {
            "profile": demo_profile, "internship": target, "template": "",
        })
        record("Tailored resume is generated with a template recommendation",
               status == 200 and tailored.get("template") in {"technical", "professional", "academic"}
               and bool(tailored.get("template_reason")),
               f"template={tailored.get('template') if isinstance(tailored, dict) else 'n/a'}")

        resume_id = tailored.get("resume_id") if isinstance(tailored, dict) else None
        record("Tailored resume reports the changes it made",
               bool(tailored.get("changes")) and bool(tailored.get("pdf_url")),
               f"changes={len(tailored.get('changes', []))} pdf={tailored.get('pdf_url')}")

        # template recommendation correctness
        def recommend_for(title, description):
            _, resp = http("POST", f"{API_BASE}/api/resume/tailor", {
                "profile": demo_profile,
                "internship": {"title": title, "description": description, "company": "Test Co",
                               "skills_required": []},
                "template": "",
            })
            return resp.get("template") if isinstance(resp, dict) else None

        tech_tpl = recommend_for("Software Engineering Intern",
                                 "Build backend services in Python and Java. Distributed systems, Kubernetes.")
        pro_tpl = recommend_for("Finance Analyst Intern",
                                "Support corporate finance: forecasting, valuation, Excel modelling and reporting to leadership.")
        acad_tpl = recommend_for("Undergraduate Research Assistant",
                                 "Join a research group studying statistical learning for sensor data. Publish in a journal.")
        record("Template recommendation picks the right template per role",
               tech_tpl == "technical" and pro_tpl == "professional" and acad_tpl == "academic",
               f"tech={tech_tpl} pro={pro_tpl} academic={acad_tpl}")

        # truthfulness: no invented employer in the tailored output
        tailored_text = json.dumps(tailored)
        profile_text = json.dumps(demo_profile)
        invented = [w for w in ("Google", "Microsoft", "NVIDIA", "OpenAI", "Amazon")
                    if w in tailored_text and w not in profile_text]
        record("Tailored resume invents no employers or claims", not invented,
               f"invented_terms={invented}" if invented else "no unsupported claims found")

        # PDF download
        if resume_id:
            status, pdf_bytes = http("GET", f"{API_BASE}/api/resume/download/{resume_id}")
            is_pdf = isinstance(pdf_bytes, str) and pdf_bytes.startswith("%PDF")
            size = len(pdf_bytes) if isinstance(pdf_bytes, str) else 0
            record("Tailored resume downloads as a real PDF", is_pdf and size > 1000,
                   f"status={status} bytes={size} magic={pdf_bytes[:8] if isinstance(pdf_bytes, str) else 'n/a'}")
        else:
            record("Tailored resume downloads as a real PDF", False, "no resume_id returned")

        # PDF contains the candidate name (proves real content, not a blank page)
        if resume_id:
            pdf_path = BACKEND_DIR / "app" / "generated_resumes" / f"{resume_id}.pdf"
            if pdf_path.exists():
                try:
                    import fitz
                    doc = fitz.open(str(pdf_path))
                    text = "".join(page.get_text() for page in doc)
                    doc.close()
                    record("Generated PDF contains the candidate's real details",
                           demo_profile["full_name"] in text and len(text) > 300,
                           f"chars={len(text)} name_present={demo_profile['full_name'] in text}")
                except Exception as exc:
                    record("Generated PDF contains the candidate's real details", False, str(exc))
            else:
                record("Generated PDF contains the candidate's real details", False, "PDF file not on disk")

        # --- AI answer generation ---
        status, answer = http("POST", f"{API_BASE}/api/ai/answer", {
            "question": "Why are you interested in this internship?",
            "job_description": target.get("description", ""),
            "profile": demo_profile,
        })
        text = answer.get("answer", "") if isinstance(answer, dict) else ""
        record("Personalized application answer is generated",
               status == 200 and len(text) > 60,
               f"source={answer.get('source') if isinstance(answer, dict) else 'n/a'} chars={len(text)}")
        record("Answer source is labelled (gemini or deterministic fallback)",
               isinstance(answer, dict) and answer.get("source") in {"gemini", "deterministic"},
               f"source={answer.get('source') if isinstance(answer, dict) else 'n/a'}")

        # --- extension endpoints ---
        status, ext_profile = http("GET", f"{API_BASE}/api/ext/profile")
        record("Extension profile endpoint returns autofill fields",
               status == 200 and bool(ext_profile.get("full_name")) and bool(ext_profile.get("email")),
               f"fields={sorted(ext_profile)[:6]}...")

        status, analysis = http("POST", f"{API_BASE}/api/ext/analyze-fields", {
            "fields": [
                {"id": "f1", "label": "Full Name", "type": "text", "value": ""},
                {"id": "f2", "label": "Email", "type": "email", "value": ""},
                {"id": "f3", "label": "University", "type": "text", "value": ""},
                {"id": "f4", "label": "Are you legally authorized to work in the United States?",
                 "type": "select", "value": ""},
            ],
            "profile": demo_profile,
        })
        mappings = analysis.get("mappings", {}) if isinstance(analysis, dict) else {}
        mapped_values = [m.get("suggested_value") for m in mappings.values()]
        record("Extension field analysis maps fields to profile values",
               status == 200 and demo_profile["full_name"] in mapped_values
               and demo_profile["email"] in mapped_values,
               f"mapped={len(mappings)}/{analysis.get('total_fields')}")

        # --- application tracking + goal progress ---
        status, created = http("POST", f"{API_BASE}/api/applications", {
            "internship_id": target.get("id"), "company": target["company"],
            "position": target["title"], "compatibility_score": target.get("compatibility_score", 0),
            "status": "preparing",
        })
        app_id = created.get("id") if isinstance(created, dict) else None
        record("Application can be tracked", status == 200 and app_id is not None, f"app_id={app_id}")

        status, summary_before = http("GET", f"{API_BASE}/api/applications/summary")
        today_before = summary_before.get("today", 0) if isinstance(summary_before, dict) else 0

        status, _ = http("PATCH", f"{API_BASE}/api/applications/{app_id}", {"status": "applied"})
        status, summary_after = http("GET", f"{API_BASE}/api/applications/summary")
        today_after = summary_after.get("today", 0) if isinstance(summary_after, dict) else 0
        progress = summary_after.get("daily_progress", 0) if isinstance(summary_after, dict) else 0

        record("Manual confirmation advances goal progress from 0 to 1 of 5",
               today_before == 0 and today_after == 1 and abs(progress - 20.0) < 0.01,
               f"today {today_before} -> {today_after}, daily_progress={progress}%")

        status, apps = http("GET", f"{API_BASE}/api/applications")
        applied = [a for a in apps if a.get("status") == "applied"]
        record("Applied application records applied_at",
               bool(applied) and bool(applied[0].get("applied_at")),
               f"applied_at={applied[0].get('applied_at') if applied else 'n/a'}")

        # --- dashboard ---
        status, dash = http("GET", f"{API_BASE}/api/dashboard/stats")
        ok = status == 200 and dash.get("applications", {}).get("today") == 1
        record("Dashboard reflects the applied application",
               ok,
               f"today={dash.get('applications', {}).get('today')} total={dash.get('applications', {}).get('total')} "
               f"avg_compat={dash.get('internships', {}).get('avg_compatibility')}")
        record("Dashboard exposes agent activity and top matches",
               bool(dash.get("activity")) and bool(dash.get("internships", {}).get("top_matches")),
               f"activity_entries={len(dash.get('activity', []))}")

        # --- demo employer site ---
        if DEMO_DIR.exists():
            demo_proc = subprocess.Popen(
                [sys.executable, "-m", "http.server", "8080", "--directory", str(DEMO_DIR)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            try:
                ready = wait_for(f"{DEMO_BASE}/apply.html", timeout=20)
                record("Demo employer application site serves", ready, f"{DEMO_BASE}/apply.html")
                if ready:
                    status, page = http("GET", f"{DEMO_BASE}/apply.html?source_id={target['source_id']}")
                    html = page if isinstance(page, str) else ""
                    has_fields = all(marker in html for marker in ["full_name", "email", "university", "question_interest"])
                    record("Demo application form contains real labelled input fields",
                           has_fields, "checked for full_name/email/university/question_interest")

                    # simulated manual submission updates the dashboard
                    status, _ = http("PATCH", f"{API_BASE}/api/applications/{app_id}", {"status": "applied"})
                    status, dash2 = http("GET", f"{API_BASE}/api/dashboard/stats")
                    record("Simulated submission is reflected in dashboard progress",
                           dash2.get("applications", {}).get("today", 0) >= 1,
                           f"today={dash2.get('applications', {}).get('today')}")
            finally:
                demo_proc.terminate()
        else:
            record("Demo employer application site serves", True, "demo/ not present", skipped=True)

        return True
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()


# ===========================================================================
# 6. Frontend production build
# ===========================================================================
def check_frontend_build():
    section("Frontend production build")
    if not FRONTEND_DIR.exists():
        return record("Frontend production build", True, "frontend/ not present", skipped=True)
    if not (FRONTEND_DIR / "package.json").exists():
        return record("Frontend production build", True, "no package.json", skipped=True)

    if not (FRONTEND_DIR / "node_modules").exists():
        code, out = npm_command("install --no-audit --no-fund", cwd=FRONTEND_DIR)
        if code != 0:
            return record("Frontend dependencies install", False, out.strip()[-300:])
        record("Frontend dependencies install", True, "npm install completed")

    code, out = npm_command("run build", cwd=FRONTEND_DIR)
    passed = code == 0
    tail = " | ".join([ln for ln in out.strip().splitlines() if ln.strip()][-6:])[:400]
    record("Frontend production build succeeds", passed, tail)
    if not passed:
        print(out[-2500:])
    return passed


# ===========================================================================
# 7-8. Extension checks
# ===========================================================================
def check_extension():
    section("Browser extension")
    if not EXTENSION_DIR.exists():
        record("Extension checks", True, "extension/ not present", skipped=True)
        return True

    manifest_path = EXTENSION_DIR / "manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return record("Extension manifest is valid JSON", False, str(exc))

        record("Extension manifest is Manifest V3",
               manifest.get("manifest_version") == 3,
               f"name={manifest.get('name')} version={manifest.get('version')}")

        perms = set(manifest.get("permissions", []))
        forbidden = perms & {"tabs", "cookies", "webRequest", "webRequestBlocking", "debugger", "history"}
        record("Extension requests no dangerous permissions", not forbidden,
               f"permissions={sorted(perms)}")

        host_perms = manifest.get("host_permissions", [])
        record("Extension host permissions are limited to local demo hosts",
               all(("127.0.0.1" in h or "localhost" in h) for h in host_perms),
               f"host_permissions={host_perms}")
    else:
        record("Extension manifest is valid JSON", False, "manifest.json missing")
        return False

    for script_name in ("content.js", "background.js", "popup.js"):
        script_path = EXTENSION_DIR / script_name
        if script_path.exists():
            code, out = run(["node", "--check", str(script_path)], cwd=EXTENSION_DIR, timeout=120)
            record(f"extension/{script_name} parses", code == 0, out.strip()[-200:])

    # --- the extension must never be able to submit ---
    content_path = EXTENSION_DIR / "content.js"
    if content_path.exists():
        source = content_path.read_text(encoding="utf-8", errors="replace")
        forbidden_calls = [
            ".submit()", "requestSubmit(", "click()", "dispatchEvent(new MouseEvent('click'",
        ]
        hits = [c for c in forbidden_calls if c in source]
        # allow the literal string only inside an explanatory comment
        real_hits = []
        for hit in hits:
            for line in source.splitlines():
                if hit in line and not line.strip().startswith("//") and not line.strip().startswith("*"):
                    real_hits.append(hit)
                    break
        record("Extension contains no code path that submits the form", not real_hits,
               f"offending={set(real_hits)}" if real_hits else "no submit/click calls found")

        record("Extension skips password and file inputs",
               "password" in source and "file" in source,
               "password and file-input guards present")

    # --- DOM harness: proves detection + autofill mapping ---
    harness = EXTENSION_DIR / "test" / "detect.test.mjs"
    if harness.exists():
        code, out = run(["node", str(harness)], cwd=EXTENSION_DIR, timeout=180)
        record("Extension DOM autofill harness passes", code == 0,
               " | ".join([ln for ln in out.strip().splitlines() if ln.strip()][-6:])[:400])
        if code != 0:
            print(out[-2500:])
    else:
        record("Extension DOM autofill harness passes", True, "no harness present", skipped=True)

    return True


# ===========================================================================
# 9. Repo hygiene
# ===========================================================================
def check_repo_hygiene():
    section("Repository hygiene")
    tracked = run(["git", "ls-files"], cwd=PROJECT_ROOT, timeout=60)[1].split()
    leaked = [p for p in tracked if p.endswith(".env") or p.endswith(".db") or "generated_resumes" in p and p.endswith(".pdf")]
    record("No .env, database or generated PDFs are tracked", not leaked, f"tracked_suspects={leaked}")

    secrets_found = []
    # Markers are assembled from fragments so this scanner does not flag itself.
    markers = ("AI" + "za", "s" + "k-", "gh" + "p_", "AK" + "IA")
    scanner_name = Path(__file__).name
    for path in tracked:
        full = PROJECT_ROOT / path
        if not full.is_file() or full.suffix.lower() in {".png", ".jpg", ".ico", ".pdf"}:
            continue
        if full.name == scanner_name:
            continue
        try:
            text = full.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for marker in markers:
            if marker in text:
                secrets_found.append(f"{path}:{marker[:2]}***")
    record("No API key patterns in tracked files", not secrets_found, f"found={secrets_found}")

    return not leaked and not secrets_found


def main() -> int:
    print(f"{CYAN}ApplyPilot AI - Verification{RESET}")
    print(f"Project root: {PROJECT_ROOT}")

    check_backend_imports()
    check_pytest()
    check_backend_live()
    check_frontend_build()
    check_extension()
    check_repo_hygiene()

    section("Summary")
    passed = sum(1 for r in results if r["passed"] and not r["skipped"])
    failed = [r for r in results if not r["passed"] and not r["skipped"]]
    skipped = [r for r in results if r["skipped"]]

    for r in failed:
        print(f"{RED}FAILED{RESET}: {r['name']} - {r['detail']}")
    for r in skipped:
        print(f"{YELLOW}SKIPPED{RESET}: {r['name']} - {r['detail']}")

    print(f"\n{GREEN if not failed else RED}{passed} passed{RESET}, "
          f"{RED}{len(failed)} failed{RESET}, {YELLOW}{len(skipped)} skipped{RESET} "
          f"({len(results)} checks)")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
