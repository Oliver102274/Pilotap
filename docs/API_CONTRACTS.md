# ApplyPilot AI — Shared API Contracts

**Backend base URL:** `http://127.0.0.1:8000`
**Frontend dev URL:** `http://127.0.0.1:5173`
**Demo employer site URL:** `http://127.0.0.1:8080`

All backend routes are prefixed `/api`. Request/response bodies are JSON unless noted.

---

## 1. Profile

### `GET /api/profile`
Returns the persisted professional profile object (below). Returns `{}` if never set.

### `PUT /api/profile`
Body: the full profile object. Returns `{"status":"ok"}`.

### Profile object schema
```jsonc
{
  "full_name": "Jordan Rivera",
  "email": "jordan.rivera@university.edu",
  "phone": "+1 (305) 555-0142",
  "location": "Miami, FL",
  "university": "University of Miami",
  "degree": "Bachelor of Science",
  "major": "Data Science",
  "gpa": "3.85",
  "graduation_date": "2027-05-15",
  "skills_technical": ["Python", "SQL", "Machine Learning", ...],
  "skills_soft": ["Communication", "Teamwork", ...],
  "work_experience": [
    { "role": "Data Analyst Intern", "company": "Acme Corp", "location": "Miami, FL",
      "start_date": "2025-06", "end_date": "2025-09",
      "description": "Built dashboards...", "bullets": ["Did X", "Did Y"] }
  ],
  "projects": [
    { "name": "VisionLab", "description": "...", "tech": ["Python","PyTorch"], "link": "https://..." }
  ],
  "hackathons": [ { "name": "SmartEnergy Hackathon", "project": "...", "award": "1st Place", "date": "2025-10" } ],
  "awards": ["Dean's List 2024-2025"],
  "certifications": ["AWS Cloud Practitioner"],
  "coursework": ["Machine Learning", "Database Systems"],
  "github": "https://github.com/...",
  "linkedin": "https://linkedin.com/in/...",
  "portfolio": "https://...",
  "career_interests": ["Data Science", "Artificial Intelligence"],
  "preferred_locations": ["Miami, FL", "Remote"],
  "work_type_preference": "Remote",         // "Remote" | "Hybrid" | "On-site" | ""
  "preferred_industries": ["Technology"],
  "graduation_eligibility": "2027",
  "internship_seasons": ["Summer 2027"],
  "confirmed": false                         // true once the user reviewed & confirmed
}
```

---

## 2. Company preferences

### `GET /api/preferences/companies`
```jsonc
{ "dream_companies": ["Google"], "interest_companies": ["Microsoft"],
  "excluded_companies": [], "allow_recommendations": true }
```

### `PUT /api/preferences/companies`
Body: same shape. Returns `{"status":"ok"}`.

---

## 3. Goals

### `GET /api/goals`
```jsonc
{ "daily_goal": 5, "weekly_goal": 25, "min_compatibility": 60.0,
  "discovery_frequency_min": 30, "agent_enabled": 1 }
```

### `PUT /api/goals`
Body: same shape (`agent_enabled` accepts `true`/`false` or `1`/`0`). Returns `{"status":"ok"}`.

---

## 4. Internships & discovery

### `GET /api/internships?status=all&limit=50`
`status` ∈ `all | discovered | saved | dismissed`. Returns array:
```jsonc
{
  "id": 1, "source_id": "demo-google-ai-001", "source": "demo",
  "company": "Google", "title": "AI/ML Research Intern",
  "location": "Mountain View, CA / Remote", "description": "...",
  "url": "https://...", "skills_required": ["Python", ...],   // JSON string
  "discovered_at": "2026-11-30T16:00:00", "status": "discovered",
  "compatibility_score": 82.4,
  "ranking_details": {
    "score": 82.4,
    "breakdown": { "technical_skills": 80.0, "qualifications": 85.0,
                   "career_interests": 100.0, "company_preference": 100.0,
                   "location_preferences": 90.0, "experience_projects": 65.0 },
    "matching_qualifications": ["Meets education requirement"],
    "missing_qualifications": [],
    "relevant_projects": [ { "name": "...", "description": "..." } ],
    "warnings": [],
    "company_status": "Dream",     // Dream | Interest | Excluded | Other
    "explanation": "…plain text or markdown…"
  }
}
```

### `POST /api/discover/trigger`
Runs one discovery cycle immediately. → `{"status":"ok","internships_found":12,"is_demo_data":true}`

### `POST /api/rank`
Re-ranks every stored internship against the current profile. → `{"status":"ok","ranked":12}`

---

## 5. Agent status

### `GET /api/agent/status`
```jsonc
{ "enabled": true, "status": "active",          // active | paused
  "last_search": "2026-11-30T16:00:00", "next_search": "2026-11-30T16:30:00",
  "total_discovered": 12, "new_matches": 3, "is_demo_data": true,
  "recent_activity": [ { "action": "discovery_run", "details": "{...}", "timestamp": "..." } ] }
```

### `POST /api/agent/toggle`
Body `{"enabled": true|false}`. → `{"status":"ok","enabled":true}`

---

## 6. Applications (tracking)

