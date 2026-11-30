# ApplyPilot AI

**An always-active, personalized AI career copilot that discovers and ranks internships, tailors your resume, and assists you on the page while you apply.**

Built for the Mel x IEE Hackathon.

---

## The problem: application fatigue

Students spend enormous time on the same repetitive loop: scrolling job boards, deciding which postings are worth applying to, tailoring a resume from scratch for each one, re-typing the same contact details into every form, and writing thoughtful answers to questions that barely differ from the last application.

Most of that work is mechanical. Almost none of it is where a candidate's judgment matters.

## The solution

ApplyPilot AI automates the mechanical parts and keeps the human in control of everything that actually matters:

- **A discovery agent that works in the background** — pulls new internships from public job board APIs on a schedule, normalizes them, detects duplicates, and surfaces only the ones that fit your profile.
- **Explainable compatibility ranking** — a deterministic, auditable score built from six weighted factors. It tells you *why* a role is a match and what you are missing. It is a profile-match score, never a hiring probability.
- **A resume studio that tailors from your verified profile** — picks one of three ATS-readable templates, selects your most relevant projects, reorders sections, and rewrites bullets *truthfully*. It reports every change it made.
- **A floating on-screen assistant** — a Chrome extension that appears on the application page, detects real form fields, highlights them, fills them from your verified profile **only after you activate it**, and drafts personalized answers you review before inserting.

**The extension never submits an application.** You press submit. Always.

---

## Features

| Area | What works today |
|---|---|
| **Onboarding** | Four-step flow: professional profile (with PDF upload and review), career interests, company preferences, application goals. Profiles are persistent and confirmable. |
| **Discovery agent** | Background scheduler (APScheduler) plus a **Search Now** button. Tries live Greenhouse / Lever / Ashby public endpoints first, then falls back to clearly labelled demonstration data. Duplicate postings are detected and skipped. |
| **Ranking** | Six weighted factors (skills 30%, qualifications 25%, interests 20%, company preference 15%, location 5%, experience/projects 5%). Every card shows matched skills, missing qualifications, relevant projects, eligibility warnings, and a plain-language explanation. |
| **Dashboard** | Goal progress rings, application streak, recommended internships, newly discovered count, average compatibility, dream-company opportunities, applications in progress/completed, and an agent activity feed. |
| **Resume Studio** | Three ATS-readable templates (technical / professional / academic), automatic template recommendation with a stated reason, truthful tailoring, change log, PDF download, and cover-letter generation. |
| **Browser extension** | Manifest V3 floating, draggable assistant. Real DOM field detection with label association, field highlighting, user-gated autofill, personalized answer suggestions with insert/edit/regenerate/skip, and a completion meter. |
| **Application tracking** | Nine-stage pipeline from `discovered` to `applied`, `interview`, `offer` or `rejected`. Manual confirmation stamps `applied_at` and updates goal progress. |
| **Demo mode** | A fictional student profile, a realistic simulated employer application site, and a scripted 12-step demo flow. |

---

## Architecture

```
                    ┌───────────────────────────────────────┐
                    │   Chrome Extension (Manifest V3)       │
                    │   floating assistant · field detection  │
                    │   user-gated autofill · answer drafts │
                    └───────────────┬───────────────────────┘
                                    │ HTTP  /api/ext/*
                                    │  (never submits)
                                    ▼
┌─────────────────┐   HTTP    ┌──────────────────────────┐    SQLite    ┌──────────────┐
│  React + Vite   │ ────────► │   FastAPI backend        │ ──────────► │  applypilot  │
│  TypeScript     │  /api/*   │   discovery · ranking    │ ◄────────── │     .db      │
│  Tailwind CSS   │           │   resume · AI · tracking │             └──────────────┘
└─────────────────┘           └────────────┬─────────────┘
                                            │ APScheduler
                                            ▼
                            ┌───────────────────────────────┐
                            │ Greenhouse / Lever / Ashby    │
                            │ public job posting APIs       │
                            │ (falls back to labelled demo) │
                            └───────────────────────────────┘

       ┌────────────────────────────────────────────┐
       │  demo/  simulated employer application site │  ← the extension's target
       │  http://127.0.0.1:8080/apply.html          │
       └────────────────────────────────────────────┘
```

**Repository layout**

```
backend/          FastAPI service, SQLite access, AI tools, resume engine
frontend/         React + Vite + TypeScript + Tailwind dashboard
extension/        Chrome Manifest V3 floating assistant
demo/             Simulated employer application site
tests/            verify.py end-to-end runner + pytest unit tests
docs/             API_CONTRACTS.md, DEMO_SCRIPT.md
start.cmd         One-click Windows launcher
```