### `GET /api/applications`
Array of application rows:
```jsonc
{ "id": 1, "internship_id": 3, "company": "Google", "position": "AI/ML Research Intern",
  "compatibility_score": 82.4, "tailored_resume_url": "/api/resume/download/<id>",
  "application_answers": { "Why are you interested?": "…" },
  "status": "discovered",   // discovered|saved|preparing|ready_to_apply|in_progress|applied|interview|offer|rejected
  "applied_at": null, "notes": "", "created_at": "2026-11-30T16:05:00" }
```

### `POST /api/applications`
Body: `{"internship_id":3,"company":"Google","position":"AI/ML Research Intern","compatibility_score":82.4,"tailored_resume_url":"/api/resume/download/x"}` → `{"id":1,"status":"created"}`

### `PATCH /api/applications/{id}`
Body: any subset of `{status, notes, tailored_resume_url, application_answers, compatibility_score}`.
Setting `status:"applied"` stamps `applied_at`. → `{"status":"ok"}`

### `GET /api/applications/summary`
→ `{"total":1,"by_status":{"saved":2,"applied":1},"today":1,"this_week":1,"streak_days":3,"daily_goal":5,"weekly_goal":25,"daily_progress":20.0,"weekly_progress":4.0}`

---

## 7. Dashboard

### `GET /api/dashboard/stats`
```jsonc
{
  "profile": { …profile object… },
  "goals": { …goals object… },
  "applications": { "total":1, "today":1, "this_week":1, "daily_goal":5, "weekly_goal":25,
                    "daily_progress":20.0, "weekly_progress":4.0, "streak_days":3,
                    "in_progress":2, "completed":1 },
  "internships": { "total":12, "new_matches":3, "avg_compatibility":78.2,
                   "dream_company_matches":4, "top_matches":[ …top 3 ranked internships… ] },
  "activity": [ { "action":"discovery_run", "details":"{...}", "timestamp":"..." } ],
  "agent": { "status":"active", "last_search":"…", "next_search":"…" },
  "notifications": [ { "id":1, "message":"…", "type":"success", "read":0, "created_at":"…" } ]
}
```

---

## 8. Resume Studio

### `POST /api/resume/parse`
Body: `{"content_b64": "<base64 PDF>", "filename": "resume.pdf"}`
→ `{"status":"ok","source":"pdf","profile":{ …profile-shaped object… },"raw_text":"…","extracted_fields":42}`

### `POST /api/resume/tailor`
Body:
```jsonc
{ "profile": { …profile object… },
  "internship": { "id":3, "company":"Google", "title":"AI/ML Research Intern",
                  "description":"…", "skills_required":["Python",…], "location":"…" },
  "template": "technical" }   // technical | professional | academic | "" (empty = auto-recommend)
```
→
```jsonc
{ "status":"ok", "resume_id":"a1b2c3d4", "template":"technical",
  "template_reason":"Software/AI roles map to the ATS technical template…",
  "sections": { "header": {...}, "education":[...], "experience":[...], "projects":[...], "skills":[...] },
  "changes": [ { "type":"reordered_section", "detail":"Moved Projects above Experience" } ],
  "keywords_added": ["PyTorch","research"],
  "source": "deterministic",     // deterministic | gemini
  "pdf_url": "/api/resume/download/a1b2c3d4" }
```

### `GET /api/resume/templates`
→ `{"templates":[{ "id":"technical","name":"Technical (Jake's Resume-inspired)","description":"…","best_for":["Software Engineering","AI","Data Science"] }, …]}`

### `GET /api/resume/download/{resume_id}`
Returns `application/pdf`.

---

## 9. AI answers

### `POST /api/ai/answer`
Body: `{"question":"…","job_description":"…","profile":{…}}`
→ `{"answer":"…","source":"gemini"|"deterministic"}`

---

## 10. Extension-facing

### `GET /api/ext/profile`
Safe subset of the profile for autofill: `full_name,email,phone,university,major,degree,gpa,graduation_date,linkedin,github,portfolio,skills_technical,work_experience,projects`.

### `POST /api/ext/analyze-fields`
Body: `{"fields":[{"id":"f1","label":"Full Name","type":"text","placeholder":"","required":true,"value":""}],
"profile":{…}}`
→ `{"mappings":{ "<field_id>": { "field_id","label","type","mapped_to","suggested_value","confidence" } },
"unmapped_fields":[…], "detected_questions":[…], "total_fields":12, "mappable_count":9 }`

### `POST /api/ext/answer`
Body: `{"question":"…","job_description":"…","profile":{…}}` → `{"answer":"…","source":"…"}`
(same shape as `/api/ai/answer`; the extension uses this one)

### `GET /api/ext/job-context?source_id=demo-google-ai-001`
→ `{"company":"Google","title":"AI/ML Research Intern","description":"…","skills_required":[…],"url":"…"}`

---

## 11. Demo mode

### `GET /api/demo/profile`
→ the fictional student profile object (same schema as §1), ready to PUT to `/api/profile`.

### `POST /api/demo/reset`
Resets demo data to a clean known state (clears applications, re-seeds demo internships). → `{"status":"ok"}`

---

## Demo employer application site

`http://127.0.0.1:8080/apply.html?source_id=demo-google-ai-001&app_id=<optional>`
A realistic multi-section job application form: personal info, education, professional links,
technical skills, work experience, resume upload, open-ended questions, submit button.
On submit it shows a confirmation panel and `POST`s the confirmed application to the backend.