---

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 6, TypeScript, Tailwind CSS 4, lucide-react |
| Backend | Python 3.11+, FastAPI, Uvicorn, SQLite (stdlib `sqlite3`) |
| AI | Gemini API (`gemini-2.0-flash`) with a deterministic offline fallback |
| Scheduling | APScheduler background scheduler |
| Resume parsing | PyMuPDF |
| Resume PDF output | ReportLab (single-column, text-based, ATS-readable) |
| Job sources | Greenhouse, Lever and Ashby public posting APIs |
| Extension | Chrome Manifest V3, vanilla JS, DOM inspection |
| Testing | pytest + a custom end-to-end verification runner |

Everything is free and open-source. There are no paid services and no external infrastructure.

---

## AI agent workflow

```
        ┌──────────────┐
        │  Your profile│  verified once, stored in SQLite
        └──────┬───────┘
               │
   ┌───────────▼───────────┐
   │  Discovery agent     │  scheduled, or triggered by "Search Now"
   │  fetch · normalize   │
   │  dedupe · store      │
   └───────────┬───────────┘
               │
   ┌───────────▼───────────┐
   │  Ranking engine      │  deterministic, 6 weighted factors
   │  score · explain     │  → score, breakdown, warnings
   └───────────┬───────────┘
               │
     ┌─────────┼─────────┐
     │         │         │
┌────▼────┐┌───▼──────┐┌─▼───────────┐
│ Resume  ││ Answer   ││ Notification│
│ tailor  ││ engine   ││ + activity  │
└────┬────┘└───┬──────┘└─────────────┘
     │         │
     │    ┌────▼────────────────┐
     │    │ Browser extension   │
     │    │ field detection     │
     │    │ approved autofill   │
     │    │ answer insertion    │
     │    │ NO SUBMISSION       │
     │    └─────────────────────┘
```

The AI is used for **semantic** work — explaining a match, drafting an answer, choosing a template. The **scores** are computed deterministically so a number can always be explained and audited.

---

## Installation (Windows)

### Prerequisites

- **Python 3.11+** (tested on 3.14) with `pip`
- **Node.js 18+** with npm (tested on Node 24 / npm 11)

### 1. Backend

```cmd
cd "C:\Users\olive\OneDrive\Desktop\Hackathon Projects\Mel x IEE Hackathon\backend"
python -m pip install -r requirements.txt
```

> **Note:** `python -m venv` and `uv venv` are blocked by an Application Control policy on the machine this was built on. Installing into the current interpreter works and is what `start.cmd` does. If your machine allows virtualenvs, using one is fine too.

### 2. Frontend

```cmd
cd "C:\Users\olive\OneDrive\Desktop\Hackathon Projects\Mel x IEE Hackathon\frontend"
npm install
```

### 3. Environment variables

Copy `.env.example` to `.env` and add your Gemini key if you have one:

```cmd
copy .env.example .env
```

The key is optional. Without it, the answer engine uses a deterministic offline fallback that still produces specific, truthful answers grounded in your profile — the UI labels the source so you always know which one you are reading.

**`.env` is gitignored. No API keys are committed to this repository.**

---

## Running the application

### The quick way

Double-click **`start.cmd`**. It checks the backend dependencies, starts all three services, and opens the dashboard.

| Service | URL |
|---|---|
| Dashboard | http://127.0.0.1:5173 |
| Demo employer application | http://127.0.0.1:8080/apply.html |
| Backend API | http://127.0.0.1:8000 (docs at `/docs`) |

### The manual way

Open three command windows:

```cmd
:: Window 1 - backend
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

:: Window 2 - frontend
cd frontend
npm run dev

:: Window 3 - demo employer site
python -m http.server 8080 --directory demo
```

---

## Chrome extension installation

1. Open **`chrome://extensions`**.
2. Turn on **Developer mode** (top right).
3. Click **Load unpacked**.
4. Select the **`extension`** folder inside the project root.
5. Visit **http://127.0.0.1:8080/apply.html** and look for the floating ApplyPilot bubble in the bottom-right corner.

The extension declares host permissions for `http://127.0.0.1:8080/*`, `http://localhost:8080/*`, `http://127.0.0.1:8000/*` and `http://localhost:8000/*` only, plus `activeTab`, `scripting` and `storage`. It asks for no broad host access and never reads passwords.

---

## Demonstration

The full 12-step runbook is in **[`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)**. In short:

1. Open the dashboard and press **Load Demo Student Profile** (or complete onboarding yourself).
2. Set your **career interests**, **company preferences** and a **5 applications/day** goal.
3. Press **Search Now** — the discovery agent fetches and stores internships.
4. Open **Discover** — roles are ranked with a visible compatibility score and an explanation.
5. Select a top match and press **Prepare Application**.
6. In **Resume Studio**, generate a tailored resume — see the template recommendation, the change list, and download the PDF.
7. Open **http://127.0.0.1:8080/apply.html**.
8. Activate the **floating assistant**. It reports every field it detected and the completion meter.
9. Press **Fill all supported fields**. Your verified profile values are inserted; fields you already filled are left alone; the voluntary self-identification questions are flagged for you to complete manually.
10. Press **Suggest answer** on an open-ended question, review the draft, and **Insert** it.
11. Complete the voluntary questions yourself and press **Submit Application** on the page.
12. Return to the dashboard — your progress moves from **0 to 1 of 5**.

---

## Testing

```cmd
:: End-to-end verification runner (backend, frontend build, extension, demo flow)
python tests\verify.py

:: Unit tests
python -m pytest tests\ -v
```

`tests/verify.py` starts the backend, exercises the live API, and asserts on real behaviour: route inventory, profile round-trip, discovery and duplicate detection, company-preference prioritisation, excluded-company scoring, resume template selection, PDF generation and content, answer generation, field mapping, goal-progress arithmetic, the frontend production build, and the extension's DOM autofill harness. It exits non-zero if a required check fails.

---

## Limitations

These are real, and none of them are hidden:

- **No authentication.** Single local user by design for a hackathon MVP.
- **Demo data is fictional.** The student profile ("Jordan Rivera") and the demo internships are invented for the demonstration. `demo/` postings are labelled as simulated, and the UI badges demo-sourced rows.
- **The Gemini key is optional.** Without it, answers come from a deterministic fallback that is grounded in your profile but less fluent than a live model. The UI always labels which source produced a response.
- **Live job boards are best-effort.** The discovery agent tries real Greenhouse/Lever/Ashby endpoints, but these are undocumented, change without notice, and are rate-limited. When they fail, the agent falls back to labelled demo data rather than failing.
- **LinkedIn and Indeed are never scraped.** Their terms prohibit it. Users may manually import a posting URL or description for permitted processing.
- **The extension is verified by a DOM harness, not a live Chrome session.** `extension/test/detect.test.mjs` exercises the real detection and autofill code against a representative form (29 fields, 17 categories, manual-only safeguards) and passes. Loading it in Chrome still needs a human — that is the one step the automated runner cannot do for you.
- **The extension never submits.** By design and by construction: there is no submit/click code path in `content.js`, and the verification runner asserts that.
- **Sensitive questions are never auto-answered.** Work authorization, sponsorship, disability, demographic, veteran, citizenship, clearance, relocation and salary questions are flagged for you to answer manually. Passwords and file uploads are never touched.
- **No cloud deployment, no payments, no real application submission.** Everything runs locally on SQLite.

## Future improvements

- A browser-side model for instant, offline answer drafting
- Cover letter + portfolio generation from a richer profile model
- Interview preparation mode driven by the job description and your answers
- Live application status sync via employer ATS integrations where permitted
- A pluggable job-provider registry so new boards need one adapter
- Postgres + multi-user mode for a hosted deployment

---

## How Mel was used during development

This project was built with **Mel**, an agentic coding assistant, working as the lead engineer:

- **Architecture and contracts first.** The shared API contract (`docs/API_CONTRACTS.md`) was written before any component was built, so four parallel agents could work without stepping on each other. Each agent owned a disjoint file scope, which is why there were no cross-agent merge conflicts.
- **Parallel sub-agents.** Four sub-agents ran concurrently — frontend, browser extension, resume/AI intelligence, and demo site/documentation. The lead agent handled the backend integration layer, the shared database module, and the verification runner.
- **Continuous verification.** `tests/verify.py` was written as the single source of truth for "is this actually working?". It caught three real defects during the build: a `list.sort()` that mutated the list it was reading from inside its own key function, a `demo/reset` that pre-seeded data and so made the discovery button look broken, and a `npm` invocation that failed on Windows because npm is a `.cmd` shim.
- **Integration over assumption.** Every component was validated against the running backend rather than against a mock, and the results of the verification runner are reported honestly below — including what could not be observed automatically.

---

## License

MIT — see the repository for details.
