# AI Job Agent — Project Handoff

> **Status (2026-12-25): Phase 4D release preparation is done and Phase 4D
> is closed.** On the owner's decisions after the Phase 4D FINAL review:
> - F1 (matching rules 4d21.6): a role's duty lines alone never verify
>   years or an experience path. Such a role is "Related experience — needs
>   confirmation". Only a matching title or the same occupation verifies,
>   with enough documented time. Never a gap, never Strong.
> - XE07-09 ("Welcomed volunteers at the door" for 4 years of volunteer
>   coordination) is no longer a claim. 0 unsupported claims and 0
>   unsupported Strong on every evaluation set; no new false gap.
> - Cost: 39 of 787 previously correct "met" results (5.0%) now need
>   confirmation (the comparable-duties candidates).
> - Ranking: 0 order, label or gap changes. Performance: within +2.8% of
>   65f5739.
> - Evaluation temporary folders are removed at exit, after errors and on
>   Ctrl-C, SIGTERM or SIGHUP (`backend/evaluation/tempdirs.py`).
> - The accuracy limitations are accepted (challenge T1-T7 unresolved,
>   same-author synthetic data only). Not production-ready accuracy.
> - Push: conditionally authorised (fast-forward of
>   `phase2-ui-redesign-sanitized` to `origin/phase2-ui-redesign` only). The
>   outcome is in `~/AI-Job-Agent-review/PHASE4D_RELEASE_PREPARATION_REPORT.txt`.
>   No merge into main.
> - Phase 4E has NOT started; Greenhouse was not contacted.
>
> See the "Phase 4D release preparation" section at the end and
> `docs/PHASE4D_RELEASE_PREPARATION.md`.

> Earlier status (2026-12-25): **Phase 4D FINAL (qualification safety
> containment and Phase 4D closure) was implemented, NOT pushed, and waiting
> for the owner's review.**
> - Rules 4d21.5 (career areas 3g.4; labels, weights and ranking unchanged)
>   add five structural safeguards (A-E):
>   - an alternative keeps its degree's level and field (screenshot 9: a Music
>     degree no longer meets a Bachelor's degree in IT);
>   - an unread education requirement is kept and needs confirmation;
>   - a duty line must describe the activity, not its object;
>   - a degree and years whose relation is not placed are decided only when
>     both readings agree;
>   - descriptive years are not mandatory.
> - Every development set gives the same result as 4D.2.4. On the exposed
>   4D.2.4 sets: 0 claims, 0 false gaps, 0 invented years.
> - The fresh challenge set (same author, run once) missed T1-T7 (T8 met):
>   1 claim (14 with the 4D.2.4 code), 17 false gaps (32), recall 0.846.
> - One claim class remains (noun-activity duty lines); a conservative display
>   fallback (F1) is proposed, not implemented.
> - Performance within +5.0% of 4D.2.4 (met).
> - Phase 4E has NOT started.
>
> See the "Phase 4D FINAL" section at the end,
> `docs/PHASE4D_FINAL_CONTAINMENT.md` and
> `~/AI-Job-Agent-review/PHASE4D_CLOSURE_REPORT.txt`.

> Earlier status (2026-12-25): **Phase 4D.2.4 was implemented, NOT pushed, and
> waiting for the owner's review.** Rules 4d21.4 (career areas 3g.4), with
> the owner-approved M7 change: the same broad career area is "Related
> experience — needs confirmation.", never verified years, never a gap by
> itself, never Strong; degree fields named around the degree ("Biology
> majors who have completed their degree"); "Not degreed? Then ...", "Degree
> / N years", waivers, "an equivalent combination" and "N years plus a degree
> or comparable experience"; "Degree in IT". Every target was met on the
> development and earlier sets (0 claims, 0 false gaps). The fresh held-out
> sets (run once) met T8 (no unsupported Strong) but missed T1-T7 (e.g. 4
> claims, 30 false gaps, 0.765 required-years precision); every error is
> lower than or equal to the 4D.2.3 code's on the same sets (19 claims, 82
> false gaps). A new
> unsupported-claim class was found in the browser review after the freeze
> (two-sentence degree-or-experience alternatives lose the degree's field);
> not fixed. Performance within +2.4% of 4D.2.3 (target 5%: met). A Phase 4D
> closure assessment proposes a small structural containment step before any
> release and no further vocabulary-driven correction phase. Phase 4E has NOT
> started. See the "Phase 4D.2.4" section at the end,
> `docs/PHASE4D24_QUALIFICATION_SAFETY.md` and
> `~/AI-Job-Agent-review/PHASE4D24_FINAL_REPORT.txt`.

> Earlier status (2026-12-24): **Phase 4D.2.3 was implemented, NOT pushed, and
> waiting for the owner's review.** Rules 4d21.3 (career areas 3g.3): years
> are required only with positive evidence (otherwise "needs confirmation"),
> other people's years are never the applicant's, parenthetical and hedged
> alternatives, named fields (a degree in another known field is a gap),
> "Completed degree ..." shown, comparable experience by occupation, and the
> same qualification row in the AI insight input. Every target was met on the
> 4D.2.3 development sets. The fresh held-out sets improved sharply on the
> 4D.2.2 code (invented years 18 -> 2, false gaps 41 -> 8), but T1-T4 and
> T6-T8 were missed (e.g. 0.923 required-years precision, 5 unsupported
> claims). The performance work (identical output) brought the views close
> to target, but the reader (+33%), matching (+34%) and the dashboard (+6%)
> are still over their targets against 4D.2.1. As the brief asks, work
> stopped; a safe continuation is recommended. Phase 4E has NOT started.
> See the "Phase 4D.2.3" section at the end,
> `docs/PHASE4D23_QUALIFICATION_FINALIZATION.md` and
> `~/AI-Job-Agent-review/PHASE4D23_FINAL_REPORT.txt`.

> Earlier status (2026-12-24): **Phase 4D.2.2 was implemented, NOT pushed, and
> waiting for the owner's review.** Rules 4d21.2: a compositional
> qualification reader (nested A AND (B OR C), substitution, conditions,
> questions, lists, a conservative fallback), one "Education or experience"
> explanation (the "does not ask for a number of years" contradiction is
> gone) and the completed-degree rule M1. Dev, regression and the exposed
> 4D.2.1 set are at 1.0. The fresh held-out set reached 0.95 clear-alternative
> accuracy (target met), but missed required-years precision (0.882), zero
> preferred-made-mandatory (2), zero invented years (4) and zero unsupported
> claims (3); as the brief asks, this is documented and work stopped. Phase
> 4E has NOT started. See the "Phase 4D.2.2" section at the end,
> `docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md` and
> `~/AI-Job-Agent-review/PHASE4D22_FINAL_REPORT.txt`.

> Earlier status (2026-12-23): **Phase 4D.2.1 was implemented, NOT pushed, and
> waiting for the owner's decision.** It reads, matches and shows
> degree-or-experience alternatives ("A degree in IT, or 3 years of
> comparable work experience" is no longer 3 required years). Dev,
> regression and the applicant sets are at target, but the fresh held-out
> postings were not (clear-alternative accuracy 0.56 against 0.95), so the
> authorized push was stopped. Phase 4E has NOT started. See the "Phase
> 4D.2.1" section at the end, `docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md`
> and `~/AI-Job-Agent-review/PHASE4D21_FINAL_REPORT.txt`.

> Earlier status (2026-12-23): **Phase 4D.2 was implemented and waiting for the
> owner's review (local commits only, not pushed).** It corrects whose
> experience level and whose years of experience the posting reader gives
> matching: "Our senior engineers earn $150,000 a year" no longer makes an
> intern posting senior. The ranking engine is unchanged. Phase 4E has NOT
> started. See the "Phase 4D.2" section at the end,
> `docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md` and
> `~/AI-Job-Agent-review/PHASE4D2_FINAL_REPORT.txt`.

> Earlier status (2026-12-22): Phase 4D.1 implemented; Phase 4D and 4D.1
> were reviewed, accepted and pushed (`origin/phase2-ui-redesign` at
> `2a64a9c`).

> Earlier status (2026-12-22): Phase 4D implemented and waiting for the
> owner's review; accepted with corrections the same day.

> Earlier status (2026-12-21): Phase 4C is accepted by the owner, with the
> Phase 4C.1 corrections, and pushed (`c3bc26c`).

> Earlier status (2026-12-21): Phase 4C implemented and waiting for the
> owner's review.

> Earlier status (2026-12-20): **Phase 4B is complete and accepted** by
> the owner, and pushed with Phase 4A to `origin/phase2-ui-redesign`
> (`c6ae6de`). The owner's decisions are in the "Phase 4B" section at the
> end and in `docs/PHASE4B_DUPLICATE_DETECTION.md`, section 14.
>
> Phase 4B added duplicate detection across sources:
> - one card per job with all its sources;
> - possible duplicates shown for the person to decide;
> - every decision asked first and undoable;
> - one application per job;
> - matching and ranking unchanged;
> - indexed duplicate lookups (Find & Save again 7.3× faster at 5,000 saved jobs);
> - the Phase 4A display corrections.
>
> Held-out recall was 0.76, below the 0.85 target; this is reported.
> See the "Phase 4B" section at the end, `docs/PHASE4B_DUPLICATE_DETECTION.md`
> and `~/AI-Job-Agent-review/PHASE4B_FINAL_REPORT.txt`.

> Earlier status (2026-12-20): **Phase 4A is complete** and was approved
> by the owner.
>
> Phase 4A built the job discovery architecture:
> - a provider interface;
> - one standard job record;
> - an orchestrator with request budgets, partial results and independent provider failures;
> - adapters for Adzuna (same requests as before), the sample jobs and a test-only fake provider;
> - safe handling of malformed answers and unsafe links;
> - one live search at a time;
> - test processes no longer read `backend/.env`.
>
> See the "Phase 4A" section at the end, plus:
> - `docs/PHASE4A_DISCOVERY_ARCHITECTURE.md`
> - `docs/PROVIDER_INTEGRATION_GUIDE.md`
> - `docs/PHASE4_FUTURE_PROVIDERS.md`
>
> **Branches (since 2026-12-19):**
> - Work happens on `phase2-ui-redesign-sanitized`, which tracks `origin/phase2-ui-redesign` (pushed at `e961229`, then at `c6ae6de` with Phases 4A and 4B).
> - The repository's `user.email` is the GitHub noreply address.
> - The original local branch `phase2-ui-redesign` (`3737077`) keeps the university address and must **never be pushed**.
> - Older sections cite commits by their original hashes. `docs/SANITIZED_COMMIT_MAP.md` gives the sanitized hash of each one.
> - `main` and `origin/main` are still `55ef9ab`.
>
> **Phase 3 closure decisions (owner, 2026-12-19), still in force:**
> 1. Unknown experience stays unknown. Zero experience is never assumed. The RC15 and HC08 ranking drops are known limitations.
> 2. The historical evaluation labels stay frozen. The HC20 scheduling disagreement is accepted. Month counts include the first and last month (verified: RC01 is 36 months, the label says 35).
> 3. The retired endpoints keep returning 410 Gone. They are not deleted, and external callers are not assumed absent.
> 4. Paid AI evaluation is not approved. The plan is kept for later.

> Earlier status (2026-12-19): **Phase 3 is closed (Phase 3G.2 complete)** on
> `phase2-ui-redesign`. Phase 3G.2 made the final matching corrections:
> - the senses of scheduling;
> - experience accuracy;
> - incomplete profiles;
> - the screenshot fixes;
> - output-token limits.
>
> - It is local only (not pushed, not merged) and waits for the user's
>   review.
> - **Phase 4 has NOT started** (a proposal only:
>   `docs/PHASE4_PROPOSAL.md`).
> - `main` and `origin/main` are still `55ef9ab`.
> - The real database fingerprint is unchanged (`ef8938cc34fe9533`).
> - See the "Phase 3G.2" section at the end,
>   `docs/PHASE3G2_CORRECTIONS.md` and `docs/PHASE3G2_EVALUATION.md`.
>
> Remaining, in order:
> 1. **User review of Phase 3G.2 and the Phase 3 closure:**
>    - `~/AI-Job-Agent-review/PHASE3_FINAL_REPORT.txt`
>    - `~/AI-Job-Agent-review/phase3g2-screenshots-2026-12-19-1504/gallery.html`
> 2. **Decide on the RC15 held-out drop** (thin profile, years unknown
>    rather than below). See `docs/PHASE3G2_EVALUATION.md` section 4.
> 3. **Phase 4, only after approval.**

> Earlier status (2026-12-19): Phase 3G and Phase 3G.1 were completed and
> approved, subject to the Phase 3G.2 corrections.

> Earlier status (2026-12-18): Phase 3F (AI career insights, job
> explanations, flexible and strict preferences) was completed and
> approved.

> Earlier status (2026-12-18): Phase 3E (personalized job matching) was
> completed and approved.

> Earlier status (2026-12-17, late night): Phase 3D (advanced resume
> understanding, candidate evidence and experience intelligence) is
> complete** on `phase2-ui-redesign`. It is local only (not pushed, not
> merged) and waits for the user's review.
> - Phase 3E has NOT started.
> - `main` and `origin/main` are still `55ef9ab`.
> - The real database fingerprint is unchanged (`ef8938cc34fe9533`).
> - See the "Phase 3D" section below and `docs/PHASE3D_*.md`.
>
> Remaining, in order:
> 1. **User review of Phase 3D**, including
>    `~/AI-Job-Agent-review/phase3d-screenshots-2026-12-17-2137/gallery.html`
>    and `~/AI-Job-Agent-review/PHASE3D_FINAL_REPORT.txt`.
> 2. **Phase 3E, only after approval:**
>    - evidence-based comparison using `matching_view`;
>    - preference alignment and level matching (internship versus
>      experienced, career area);
>    - the "not counted as a match" filter for keyword-only skills
>      (`docs/PHASE3D_EVALUATION.md` §5).
> 3. **Optional backup bundle, if asked.**
>
> Nothing pushed; publication stays postponed.

> Earlier status (2026-12-17, night): Phase 3C.1 (job understanding
> completion, evaluation expansion and reliability verification) was
> completed and approved.

> Earlier status (2026-12-17, late): Phase 3C (skill intelligence and job
> requirement extraction) was completed and approved; Phase 3C.1 then
> completed the parts of its original specification that 3C had not
> covered.

> Earlier status (2026-12-17): **Phase 3B (matching correctness, AI safeguards and
> analysis reliability) is complete** and was approved by the user. GitHub publication is postponed by the user; nothing has been
> published. See the "Phase 3B" section below and
> `docs/PHASE3B_RELIABILITY.md`.
> Earlier status: **Phase 3A (job matching and AI accuracy audit)** was
> approved by the user; see the "Phase 3A" section and `docs/PHASE3_*.md`.
> Earlier status: **(2026-12-16): Phase 2G.1 is complete** and approved for
> local development. See the "Phase 2G.1" and "Phase 2G" sections below,
> `docs/RELEASE_NOTES_PHASE2.md` and, before any publication,
> `docs/PUBLISHING.md`.
> Earlier status: **(2026-12-15): Phase 1 is complete** on the local branch
> `safety-fixes` (not pushed, not merged). Start with §30, "Phase 1
> complete": results, test rules, review findings and the proposed
> Phase 2 order. Phase 2 has NOT started - wait for the user's go-ahead.

## 1. Project Overview

This project is an AI-powered internship and job application assistant.

The main goal is to help a student:

- Upload and analyze a resume
- Discover relevant internships/jobs
- Compare resume skills with job descriptions
- Rank job matches with AI
- Save discovered jobs
- Move selected jobs into an application tracker
- Track application status
- Monitor recruiting emails
- Detect interview / assessment / offer / rejection updates
- Extract interview dates
- Send interview reminders
- Generate tailored application materials
- Generate AI interview preparation
- Assist with application form answers
- Keep sensitive/legal application questions for user review
- Eventually assist with job application forms while keeping the user in control

The project should remain **human-controlled**.

The AI should assist, prepare, organize, draft, and prefill safe fields.

It should NOT blindly submit applications or guess sensitive/legal answers.

---

# 2. Development Style

The developer is a Computer Science student and prefers:

- Simple explanations
- One small step at a time
- Beginner-friendly language
- Exact terminal commands
- Test each feature before moving on
- Finish core functionality before spending time on UI polish
- Avoid rebuilding features that already exist
- Inspect current code before adding new functionality

Important rule:

> The GitHub repository is the source of truth.

Before changing code, inspect the current repository because older conversation notes may not perfectly match the latest files.

---

# 3. Main Architecture

```text
Resume
  ↓
Resume Parser
  ↓
Candidate Profile
  ↓
Live Job Discovery
  ↓
AI Job Matching
  ↓
Discovered Jobs
  ↓
User Selects Job
  ↓
Applications Tracker
  ↓
AI Application Materials
  ↓
Application Form Assistance
  ↓
Recruiting Email Monitoring
  ↓
Status Updates
  ↓
Interview Date Extraction
  ↓
Interview Reminders
  ↓
AI Interview Preparation
  ↓
Offer / Rejection
```

Frontend:

```text
React / Vite
```

Backend:

```text
FastAPI
```

Database:

```text
SQLite
```

AI:

```text
OpenAI API
```

Job discovery:

```text
Adzuna API
```

Email:

```text
Gmail OAuth / Gmail API
```

Scheduling:

```text
APScheduler
```

---

# 4. Project Structure

Approximate repository structure:

```text
AI-Job-Agent/
│
├── README.md
├── PROJECT_HANDOFF.md
├── .gitignore
│
├── backend/
│   ├── main.py
│   ├── requirements.txt
│   ├── applications.db
│   │
│   ├── database/
│   │   └── database.py
│   │
│   ├── models/
│   │   ├── application.py
│   │   ├── discovered_job.py
│   │   ├── interview_update.py
│   │   ├── job.py
│   │   ├── match_request.py
│   │   ├── notes_update.py
│   │   ├── profile.py
│   │   ├── profile_edit.py      editable profile sections (validation)
│   │   ├── resume_profile.py
│   │   └── status_update.py
│   │
│   ├── services/
│   │   ├── ai_service.py
│   │   ├── application_lifecycle.py
│   │   ├── application_matcher.py
│   │   ├── ats_detector.py
│   │   ├── contact_extractor.py
│   │   ├── date_extractor.py
│   │   ├── email_classifier.py
│   │   ├── email_service.py
│   │   ├── experience_extractor.py
│   │   ├── ai_candidate.py      what the AI is told about the candidate
│   │   ├── job_discovery_service.py
│   │   ├── skill_catalog.py     known skills, detection, suggestions
│   │   ├── job_analysis.py
│   │   ├── job_matcher.py
│   │   ├── candidate_profile.py
│   │   ├── privacy.py
│   │   ├── profile_extractor.py
│   │   ├── project_extractor.py
│   │   ├── reminder_service.py
│   │   ├── resume_parser.py
│   │   ├── scheduler_service.py
│   │   ├── skill_extractor.py
│   │   │
│   │   └── apply_adapters/
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── greenhouse.py
│   │       └── lever.py
│   │
│   └── tests...
│
└── frontend/
    └── src/
        ├── main.jsx             imports fonts + all CSS (components import none)
        ├── App.jsx              page state, navigation, Refresh, profile name
        ├── App.css              styles of the older pages
        ├── index.css            reset + base type (uses the tokens)
        ├── styles/              tokens.css, ui.css, layout.css, dashboard.css,
        │                        discover.css
        ├── ui.js                initials, firstName, statusTone
        ├── dashboardData.js     dashboard loading + metrics (real data only)
        ├── useReducedMotion.js  prefers-reduced-motion hook
        ├── discovery.js         Discover list items, search, filters, sorts,
        │                        display helpers (pure, never calls the API)
        ├── discoveryStore.js    Discover state kept while visiting other pages
        ├── useSavedJob.js       one saved job: load, reanalyze, save
        ├── useDialogFocus.js    focus trap / Escape for drawers and sheets
        ├── pageMemory.js        "Back" returns to the same filter and scroll
        │
        ├── api.js               every backend call + safe error messages
        ├── analysis.js          AI analysis display helpers
        ├── lifecycle.js         application statuses, filters, dates
        ├── formAssistance.js    Prepare Application panel logic + safety
        │
        ├── profile.js           profile fields, validation, skills, review
        ├── unsavedChanges.js    "leave with unsaved edits?" guard
        ├── testing/compileComponent.js   test helper (render .jsx in node:test)
        │
        ├── components/
        │   ├── ui/              Button, StatusBadge, StatCard, DashboardWidget,
        │   │                    EmptyState, LoadingSkeleton, Avatar
        │   ├── layout/          AppLayout, Sidebar, TopHeader, MobileNavigation,
        │   │                    BrandMark, ConnectionStatus, navigation.js
        │   ├── dashboard/       charts (lazy), widgets, skeleton
        │   ├── discover/        Discover list, toolbar, filters, tabs, summary,
        │   │                    job details panel and its sections
        │   ├── FormAssistancePanel.jsx
        │   └── profile/         ProfileSectionCard, SkillsCard, ResumeReviewPanel
        │
        └── pages/
            ├── ApplicationsPage.jsx
            ├── DashboardPage.jsx
            ├── DiscoverJobsPage.jsx
            ├── InterviewsPage.jsx
            ├── JobDetailsPage.jsx
            └── ProfilePage.jsx
```

Always inspect the actual repository because this structure may have changed.

---

# 5. Environment

Typical local project location:

```text
~/AI-Job-Agent
```

Backend:

```text
~/AI-Job-Agent/backend
```

Frontend:

```text
~/AI-Job-Agent/frontend
```

Backend virtual environment:

```text
~/AI-Job-Agent/backend/venv
```

Typical backend startup:

```bash
cd ~/AI-Job-Agent/backend
source venv/bin/activate
uvicorn main:app --reload
```

Swagger:

```text
http://127.0.0.1:8000/docs
```

Frontend:

```bash
cd ~/AI-Job-Agent/frontend
npm run dev
```

Frontend production test:

```bash
npm run build
```

Environment variables live in `backend/.env` (never committed).
`backend/.env.example` lists every variable with placeholder values:

```text
OPENAI_API_KEY          OpenAI key (AI matching / materials / prep)
ADZUNA_APP_ID           Adzuna Jobs API
ADZUNA_APP_KEY          Adzuna Jobs API
NOTIFICATION_EMAIL      Address that reports and interview reminders go to
ENABLE_EMAIL_SCHEDULER  false (default) = no automatic emails; true = on
```

These are read through `backend/config.py`, which loads
`backend/.env` by absolute path.

Run the backend tests (skip the Gmail test, which contacts Google
and may open an OAuth window when `credentials.json` exists):

```bash
cd ~/AI-Job-Agent/backend
source venv/bin/activate
pytest -q --ignore=test_gmail_auth.py
```

Run the frontend tests (Node's built-in test runner, no extra packages):

```bash
cd ~/AI-Job-Agent/frontend
npm test
```

The frontend calls the backend at `http://127.0.0.1:8000` by default.
To change it, create `frontend/.env.local` with:

```text
VITE_API_BASE_URL=http://127.0.0.1:8000
```

---

# 6. Resume Processing

The user can upload a resume.

The backend extracts text from the PDF and builds a candidate profile.

Resume-related services include:

```text
resume_parser.py
skill_extractor.py     (uses skill_catalog.py)
skill_catalog.py       (known skills: whole-word detection, aliases, suggestions)
profile_extractor.py
experience_extractor.py
project_extractor.py
contact_extractor.py
candidate_profile.py   (load / clean / merge the one saved profile)
privacy.py             (remove personal details before AI calls)
ai_candidate.py        (the one candidate text every AI feature sends)
```

Candidate information includes things like:

- name
- education
- career goal
- skills
- experience
- projects
- email
- phone
- LinkedIn URL
- GitHub URL (profile link only, never a repository link)
- portfolio website (only when clearly labeled or on the contact line)

The profile is stored in the `resume_profiles` table (one row: the
current profile) and read from the database by every feature through
`services/candidate_profile.py` → `load_candidate_profile()`. There is
no in-memory copy, so a backend restart changes nothing. See the
"Phase 1, step 3" and "Phase 1, step 7a" sections in §30 for the rules.

Since step 7a the user edits the profile on the Profile page, and
every field remembers whether it came from the resume or the user.
Uploading another resume never changes the profile silently: the
differences are shown and only the ticked ones are applied.

Since Phase 3D the saved text is also read locally by
`resume_understanding.py`, `resume_dates.py` and `candidate_evidence.py`,
for the "Resume understanding" section of Profile & Resume
(`GET /profile/evidence`). See `docs/PHASE3D_RESUME_UNDERSTANDING.md` and
`docs/PHASE3D_CANDIDATE_EVIDENCE.md`.

Important AI rule:

> Never invent candidate experience, education, skills, projects, achievements, or certifications.

---

# 7. AI Job Matching

The project compares the saved resume with a job description using AI.

Main function:

```text
analyze_resume_and_job(...)
```

The scoring system has used categories similar to:

```text
Technical skills: 0–40
Experience/projects: 0–25
Education: 0–15
Role relevance: 0–10
Preferred qualifications: 0–10
```

The backend recalculates the final match score from the score breakdown instead of blindly trusting an AI-provided total.

Typical AI output includes:

- match_score (recalculated from the breakdown)
- score_breakdown (all five parts required, each clamped to its range)
- matching_skills
- missing_skills
- strengths
- gaps
- improvement_suggestions
- recommendation (whether to apply and why)
- explanation (how the score was reached)
- analysis_model (the model that answered, e.g. a gpt-5 snapshot)

`clean_analysis()` in `ai_service.py` rejects an answer that is not
JSON, is missing any breakdown part, has non-numeric parts, or has no
content at all - those count as a failed analysis and are never saved.

Saved analyses are stored on the discovered job (see "Phase 1, step 4"
in §30) and are read back without calling the AI. Only "Reanalyze"
(a user action) calls the AI again, and it reuses the saved analysis
when it is still current.

---

# 8. Live Job Discovery

Live internships/jobs are retrieved using Adzuna.

The project searches categories such as:

```text
software engineering intern
AI intern
machine learning intern
generative AI intern
```

The project tries to avoid duplicate jobs.

Discovered jobs can be classified approximately as:

```text
70+ → Discovered
55–69 → Review
Below 55 → skipped
```

These thresholds may change, so inspect the current implementation.

---

# 9. Discovered Jobs

Discovered jobs are stored in SQLite.

Fields may include:

```text
id
title
company
description
location
job_url
source
match_score
status
score_breakdown
matching_skills
missing_skills
strengths
gaps
recommendation
```

Features include:

- viewing discovered jobs
- AI analysis
- reanalyzing a job
- moving a discovered job to applications
- duplicate prevention

The frontend includes:

```text
DiscoverJobsPage.jsx      list + details workspace (Phase 2B)
JobDetailsPage.jsx        the same details panel, opened from the
                          Dashboard or Applications
components/discover/      see "Phase 2B" at the end of this file
```

---

# 10. Applications Tracker

Selected jobs can be moved into the applications table.

Application data can include:

```text
id
title
company
description
status
job_url
match_score
location
date_applied
interview_date
deadline
notes
```

Application statuses (the lifecycle, `services/application_lifecycle.py`):

```text
Saved -> Preparing -> Applied -> Assessment -> Interview -> Offer
                                                         -> Rejected
(any stage) -> Withdrawn
```

- **Saved / Preparing** = not applied yet. They never count as
  submitted, and the applied date is empty.
- **Applied** is only reached with the explicit **Mark as Applied**
  action (`POST /applications/{id}/mark-applied`), which records the
  date. The app never submits anything to an employer.
- "Move to Applications" creates a **Saved** application (it does not
  apply). See "Phase 1, step 5" in §30.

Features include:

- view applications (status filter + badges)
- Mark as Applied / correct the applied date
- change status
- add notes
- schedule interview
- delete application
- generate AI application materials

---

# 11. AI Application Materials

The project contains AI logic for application materials.

Main function:

```text
generate_application_materials(...)
```

Typical output:

- tailored cover letter
- resume suggestions
- skills to emphasize

The AI must use only information supported by the resume and job description.

It must not invent experience or skills.

**Important current-repo note:**

The frontend may call:

```text
POST /applications/{id}/generate-materials
```

but the current GitHub backend may not yet expose that route.

Inspect `main.py` before assuming it exists.

---

# 12. Recruiting Email Monitoring

The project integrates Gmail.

The application can inspect recent emails and determine whether they are recruiting/job-related.

The email classifier can detect statuses such as:

```text
Applied
Assessment
Interview
Offer
Rejected
```

Examples of recognized phrases:

```text
thank you for applying
application received
coding challenge
online assessment
interview invitation
offer letter
unfortunately
not moving forward
```

Job emails are matched to tracked applications.

Processed email IDs are stored to prevent duplicate processing.

A dashboard button exists for:

```text
Check Recruiting Emails
```

Backend route:

```text
POST /emails/process
```

This can update the application status automatically when a clear recruiting email is found.

---

# 13. Interview Date Extraction

When an interview email is detected, the project attempts to extract a date/time.

The normalized interview date is stored in the application.

The project has a service similar to:

```text
date_extractor.py
```

---

# 14. Interview Reminders

The project uses APScheduler.

Scheduled tasks include:

```text
Hourly interview reminder checks
Daily application report
```

The scheduler only runs while the backend process is running locally.

Deployment will eventually be needed for 24/7 scheduling.

**The email scheduler is OFF by default.**

It only starts when `backend/.env` contains:

```text
ENABLE_EMAIL_SCHEDULER=true
```

Any other value (or a missing value) keeps it off, and the server
prints this on startup:

```text
Email scheduler is OFF (ENABLE_EMAIL_SCHEDULER is not 'true'). No automatic emails will be sent.
```

All emails (scheduled jobs and the manual endpoints
`POST /reports/send` and `POST /interviews/send-reminders`) are sent to
`NOTIFICATION_EMAIL` from `backend/.env`. No address is hardcoded in the
code any more. If `NOTIFICATION_EMAIL` is missing, nothing is sent and
reminders are not marked as sent.

The manual endpoints are user-triggered, so they are NOT controlled by
`ENABLE_EMAIL_SCHEDULER` - calling them still sends a real email.

Check the current state with:

```text
GET /scheduler/status
→ enabled, notification_email_configured, running, total_jobs, jobs
```

Implementation:

```text
backend/config.py                      is_email_scheduler_enabled(), get_notification_email()
backend/services/scheduler_service.py  start_scheduler() checks the switch
backend/test_email_scheduler.py        34 tests, all email sending mocked
```

---

# 15. AI Interview Preparation

AI interview preparation logic exists.

Main function:

```text
generate_interview_preparation(...)
```

Typical output:

```text
likely_interview_questions
technical_topics_to_review
project_talking_points
questions_to_ask_interviewer
preparation_advice
```

The frontend may call:

```text
POST /applications/{application_id}/interview-prep
```

**Important current-repo note:**

The current GitHub backend may not yet expose this route even though the frontend expects it.

Inspect `main.py` first.

---

# 16. Application Form Assistance

This is the current major feature area.

A function exists in:

```text
backend/services/ai_service.py
```

Named:

```text
generate_application_form_answers(...)
```

Its purpose is to create draft answers for common application questions.

Expected output includes things such as:

```json
{
  "why_this_role": "",
  "why_this_company": "",
  "relevant_experience": "",
  "projects_to_highlight": [],
  "skills_to_highlight": [],
  "short_professional_summary": "",
  "strengths": [],
  "additional_information": "",
  "work_authorization": "USER INPUT REQUIRED",
  "visa_sponsorship": "USER INPUT REQUIRED",
  "demographic_questions": "USER INPUT REQUIRED",
  "legal_attestations": "USER INPUT REQUIRED",
  "salary_expectations": "USER INPUT REQUIRED",
  "relocation_willingness": "USER INPUT REQUIRED",
  "user_input_required": ["work_authorization", "..."],
  "review_warnings": []
}
```

**The server enforces this, not just the prompt.** Every AI answer goes
through `enforce_form_answer_safety()` in `services/ai_service.py`:

- Only the 8 draftable fields are kept (with the correct types).
- The 6 sensitive fields are ALWAYS overwritten with
  `USER INPUT REQUIRED`, even if the AI filled them in.
- Any extra field the AI invents (e.g. `gender`) is dropped.
- If a drafted answer mentions a sensitive topic (work authorization,
  citizenship, visa/sponsorship, demographics, criminal history,
  salary, relocation), a `review_warnings` entry is added. The draft
  text itself is not changed - the user decides.
- If the AI returns invalid JSON, safe empty answers are returned with
  an `error` message. The raw AI text is NOT returned, because it could
  contain a guessed sensitive answer.
- A valid JSON reply with no usable draft at all (e.g. `{}`, only
  sensitive fields, only wrong types) is also an `error` - the route
  returns 502 `ai_response_invalid` instead of an empty panel.

The field lists live in `DRAFTABLE_FORM_FIELDS` and
`SENSITIVE_FORM_FIELDS`. Tests: `backend/test_form_assistance_safety.py`
and `backend/test_form_assistance_panel.py`.

Sensitive questions must NOT be guessed.

Examples:

```text
work authorization
visa sponsorship
citizenship
race/ethnicity
gender
disability
veteran status
criminal-history questions
legal attestations
```

Those fields should require the user to answer them personally.

The project should remain a human-reviewed application assistant.

**Current-repo note:**

The backend route exists:

```text
POST /applications/{application_id}/form-assistance
```

The Applications page calls it from the **Prepare Application** panel
(Phase 1, step 6 - see section 30), only when the user clicks
"Generate AI Drafts".

---

# 17. Application Submission / ATS Groundwork

The repository contains early groundwork for application-system adapters.

Files include:

```text
backend/services/ats_detector.py
backend/services/contact_extractor.py

backend/services/apply_adapters/
    base.py
    greenhouse.py
    lever.py
```

The ATS detector recognizes multiple platforms.

The current groundwork may recognize:

- Greenhouse
- Lever
- Workday
- iCIMS
- SmartRecruiters
- Ashby
- Workable
- LinkedIn
- Indeed

Only Greenhouse and Lever currently have dedicated adapters.

These adapters prepare/prefill known application fields.

They should NOT perform blind final submission.

There is also a backend route similar to:

```text
POST /discovered-jobs/{job_id}/prepare-application
```

This can detect the ATS and return a preview of fields that could be filled.

Before extending this functionality:

1. Read the current implementation.
2. Determine what is already supported.
3. Do not assume these files are complete.
4. Do not build blind autonomous application submission.
5. Keep the user in control before final submission.
6. Never auto-answer sensitive/legal fields.

---

# 18. Dashboard

Redesigned in Phase 2A (see §30, "Phase 2A"). The dashboard shows:

- a greeting with the profile's first name ("Welcome back" without one)
- 4 metric cards: Applications Submitted, Saved Jobs (not applied yet),
  Interviews, Response Rate (share of submitted applications that
  reached Assessment / Interview / Offer / Rejected; "—" until one is
  submitted). Saved/Preparing never count as submitted.
- an outcome strip: Assessments, Offers, Rejections, Withdrawn
- Application Pipeline (applications per current status) and
  Application Activity (applications per month of `date_applied`;
  undated ones are counted and named, never estimated)
- Top Recommended Jobs ("View" opens the saved analysis), Upcoming
  Interviews, Recent Applications, Profile Completeness, Quick Actions

Data: `application_stats` etc. from `GET /dashboard`, plus
`GET /applications` (activity) and `GET /profile` (name, completeness).
All three are read-only; nothing calls AI.

The dashboard also has the "Check recruiting emails" button (unchanged:
`POST /emails/process`, only on click). Refresh is now in the top
header and works on every page.

Backend endpoint:

```text
GET /dashboard
```

---

# 19. Important Security Rules

The following files are local only and MUST NOT be committed or shared:

```text
backend/.env
backend/credentials.json
backend/token.json
backend/applications.db
```

`.gitignore` protects them.

`backend/.env.example` IS committed and must only ever contain
placeholder values (no real keys, no real email address).

Never ask the user to paste:

- OpenAI API keys
- Adzuna credentials
- Gmail OAuth token
- Gmail credentials
- passwords
- private tokens

The repository was checked before the latest commit.

Secrets were ignored properly.

---

# 20. Git / GitHub

The repository is synchronized with GitHub.

Latest known status:

```text
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
```

The GitHub repository should be treated as the source of truth.

Before implementing changes:

```bash
git status
```

After a meaningful feature:

```bash
git add ...
git commit -m "..."
git push origin main
```

Do not commit:

```text
.env
credentials.json
token.json
applications.db
backend 2/
*.backup
*.zip
__pycache__/
*.pyc
```

---

# 21. Known Local Backup / Temporary Files

The local machine contains some old or temporary items such as:

```text
backend 2/
ai-job-agent-phase2-autoapply-groundwork.zip
*.backup
```

These are intentionally ignored.

Do not treat them as the main source code.

Use:

```text
backend/
frontend/
```

as the active project.

---

# 22. Important Development Lessons

Before adding a feature, `grep` the repository to check whether similar functionality already exists.

Avoid duplicate endpoints.

Keep:

```text
FastAPI routes → main.py
Database helpers → database/database.py
AI functions → services/ai_service.py
```

Avoid naming an endpoint function the same as an imported helper because this can cause recursion/name conflicts.

**Error handling rules (see `backend/errors.py`):**

- Never return HTTP 200 with an error message. Raise an error instead:

  ```python
  raise application_not_found(application_id)   # 404
  raise resume_required()                        # 400
  raise ConflictError("...", code="...")         # 409
  ```

  Shared helpers in `main.py`: `require_application()`,
  `require_discovered_job()`, `require_resume_text()`,
  `require_usable_ai_result()`, `require_notification_email()`.
- Put allowed values and formats in the Pydantic model
  (`field_validator`) so FastAPI returns 422 automatically.
- Never put `str(exception)` in a response. It can contain API keys
  (the Adzuna URL does), file paths or personal data. Unexpected
  errors become a generic 500 and the details go to the server log.
- In the frontend, call the backend only through `apiRequest()` in
  `frontend/src/api.js` and show errors with `getErrorMessage(error)`.

After backend edits:

```bash
python -m py_compile ...
```

No output usually means syntax passed.

But also test the endpoint because syntax success does not guarantee runtime success.

Typical endpoint testing:

```bash
curl -s -X POST http://127.0.0.1:8000/... | python -m json.tool
```

After frontend changes:

```bash
npm run build
```

Expected success:

```text
✓ built
```

---

# 23. Common Local Development Issues Already Encountered

## Port already in use

If Uvicorn reports:

```text
Address already in use
```

check:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

and if necessary:

```bash
pkill -f uvicorn
```

Note: Uvicorn `--reload` can create two processes. That is normal.

## Terminal vs JavaScript

Do not paste JavaScript code directly into zsh.

React code belongs inside `.jsx` files.

Terminal commands belong in Terminal.

## Python compile check

If:

```bash
python -m py_compile file.py
```

shows no output, syntax passed.

---

# 24. Current Repository Gaps Found During Review

The current GitHub repository appears to have some frontend/backend mismatches.

The frontend expects routes such as:

```text
POST /applications/{id}/generate-materials
POST /applications/{id}/interview-prep
POST /discovered-jobs/{id}/reanalyze
```

but the current `main.py` may not expose them.

Also:

```text
get_application_by_id(...)
```

may be missing from:

```text
backend/database/database.py
```

This is important because multiple application-specific AI routes need to fetch a single application by ID.

Before coding, verify these gaps against the actual latest GitHub files.

Do not rely only on this handoff.

**Update (Sep 24 commits):** all of the gaps above are now fixed.
`get_application_by_id`, `/generate-materials`, `/interview-prep`,
`/discovered-jobs/{id}/reanalyze` and `/applications/{id}/form-assistance`
exist in the current code. See section 30 for the remaining issues.

---

# 25. Current Priority

Do NOT spend significant time polishing styling yet.

The priority is:

```text
Complete core functionality
↓
Reconnect missing backend routes
↓
Test workflows
↓
Improve safety/reliability
↓
Clean sample/test data
↓
Deployment
↓
UI polish
```

---

# 26. Current Recommended Repair Order

**Status:** Steps 1–5 are done (commits on Sep 24). Steps 6–8 are
still open. The newer plan in section 30 replaces this list.

Based on the current GitHub review, the safest next order is:

## Step 1

Add and test:

```text
get_application_by_id(application_id)
```

in:

```text
backend/database/database.py
```

## Step 2

Reconnect AI application materials route:

```text
POST /applications/{id}/generate-materials
```

## Step 3

Reconnect interview preparation route:

```text
POST /applications/{id}/interview-prep
```

## Step 4

Reconnect discovered-job reanalysis route:

```text
POST /discovered-jobs/{id}/reanalyze
```

## Step 5

Add Application Form Assistance backend route:

```text
POST /applications/{id}/form-assistance
```

This should call:

```text
generate_application_form_answers(...)
```

## Step 6

Test all routes individually with curl or Swagger.

## Step 7

~~Connect Application Form Assistance to the frontend.~~ Done (Phase 1,
step 6: Prepare Application panel).

## Step 8

Then improve ATS adapter integration and controlled form prefill.

---

# 27. Application Form Assistance Safety Rules

For normal application questions, AI may draft:

- Why this role?
- Why this company?
- Relevant experience
- Skills summary
- Project highlights
- Short professional summary

For sensitive or legal fields, AI must not guess.

Return:

```text
USER INPUT REQUIRED
```

for fields such as:

- work authorization
- sponsorship
- citizenship
- race/ethnicity
- gender
- disability
- veteran status
- criminal-history questions
- legal attestations
- salary expectations unless explicitly provided by the user
- relocation willingness unless explicitly provided by the user

The user should review everything before any application is submitted.

These rules are enforced in code by `enforce_form_answer_safety()`
(see section 16). There is no place yet for the user to store their own
answers (e.g. salary or relocation), so those fields are currently
always `USER INPUT REQUIRED`.

---

# 28. Instructions for the Next AI Assistant

You are continuing an existing project.

Do NOT rebuild it from scratch.

First:

1. Inspect the repository.
2. Read this `PROJECT_HANDOFF.md`.
3. Compare this handoff with current code.
4. Treat current code as the source of truth.
5. Identify exactly what is already implemented.
6. Continue from the next missing core feature.

Work with the developer one small step at a time.

Give exact commands when appropriate.

After each step, explain how to verify that it worked.

Do not make large unrequested refactors.

Do not spend time on UI polish until the core system is complete.

Never invent resume facts.

Never guess sensitive job-application answers.

Always keep final application submission under user control.

---

## Phase 2C (2026-12-15): application tracker and Kanban board

Same branch `phase2-ui-redesign`, local only. Commits: `2887410` (2B
follow-ups), `f729a99` (tracker logic), `22a7aa8` (workspace, table,
list, details drawer), `5584466` (Kanban board), `356f20b` (Dashboard
links), plus a final commit with phone/contrast fixes and this note.
Frontend only: no backend, API, database, scoring or lifecycle change.
Interviews and Profile were not redesigned.

**Logic** (`frontend/src/applications.js`, pure and unit-tested)

- Filters (search on company / title / location, statuses, Submitted
  at any stage, AI match bands, applied-date range, deadline, interview,
  missing applied date, needs review), sort presets and column sorts
  (missing values last), pagination (50), summary counts, board
  columns, key dates, next actions, transition plans, Dashboard links
  (`filtersForLink`), duplicate check for manual adds.
- `planStatusChange` / `boardDropState` / `moveOptions` mirror the
  backend rules so the UI never sends a request the server would
  refuse: Saved/Preparing -> a submitted status goes through Mark as
  Applied (date picker, today by default, no future dates, not before
  2000); moving back to Saved/Preparing asks first and says the
  applied date will be cleared; Withdrawn asks first and keeps the
  date; older (legacy) statuses can be moved out but never into.
- Next actions are deterministic per status and only use stored data
  (deadline, interview date, applied date, notes, review flags). No
  emails are sent and nothing is submitted.

**Data hook** (`useApplications.js`)

- Reads `GET /applications` and `GET /applications/status-review`
  only, on mount and on Refresh. Each mutation is refused while the
  same record is saving, applied optimistically, then confirmed by a
  refresh; a failure restores the record and shows an inline message
  (one message slot; a newer result replaces an older error). A 404
  refreshes the list. `generate-materials` is the only AI request and
  runs only from its button ("Uses AI credits").

**Workspace** (`pages/ApplicationsPage.jsx`, `components/applications/`)

- Shared header (no page title or Refresh), summary chips that filter
  (Submitted counts every sent application and is marked "all
  stages"; it is a separate filter from the Applied status), toolbar
  (search, Filters drawer / phone bottom sheet, Sort, Table / Board /
  List switch, results count, removable chips, Review statuses with a
  count, Add application). View and sort are stored in localStorage
  (`jobAgent.applications.view.v1`, nothing else); filters are kept in
  memory while the app is open.
- Table: sticky header, sortable columns with `aria-sort`, optional
  columns appear as the container grows (applied 720px, next action
  910px, deadline 1000px, interview 1150px, location 1280px),
  "Missing" for submitted records with no date, "Not analyzed" / "—"
  for no score. Phones never get the table (List and Board only).
- Board: 8 lifecycle columns (+ "Older status" when present) with icon,
  label and count; native drag and drop (no new dependency) that uses
  the same transition plan as the menus; refused columns say why while
  dragging; cancel or failure leaves the card where it was; a saving
  card cannot be dragged again. Each card's actions menu (Move to) is
  the keyboard / touch alternative. The board scrolls inside itself;
  on phones one column per swipe.
- Details drawer (right side from 768px, full screen with Back on
  phones): Overview, Status and dates, AI analysis (reuses the 2B
  components; GET only), Preparation (the existing
  FormAssistancePanel, unchanged, only before applying), Interview
  (date and time; saving also sets status Interview, as the backend
  does), Notes (Save / Cancel, unsaved indicator, leave-confirmation),
  Application materials (marked "Uses AI credits", never automatic,
  says the result is not saved), More actions (review, original
  posting, delete with confirmation in a separate danger zone). No
  status history is shown because none is stored.
- Status review panel: read-only list of the backend's flags with
  "Open record" and "Show N in the list"; nothing is changed
  automatically.
- Add application: title, company, description required; always
  created as Saved with no applied date; warns about a likely
  duplicate before adding.
- All `alert()` / `confirm()` calls are replaced by inline messages and
  `ConfirmDialog` (`role=alertdialog`, Cancel focused). Dialog focus
  handling supports stacked dialogs (`useDialogFocus`).
- The old ApplicationsPage `set-state-in-effect` lint warning is gone
  (fixed, not suppressed).

**Dashboard links**: Applications Submitted and Response Rate open
Applications filtered to "Submitted (any stage)"; Saved Jobs opens
Saved + Preparing; a pipeline bar opens that status. Interviews still
goes to the Interviews page.

**Results (2026-12-15)**

- Frontend tests: 279 passed (`applications.test.js`,
  `applicationsWorkspace.test.js`, updated FormAssistancePanel and
  smallFixes tests). Backend tests: 606 passed. Lint: 0 errors, 2
  older warnings (InterviewsPage, ProfilePage). Build passes.
  `npm audit`: 0 vulnerabilities. Every commit was checked out from
  `git archive` and tested and built on its own.
- Browser checks on a temporary copy with isolated synthetic databases
  and fake AI / job board / blocked Gmail: 48 workspace flow checks,
  21 board checks, 45 width / scenario / state checks (375, 390, 768,
  1024, 1280, 1366, 1440, 1920; 0, 1, 15 and 120 applications; loading;
  failed request; Dashboard links), 76 Discover regression checks, 13
  Step 0 checks; WCAG AA contrast scan of table, board, list, drawer
  and review panel on desktop and phone. Zero AI, job-board or Gmail
  requests; no browser dialogs; no console errors.
- Screenshots (synthetic data, outside the repo):
  `/Users/sandeep/AI-Job-Agent-review/phase2c-screenshots-2026-12-15/`.

**Known issues after Phase 2C**

1. The backend keeps no status history, so the drawer shows only the
   current status and stored dates.
2. Drag and drop uses the HTML5 API, which phones do not support; on
   touch screens the card menu (Move to) is the way to move a card.
3. Filters are remembered only in memory; a browser reload resets them
   (view and sort persist).
4. The older application card styles in `App.css` are no longer used
   by any component (kept because `smallFixes.test.js` reads them;
   remove in cleanup together with the test).
5. Generated materials are not stored by the backend; they are lost
   when the drawer closes (the drawer says so).
6. Interviews and Profile still use the older styles (Phase 2D+).

## Phase 2D (2026-12-16): application preparation workspace and saved materials

Same branch `phase2-ui-redesign`, local only. Commits: `c79ac19` (2D.0
Phase 2C polish), `8685227` (2D.1 workspace), `e3963d0` (2D.2 storage +
checklist), `19481a0` (2D.3 cover letter editor), `c65e513` (2D.4 AI
answers + private questions), `3a841e4` (2D.5 documents + final review),
`ed9dbb2` (2D.6 Word/PDF export), plus this note. Interviews and Profile
were not redesigned. Scoring, stored scores, recommendations and the
application lifecycle rules are unchanged.

**2D.0 polish.** Phone chip overlap, truncated sort labels and next
actions fixed; Board navigation buttons; Mark as Applied shown once in
the drawer; AI analysis collapsible (`components/ui/Disclosure.jsx`);
Submitted counts explained (`submittedBreakdown`). Filter choices
(statuses, bands, dates; never the search text) are remembered in
`localStorage` key `applications.filters.v1`. This replaces Phase 2C
known issue 3.

**Workspace** (`pages/PreparationPage.jsx`, `components/preparation/`).
Opened from the next-action button, the drawer or the board for Saved /
Preparing applications; submitted applications open it read-only
("View saved materials"). Header: title, company, location, match,
deadline, status, posting link, Back, preparation progress. Sections:
Overview (+ readiness checklist), Personal information, Resume review,
Cover letter, AI application answers, Private questions, Documents,
Final review. Desktop side nav, phone `<select>`. Opening the
workspace or the posting never changes the status and never calls the
AI.

- *Checklist:* 4 required items (profile, resume, requirements, final
  review) and 4 optional ones (cover letter, answers, private questions,
  documents) that can be "Not applicable". Labelled "preparation
  progress"; 100% never means submitted. Only the tick is stored.
- *Personal information:* from the saved profile, with source
  (profile / edited here / missing), copy buttons and a Profile link.
  Edits are temporary, per application, in tab memory; the profile is
  never overwritten.
- *Resume review:* only the saved analysis; a notice when the job
  description is short (< 400 characters); no invented gaps, no ATS score.
- *Cover letter:* generate (confirmed, "may use AI credits"), write your
  own, edit with counts, Save draft, Save as new version, Mark reviewed,
  version history with restore, regenerate (confirmed; unsaved edits are
  saved as a version first), unsaved indicator and leave prompt, 16px
  text on phones. Contact details are put back locally
  (`restore_personal_details`). An AI failure keeps the user's text.
- *AI answers:* 8 cards (professional questions only). One confirmed
  request for all 8 (`POST /applications/{id}/form-assistance`, no
  body). Each card has edit, copy, counts, state (AI draft not saved /
  draft / reviewed), explicit save, reset (confirmed), and "Use this
  draft / Keep mine" when a new suggestion arrives. Review warnings are
  shown on the card. The AI original is stored separately from the
  user's text. Answers mentioning private topics are refused by the
  server (`sensitive_content`) and explained on the card.
- *Private questions:* work authorization, visa sponsorship, salary,
  relocation, demographics, legal-attestation notes. Never generated,
  inferred, prefilled, sent or stored. They live only in a JavaScript
  `Map` for the tab (`prepMemory.js`), with a Clear button (confirmed)
  and a warning before reload or close. Attestations are notes only;
  the app never agrees to anything.
- *Documents:* every saved document with type, version, source, review
  state, timestamps and an "outdated" flag when the job or profile
  changed since it was written (fingerprints). Open, edit as new
  version, copy, restore, Download .txt, delete (confirmed). Cover
  letters also export as Word (.docx) and Print / Save as PDF.
- *Final review:* job facts, checklist tasks, documents, missing
  information, open warnings, posting link, and Mark as Applied through
  the existing dialog (disabled while there are unsaved edits). No
  automatic submission.

**Exports** (`frontend/src/documentExport.js`). Business-letter layout:
sender block (the personal information shown in the workspace), date,
employer, letter; US Letter, 1-inch margins. The .docx comes from a
small dependency-free writer (stored zip with CRC-32 + WordprocessingML);
PDF uses the browser's print dialog showing only the letter (built with
text nodes). Exports use the saved version, are made in the browser (no
request, no AI) and cannot include private answers.

**Database** (new tables only, `backend/database/materials.py`;
created with `CREATE TABLE IF NOT EXISTS` at backend start-up; existing
tables and rows untouched):

```text
application_documents          id, application_id, doc_type, slot, title,
                               review_state, current_version, revision,
                               created_at, updated_at
                               UNIQUE (application_id, doc_type, slot)
application_document_versions  id, document_id, version, content, source
                               (ai / user / restored), restored_from,
                               profile_fingerprint, job_fingerprint,
                               created_at, updated_at
                               UNIQUE (document_id, version)
application_preparation        application_id (PK), checklist (JSON of
                               item -> done / not_applicable), revision,
                               updated_at
```

- Allowed types (`services/application_materials.py`): `cover_letter`
  (20,000 chars), `resume_suggestions` (10,000), `answer` (5,000; slot
  must be one of the 8 draftable fields). Private field names are
  refused (`private_field_rejected`). Text is NFC-normalised with
  control characters removed. No raw AI payloads are stored.
- Optimistic concurrency: every write sends `expected_revision`; a
  stale one gets 409 (`document_conflict` / `checklist_conflict`) and
  the UI keeps the user's text and offers to load the latest. Earlier
  versions are kept; restore makes a new version.
- Writes are allowed only while the application is Saved / Preparing
  (409 `preparation_closed`); saved materials stay readable afterwards.
- Deleting an application deletes its materials in the same transaction
  (the response reports `deleted_documents`; the confirmation says so).

**Endpoints** (`backend/main.py`, models in `backend/models/materials.py`,
`extra="forbid"`):

```text
GET    /applications/{id}/documents
POST   /applications/{id}/documents                     (201; 409 document_exists)
GET    /applications/{id}/documents/{doc_id}            (with versions)
PUT    /applications/{id}/documents/{doc_id}            (expected_revision)
POST   /applications/{id}/documents/{doc_id}/restore
DELETE /applications/{id}/documents/{doc_id}?confirm=true  (400 without confirm)
POST   /applications/{id}/documents/generate-cover-letter  (explicit; one at a
       time per application, 409 generation_in_progress; failure changes nothing)
GET    /applications/{id}/preparation
PUT    /applications/{id}/preparation                   (expected_revision)
```

**Backup.** Before the schema work:
`/Users/sandeep/AI-Job-Agent-backups/applications.db.20261215-234047.before-phase2d`
(integrity ok, row counts and full dump hash equal to the original).
All development used throw-away test databases; the real database was
re-checked read-only afterwards and was unchanged (no new tables yet:
they appear the next time the real backend starts).

**Checks.** Backend 662 tests (56 new in `test_application_materials.py`);
frontend 324 tests; oxlint (2 older warnings only); Vite build; `npm
audit` 0 vulnerabilities. Browser checks on a test backend with a fake
AI: workspace 24, checklist 16, cover letter 34, answers + private 36
(network capture: no private text in any request, storage, cookie,
IndexedDB, cache, server log, AI prompt or database file), documents +
final review 25, exports / widths / keyboard 17 (375-1920, no sideways
scroll in any section), Phase 2C regression 31, WCAG AA contrast on
every section (desktop and phone).
Screenshots (synthetic data, outside the repo):
`/Users/sandeep/AI-Job-Agent-review/phase2d-screenshots-2026-12-16/`.

**Known issues after Phase 2D**

1. AI answers regenerate all 8 together (`/form-assistance` has no
   per-question mode); saved answers are never overwritten, the new text
   appears as a suggestion.
2. Private answers are lost on reload or close by design (a warning is
   shown first).
3. `FormAssistancePanel.jsx` is no longer used (kept with its test);
   the drawer's older "Generate materials" section still produces
   unsaved materials and now points to the workspace. Remove both in a
   cleanup step.
4. PDF export goes through the browser's print dialog (the user picks
   "Save as PDF"); there is no direct PDF download.
5. Phase 2C issues 1, 2, 4 and 6 still apply; issue 5 is resolved by
   saved materials.

## Phase 2E (2026-12-16): Interviews page and interview preparation

Same branch `phase2-ui-redesign`, local only. Commits: `2747a50` (2E.0
Phase 2D polish), `e2dbfff` and `f1fc6d7` (2E.8 backend storage and
endpoints), `98616b2` (2E.1-2E.2 interview logic), `20e719c` (2E.1-2E.3
Interviews page), `7cdd546` (2E.4-2E.7 preparation workspace),
`4220762` (delete confirmations mention interview records), `e038809`
and `b4c6970` (2E.9 fixes from the browser checks), plus this note.
Profile was not redesigned. Gmail, email sending and the reminder
scheduler are unchanged.

**2E.0 polish (Phase 2D).** One checklist progress bar; 'Not applicable'
rows no longer squeeze labels; AI answer cards collapse, with Expand all
and Collapse all; reviewed text with unsaved edits says so; Final review
links to sections with unsaved changes and shows loading and failure
states; document actions grouped for phones; answers that mention
private topics are stopped in the browser before any save request
(`frontend/src/sensitiveTopics.js`, same patterns as the backend).

**Interviews page** (`pages/InterviewsPage.jsx`,
`components/interviews/`, logic in `frontend/src/interviews.js`, data
in `useInterviews.js`). Real data only.

- *Summary cards:* Upcoming, Today, Next 7 days, Past, Needs attention.
  Each filters the list; "How are these counted?" explains them. On
  phones they wrap into a grid.
- *Toolbar:* search (company or position; kept in memory, never
  stored), filters (type, state, preparation, show cancelled), sort
  (soonest, latest, company, least prepared), Calendar / List,
  Schedule interview. View and sort are stored in `localStorage` key
  `jobAgent.interviews.view.v1`; filter choices in
  `jobAgent.interviews.filters.v1` (never the search text).
- *Calendar:* month grid (42 cells), previous / next / Today, selected
  day with an agenda, indicators and "+N more", keyboard navigation
  (arrows, Home / End, PageUp / PageDown). Phones default to the list.
- *List:* groups Today, Tomorrow, Upcoming, Past, Date not scheduled.
  Each card shows the next action (prepare, record outcome, add the
  date, notes and follow-up).
- *Dates:* a date without a time is shown as "time not set". No time
  is invented. Each round keeps its IANA time zone. Times are shown in
  the browser's zone, with the original time when the zones differ.
  DST gaps are warned about, and invalid dates are flagged instead of
  guessed. Past interviews are never completed automatically: they show
  "Outcome not recorded" under Needs attention.
- *Details drawer* (full screen on phones): when and where, link (open
  or copy only, never opened automatically), interviewers, notes,
  outcome, reschedule history, rounds of the same application.
  Actions: prepare, edit / reschedule (old and new time shown before
  saving), cancel (confirmed; status unchanged), delete (confirmed),
  add another round.
- *Schedule form:* only submitted applications can be picked. Saved and
  Preparing are never offered, and the page says why. If the
  application's status will change to Interview, the form says so and
  asks first. Nothing is sent: no emails, calendar invites or links.

**Preparation workspace** (`pages/InterviewPrepPage.jsx`,
`components/interviewPrep/`, logic in `frontend/src/interviewPrep.js`,
data in `useInterviewPrep.js`). Opened from an interview, with the
round chosen in the header. Opening it only reads. Sections:

1. Overview: the interview, practice progress, next steps.
2. Job & company research: requirement lines quoted from the saved
   description, research prompts (no facts are fetched or invented),
   the user's skills named in the job.
3. Resume & skills review: the Phase 2D review plus resume questions.
4. Behavioral, 5. Technical & role-specific, 6. Questions to ask:
   free common questions, the user's own questions, optional AI
   suggestions. Answers are written by the user, with a STAR helper.
   AI suggestions are kept apart and are only added below the user's
   text on request. Numbers that are not in the resume are flagged.
   Private topics are stopped before saving. Each question has Save,
   Discard and Mark as practiced.
7. Interview checklist: ticks are saved in order, with revisions.
8. Notes & follow-up, per round: notes, questions asked, topics to
   improve, outcome (only after the interview; status unchanged),
   follow-up date, next steps, an optional thank-you note. The AI draft
   of the note is shown but not saved, never replaces the user's note
   and is never sent.

Practice mode: one question at a time, an optional timer, the saved
answer on request, and a summary of counts and times only (no score).
It works from questions already loaded.

Every AI request first asks for confirmation. The dialog says it uses
AI credits, what is sent and what is never sent. Unsaved text stays in
page memory only, and leaving asks first.

**Database** (new tables only, `backend/database/interviews.py`; created
with `CREATE TABLE IF NOT EXISTS` at start-up and safe to run again;
existing tables and rows untouched; `PRAGMA foreign_keys = ON` for these
writes):

```text
interview_rounds        id, application_id, round_number, round_label,
                        interview_type, scheduled_at, time_zone,
                        duration_minutes, location, meeting_link,
                        interviewer_details, notes, state, outcome,
                        questions_asked, topics_to_improve,
                        follow_up_date, next_steps, thank_you_draft,
                        schedule_history (JSON, up to 20 entries with
                        both time zones), revision, created_at, updated_at
                        UNIQUE (application_id, round_number)
interview_preparation   application_id (PK), checklist (JSON), revision,
                        updated_at
interview_questions     id, application_id, category, question,
                        question_key, source (starter / user / ai), hint,
                        ai_suggestion, ai_warnings, answer, star (JSON),
                        practiced, practiced_at, position, revision,
                        created_at, updated_at
                        UNIQUE (application_id, category, question_key)
```

- `applications.interview_date` mirrors the current round. It is
  updated in the same transaction, so the dashboard, the reminder
  scheduler and the Applications page keep working unchanged.
- An older interview date without rounds is shown as its own item. It
  is kept, or replaced only when the user says so. A date that matches
  no round is never cleared.
- Every write sends `expected_revision`. A stale one gets 409 and the
  UI keeps the user's text. Field limits are in
  `services/interviews.py` (`LIMITS`); there are at most 200 questions
  per application. Unknown fields are refused (`extra="forbid"`).
- Deleting an application deletes its rounds, preparation and
  questions in the same transaction. The confirmations say so.

**Endpoints** (`backend/main.py`, models in `backend/models/interviews.py`):

```text
GET    /interviews                                   (rounds + applications)
POST   /applications/{id}/interviews                 (201; confirm_status_change
                                                       needed for Applied -> Interview)
PUT    /interviews/{round_id}                        (expected_revision; reschedule
                                                       adds history)
POST   /interviews/{round_id}/cancel                 (confirmed; status unchanged)
DELETE /interviews/{round_id}?confirm=true
POST   /applications/{id}/interviews/sync-date       (keep or replace an older date)
GET    /applications/{id}/interview-prep
PUT    /applications/{id}/interview-prep/checklist   (expected_revision)
POST   /applications/{id}/interview-questions        (201)
POST   /applications/{id}/interview-questions/starter   (free, no AI)
PUT    /interview-questions/{question_id}            (expected_revision)
DELETE /interview-questions/{question_id}?confirm=true&expected_revision=N
POST   /applications/{id}/interview-questions/generate  (AI; one at a time,
                                                       409 generation_in_progress)
POST   /interviews/{round_id}/thank-you/generate     (AI draft; not stored)
```

`PUT /applications/{id}/interview` (existing) now reschedules the
current round when rounds exist.

**Privacy.** AI prompts receive only the job and the redacted profile.
They never receive notes, meeting links, locations, interviewer
details, round names or the user's answers. The browser stores only UI
preferences: no search text, notes or answers. Nothing private goes
into URLs or logs.

**Checks.** Backend 708 tests (46 new in `test_interviews.py`);
frontend 364 tests (`interviews.test.js`, `interviewPrep.test.js`,
`interviewsUi.test.js`); oxlint (only the older ProfilePage warning);
Vite build; `npm audit` 0 vulnerabilities.

Browser checks ran on a temporary backend with synthetic data, a fake
AI and outbound connections blocked (none were attempted):

- All 25 screenshot steps passed on desktop (1440) and phone (390).
- An audit for overflow, unnamed controls, unlabelled fields, duplicate
  ids and WCAG AA contrast ran on every step and at widths 375, 390,
  430, 768, 1024, 1280, 1440 and 1920.
- Calendar keyboard navigation was tested at every width.
- Empty, loading, error and 160-interview datasets were checked.
- The Phase 2A-2D regression covered Dashboard, Discover, Applications
  (drawer) and the 2D workspace. It found one older Profile contrast
  issue (see below).
- Network capture: every request went to the local app; there was no
  private text in URLs, storage or the 8 captured AI prompts.
- The real database checksum was unchanged throughout.

Screenshots (synthetic data, outside the repo):
`/Users/sandeep/AI-Job-Agent-review/phase2e-screenshots-2026-12-16/`.

**Known issues after Phase 2E**

1. Reminders still use the application's interview date (the current
   round) through the existing scheduler. Per-round reminder settings
   are not built.
2. No calendar export (.ics) and no calendar sync, by design for this
   phase.
3. Company research gives prompts only. Nothing is looked up online.
4. The older `POST /applications/{id}/interview-prep` endpoint and
   `generate_interview_preparation` are kept but no longer used by the
   UI. Remove them in a cleanup step.
5. Practice mode is text only (no voice) and gives no scores, by design.
6. Fixed in Phase 2F: the Profile "Missing" style is now above AA
   contrast.
7. Phase 2D known issues 1-5 still apply.

## Phase 2G (2026-12-16): polish, correctness, cleanup, GitHub readiness

Progress log (updated after each step so an interrupted session can
resume). Branch `phase2-ui-redesign`, local only. Start: `be8806c`,
clean tree; baseline 787 backend / 400 frontend tests pass, lint 0,
build OK (main chunk 474.65 kB).

- [x] 1. Backups: `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261216-184217.before-phase2g.bundle`
  (all branches; verified; restored to a temp clone, HEAD and tree
  match) and `applications.db.20261216-184230.before-phase2g` (SQLite
  backup API from a read-only connection; integrity_check ok).
- [x] 2. Profile correctness - `39e8f2f` (GET /profile/completeness: an
  empty profile shows 0 of 11 on Profile and Dashboard; no success
  message without a profile; expected graduation as "May 2027").
- [x] 3. AI factual accuracy - `2081eb0` (claim guard removes whole
  unsupported sentences in all six AI text features; placeholders block
  "reviewed" and exports ask first).
- [x] 4. Resume import duplicates - `3786d3c` (exact / possible matches,
  side-by-side review, skill aliases, only real content changes count).
- [x] 5. Success, error and unsaved states - `d440a76` (one shared
  ConflictNotice; no second red banner on a conflict; latest saved
  values shown; resume messages cleared when a new resume action starts;
  import choices, practice text and round notes protected).
- [x] 6. Interview count consistency - `cf7dbd9` (cause: the Interviews
  page counted questions for the interviewer, the workspace did not;
  backend `question_counts` now leaves out category "ask"; plurals).
- [x] 7-8. Mobile and desktop polish - `ac5dc77`, `33bd903`, `326cee2`
  (stats stack at 320px with 4-digit counts; phone calendar legend uses
  dots and says "Tap a date"; shorter prep and profile headers; skills
  short labels and collapsible categories; badges per question card at
  most 3; scroll padding; colour / size / radius tokens).
- [x] 9. Preference audit - `a42e6ee` (docs/PREFERENCES.md).
- [x] 10. Legacy cleanup - `59db90e`, `f962b07`, `1b18ec9` (removed:
  FormAssistancePanel + panel-only helpers, Phase 1 PreferenceFit,
  CollapsiblePanel, panelSummaries, useNarrowScreen, 236 dead CSS rules,
  2 unused backend imports; kept: POST /applications/{id}/interview-prep
  (deprecated, Deprecation header), POST /generate-materials (still used
  by the drawer's "Generate cover letter & tips"), migration code, all
  dependencies (react-is is a recharts peer). f962b07 alone has one
  failing test; 1b18ec9 fixes it.)
- [x] 11. Privacy audit (synthetic profile, fake AI, outbound network
  blocked): opening every page and section sent 114 requests, all GET,
  and 0 AI prompts. Typed drafts (private question, interview notes)
  were in no request, not in localStorage / sessionStorage / IndexedDB /
  Cache Storage / cookies / the URL (localStorage holds only the
  interview view and sort). Two confirmed AI actions (summary, practice
  questions): neither prompt held the email, phone, links, city, region,
  full name, job URL or a typed draft; the practice-question prompt
  matched its "sent / not sent" list (interview format sent, round
  name not). Backend log: no personal values.
- [x] 12. Workflow regression: covered by the suites on temporary
  databases (DST, date-only interviews, past interviews never completed
  automatically, migrations). Schema-only upgrade check: the real
  database's table definitions (no rows, read-only) copied to a temp
  database upgrade to the same 12 tables and columns as a fresh one;
  a second run changes nothing. Real database checksum unchanged.
- [x] 13. Accessibility and performance: 11 widths (320-1920) and 200%
  zoom with no overflow, unnamed control, unlabelled field, duplicate id
  or contrast failure on Dashboard, Discover, Applications, Interviews,
  interview preparation and Profile (130 skills). Schedule dialog,
  interview drawer, application drawer and AI confirmation keep focus
  inside, close on Escape and return focus. Reduced motion: no element
  animates. Phone targets raised to 24px (`b8100e1`). Production build,
  400 applications / 160 interviews: Applications 9 ms, search over 400
  27 ms, calendar/list switch about 40 ms; first visit to Interviews
  about 360 ms (API 12 ms; the request starts about 300 ms after the
  click, when the lazily loaded page is shown, and CPU is mostly idle
  meanwhile; not changed). Not done: real devices, screen readers.
- [x] 14. Full run (final, after `b504d3c`): backend 810 passed (4
  FastAPI `on_event` deprecation warnings), frontend 389 passed, oxlint
  0, build OK. CSS 180.62 -> 167.55 kB, main JS 474.65 -> 476.68 kB
  (same local Vite).
- [x] 15. Screenshots: `~/AI-Job-Agent-review/phase2g-screenshots-2026-12-16-1947/`
  (README, offline index.html gallery): 37 desktop + 38 phone shots,
  items 01-35, all passing the page audit; 14 before/after pairs per
  mode against the 2E/2F sets; 10 key phone comparisons. The 320px shot
  showed "Applicati..." in the bottom bar: fixed in `b504d3c` (letter
  spacing below 360px, same font size).
- [x] 16. GitHub readiness - `0494131`, `88f46e9`: test fixtures use
  reserved email domains; docs/ (SETUP, TESTING, MIGRATIONS, PRIVACY,
  RELEASE_NOTES_PHASE2), frontend/.env.example, README updated. No
  tracked database, env file, key, resume or file over 500 kB; no secret
  pattern anywhere in history. History: a personal email address is in
  two backend files in 11 older commits, including commits on `main`
  and `origin/main` (already public); it is not in this branch's files.
  Commit author/committer fields hold two addresses (one personal
  mailbox, one school address), as Git records them. Not rewritten
  (user's decision). Clean clone of this branch in a temp
  folder: pip install + 810 backend tests pass (Python 3.15), npm ci +
  388 tests + lint + build pass (at `88f46e9`). Local `frontend/node_modules` has Vite
  8.2.2 while the lockfile pins 8.4.4 (run `npm ci`).

**Known issues after Phase 2G**: see "Known limitations" in
`docs/RELEASE_NOTES_PHASE2.md` (14 items), which replaces the 2C-2F
lists; Phase 3 ideas are in the same file. For the user to decide: the
personal email address in older commits on `main`/`origin/main`
(rewriting history needs a force push), and running `npm ci` in
`frontend/` so the local Vite matches the lockfile (8.4.4).

## Phase 3C (2026-12-17): skill intelligence and job requirement extraction

The user approved Phase 3C with no detailed spec. Its scope came from
`docs/PHASE3_IMPLEMENTATION_PLAN.md` §2.2-2.3 and
`docs/PHASE3B_RELIABILITY.md` §13. Same safety rules as 3B. Full write-up:
`docs/PHASE3C_SKILLS_AND_REQUIREMENTS.md`.

- [x] 1. Held-out data first - `a83db69`:
  - 12 postings (H01-H12) with hand-written requirements and 14 skill
    snippets (B01-B14);
  - committed before any code change;
  - hashes pinned in a test;
  - measured on the unchanged code: snippets 9/14.
- [x] 2. Skill names - `fca5192`:
  - aliases (ML, golang, Gen AI, unit tests);
  - context rules for C / R / Go / Spark / Excel / Rust / Node;
  - development snippets 32/32 and false friends 0/24 (3B: 22/32, 4/24);
  - held-out snippets 14/14.
- [x] 3. Requirement extractor - `42c30bb`:
  - `services/job_requirements.py`: required / preferred / other skills
    with quotes, years, degree, graduation window, employment, arrangement,
    location limit, salary, eligibility statements, and ignored text
    (keyword lists, negated skills, instructions to AI);
  - catalog longest match;
  - the legacy `/match-job` counts only extracted requirements: false
    matches 35 → 0;
  - evaluation section `phase3c` (development and held out reported
    separately).
- [x] 4. API and Job Details - `4d378d1`:
  - `requirements` in the job details, application analysis and
    `/ai-match` responses (not in lists);
  - read-only section "What the posting asks for";
  - no score, ranking or status change; no AI call.
- [x] 5. Screenshots and fixes - `e33be7d`:
  - quotes keep their label and drop the bullet;
  - bulleted preferred lists are honoured for years and degree;
  - keyword lines really excluded from facts;
  - neutral folded summary on phones.
  - 13 screenshots (desktop 6, mobile 7) in
    `~/AI-Job-Agent-review/phase3c-screenshots-2026-12-17/`.
- [x] 6. Docs: this section, `docs/PHASE3C_SKILLS_AND_REQUIREMENTS.md`,
  §11 of `docs/PHASE3_MATCHING_BASELINE.md`, TESTING, PRIVACY and the
  evaluation README.

Key facts for later phases:

- **Extractor results:**
  - development: required P/R 1.0 / 0.981, every fact 44/44;
  - held out: required P/R 1.0 / **0.808** (duty-sentence skills are
    "other", never guessed as required), every fact 12/12;
  - 0 must-not-count skills counted.
- **One held-out number was seen before its fix.** Held-out preferred
  precision was 0.909 on the first run (GitHub inside GitHub Actions). The
  longest-match rule came after that. The `42c30bb` message overstates
  "not changed after"; this is recorded in the doc.
- **Legacy matcher nDCG@10:** 0.817 → 0.753, entirely because of C9. J23
  was found only through its own tag list. Without C9 it went 0.819 →
  0.847. No grade was changed.
- **What still does not use the extractor:**
  - the list labels (`posting_facts`): employment 18/44, salary 1/4;
  - the AI prompt;
  - ranking.
  All of these are 3D candidates; measure first.
- **Legacy endpoints are kept** (`/match-job` and the deprecated
  interview-prep route). Do not remove them without asking.
- **Final checks:** backend 1159 passed, 0 xfail; frontend 417 passed;
  lint 0; build OK (main chunk 500.54 kB, gzip 147.69; CSS 170.81 kB);
  `run_baseline --check` unchanged.

## Phase 3B (2026-12-17): matching correctness, AI safeguards, reliability

Approved scope: fix the 8 Phase 3A failures and make the existing AI
analysis safe and consistent, with no new matching engine (that is 3C+).
Start: `7d082c3`, clean tree. The real database checksum was unchanged
throughout (`ef8938cc34fe9533...`). No paid AI, no job API, no email:
synthetic data, mocked replies and temporary databases only.

Commits:

- `0fb516d` strict validation and the separated request;
- `08239df` evidence checks, injection flags, insufficient postings, score
  policy, stale fixes and legacy endpoints;
- `2dede1f` evaluation through the full path, plus 14 regression replies;
- `54c985f` frontend analysis states;
- `08c4b20` UI fixes found in the screenshots;
- the docs commit after these.

What changed (details: `docs/PHASE3B_RELIABILITY.md`):

- **The 8 xfails are normal tests:** A1, A2, A3, A4, M1, M3, M4 and M5.
- **Strict reply validation** (`ai_service.validate_analysis`):
  - non-finite numbers, booleans, text numbers, out-of-range values and
    wrong types are rejected, never clamped;
  - the total is recalculated from the parts;
  - a failure writes nothing and is not retried.
- **Request:** rules in `instructions`; candidate and posting as JSON
  untrusted data; a strict JSON schema; `store=False`.
- **New services:**
  - `services/match_policy.py`: 70 / 55 Strong / Moderate / Low, plus
    statuses and `ANALYSIS_VERSION`;
  - `services/posting_checks.py`: description quality,
    instruction-like sentences, eligibility quotes;
  - `services/analysis_checks.py`: claim categories, missing-skill
    checks, reliability, removal of personal assumptions.
- **Statuses:**
  - Discovered and Review are "Recommended";
  - Low match and Needs review are "Other saved" (a new frontend tab);
  - user statuses are never changed by a reanalysis.
- **DB:** four additive `discovered_jobs` columns (`analysis_version`,
  `analysis_checks`, `analysis_issue`, `analysis_revision`). Older
  analyses read as outdated with "earlier matching rules".
- **Concurrency:** a per-job lock (409 `analysis_in_progress`) plus
  compare-and-set on `analysis_revision` (409 `analysis_conflict`).
- **Legacy:**
  - `/match-job` uses word boundaries and has a Deprecation header;
  - the deprecated interview-prep is guarded.

  Both are kept; removal needs only moving their test uses and confirming
  there are no outside callers.

Evaluation (`backend/evaluation/results/phase3b_results.json`; the 3A file
is frozen with its hash pinned):

- mocked replies, 3A method: 14 / 20 (3A: 13);
- full analysis path: 20 / 20, plus 14 / 14 on new independent replies;
- posting checks match the existing ground truth exactly;
- false friends 4 / 24 (3A: 5);
- legacy false matches 35 (3A: 124);
- legacy P@5 0.444 (0.40), nDCG@10 0.817 (0.833, explained in the
  baseline doc §10.5), MRR 0.944.

Results:

- backend 1032 passed, 0 xfailed, no warnings;
- frontend 406 passed;
- oxlint 0;
- build OK (main chunk 493.74 kB, gzip 145.59; CSS 168.84 kB);
- `run_baseline --check`: unchanged.

Screenshots: `~/AI-Job-Agent-review/phase3b-screenshots-2026-12-17/`
(desktop and mobile, README inside).

Known limits:

- mocks only, so real-model accuracy is unmeasured;
- evidence checks look at skills only (not project vs paid work, years or
  seniority);
- injection detection is pattern-based and is not immunity;
- the thresholds are provisional.

Next (not started, wait for approval): Phase 3C, covering skill
normalization (4 remaining false friends), deterministic requirement
extraction and keyword-stuffing resistance.

## Phase 3A (2026-12-17): job matching and AI accuracy audit

Approved scope: investigate and measure, without replacing the matching
algorithm or the UI. Start: `778c1a7`, clean tree. No production code
changed. The real database checksum was unchanged throughout
(`ef8938cc34fe9533...`). No paid AI, no job API, no email: synthetic data
and mocked replies only.

Deliverables:

- `docs/PHASE3_CURRENT_SYSTEM_AUDIT.md`: the workflow, the actual scoring
  formula, files, endpoints and tables, the preference matrix, resume and
  posting understanding, findings M1-M9, A1-A7, R1-R5, J1-J5, privacy, and
  the deprecated interview-prep endpoint (recommendation: remove early in
  Phase 3, after moving its 4 test uses; not removed).
- `docs/PHASE3_MATCHING_BASELINE.md`: measured numbers and 15 examples of
  incorrect or misleading behaviour.
- `docs/PHASE3_IMPLEMENTATION_PLAN.md`: deterministic, evidence-based
  matching with AI only for optional, validated extraction and on-request
  explanations; ordered steps 3B-3F with measurable targets.
- `backend/evaluation/`: 9 synthetic candidates, 44 synthetic jobs, 20
  mocked AI replies (`dataset/`); hand-written ground truth kept separate
  (`ground_truth/`); `run_baseline.py` (offline, no network, temp folder) and
  `results/baseline_results.json`.
- `backend/test_matching_baseline.py`: 9 tests (dataset, separation,
  privacy, exact reproduction of the baseline, protections to keep) and 8
  strict-xfail known gaps (A1-A4, M1, M3-M5).

Key facts for Phase 3B:

- The live match score is 100% AI: `clean_analysis` only clamps and sums the
  5 parts. No deterministic evidence; the AI's skill lists are saved
  unchecked.
- The job text goes into the prompt unmarked (injection reaches the model).
  Empty postings can be scored via `/ai-match`. Infinity counts as full
  marks.
- Re-analysis never updates Discovered / Review. The Dashboard has no
  outdated flag. `POST /discovered-jobs` stores any score.
- 4 of 9 preferences do nothing (experience level, preferred technologies,
  excluded keywords, career areas); no preference affects score or ranking.
- Baseline: resume skills P 1.00 / R 0.97 (clean lists); alias recall
  24/30; 5/24 false-friend errors; roles 11/15; projects 2/11; employment
  type 18/44; salary 1/4; legacy matcher P@5 0.40 (best possible 0.67), 124
  false matches; mocked replies handled as desired 13/20.
- Results: backend 875 passed + 8 xfailed, no warnings; frontend 390
  passed; lint clean; build OK (main chunk 485.29 kB).

## Phase 2G.1 (2026-12-16): final verification, privacy, publication prep

Approved scope: verify, fix only what the checks find, prepare (not
perform) publication. Start: `149e2b0`, clean tree. Real database
checksum unchanged throughout (`ef8938cc34fe9533...`).

- [x] 1. Dependencies: `npm ci` in `frontend/` (user-requested): Vite
  8.2.2 -> 8.4.4, as the lockfile pins; `npm ls --all` clean; all 109
  lockfile entries match the installed versions. Main chunk 485.29 kB
  (gzip 143.00), CSS 167.55 kB (gzip 26.01).
- [x] 2. Populated migrations - `9043623`: the 8 historical schemas
  (`backend/test_data/legacy_schemas/`, from `7a8a76d` to `aa46e68`;
  Phase 2G did not change the schema) filled with synthetic records
  (6 to 29 rows in 1 to 12 tables), complete and incomplete profiles,
  upgraded three times: ids, values, counts and links unchanged, foreign
  keys and integrity OK, same shape as a new database, idempotent, API
  reads everything, reads write nothing (16 cases + 1). A deliberate
  data-loss change made 8 of them fail (then reverted). Finding: uploads
  decided before Phase 2F keep their text until the resume is removed
  (documented; start-up never rewrites data).
- [x] 3. AI privacy - `e4dd8a6`, `05a5de4`: `backend/test_ai_privacy_matrix.py`
  records each AI feature's exact request (6 text features + the
  deprecated preparation + job analysis). **Found and fixed:** a
  sentence about visas, sponsorship, work authorization or salary
  expectations typed into the resume text or career objective was sent
  to the AI by every feature that sends the candidate text.
  `services/privacy.py` now replaces such sentences with `[personal
  detail removed]` (narrow patterns; ordinary experience such as "salary
  dashboard" is kept). Contact details, links, location, preferences,
  notes, saved answers, interview notes, interviewer details, meeting
  links, round names and practice answers were already excluded. Claim
  guard: invented achievements removed with a warning in all six text
  features; technical explanations and the user's own facts kept.
- [x] 4. Frontend coverage - `8e58f5c`: 400 -> 389 was 28 test names
  removed and 17 added (one of each is a rename): 23 tests of the
  deleted FormAssistancePanel files, 2 of CollapsiblePanel /
  useNarrowScreen, 2 PreferenceFit tests replaced by one PreferenceMatch
  test; 16 new tests. (The Phase 2G report said 26; the correct count is
  27 removed.) Gap found: "no submit, apply or agree control" was only
  tested on the deleted panel - now an app-wide test (one fetch call, to
  the local API; no form posts; no mailto or window.open; no
  submit/apply/agree labels). Node coverage of the plain modules: lines
  71.06% -> 70.96%, branches 58.28% -> 57.76% (deleted code changes the
  denominator; JSX components are compiled to temp files and cannot be
  compared). text.js branch gap closed (100%).
- [x] 5. FastAPI warnings - `9a8dff2`: lifespan handler replaces
  `on_event`; tables still created at import (before start-up),
  scheduler started once and stopped on shutdown; real uvicorn run in a
  temp folder confirmed it (2 jobs, stopped after shutdown). 0 warnings.
- [x] 6. Git email privacy (read-only): 89 unpublished commits, all
  with the university address as author and committer (global
  user.email; no repository setting); 0 in messages, trailers or
  tracked files. Personal mailbox: 13 public commits (metadata), in the
  files of 11 of them and still in `backend/main.py` and
  `backend/services/scheduler_service.py` on `main` / `origin/main`.
  Plan in `docs/PUBLISHING.md` (consolidated noreply commit on a new
  branch from `origin/main`, fast-forward, no force push). Not created.
- [x] 7. Backup: a new all-branches bundle in `~/AI-Job-Agent-backups/`
  is made after the last commit of this phase (see the final report).
- [x] 8. Final run: backend 866 passed, 0 warnings; frontend 390
  passed; oxlint 0; build OK.

Demo for the user's visual review (between steps 2 and 3, on request):
temporary database with synthetic data, fake AI, network blocked, ports
8010/5173; stopped afterwards. 5 fake-AI calls, 0 blocked connections.

## Phase 2F (2026-12-16): Profile & Resume redesign

Status: complete, waiting for the user's visual review. Branch
`phase2-ui-redesign`, local only (not pushed, not merged). Phase 2G and
Phase 3 have not started.

**2F.0 Phase 2E review fixes.** AI claim guard
(`backend/services/claim_guard.py`): personal claims the profile does
not support (numbers, employers, "at <organization>", degrees,
certifications, awards, years of experience) are replaced by
[bracketed placeholders], with a warning. Calendar: status colours, a
legend, dashed "Time not set", a day popover with every interview.
Phones: no clipping; summary labels wrap. Practice mode rewritten
(focused screen, Previous / Answered / Skip / Finish, practice answers
kept only in memory). Questions to ask: saved for an interview,
priority, asked, response.

**Profile workspace** (`pages/ProfilePage.jsx`, loaded on demand;
`components/profile/`, `profileWorkspace.js`, `styles/profile.css`).
Desktop: summary header, section list, workspace. Phones: compact header
and a numbered section selector. Eleven sections: Overview, Personal
information, Professional summary, Education, Experience, Projects,
Skills, Certifications & achievements, Job preferences, Resume, Privacy
& data use. Every section stays mounted, so unsaved edits survive
switching; the list marks sections with unsaved edits, and leaving asks
first. Drafts live only in memory (no browser storage, no URLs).

- Overview: completeness is 11 equally weighted items, each listed with
  why it matters; optional items are listed but not counted. "Experience
  or projects" counts either, so students are not penalized. The text
  says it is not an ATS score, match score or hiring prediction.
- Personal information: name, preferred name, headline, email, phone
  (any country format), city, region, country, LinkedIn, GitHub,
  portfolio, website. Validated on both sides. No ID, banking,
  immigration, salary or demographic fields.
- Summary: counts and guidance. Optional AI suggestion only after a
  confirmation that mentions AI credits; the draft is redacted, the
  result runs through the claim guard, is shown beside the user's text
  and changes nothing until "Use this text" and Save. On failure the
  text is untouched.
- Education / Experience / Projects / Certifications: structured
  records with add, edit, reorder, confirmed removal (projects can be
  duplicated). Server rules: an in-progress degree cannot be saved as
  completed with a future date, a current job has no end date, start is
  not after end. Certifications are not checked externally (the page
  says so).
- Skills: categories, several at once, case-insensitive duplicates,
  search, optional notes. No percentages or ratings.
- Job preferences: each field says what it really affects. Titles,
  employment type, locations and work arrangement are used by Discover;
  industries are a fit check; experience level, technologies, excluded
  keywords and career areas are "Saved for your reference" only.
- Resume: PDF only, 5 MB (checked on the server, including the `%PDF-`
  signature), drag and drop, file facts, text preview, replace,
  confirmed removal, upload history. The original file is not stored.
- Import review: for each changed field, Keep existing / Use imported /
  Edit manually; new record lines are offered one by one, with likely
  duplicates marked. Nothing changes until confirmed; a value is never
  replaced by an empty one; values entered by hand are kept by default.
- Privacy: describes what is stored, what is sent to the AI (never
  contact details or preferences) and what is not stored.

**Database** (additive only; `backend/database/database.py`).
`resume_profiles` gains 17 nullable columns (`PROFILE_2F_COLUMNS`:
preferred_name, city, region, country, website_url, experience_level,
resume_filename, resume_uploaded_at, resume_file_size, the four
`*_entries` JSON columns, preferred_technologies, excluded_keywords,
career_areas, skill_meta). `resume_imports` gains `file_size`. Record
columns stay NULL until a section is first saved; until then the old
text fields are shown as records. Each save writes the records and the
derived old text fields in one write, guarded by `expected_version`
(stale writes get 409 `profile_changed_elsewhere`). Unchanged older
entries derive exactly the old text, so saved analyses are not flagged
as outdated. Checked: an older layout upgrades twice without changing
values (`test_older_database_layout_upgrades_without_changing_values`),
and a copy of the real database upgraded in the scratchpad with no
existing value changed. The real `backend/applications.db` was never
opened by the app; SHA-256 unchanged
(`ef8938cc34fe953302334ba1aef1d083699aa542b0e39c6a978c51b35b5ab250`).

**Decision (data minimization).** Once an upload is decided (applied,
discarded or replaced), its stored resume text and extracted values are
cleared. Removing the resume also clears the text of older decided
uploads. Only the pending upload keeps its text until reviewed.

**Endpoints** (`backend/main.py`): `PUT /profile/sections/{section}`
accepts identity, summary, education, experience, projects,
certifications, skillset, job_preferences; `GET /profile/resume`;
`POST /profile/resume/remove?confirm=true`; `POST
/profile/summary/suggest` (needs `confirm`, returns `stored: false`);
`/upload-resume` checks size and type; import decisions accept
`accept_items` and `edited_fields`.

**Integration.** Application prep, interview prep, Discover and the
Dashboard read the saved profile. Saving never calls the AI; relevant
edits only mark saved analyses and documents as possibly outdated
(tests in `test_profile_integration.py`).

**Checks (final).** Backend 787 tests, frontend 400 tests, oxlint 0
warnings, build OK (main chunk 475 kB, under the 500 kB warning), npm
audit 0 vulnerabilities. Browser (headless Chrome, temporary backend,
fake AI, outside network blocked): all Profile steps on desktop and
phone across 4 data sets; every section and edit mode at 375, 390, 430,
768, 1024, 1280, 1440 and 1920 px with no overflow, unnamed controls,
unlabelled fields, duplicate ids or contrast below AA; edit buttons
never under the phone navigation; keyboard selection moves focus to the
section heading. The only AI prompts were the confirmed summary
suggestions; none contained contact details. The Phase 2E pass was
re-run with no errors. Screenshots and README:
`/Users/sandeep/AI-Job-Agent-review/phase2f-screenshots-2026-12-16/`.

**Commits.** `3f1fcf8`, `a31d9a2`, `920e03e`, `13cf682` (2F.0);
`331633f`, `aa46e68` (backend); `5d632ab` (frontend); `fdda676`;
`e4a882e` (review fixes); `624a002` (integration tests); `b1c1af4`
(phone summary labels); `50bdf2b` (Profile page loaded on demand); and
this handoff update.

**Known issues after Phase 2F**

1. Experience level, preferred technologies, excluded keywords and
   career areas are saved but not used by Discover or matching yet.
2. Only PDF resumes are supported, and the original file is not kept
   (by design). Scanned PDFs without a text layer give no text.
3. Imported record lines arrive as text-only records; dates, school or
   employer are not split into fields. The user can edit them.
4. Upload rows decided before Phase 2F keep their text until the resume
   is next removed (the real database has none).
5. The version check covers the whole profile, so an edit in another
   tab to any section asks the user to review before saving.
6. Checked with automated audits, keyboard focus checks and phone
   emulation; not yet tested with a screen reader or on real devices.
7. Phase 2E known issues 1-5 and Phase 2D known issues still apply.
   Legacy cleanup is left for Phase 2G.

# 29. Immediate Next Task

Before changing anything, inspect these files:

```text
backend/database/database.py
backend/main.py
backend/services/ai_service.py
backend/services/ats_detector.py
backend/services/apply_adapters/
frontend/src/pages/ApplicationsPage.jsx
frontend/src/pages/InterviewsPage.jsx
frontend/src/pages/JobDetailsPage.jsx
```

Confirm whether the following exist:

```text
get_application_by_id
generate_application_materials
generate_interview_preparation
generate_application_form_answers
/applications/{id}/generate-materials
/applications/{id}/interview-prep
/discovered-jobs/{id}/reanalyze
/applications/{id}/form-assistance
```

Then report:

1. What exists
2. What is missing
3. The single safest next implementation step

Do not modify code until that review is complete.

**Status (Dec 2026):** that review is complete - see section 30.

---

# 30. Change Log and Current Plan (Dec 2026 review)

## Codebase review findings

- `backend/` is the active, most complete backend.
- `backend 2/` is byte-for-byte the same as
  `ai-job-agent-phase2-autoapply-groundwork.zip` (Sep 17 snapshot).
  Everything in it already exists in `backend/` in a newer form.
  It is kept for now (not deleted) and stays ignored by Git.
- `backend/*.backup` files are Aug 27 versions, also superseded.

## Step 1 (done): email scheduler switch + notification address

Files:

```text
backend/config.py                        NEW  - reads ENABLE_EMAIL_SCHEDULER / NOTIFICATION_EMAIL
backend/.env.example                     NEW  - placeholder values for every variable
backend/test_email_scheduler.py          NEW  - 34 tests, all email mocked, Gmail blocked
backend/services/scheduler_service.py    switch check + recipient from .env
backend/main.py                          recipient from .env, /scheduler/status shows enabled
backend/.env                             (local only) NOTIFICATION_EMAIL, ENABLE_EMAIL_SCHEDULER=false
```

Behaviour:

- Scheduler is OFF unless `ENABLE_EMAIL_SCHEDULER=true`.
- No email address is hardcoded in backend code (a test enforces this).
- Missing `NOTIFICATION_EMAIL` → nothing is sent, reminders are not
  marked as sent.

## Phase 1, step 1 (done): sensitive form fields enforced on the server

Files:

```text
backend/services/ai_service.py              enforce_form_answer_safety(), find_sensitive_mentions(),
                                            prompt adds salary/relocation, raw AI text no longer returned
backend/test_form_assistance_safety.py      NEW - 22 tests, OpenAI replaced by a fake client
```

Response changes for `POST /applications/{id}/form-assistance`
(the frontend does not use this route yet, so nothing breaks):

- New fields: `salary_expectations`, `relocation_willingness`,
  `user_input_required`, `review_warnings`.
- Removed on invalid AI JSON: `raw_response`.

## Phase 1, step 2 (done): real HTTP status codes + standard errors

Every error now has this shape (and never 200):

```json
{
  "error": {
    "status": 404,
    "code": "application_not_found",
    "message": "Application 7 was not found. It may have been deleted.",
    "details": [{"field": "status", "message": "..."}]
  }
}
```

`details` is only present for validation errors.

| Status | When | Example `code` |
|---|---|---|
| 400 | Request can't be done yet / bad upload | `resume_required`, `invalid_file_type`, `unreadable_pdf`, `empty_resume` |
| 404 | Id does not exist / no profile / unknown route | `application_not_found`, `discovered_job_not_found`, `profile_not_found`, `analysis_not_found`, `route_not_found` |
| 405 | Wrong HTTP method | `method_not_allowed` |
| 409 | Conflict with existing data | `job_already_moved`, `duplicate_discovered_job`, `already_applied`, `mark_as_applied_first`, `not_applied_yet` |
| 422 | Invalid input | `validation_error` (unknown status, bad interview date, missing field, non-numeric id, no skills for `/match-job`) |
| 500 | Bug / unexpected error (details only in the server log) | `internal_error` |
| 502 | OpenAI / Adzuna / Gmail returned an error or unusable answer | `ai_response_invalid`, `ai_service_error`, `job_search_error`, `gmail_error` |
| 503 | Service not configured or temporarily unavailable | `ai_service_not_configured`, `ai_service_busy`, `ai_service_unavailable`, `job_search_not_configured`, `gmail_not_configured`, `gmail_authorization_expired`, `notification_email_not_configured` |

Files:

```text
backend/errors.py                    NEW  - error classes, handlers, 500 middleware
backend/main.py                      routes raise errors; require_* helpers
backend/models/application.py        APPLICATION_STATUSES + status validation
backend/models/status_update.py      status validation (422)
backend/models/interview_update.py   date validation; accepts "YYYY-MM-DD HH:MM",
                                     "...T..." and seconds, stores "YYYY-MM-DD HH:MM:SS"
backend/services/ai_service.py        503 when OPENAI_API_KEY missing; failed analyses
                                     flagged with analysis_failed; raw AI text never returned
backend/services/job_discovery_service.py   503 when Adzuna keys missing
backend/services/email_service.py           503 when credentials.json missing
backend/conftest.py                  NEW  - shared main_module fixture
backend/test_api_errors.py           NEW  - 80 API error regression tests
frontend/src/api.js                  NEW  - apiRequest(), ApiError, getErrorMessage()
frontend/src/api.test.js             NEW  - 12 tests (npm test)
frontend/src/App.jsx + all 6 pages   use apiRequest(); friendly messages
frontend/package.json                "test" script
```

Bugs fixed along the way:

- **`GET /jobs/live-preview` could leak the Adzuna `app_id`/`app_key`**:
  it returned `str(error)`, and requests' HTTP error text contains the
  full URL with the keys. Now a generic 502; the log records only the
  error type and status code.
- A failed AI answer on **reanalyze** overwrote the job's saved analysis
  with zeros. It now returns 502 and leaves the job unchanged.
- Uploading a **PDF with no text** (scanned image) replaced the existing
  profile with an empty one. It is now rejected with 400.
- Any string was accepted as an **interview date**, and bad formats were
  then silently ignored by reminders. Now validated (422).
- Any string was accepted as a **status** in `POST /applications`.
- `POST /match-job` crashed (500) when the profile had no skills.
- Live discovery silently treated a failed AI analysis as "score 0, below
  threshold". It is now skipped with reason "AI analysis failed".

Behaviour changes to know about:

- `GET /profile` returns 404 `profile_not_found` (not an empty 200
  profile) before a resume is uploaded. The Profile page handles this
  as its normal empty state.
- `POST /reports/send` and `POST /interviews/send-reminders` return 503
  when `NOTIFICATION_EMAIL` is not set (was 200 with a message).
- `POST /discovered-jobs` returns 409 for a duplicate and now includes
  the new `id`.
- Moving a job that is already in Applications returns 409. The
  frontend removes it from the Discover list and shows the message.
- Error handlers must be registered BEFORE `CORSMiddleware`
  (`register_error_handlers(app)` in `main.py`), otherwise the browser
  hides error responses from the frontend. A test checks this.

## Phase 1, step 3 (done): persistent, complete candidate profile

The full profile (name, email, phone, LinkedIn, GitHub, portfolio,
education, skills, experience, projects) now survives restarts and is
the same in every feature.

**Database** (backward compatible, no data changed):

- `resume_profiles` gets two new nullable columns, `github_url` and
  `portfolio_url`, added with `ALTER TABLE ... ADD COLUMN` in
  `create_resume_profile_table()`. Existing rows keep every value; the
  new columns start empty. Running the migration again is harmless.
- `save_resume_profile_to_db()` now runs its DELETE + INSERT in one
  transaction, so a failed save can never leave the table empty.
- Damaged JSON in `skills`/`experience`/`projects` reads as `[]`
  instead of crashing.

**One loader for everyone** - `services/candidate_profile.py`:

- `load_candidate_profile()` reads the database every time. Used by
  `GET /profile`, `/upload-resume`, `/ai-match`, both discovery routes,
  reanalyze, prepare-application, materials, interview prep and form
  assistance. The old in-memory `profile_store.py` was removed; it was
  the cause of the restart bug (routes rebuilt it without contact
  details).
- Missing values are `None` / `[]`. The old placeholders `"Unknown"`
  (name) and `"Not detected"` (education) count as missing, and a
  contact line (email/phone/link) is never used as the name.
- Profiles saved before these columns existed: missing contact details
  are read from the saved resume text when loading. The stored row is
  not modified by reading.
- Re-upload uses `merge_profiles()`: a value the new resume provides
  replaces the old one; a value it does NOT provide keeps the saved
  value. The upload response lists those in
  `kept_from_previous_profile`, and the Profile page says which ones.
  (This also applies to lists: a resume where no skills are detected
  keeps the saved skills.)

**Nothing invented**:

- GitHub: only a profile link (`github.com/user`), not a repository.
- Portfolio: only a labeled link ("Portfolio:", "Website:"), a site on
  the contact line, or `user.github.io`. Words like `Node.js` or a
  company site in the summary are never treated as a portfolio.
- Greenhouse/Lever: `github_url`/`portfolio_url` are filled when known
  and are optional (not reported as missing).
- Form assistance now also returns `contact_fields` (filled from the
  saved profile, locally) and `missing_contact_fields`; anything not
  saved is `USER INPUT REQUIRED`.

**Privacy** - `services/privacy.py`:

- Before any OpenAI call, the resume text has the name (whole words,
  plus "First Last" for a middle name), contact lines (email/phone,
  which removes the street address too), LinkedIn/GitHub/portfolio
  links replaced by placeholders such as `[Candidate Name]`. The AI
  still gets skills, education, experience and projects.
- `ai_service.py` also redacts contact details itself, as a safety net
  for any future caller.
- After the AI answers, `restore_personal_details()` puts the saved
  values back locally (e.g. the cover-letter signature). A placeholder
  with no saved value stays visible for the user to fill in.
- No profile values are printed or logged (a test checks logs and
  stdout).

**Bug found while testing**: `POST /discovered-jobs/{id}/reanalyze`
returned 500 if the AI reply had no `score_breakdown` (KeyError).
`analyze_resume_and_job()` now always returns the key.

Files:

```text
backend/services/candidate_profile.py   NEW  - load / normalize / merge the profile
backend/services/privacy.py             NEW  - redact before AI, restore after
backend/services/profile_store.py       REMOVED (in-memory copy)
backend/services/contact_extractor.py   GitHub + portfolio extraction
backend/models/resume_profile.py        github_url, portfolio_url
backend/database/database.py            2 new columns, atomic save, safe JSON load
backend/main.py                         every route uses load_candidate_profile()
backend/services/ai_service.py          redaction safety net; score_breakdown fix
backend/services/apply_adapters/*.py    optional github_url / portfolio_url
backend/conftest.py                     shared client + external-service blocking
backend/test_candidate_profile.py       NEW  - 37 profile tests (incl. real restart)
frontend/src/profile.js(+ .test.js)     NEW  - contact field list, safe links
frontend/src/pages/ProfilePage.jsx      shows contact details + "kept" message
```

Tests: 201 backend (`pytest -q --ignore=test_gmail_auth.py`), 17
frontend (`npm test`). The restart test starts a separate Python
process against the same temp database. Each important rule was
checked by breaking it on purpose in a scratch copy (13 mutations,
all caught).

## Phase 1, step 4 (done): the complete AI analysis is saved

Live discovery (and sample discovery) now save the whole analysis with
the job, and it stays available after restarts, refreshes, reopening a
job, and moving it to Applications.

**Database** (backward compatible, ADD COLUMN only, no data changed):

| Table | New column | Meaning |
|---|---|---|
| `discovered_jobs` | `improvement_suggestions` | JSON list |
| | `explanation` | text |
| | `analyzed_at` | UTC ISO time of the analysis |
| | `analysis_model` | model name from the OpenAI response |
| | `analysis_resume_hash` | SHA-256 of the resume text used (text itself not copied) |
| | `analysis_job_hash` | SHA-256 of the job description used |
| `applications` | `discovered_job_id` | job it was moved from (NULL = manual / older) |

The existing columns (`match_score`, `score_breakdown`,
`matching_skills`, `missing_skills`, `strengths`, `gaps`,
`recommendation`) are reused. All reads go through one row converter;
damaged JSON reads as `{}` / `[]`.

**Rules** (`services/job_analysis.py`):

- Only a validated, successful analysis can be written
  (`analysis_columns()` raises otherwise). A failed / empty / invalid
  AI answer or an OpenAI outage leaves the saved analysis untouched
  (502/503).
- Duplicates are checked BEFORE any AI call, in both discovery routes
  (sample discovery used to call the AI first).
- If live discovery finds a saved job again with a **changed
  description**, the newer text is stored, the analysis is kept, and
  the job is shown as possibly outdated. No automatic re-analysis.
- `analysis_status`: `complete`, `score_only` (older jobs: only a
  score was saved), or `none`. Nothing is filled in for older jobs.
- `analysis_outdated` / `outdated_reasons`: compares the stored
  fingerprints with the current resume and job description
  (`resume_changed`, `job_description_changed`). `null` = unknown
  (analysis saved before fingerprints existed, or no resume).
  Whitespace-only differences do not count as a change.
- `POST /discovered-jobs/{id}/reanalyze` returns the saved analysis
  (`reused_saved_analysis: true`, no AI call) when it is current;
  `?force=true` always calls the AI.
- Applications: the link is stored when a job is moved. Applications
  moved before this step are matched to a discovered job with status
  `Applied` and the same job URL (or same title + company + location),
  only if exactly one matches - never a guess between several.

**API**:

```text
GET  /discovered-jobs                 jobs + analysis_status / analysis_outdated / outdated_reasons
GET  /discovered-jobs/{id}            NEW - one job with its saved analysis (never calls AI)
POST /discovered-jobs/{id}/reanalyze  reuses a current analysis; ?force=true to re-run
GET  /applications                    + discovered_job_id, analysis_job_id
GET  /applications/{id}/analysis      NEW - saved analysis of the job it came from
                                      (404 analysis_not_found for manual applications)
```

**Frontend**: Job Details reloads the saved job from the server when
opened, shows "How to Improve Your Match", "Why This Score", the
analysis date and model, and a notice for outdated / score-only /
missing / unknown-age analyses (the button then reads "Update Analysis"
or "Get Full Analysis"). Applications cards have "View AI Analysis",
which opens the same page (with "Back to Applications"). Discover cards
no longer show a 0/40... breakdown for score-only jobs.

**Privacy**: prompts are still redacted (Step 3); the discovered-job
row stores only hashes of the resume, never its text or contact
details; analysis wording refers to "the candidate". Form-answer
safeguards are unchanged.

On the real database (read-only check after the migration): 16 jobs -
2 with a full analysis (age unknown), 12 score-only shown as such;
5 of the 7 applications were linked to their discovered job, the 2
manual ones have none.

Files:

```text
backend/services/job_analysis.py      NEW  - validation for saving, status, outdated check, application link
backend/services/ai_service.py        AI_MODEL, clean_analysis(), new fields, model name
backend/database/database.py          new columns, one row converter, find_discovered_job(),
                                      update_discovered_job_description(), applications link
backend/main.py                       discovery saves full analysis; GET job / application analysis;
                                      reanalyze reuse + force; move stores link
backend/test_job_analysis.py          NEW  - 53 tests (incl. a real restart in a new process)
backend/test_api_errors.py            missing-breakdown reply is now 502 (was 200 with score 0)
frontend/src/analysis.js (+ .test.js) NEW  - notice / caption helpers
frontend/src/pages/JobDetailsPage.jsx reloads from server; new sections; back target
frontend/src/pages/DiscoverJobsPage.jsx, ApplicationsPage.jsx, App.jsx, App.css
```

Tests: 254 backend, 23 frontend. 19 deliberate bugs were introduced in
a scratch copy (e.g. saving only the score, analyzing duplicates,
accepting empty answers, guessing application links) - all caught.

## Phase 1, step 5 (done): saving a job is not applying

**Lifecycle**: `Saved, Preparing, Applied, Assessment, Interview,
Offer, Rejected, Withdrawn` (Preparing and Withdrawn are new; all
older statuses are still valid). Rules live in
`backend/services/application_lifecycle.py`, mirrored for the UI in
`frontend/src/lifecycle.js`.

**Move to Applications** (`POST /discovered-jobs/{id}/apply`):

- creates the application with status **Saved**, `date_applied` empty,
  the job's URL, description and score, and `discovered_job_id` (so the
  saved AI analysis stays linked); the discovered job becomes `Saved`
  (older moves show `Applied`)
- 409 `job_already_moved` if the job was already moved, or an
  application already exists with the same link, job URL, or title +
  company + location
- a partial UNIQUE index on `applications(discovered_job_id)` stops
  double clicks / two tabs (skipped, not failed, if older data already
  has duplicates)

**Mark as Applied** (`POST /applications/{id}/mark-applied`,
body `{"date_applied": "YYYY-MM-DD"}`, empty = today):

- only from Saved / Preparing; otherwise 409 `already_applied`
- the UPDATE itself re-checks the status, so a double click changes
  nothing the second time
- date must be a real date, not in the future (422)
- the frontend asks for confirmation; nothing is sent anywhere
- `PUT /applications/{id}/applied-date` corrects the date of a
  submitted application (409 `not_applied_yet` otherwise)

**Status changes** (`PUT /applications/{id}/status`):

- Saved/Preparing → Applied/Assessment/Interview/Offer/Rejected is
  409 `mark_as_applied_first` (the dropdown only offers Saved,
  Preparing, Withdrawn for those)
- back to Saved/Preparing clears `date_applied` and returns it as
  `cleared_date_applied` ("I have not applied")
- Withdrawn keeps the date; the same status again changes nothing
- scheduling an interview on a Saved/Preparing job is 409

**Gmail and reminders**: `/emails/process` never changes a Saved,
Preparing or Withdrawn application, and only moves statuses forward
(Applied < Assessment < Interview < Offer/Rejected). Such emails are
skipped with a reason and NOT marked processed, so they are checked
again later (e.g. after Mark as Applied). Interview reminders already
only use status `Interview`; a test now locks that in.

**Dashboard**: `GET /dashboard` adds `application_stats` (see §18).
`application_summary` now lists all 8 statuses. The daily report shows
Saved (not applied yet), Preparing and Withdrawn too.

**Review of historical statuses** (`GET /applications/status-review`,
"Review Statuses" on the Applications page) - read-only, never
changes data (`changes_made: 0`). Flags: `auto_marked_applied` (moved
by an older version, which set Applied automatically),
`missing_applied_date`, `invalid_applied_date`,
`applied_date_in_future`, `saved_with_applied_date`,
`interview_without_date`, `interview_date_passed`, `unknown_status`,
`sample_or_test_data`. Each item has a suggestion for the user.

Result on the real database (Dec 15, 2026, nothing changed). Job
titles/companies are left out of this file on purpose - open "Review
Statuses" on the Applications page for the full list.

```text
checked 7, flagged 7
#8  Applied     auto_marked_applied
#7  Interview   auto_marked_applied, interview_without_date, sample_or_test_data
#6  Offer       auto_marked_applied
#5  Assessment  auto_marked_applied, missing_applied_date, sample_or_test_data
#4  Assessment  auto_marked_applied, missing_applied_date, sample_or_test_data
#3  Interview   interview_date_passed
#2  Applied     missing_applied_date
```

Dashboard on that data: 7 submitted, 0 saved, response rate 71.4% -
inflated until the user reviews the flagged records.

**Bug found while testing**: `save_application_to_db()` left its
connection open when the INSERT failed, so the database stayed locked
for the next write. It now uses a transaction and always closes.

Files:

```text
backend/services/application_lifecycle.py   NEW  - statuses, rules, statistics, review
backend/models/application.py               8 statuses; MarkApplied, AppliedDateUpdate
backend/database/database.py                unique index, mark_application_applied(),
                                            update_application_applied_date(), summary, safe insert
backend/main.py                             move = Saved; mark-applied; applied-date; status rules;
                                            Gmail rules; dashboard stats; status-review
backend/services/email_service.py           report lists all statuses
backend/services/job_analysis.py            a "Saved" discovered job counts as moved
backend/test_application_lifecycle.py       NEW  - 106 tests (incl. a real restart)
backend/test_job_analysis.py                moved job is now "Saved"
frontend/src/lifecycle.js (+ .test.js)      NEW  - statuses, filters, options, dates
frontend/src/pages/ApplicationsPage.jsx     filter bar, badges, Mark as Applied, Correct Date,
                                            Review Statuses panel
frontend/src/pages/DashboardPage.jsx        7 statistics cards
frontend/src/pages/DiscoverJobsPage.jsx     "saved ... as Saved" message
frontend/src/App.css                        badge colours, filter, lifecycle panel
```

Tests: 360 backend, 31 frontend. 18 deliberate bugs were introduced in
a scratch copy; 17 were caught directly. The 18th (route allows a
second Mark as Applied) is still blocked by the conditional UPDATE; with
both safeguards removed the tests fail.

## Phase 1, step 6 (done): Prepare Application panel

The Applications page has a **Prepare Application** button for Saved
and Preparing jobs. It opens a Form Assistance panel inside the card.
Opening it only toggles the panel: the status is not changed and the
only request is a free `GET /profile`.

Sections:

```text
A. Personal Information   name, email, phone, LinkedIn, GitHub, portfolio,
                          education - from the saved resume; editable
B. AI-Assisted Answers    Tell me about yourself, Why this position, Why
                          this company, Relevant experience, Technical
                          skills, Relevant projects, Strengths, Additional
                          information - editable AI drafts
C. Your Answers Required  work authorization, visa sponsorship, salary,
                          relocation, demographic questions, legal
                          attestations (private notes only, no Copy)
```

Rules (all tested):

- AI drafts are made only when the user clicks "Generate AI Drafts"
  (one OpenAI request per click). Opening the panel, reloading,
  switching applications or changing pages never calls the AI.
  Regenerating asks first because it replaces the drafts and edits.
- The draft request has no body. The user's own sensitive answers
  are never sent to the backend or the AI. Any AI value for a sensitive
  field is ignored by the panel, and the server replaces it anyway.
- Labels: "From your resume", "AI draft - review before use", "AI
  draft - check warning", "Edited by you", "Your answer", "Your input
  required" and "Missing". Each field has "Undo edit(s)".
- `review_warnings` are shown in an alert banner at the top and next to
  each affected draft.
- Each field has a Copy button with "Copied!" / failure feedback.
  Written answers show a character count.
- Work is kept per application in memory (closing the panel or opening
  another application keeps it). The browser warns before a reload or
  closed tab would lose it. "Clear all" asks first.
- Loading, inline errors (no resume, AI not configured, malformed AI
  reply), empty states, read-only drafts while generating, and a mobile
  layout. A malformed reply shows a message and keeps the old drafts.
- No submit, accept or agree control. "Set status to Preparing" is a
  separate explicit button (Saved jobs only). Mark as Applied is
  unchanged.

Backend changes:

- Two new draft fields, `strengths` (list) and `additional_information`
  (text), go through the same safety filter and warnings. The prompt
  tells the AI not to mention personal circumstances in them.
- A reply with no usable draft is now 502 `ai_response_invalid`.

Files:

```text
backend/services/ai_service.py              2 new draft fields, prompt, "no usable drafts"
backend/test_form_assistance_panel.py       NEW  - 26 tests (no AI on page loads, status
                                            unchanged, body ignored, malformed replies)
backend/test_form_assistance_safety.py      sample answer includes the new fields
frontend/src/formAssistance.js (+ .test.js) NEW  - panel state, sources, copy, safety
frontend/src/components/FormAssistancePanel.jsx   NEW  - the panel
frontend/src/FormAssistancePanel.test.js    NEW  - renders the real component
                                            (compiled with Rolldown from Vite) + source checks
frontend/src/pages/ApplicationsPage.jsx     Prepare Application button, panel, Set Preparing
frontend/src/App.css                        panel styles; shared .secondary-button style
                                            (it was used on several pages but had no CSS)
```

Tests: 386 backend, 69 frontend. 26 deliberate bugs were introduced in
a scratch copy (auto-generating on open, sending sensitive answers,
copying AI sensitive values, status change on open, dropped warnings,
no redaction and others). All 26 were caught.

Smoke test on a copy of the real database, with no OpenAI key: the
panel routes answered as expected (`GET /profile` 200,
form assistance 503 `ai_service_not_configured`, unknown 404). No row
changed in the copy or in the real database.

## Browser check of the Step 6 panel (Dec 2026)

Checked in headless Chrome (DevTools protocol, no extra packages) with
a temporary backend copy, a fresh test database, made-up data ("Alex
Example") and a fake AI - nothing real was touched, no paid calls.
23 checks passed on desktop (1366px) and mobile (390px), including:
opening the panel only calls `GET /profile` (twice in dev because of
React StrictMode), one POST per Generate click, the AI's sensitive guess
is never shown, Copy works ("Copied!" and clipboard content), edits and
sensitive answers survive switching applications and regenerating, the
user's sensitive answer never reached the AI, no console errors.

Problems found and fixed (separate commit "Fix unreadable fields in
dark mode and mobile overflow"):

- `index.css` still had Vite's template dark-mode block. With macOS in
  dark mode, field text was white on white (panel fields, interview
  date), job titles were nearly invisible and the notes box turned
  dark. The app is now light-only (`color-scheme: light`); the sidebar
  title got an explicit light colour (step 7a commit).
- On a 390px screen the Interview/Notes boxes were 7px wider than the
  screen and panel fields could be wider than the panel (Copy buttons
  cut off). Grid columns can now shrink; small screens use less padding.

## Phase 1, step 7a (done): editable candidate profile

The Profile page now has four sections, each with Edit / Save / Cancel:

```text
Personal       full name*, email*, phone, location, LinkedIn, GitHub, portfolio
Professional   headline, career objective, education, expected graduation
               (month), work experience, projects, certifications, languages
Skills         chips; searchable suggestions; add your own; remove
Preferences    job titles, Internship / Full-time, locations,
               Remote / Hybrid / Onsite, industries
(* required)
```

API (no AI calls anywhere):

```text
GET  /profile                              + sources, skill_details, completeness,
                                             has_resume, updated_at, pending_resume_import
PUT  /profile/sections/{section}           personal | professional | skills | preferences
GET  /skills/catalog                       known skills + aliases (suggestions)
POST /upload-resume                        first resume: saved directly;
                                           later: review_required + changes
GET  /profile/resume-import                the pending review (404 if none)
POST /profile/resume-import/{id}/apply     {accept_fields, accept_skills}
POST /profile/resume-import/{id}/discard
```

Rules (all tested):

- Every field of a section must be sent (missing key = 422), so nothing
  is cleared by accident; an empty value clears an optional field.
  Unknown fields are refused (422) - sensitive answers (work
  authorization, visa, demographics, salary, legal declarations) can
  never be stored in the profile. 422 details name the field; the
  submitted value is never echoed.
- Validation: email format, phone (7-15 digits), web links only
  (https:// added if missing; LinkedIn/GitHub must be their sites),
  graduation as YYYY-MM with a realistic year, length and item limits,
  single-line fields, Internship/Full-time and Remote/Hybrid/Onsite
  only. The page checks the same rules first and also shows the
  server's messages next to the fields.
- Sources: each field is "resume" or "manual" (`field_sources`).
  Saving only marks fields whose value really changed. A field cleared
  on purpose stays cleared - it is not refilled from the resume text.
- Re-upload: the first resume is saved directly. After that the new
  resume is stored as a pending import (`resume_imports` table) and
  the profile does not change until the user applies it. Values the
  user entered or cleared are never pre-ticked. Skills added by hand
  are never proposed for removal; a resume skill the user removed is
  remembered ("dismissed") and offered again unticked. Applying uses
  the new resume text plus only the ticked changes (recomputed against
  the current profile). Discard keeps everything; import rows are
  marked applied / discarded / replaced, never deleted.
- Skills: `skill_catalog.py` (about 100 skills with aliases) replaces
  the 24-keyword substring matcher. Whole words only ("rag" no longer
  matches "storage", "git" not "digital", "Java" not "JavaScript");
  ordinary words are case-sensitive ("React", "Rust", "Pandas");
  "C", "R", "Go" only count as list items. Names are canonical
  ("postgres" -> "PostgreSQL") and duplicates are merged. A skill the
  user adds is "Added by you" (confirmed); one not in the resume is
  labelled so.
- Writes update the single profile row in place (`upsert_resume_profile`);
  the profile row is never deleted.
- The page shows completeness (15 items), source labels (From resume /
  Entered by you / Cleared by you / Missing), loading and inline
  errors, and asks before discarding edits (Cancel, sidebar, reload).

Database (ADD COLUMN / new table only): 14 new `resume_profiles`
columns (location, headline, expected_graduation, certifications,
languages, the five preference lists, field_sources, skill_sources,
updated_at, ai_profile_updated_at) and the `resume_imports` table.
Backup taken first: `db-backup/applications.db.before-step7` in the
session scratchpad. Note: the 14 empty columns were added to the real
database during development (an import check run from `backend/`);
every original row and value was verified identical to the backup.

Real profile (read-only check on a copy): loads with every existing
value labelled "From resume"; completeness 53%; the old fixed career
goal now shows as missing; "RAG" is flagged (see open issue 23).

Tests: 493 backend (107 new in `test_profile_editing.py`), 107 frontend
(logic + rendering the real components). 30 deliberate bugs in a
scratch copy were all caught. Browser check with temporary data: 30
profile checks + 5 after a backend restart, desktop and mobile, no
console errors, no AI requests.

## Phase 1, step 7b (done): the edited profile is used everywhere

- `services/ai_candidate.py` → `candidate_text_for_ai(profile)` is the
  only candidate text sent to the AI, by every feature: AI match,
  sample and live discovery, reanalyze, application materials,
  interview prep and form assistance. It is the redacted resume plus a
  block of confirmed facts (headline, objective, education, expected
  graduation, skills, experience, projects, certifications, spoken
  languages) and "Do not claim these skills" for resume skills the
  user removed.
- Never sent: name, email, phone, location, links, job preferences.
  The name and contacts are removed in both versions - the edited one
  and the one still written in the resume - and also inside the facts
  (e.g. a link typed into a project).
- Outdated analyses: each new analysis stores `analysis_profile_hash`
  (fingerprint of those facts, never returned by the API). A different
  fingerprint adds the reason `profile_changed`; undoing the edit
  clears it. Older analyses (no fingerprint) are flagged only when
  `ai_profile_updated_at` is later than `analyzed_at`. Contact and
  preference edits never flag anything. Reanalyze reuses a current
  analysis; nothing is re-analyzed automatically.
- Live discovery searches Adzuna with the preferred job titles ("intern"
  added when only Internship is chosen), at most 4 - the same number
  of searches (and AI analyses) as the defaults, which are used when
  no titles are set.
- Application previews (Greenhouse/Lever) already read the saved
  profile, so edited contact details are used (tested).
- Prepare Application panel: Location added; values are labelled
  "From your profile".
- Database: one new column `discovered_jobs.analysis_profile_hash`
  (ADD COLUMN). Real database check on a copy: all 16 saved analyses
  keep their previous status (no false "profile changed"), and none
  of 14 personal values appears in the AI text.

Tests: 521 backend (28 in `test_profile_integration.py`), 108 frontend.
19 deliberate bugs all caught (one only after adding a test for
details typed into profile facts). Browser check with temporary data
and a fake AI: 14 checks - a skill edit shows the "may be outdated"
notice without any AI call, Update Analysis sends exactly one request
that contains the new skill and no personal details, a location edit
does not flag it, the panel fills Location, mobile has no overflow.

## Phase 1 complete (2026-12-15): final fixes, review and results

### Commits on `safety-fixes` after step 7 (local only)

| Commit | Change |
|---|---|
| 376fbdd | Tests cannot open the real database (see test rules below). |
| ff26464 | Backend allows form assistance only for Saved / Preparing. |
| 810d8c3 | Profile edit conflicts between tabs are detected (409). |
| 60475ec | Live discovery uses all job preferences, with honest fit labels. |
| bb994cb | `.gitignore` tidied; a duplicated database helper removed. |
| be652aa | Pale helper text darkened to #64748b (4.76:1 on white). |
| 2a15c7a | Live connection status, plural wording, round score badges, collapsible Interview/Notes on phones, expandable preference fit, one interview-date parser. |

### Database backup

Before the schema changes: `~/AI-Job-Agent-backups/applications.db.20261215-183522.before-phase1-final`
(outside the repo and outside temp folders, readable only by the user,
integrity checked). Older backups are in `~/AI-Job-Agent-backups/older/`.

The real database does not yet have the new columns (`profile_version`,
`search_details`) or the `resume_imports` table: they are added (ADD
COLUMN / CREATE TABLE only, no data changed) the first time the real
backend starts.

### Test rules (enforced)

- `conftest.py` sets `JOB_AGENT_TESTING=1`. `database.get_connection()`
  then refuses `backend/applications.db` (`RealDatabaseAccessError`),
  whatever the working folder.
- Every test runs in its own temporary folder (autouse
  `isolated_working_dir`), so the relative `applications.db` is a fresh
  test database.
- The session fails if the real database file's size, time or hash
  changed during the run.
- `test_gmail_auth.py` is never collected (it would open Google sign-in).
- OpenAI, Adzuna and Gmail are replaced by fakes (autouse fixture): no
  paid calls.
- Never `import main` from `backend/` outside pytest: it migrates the
  real database.

### API changes in this round

- `PUT /profile/sections/{section}` and
  `POST /profile/resume-import/{id}/apply` require
  `?expected_version=<GET /profile "version">`; a mismatch returns 409
  `profile_changed_elsewhere`.
- `POST /applications/{id}/form-assistance` returns 409
  `form_assistance_not_available` unless the status is Saved or Preparing.
- Live discovery returns `search_plan` (`searches`, `not_searched`,
  `notes`). Saved and previewed jobs carry `preference_fit`: for each
  preference `match`, `conflict`, `unknown` or `not_set`, with a reason.
  "unknown" is never shown as a match.
- Live discovery: at most 4 Adzuna searches, only documented filters
  (`what`, `where`, `results_per_page`, `full_time`, `what_exclude`),
  duplicates removed by URL and by title + company + location before any
  AI call, and clear conflicts / empty descriptions skipped without AI.

### Interview dates

New dates are still validated strictly (`YYYY-MM-DD HH:MM`, stored as
`YYYY-MM-DD HH:MM:SS`; ambiguous input such as `01/02/2099` is refused).
Reading is tolerant: `services/interview_dates.py` (and
`frontend/src/interviewDates.js`) read every older format - ISO with or
without `T`/seconds/timezone, `12/17/2026 at 10:00 AM`, `Dec 17, 2026 at
10:00 AM`, and date-only values (upcoming for that whole day; no hour
count is invented). The dashboard, Interviews page, reminders and the
status review all use it and sort by real time. Stored values are never
rewritten.

### Verification (2026-12-15)

- Backend: 601 tests passed. Frontend: 137 tests passed.
- Lint: 0 errors, 6 warnings (all `react(set-state-in-effect)`, the
  first-load effect of each page: InterviewsPage, DashboardPage,
  ProfilePage, JobDetailsPage, DiscoverJobsPage, ApplicationsPage).
- Production build succeeded (279 kB JS, 83 kB gzipped).
- Browser (headless Chrome, desktop 1366 px and phone 390 px) on a
  temporary copy with made-up data ("Alex Example") and fake AI / Adzuna:
  66/66 whole-app checks plus 37 checks of the final fixes. Covered:
  every page, navigation, status filter, delete (cancelled), form
  drafts, interview prep, profile validation and two-tab conflict,
  loading, backend-down and recovery states, connection indicator,
  collapsible panels (average phone card height down from about 2,600 px
  to about 950 px), round badges, preference-fit toggle, older date
  formats. No console errors; the AI received no personal details; AI
  was called only on button clicks.
- Screenshots: `~/AI-Job-Agent-review/screenshots-phase1-complete-2026-12-15/`.

### Review findings still open

Privacy and security:
- The user's personal Gmail address is in commit e8f5a9f, which is
  already on GitHub (`origin/main`). It is no longer in the code.
  Removing it from history needs a history rewrite + force push: the
  user's decision only.
- No other secrets, `.env`, database, credentials or token files were
  ever committed.
- No login (local use only); no upload size limit on `/upload-resume`;
  Gmail sign-in can start inside a request (issue 14).
- A copy of `.env` made on day 1 is in the assistant's temporary
  scratch folder; the user may delete it.

AI reliability and cost:
- No JSON-schema (structured) outputs: a malformed AI answer becomes a
  502.
- No explicit OpenAI timeout (library default: 600 s, 2 retries).
- Job text is sent without clear delimiters (prompt-injection risk).
- Materials and interview prep are not cached: each click is a paid call.

Code:
- `main.py` (about 2,000 lines) and `database.py` (about 1,550) should be
  split.
- Unused: `save_resume_profile_to_db`, `skill_extractor.extract_skills`,
  `ats_detector.is_supported_for_auto_apply`, `merge_profiles`,
  `to_resume_profile`, and a duplicated `_clean_list`. Old routes:
  `/match-job`, the `POST /profile` echo, `/jobs/discover-preview`,
  `/jobs/discover-and-save` (makes AI calls on sample data).
- `/discovered-jobs/{id}/apply` means "save to Applications" (confusing
  name).
- `backend 2/`: untracked and ignored; every file is identical to a
  committed version. Safe to delete when the user decides.

UI:
- Page subtitles and the "Missing" profile badge on the grey page
  background are 4.3-4.4:1, just under WCAG AA 4.5:1.
- No page URLs (a reload always opens the Dashboard); Prepare panel work
  is lost on reload (issue 20).

## Known open issues (verified in the review)

1. ~~Form assistance does not enforce `USER INPUT REQUIRED`~~ - fixed
   (Phase 1, step 1).
2. ~~Error cases return HTTP 200~~ - fixed (Phase 1, step 2).
3. ~~After a restart, contact details were lost from the profile~~ -
   fixed (Phase 1, step 3).
4. ~~`/jobs/live-discover-and-save` does not store the AI analysis~~ -
   fixed (Phase 1, step 4). 12 older jobs in the database still have
   only a score; "Get Full Analysis" fills them in on request (paid).
5. Adzuna descriptions are truncated (~500 chars) and job URLs are
   adzuna.com redirects, so ATS detection always returns "unknown".
6. ~~"Move to Applications" sets status `Applied` + today's date~~ -
   fixed (Phase 1, step 5). The 7 older records were NOT changed; see
   the status review list in §30 - the user should review them.
7. ~~Email processing can move a status backwards~~ - fixed (Phase 1,
   step 5). It still only reads subject + snippet, and matching is
   keyword based.
8. `applications.db`, `token.json`, `credentials.json` use paths relative
   to the current folder - always start uvicorn from `backend/`.
9. Generated materials / interview prep are not saved. Form-assistance
   drafts and answers are kept only in the browser tab's memory (on
   purpose - see issue 20).
10. ~~Frontend has no UI for form assistance~~ - fixed (Phase 1, step 6).
    There is still no UI for prepare-application / ATS detection.
    (The hardcoded API URL is fixed: it is now only in `src/api.js`.)
11. The database still contains sample/test rows.
12. `@app.on_event` is deprecated (use FastAPI lifespan).
13. Errors for actions on a single card (status change, notes, AI
    generation) are still shown with `alert()`. Inline messages per
    card belong to the UI-polish phase.
14. If `token.json` is missing or cannot be refreshed but
    `credentials.json` exists, Gmail routes still start the interactive
    Google sign-in inside the request (opens a browser on the server).
15. ~~The profile can only be changed by uploading a resume~~ - fixed
    (Phase 1, step 7a: editable profile). Experience/project
    extraction is still simple line matching (one line per "Experience:"
    / "Projects:" label) - the user can now correct it by hand.
16. ~~`career_goal` is still a fixed text set on upload~~ - fixed (7a):
    uploads no longer write it, and the old fixed text is treated as
    missing (the stored value is not changed).
17. ~~The resume text is sent back to the browser by `/upload-resume`~~
    - fixed (7a): the upload response no longer includes it.
18. There is no status history: dashboard counts use each
    application's current status (an Offer is not also counted as an
    Interview), and the response rate is an approximation.
19. Dashboard numbers are inflated by the 7 historical records flagged
    by the status review until the user corrects them by hand.
20. Prepare Application work (drafts, edits, the user's own sensitive
    answers) lives only in the browser tab's memory: it survives
    closing the panel, switching applications and changing pages, but
    a reload or closed tab loses it (the browser asks first). Saving
    non-sensitive drafts on the server would be a later step; sensitive
    answers should stay out of the database.
21. ~~The form-assistance route accepts any status~~ - fixed: the
    backend refuses it (409 `form_assistance_not_available`) unless the
    application is Saved or Preparing.
22. Personal details edited in the Prepare Application panel are not
    saved to the profile (edit them on the Profile page instead).
23. Skills an older version detected by mistake (e.g. "RAG" matched
    inside another word) are kept but labelled "Not found in resume -
    please check" on the Profile page. The real profile has one
    (RAG); the user should remove it if it is wrong.
24. The new detector finds about 15 more skills in the real resume.
    They are only offered when the user uploads the resume again
    (review screen), never added automatically.
25. ~~Two tabs can overwrite each other's profile edits~~ - fixed:
    saves send `expected_version`; a stale tab gets 409
    `profile_changed_elsewhere` and a "Load latest version" button.
26. ~~Preferences are not used by live discovery~~ - fixed: titles,
    locations, Remote/Hybrid/Onsite, full-time and industries are used
    (see "Phase 1 complete"). Sample discovery still ignores them, and
    Adzuna has no remote or industry filter (checked from the posting
    text instead).
27. The form-assistance API's `contact_fields` still lists name +
    contact links only; the panel itself reads Location from
    `GET /profile`.

## Next steps (in order, one small step at a time)

1. ~~Enforce `USER INPUT REQUIRED` for sensitive fields on the server.~~ Done.
2. ~~Return real HTTP errors and show them in the frontend.~~ Done.
3. ~~Keep contact info when the profile is reloaded from the database.~~ Done.
4. ~~Save the AI analysis when live discovery saves a job.~~ Done.
5. ~~"Move to Applications" → status `Saved`; separate "Mark as Applied".~~ Done.
6. ~~Add the Form Assistance panel to the Applications page.~~ Done.
7. ~~Let the user review and edit profile fields on the Profile page;
   saved edits must also survive re-uploads.~~ 7a done (editable
   profile, re-upload review, skill management). 7b done: every AI
   feature, discovery and the Prepare panel use the edited profile;
   analyses made before a relevant profile edit are flagged.
8. ~~Remaining Phase 1 fixes, full review, browser verification.~~ Done
   (see "Phase 1 complete").

Proposed Phase 2 order (NOT started - waiting for the user):

1. Decide about the Gmail address in GitHub history; contrast of page
   subtitles.
2. AI reliability: structured outputs, timeouts, delimited job text.
3. Save generated materials, interview prep and Prepare-panel drafts
   (never sensitive answers).
4. Status history and page URLs.
5. Split `main.py` / `database.py`; remove unused code and old routes.
6. Only then any auto-apply groundwork - final submission always stays
   with the user.

Final submission of any application always stays with the user.

---

## Phase 2A (2026-12-15): design system, navigation and Dashboard

Branch `phase2-ui-redesign` (from `safety-fixes`), local only, three
commits: design system + components, navigation + responsive layout,
Dashboard redesign. Only the shared frame and the Dashboard were
redesigned; the other pages keep their old styling inside the new
frame (their redesign waits for the user's review). No backend, API,
database, lifecycle or AI change.

**Design system**

- `styles/tokens.css`: CSS variables for the palette (primary #2563EB,
  sidebar #0F172A, background #F8FAFC, card #FFF, text #0F172A /
  #475569, border #E2E8F0, success #15803D, warning #B45309, error
  #DC2626, AI accent #7C3AED), 8px spacing scale, radius 8/12/16,
  shadows, focus ring, type scale, motion, layout sizes.
- Inter (self-hosted via `@fontsource-variable/inter`, no Google Fonts
  request), Lucide icons, Recharts for the two dashboard charts.
- `index.css` replaced the leftover Vite starter styles (fixed-width,
  centered `#root`, 56px h1) that caused the wasted space and
  centered content.
- Reusable components in `components/ui/`. Components never import
  CSS (the node:test renderer cannot load it): all CSS is imported in
  `main.jsx`.
- Reduced motion: transitions/animations are cut by a global
  `prefers-reduced-motion` rule; charts turn off animation with
  `useReducedMotion`.

**Navigation and layout** (`components/layout/`)

- Desktop (≥1024px): sidebar with logo, 5 pages, active bar,
  connection status, initials avatar (opens Profile), collapse button.
  Collapsed = icons only with tooltips (hover and keyboard focus);
  the choice is kept in localStorage `jobAgent.sidebarCollapsed`.
- Top header: page title, Refresh (asks before discarding unsaved
  profile edits, then remounts the page), profile shortcut. Below
  1024px: menu button opening a drawer (focus trap, Escape, backdrop,
  focus returns to the button), and an "Offline" pill when the backend
  cannot be reached.
- Phones (<768px): 56px header, icon-only Refresh, bottom navigation
  with 5 items.
- Skip link to the main content; `document.title` follows the page.
- The live connection check (every 30s, on focus/online/offline) moved
  into `AppLayout`.

**Dashboard** (`pages/DashboardPage.jsx`, `dashboardData.js`,
`components/dashboard/`)

- Content as listed in §18. Real data only: no invented trends,
  growth percentages or estimates; empty widgets explain what will
  fill them.
- Loading: a skeleton with the dashboard's shape (`role=status`,
  "Loading dashboard..."). Failure of `/dashboard`: "Unable to load
  dashboard" + Try Again. Failure of `/applications` or `/profile`
  only affects that widget; no profile (404) shows "Upload resume".
- Charts are lazy-loaded (Recharts is only downloaded with the
  Dashboard), hidden from screen readers and repeated as sr-only
  tables; chart colors in `chartTheme.js` are checked against the
  tokens by a test.
- Layout: 4 metric columns from 1200px, 2 below (1 under 360px). From
  1200px a 12-column grid (charts 6+6, then an 8/4 split of two
  independent columns). 768-1199px: charts side by side, other widgets
  full width. Phones: one column in priority order (upcoming
  interviews first), the recent-applications table turns into cards.
- Job details opened from the Dashboard show "← Back to Dashboard".

**Packages added** (frontend): `lucide-react` (ISC), `recharts` (MIT),
`react-is` (Recharts peer), `@fontsource-variable/inter` (OFL).
`npm audit --omit=dev`: 0 vulnerabilities. The full `npm audit` reports
2 high advisories in dev tooling (vite 8.2.0-8.2.2 dev server,
source-map-js) that existed before this change; not fixed here.

**Results**

- Frontend tests: 179 passed (new: `ui.test.js`, `layout.test.js`,
  `dashboard.test.js`; Phase 1 tests updated only where they checked
  moved code).
- Backend tests: 601 passed. Lint: 0 errors, 5 warnings (all the
  older `set-state-in-effect` ones; the Dashboard's warning is gone).
  Production build passes (Recharts chunk ~117 kB gzipped, loaded
  only by the Dashboard).
- Browser checks (temporary copy, fake "Alex Example" data, isolated
  databases, no real APIs): 375/390/768/1024/1366/1440/1920px with no
  horizontal overflow; navigation per breakpoint; metric columns;
  touch targets; skip link; collapsed tooltips on focus; drawer focus
  trap/Escape; every page opened from the sidebar and the bottom
  navigation; dashboard links (cards, job details and back, interview
  rows, Refresh); no console errors; automated contrast scan: all
  visible dashboard and navigation text meets WCAG AA.
- Screenshots (fake data, outside the repo):
  `/Users/sandeep/AI-Job-Agent-review/phase2a-screenshots-2026-12-15/`
  (`before/`, `after/`, `after/widths/`).

**Known issues after Phase 2A**

1. The older pages still have their own big title and Refresh button,
   duplicating the header; they also keep their old card styles.
   Planned for the page-by-page redesign after review.
2. 5 lint warnings (`set-state-in-effect`) on the older pages.
3. Dev-tool `npm audit` advisories (see above).
4. Page subtitles on the older pages are 4.43:1 on the grey
   background (just under AA); the new header and Dashboard pass.
5. Recharts adds ~117 kB gzipped, loaded only with the Dashboard.
6. The Activity chart counts `date_applied` only; applications without
   a date are reported under the chart, not guessed.

## Phase 2B (2026-12-15): job discovery and AI job analysis redesign

Same branch `phase2-ui-redesign`, local only. Commits: dependency
remediation (vite 8.4.4, source-map-js 1.3.0), discovery layout and
filters, job details and AI analysis, mobile improvements and
verification. Applications, Interviews and Profile were not
redesigned. No scoring, stored score, recommendation, lifecycle or
database change.

**Backend (additive only, no schema change, no new routes)**

- `posting_facts` on every job the frontend lists (saved jobs via
  `describe_job`, live preview, and skipped jobs in the
  Discover & Analyze response): `work_arrangements` (existing
  detector), `employment_type` (Internship from the title, Full-time /
  Part-time from Adzuna's contract fields, else null), `posted_at`
  (valid ISO only), `salary` (only when Adzuna says it is NOT
  predicted; USD), `description_is_partial` (Adzuna gives excerpts).
- New jobs' `search_details` also store Adzuna's `created` date and a
  stated salary (`stated_salary()`); older jobs show these as unknown.
- Skipped jobs in `/jobs/live-discover-and-save` now carry
  `preference_fit` and `posting_facts`.
- 5 new tests in `test_job_preferences.py` (unknown stays unknown,
  estimated salaries dropped, API returns the facts, no AI prompts).

**Discover page** (`pages/DiscoverJobsPage.jsx`,
`components/discover/`, `discovery.js`, `styles/discover.css`)

- From 1200px: master-detail, list ~38% / details ~62%, each pane
  scrolls on its own (the page does not). Below 1200px (tablets,
  1024px laptops with the sidebar open, phones): list, then a
  dedicated details view with "Back to results"; focus moves into
  the details and back to the same row; the list scroll position is
  kept. The page's own title and Refresh were removed (the shared
  header has them).
- Summary card: compact preference chips (first 4 + "+N more",
  expandable, Edit link); Preview Live Jobs ("Job search only · no
  AI") and Discover & Analyze ("Uses AI credits · one analysis per new
  job"); progress text without percentages; errors with Try again;
  run summary from the real response (checked / saved / skipped,
  duplicates, changed descriptions, preference skips, AI failures).
- Tabs with counts: Recommended (Discovered + Review), Live Results,
  Skipped (with each job's reason; duplicates link to the saved
  analysis).
- Toolbar: search (title, company, location; every word must match),
  Filters (drawer on desktop, bottom sheet on phones: location,
  arrangement, employment type, minimum match, status, preference
  compatibility, required skills - each offered only when the jobs
  have that information), sort (highest / lowest match, newest posted
  only when dates exist, recently found, company, search order),
  results count, removable chips, Clear filters. Default: highest
  match. A job missing a fact is excluded only while that filter is
  on. Searching, filtering, sorting and selecting never call the API.
- List rows: initials (no external logos), title, company, location /
  arrangement / type / age, match %, status, conflicts, up to 3
  skills.
- State (tab, filters, sort, selection, live results, scroll) is kept
  in memory while visiting other pages (`discoveryStore.js`); a reload
  starts fresh.

**Job details panel** (`JobDetailsPanel.jsx`, also used by
`JobDetailsPage.jsx`)

- Header facts (salary only when stated by the employer, posting
  date, source), View Original Job, Save to Applications.
- Match ring (`role=img`, labels Excellent 90+, Strong 75+, Moderate
  60+, Lower, Not analyzed - visual only), analysis date and model,
  outdated / unknown-age / score-only notices kept, reanalyze button
  (Get Full Analysis / Update Analysis / Reanalyze Job) marked "Uses
  AI credits".
- Score bars /40 /25 /15 /10 /10 (schema in `ai_service.py`); a part
  that was not saved says so. Skills: matching (green), missing
  (amber); an unavailable analysis says "not available", never "no
  missing skills".
- AI Insights (recommendation, strengths, areas to improve,
  suggestions, why this score), Preference Compatibility (Matches /
  Conflicts / Not confirmed, reasons on demand), description in
  paragraphs and lists, collapsed when long, excerpt notice for Adzuna.
- Opening a job only reads `GET /discovered-jobs/{id}`; the panel is
  remounted per job and ignores responses for another job
  (`acceptsResponse`), so quick selection never shows the wrong job.
- Saving creates a Saved application with no applied date; then
  "Saved to Applications" + View Application, counts update, 409 shows
  "Already in Applications". Opened from Applications: no save button.
- Back from details returns to the Dashboard / Applications at the
  same scroll position and (Applications) the same status filter.

**Results**

- Frontend tests: 221 passed (new `discover.test.js`, 42 tests).
- Backend tests: 606 passed. Lint: 0 errors, 3 warnings (older
  `set-state-in-effect` on Profile, Interviews, Applications).
  Build passes. `npm audit`: 0 vulnerabilities.
- Browser checks (temporary copy, synthetic data, fake AI and job
  board, isolated databases): 76 desktop checks and 38 mobile /
  width / scenario checks, all passing - search, filter combinations,
  sorts, empty results, missing information, score-only, outdated,
  keyboard (list arrows, tabs, drawer focus trap), slow older response
  never shown, save + duplicate refusal, Saved with no applied date,
  live preview, Discover & Analyze summary and Skipped tab, job-board
  outage + retry, backend offline + retry, loading skeletons, Dashboard
  and Applications round trips, 120 jobs, 375-1920px without
  horizontal overflow, 44px touch targets, WCAG AA contrast, no
  console errors. Browsing, searching, filtering and opening jobs made
  zero AI calls (prompt log).
- Screenshots (synthetic data, outside the repo):
  `/Users/sandeep/AI-Job-Agent-review/phase2b-screenshots-2026-12-15/`
  (`before/`, `after/`, README.txt).

**Known issues after Phase 2B**

1. Posting date and salary exist only for jobs found after this
   change (older rows did not store them); "Newest posted" sorts
   undated jobs last.
2. Adzuna descriptions are excerpts; the panel says so and links to
   the original. Required-skills filtering uses the AI-identified
   skills, so it only covers analyzed jobs.
3. `components/PreferenceFit.jsx` is no longer used by any page (kept
   with its tests; can be removed in cleanup).
4. Discover state is in memory only; a browser reload resets it.
5. Applications, Interviews and Profile still use the older styles.



## Phase 3C.1 (2026-12-17): job understanding completion, evaluation expansion, reliability

The user approved Phase 3C and asked for the parts of its original
specification that the 3C report had not covered. Details, figures and
caveats are in `docs/PHASE3C1_JOB_UNDERSTANDING.md`.

Steps (local commits `429f38e` … `1b18d7e`):

- [x] 1. Backup bundle `…20261217-182940.after-phase3c.bundle`, verified
  by a restore.
- [x] 2. Audit of the 3C specification against the code (doc §1).
- [x] 3. Hand-labelled dev and held-out data. The held-out split was
  frozen before any rule; same author, so it is not an independent
  evaluation.
- [x] 4. Evaluator; the unchanged 3C code was measured on the new data
  first.
- [x] 5. Catalog: 132 skills, 93 aliases, 11 categories, directional
  relationships, versions, ambiguous names.
- [x] 6. Posting reader (`services/job_understanding.py`, rules `3c1.2`):
  - classes, logic and alternatives;
  - experience, education, employment, location, pay and eligibility;
  - conflicts;
  - exact evidence.
- [x] 7. First held-out run recorded as-is; general fixes followed.
- [x] 8. Legacy matcher: one credit per skill. Tie-aware ranking metrics
  and the ranking investigation (C9).
- [x] 9. Performance: one shared capped text, input limits, a benchmark.
- [x] 10. UI: the fuller "What the posting asks for", with screenshots at
  desktop and phone widths.
- [x] 11. Regression: backend 1320 passed, frontend 428 passed, lint
  clean, build OK, every evaluation unchanged or explained.
- [x] 12. Docs: this section, the 3C.1 doc, the baseline doc §12,
  TESTING and the evaluation README.

Rules kept:
- no database change, no AI calls, no network;
- no score, ranking or status change in the app;
- the deprecated endpoints are kept with their protections.

## Phase 3D (2026-12-17): resume understanding, candidate evidence, experience intelligence

The user approved Phase 3C.1 and asked for Phase 3D. Details, figures and
caveats are in:
- `docs/PHASE3D_RESUME_UNDERSTANDING.md`;
- `docs/PHASE3D_CANDIDATE_EVIDENCE.md`;
- `docs/PHASE3D_EVALUATION.md`.

Steps (local commits `745cf22` … the docs commit):

- [x] 1. Backup bundle `…20261217-204317.after-phase3c1.bundle` (head
  `9cdb37c`), verified.
- [x] 2. Audit: the old extractors measured on the new data first.
- [x] 3. Dataset: 20 dev and 12 frozen held-out synthetic resumes, focused
  cases and 18 generated PDFs. Same author as the rules, so this is not
  an independent evaluation.
- [x] 4. Reading (rules `3d.4`):
  - sections, records, experience kinds, projects, education and
    certifications;
  - dates as written and durations without double counting;
  - skill evidence with exact quotes; stuffing signals with neutral
    wording;
  - PDF columns, headers and footers.
- [x] 5. First held-out run recorded as-is (3d.1); general fixes after
  it (3d.2); 3d.3 from the browser review; 3d.4 (accented field names)
  while writing tests.
- [x] 6. Evidence view, review choices (`evidence_review` column),
  "Add to profile", and the structured first upload and re-upload.
- [x] 7. UI: a "Resume understanding" sub-section, lazy-loaded, desktop
  and mobile, with 20 screenshot views.
- [x] 8. Offline ranking experiment (C9 and keyword-only skills). No
  change to the app's matching.
- [x] 9. Benchmark, read-once test, log privacy test, privacy matrix.
- [x] 10. Regression:
  - backend 1414 passed, frontend 444 passed;
  - lint clean, build OK;
  - every evaluation reproduced or explained.
- [x] 11. Docs: the three 3D docs, plus the plan, privacy, testing,
  migrations and baseline docs. The "3B without C9" figures were
  corrected.

Rules kept:
- no AI calls, no network, no OCR;
- no change to the main matching engine, weights, scores or statuses;
- no proficiency levels, percentages or invented years;
- manual facts are never replaced.

## Phase 3E (2026-12-18): personalized job matching, evidence-based recommendations, ranking

The user approved Phase 3D and asked for Phase 3E. Details, figures and
caveats are in:
- `docs/PHASE3E_MATCHING_ENGINE.md` (it includes the audit of the
  previous workflow);
- `docs/PHASE3E_RANKING_POLICY.md`;
- `docs/PHASE3E_EVALUATION.md`.

Steps (local commits `be3fd50` … the docs commit):

- [x] 1. Backup bundle `…20261217-224346.after-phase3d.bundle` (head
  `4e7bbd0`), verified, and restored to an identical tree.
- [x] 2. Audit of discovery, statuses, tabs, Dashboard, details and
  preferences before 3E (engine doc §1).
- [x] 3. Dataset: 20 synthetic candidates (14 dev, 6 held-out), 80 jobs,
  1,600 graded pairs and 42 preference expectations. All were frozen
  before any rule. Same author as the rules, so this is not an
  independent evaluation.
- [x] 4. Engine, rules `3e.1`:
  - requirement units and groups;
  - evidence kinds, with ignore-one-item and leave-out-a-skill (both
    reversible);
  - years, level and education with no inference;
  - career areas, where the career changer's choice wins;
  - all nine preferences, location without geocoding, eligibility
    quoted only;
  - labels, and a lexicographic order (policy `3e.1`).
- [x] 5. First held-out run recorded once (`931f450`) and pinned. Later
  engine changes reproduce it exactly.
- [x] 6. API:
  - `local_match` on every saved-job view;
  - discovery saves jobs with no AI request;
  - Dashboard top jobs come from the local match;
  - `matching_exclusions` (schema 10).
- [x] 7. UI:
  - labels and facts on cards;
  - "How this job matches your profile", with expandable requirements;
  - filters with counts;
  - AI analysis optional, with a consent dialog;
  - ignore and exclude in Resume understanding;
  - Discover, job details and preparation lazy-loaded (main chunk
    390.8 kB, no warning).
- [x] 8. Benchmark: 44 to 1,000 jobs, cold and warm, through the API.
- [x] 9. Screenshots: 30 views, desktop and mobile, with a gallery
  (`~/AI-Job-Agent-review/phase3e-screenshots-2026-12-17-2338/`).
- [x] 10. Regression:
  - backend 1495 passed, frontend 459 passed;
  - lint clean, build OK with no size warning;
  - `phase3e --check`, `run_baseline --check` and the 3C.1 evaluation
    unchanged.
- [x] 11. Docs: the three 3E docs, plus the plan, privacy, testing,
  migrations, preferences and evaluation README.

Rules kept:
- no AI or job-provider requests, no new AI explanation generation;
- no weights, totals or percentages;
- no inferred years, proficiency, residency, citizenship or visa needs;
- statuses and materials are never changed by a recommendation;
- the real database was never opened.

Phase 3F followed after approval (next section).

## Phase 3F (2026-12-18): AI career insights, job explanations, flexible and strict preferences

The user approved Phase 3E and asked for Phase 3F, plus 12 UI corrections
from the visual review of the Phase 3E screenshots. Details, figures and
caveats are in:
- `docs/PHASE3F_AI_INSIGHTS.md`
- `docs/PHASE3F_PRIVACY_AND_COST.md`
- `docs/PHASE3F_EVALUATION.md`
- `docs/PHASE3E_RANKING_POLICY.md` §6

Steps (local commits `2ca45f9` … the docs commit; the start was `6dde660`):

- [x] 1. Backup bundle `…20261218-080526.after-phase3e.bundle`, verified,
  and restored to an identical tree. All earlier backups are kept.
- [x] 2. Audit of the AI paths. The old one-step analysis is now off the
  pages, its endpoint is deprecated but kept, and the six writing
  features are unchanged.
- [x] 3. New dataset, frozen before any rule:
  - 15 candidates (FC01-FC10 dev, FC11-FC15 held out) and 60 jobs, graded
    with preference conflicts;
  - 69 mocked insight cases.
- [x] 4. Engine rules `3f.1`:
  - flexible ("Prefer") and strict ("Only show these") modes per
    preference; excluded keywords exclude or warn;
  - ranking policy D4, where each flexible conflict is one step down;
  - unknowns are never filtered, and filtered jobs are kept and one click
    away.
- [x] 5. Free local explanation and guidance: two dimensions, counts
  explained, gaps, projects, resume emphasis, interview topics marked
  when already practised, next steps.
- [x] 6. Local trends (`POST /job-trends`, lazy drawer).
- [x] 7. Optional AI career insights:
  - one confirmed request, never retried;
  - structured facts with request-scoped ids;
  - server checks;
  - saved with fingerprints, and outdated with reasons.
- [x] 8. UI corrections 1-12 from the 3E review (table in
  `PHASE3F_AI_INSIGHTS.md` §7).
- [x] 9. Evaluation: D4 was chosen by a rule disclosed in the docs; held
  out D4 0.904 vs A 0.884; mocked insight checks 100% on templated cases
  and 12 of 14 probes.
- [x] 10. Benchmark at 100 and 1,000 jobs: within noise of 3E.
- [x] 11. Screenshots: 28 views, desktop and phone, a gallery, before and
  after pairs, and a top10 folder
  (`~/AI-Job-Agent-review/phase3f-screenshots-2026-12-18-0909/`).
- [x] 12. Regression and docs (figures in the final report).

Known limitations and open items for Phase 3G:

- Career changer FC09 regressed under D4 (−0.154 nDCG@10), because years
  of experience cannot be confirmed from non-technical work.
- D2 and D5 did better on held-out. Compare them on a fresh set, not by
  switching now.
- The insight checks were tested only on templated, mocked answers from
  the same author. Two soft-praise phrasings get through. No real model
  was evaluated.
- The other six AI features still use the SDK's default retries, and
  their timeouts are not mapped to 504.
- The deprecated `POST /discovered-jobs/{id}/reanalyze` and `POST /ai-match`
  (the old one-step prompt) are still served.
  Remove it once its consumers are checked.
- The frontend tests failed for the commits `2733d61` … `a6c772c` (engine
  semantics changed before the UI caught up). They pass from `1ca5d52`
  on.
- The phone layout is checked only in headless-browser screenshots. No
  real device or screen reader was used.

Phase 3G followed after approval (next section).

## Phase 3G (2026-12-19): reliability, evidence accuracy and final Phase 3 review

The user approved Phase 3F and asked for Phase 3G (spec
`~/Downloads/Phase3G-Claude-Code.txt`). Details, figures and caveats are
in:
- `docs/PHASE3G_RELIABILITY.md`
- `docs/PHASE3G_EVALUATION.md`
- `docs/PRIVACY.md` ("Feature-specific limits (Phase 3G)")

Steps (local commits `670a99e` … the docs commit; the start was `c572683`):

- [x] 1. Backup bundle `…20261218-234830.before-phase3g.bundle`, verified
  and restored to identical tips and trees (fsck clean).
  - **Correction:** the 3F report said a 3F bundle had been verified.
    The last bundle before 3G was in fact the after-3E bundle (`6dde660`).
- [x] 2. Frozen before any 3G rule or comparison (`670a99e`):
  - a fresh ranking set of 12 × 46, split by candidate;
  - the selection rule;
  - 52 claim probes.
  - 36 fresh probes were frozen later (`7c8469e`), before their first run.
- [x] 3. Spending (`7edf80f`):
  - one client with `max_retries=0` and bounded timeouts;
  - 504 on timeout, and billing may be unknown;
  - `confirm=true` on every paid endpoint (deprecated ones included);
  - 409 on duplicates;
  - the insights consent key, and late replies guarded.
- [x] 4. Display (`d4b44ec`): one reading of requirement groups everywhere.
  - Northwind: 2 of 3 matched through Python and Flask; 3 required with
    5 technologies; 2 preferred.
  - Mode-aware preference notes.
  - The step-based ranking note.
  - Trends: mandatory vs option, and the scope.
- [x] 5. Evidence and privacy (`9a6f557`):
  - claims checked word by word, with app-written evidence lines for
    statements about the candidate;
  - rejected words not stored;
  - SDK debug logs silenced;
  - `secure_delete`;
  - serialized payload tests.
- [x] 6. Ranking (`0b5338e`, `9e18c60`, `93d24ae`, `14df70e`):
  - transferable experience (FC09 0.778 → 1.0) and eight catalog skills
    (FC05 → 1.0, GC07 0.098 → 0.923);
  - D4 stays (D2/D5 below the rule);
  - held-out once: D4 0.847, D2 0.796, D5 0.795, A 0.753.
- [x] 7. Timing (`bd2ac4d`): within a few percent of 3F, except the trends
  API at 1,000 jobs (18 → 28 ms).
- [x] 8. Browser review (`08194ff` fixed one contrast miss, 4.37:1):
  - all scenarios, desktop and phone;
  - 320 px and 200% zoom;
  - `~/AI-Job-Agent-review/phase3g-screenshots-2026-12-19-0055/`.
- [x] 9. Docs, final bundle and `~/AI-Job-Agent-review/PHASE3G_FINAL_REPORT.txt`.

Open decisions and known limitations:

- **Deprecated endpoints** (`/discovered-jobs/{id}/reanalyze`, `/ai-match`,
  the old interview-prep POST) are still served, now behind
  `confirm=true`. Removing them needs approval.
- **Legacy callers** that do not send `confirm=true` now get 400 and spend
  nothing (compatibility impact).
- **Exclusions apply to insights only.** The cover letter and the other
  writing features still send the resume text, which may contain an
  excluded skill or an ignored line.
- **The claim checks are mocked and from the same author.**
  - On fresh wording, the free-text checks missed 11 of 24, which is why
    templates are used.
  - Templates also replace valid wording (3 of 12 fresh).
  - No real model was evaluated.
- **Weak ranking spots**, not fixed:
  - GC06: the career area is inferred from a role title;
  - GC10: no administrative career area, and "customer service" is not a
    skill;
  - GC12: content-marketing postings name no recognised skill.
- **Older detection sets** now report correct mentions of the new skills
  as "extra", because their labels predate the catalog entries. The
  labels were not changed.
- **Not tested** on real phones, with a screen reader, or in a second
  browser (Safari automation needs a setting).


## Phase 3G.1 (2026-12-19): hardening, AI privacy, career coverage, UI refinement

The user approved Phase 3G and asked for Phase 3G.1 only (no Phase 4).
Details, figures and caveats are in:
- `docs/PHASE3G1_EVALUATION.md` (dev attempts, decision, held-out, probes)
- `docs/PRIVACY.md` ("One privacy preparation for every AI feature")
- `docs/PHASE3G1_REAL_MODEL_PLAN.md` (a proposal; nothing paid was run)
- `docs/PHASE3G1_ACCESSIBILITY_CHECKLIST.md`

Steps (local commits `f0e8a98` … the docs commit; the start was `248a5f9`):

- [x] 1. Backup bundle `…20261219-080128.before-phase3g1.bundle`.
- [x] 2. Frozen before any change (`f0e8a98`, `96b6216`, `143be34`):
  30 synthetic candidates x 100 postings in 13 career areas, split by
  candidate; hand grades, requirement labels and skill labels; the written
  decision rule; 48 new claim probes. FC09: 0.778 is correct (0.812 was
  never measured).
- [x] 3. Privacy (`7014831`, `371a62e`): one preparation for every AI
  feature (left-out skills and ignored evidence taken out, checked again,
  nothing sent if it cannot be guaranteed); previews with consent keys;
  saved AI material flagged after a privacy change, never rewritten.
- [x] 4. Retired (410 Gone, nothing read or sent):
  `POST /discovered-jobs/{id}/reanalyze`, `POST /ai-match`, the one-step
  `POST /applications/{id}/interview-prep`. `/match-job` names
  `POST /discovered-jobs` as its successor. **Compatibility:** any outside
  script still calling these gets 410; no outside users are known, but
  that was not assumed - the response names the replacement.
- [x] 5. Matching rules 3g.2 (`a7f80ac`, `29a8b7f`): the catalogue grew
  from 140 to 254 skills (114 added), including office, customer service, marketing, HR, healthcare
  administration, sales and IT support; credentials (CompTIA A+,
  Security+, CISSP, ITIL) only when earned, never from a course - in a
  job or project line too since `5a221f6`; tool ->
  function relations as hints; career area inference with a stated
  confidence; "transferable" alignment; years from an unrelated role only
  with two common skills or work that carries over; "Experience needs
  confirmation" in the list and details.
- [x] 6. Decision on dev data (`1a51b72`): keep (nDCG@10 0.639 -> 0.889, all
  six checks). Held-out once (`422acaa`): 0.669 -> 0.824, but false skill
  matches 3 -> 16 and three candidates drop more than 0.100 - the rule
  would have failed there. Nothing was tuned afterwards.
- [x] 7. Insight checks 3g.2 and priority order (`49b5381`).
- [x] 8. UI: trends table, shorter preference notes, mobile title and
  overview, material state chips, row metadata wrapping, 24 px text
  buttons, left-out skill row alignment.
- [x] 9. Performance (`383df05`): posting cache 2,048 -> 6,144.
- [x] 10. Browser review: `~/AI-Job-Agent-review/phase3g1-screenshots-2026-12-19-1118/`.

Open decisions and known limitations:

- **Held-out errors** (diagnosed, not fixed): "Scheduled interviews"
  credited as Scheduling; IT support years credited to an information
  security requirement; a thin profile drops.
- **SEO heading bug (GC12)**: the fix failed the rule; kept as
  `docs/proposed/phase3g1_bullet_seo_heading_fix.patch`.
- **No output-token cap** is sent to the model; the real-model plan asks for
  one before any paid run.
- **Discover list at 5,000 jobs**: 16 MB payload and about 1 s warm; no
  pagination.
- **Same author** for rules, data, labels and probes; mocked AI only.
- **Not tested** on real phones, with a screen reader, or in Safari or
  Firefox.


## Phase 3G.2 (2026-12-19): final matching corrections and Phase 3 closure

The user approved Phase 3G.1, subject to focused corrections, and asked for
Phase 3G.2 only (no Phase 4). Details are in:
- `docs/PHASE3G2_CORRECTIONS.md`: what changed, the output caps and their
  reasons, the compatibility risk, and the changed assertions;
- `docs/PHASE3G2_EVALUATION.md`: attempts, decision, held-out, and label
  disagreements;
- `~/AI-Job-Agent-review/PHASE3_FINAL_REPORT.txt`: Phase 3A-3G.2 in one
  place;
- `docs/PHASE4_PROPOSAL.md`: a proposal, not started.

Steps (local commits; the start was `d7905e5`):

- [x] 1. Backup `…20261219-142729.before-phase3g2.bundle` (verified).
- [x] 2. Frozen before any change (`3554aa1`): 18 synthetic candidates x
  40 postings for the three Phase 3G.1 held-out failures, hand labels
  (ambiguous skills, months by area), the decision rule (8 checks), and the
  Phase 3G.1 engine's dev results recorded first.
- [x] 3. Output-token caps (`0023a23`): `max_output_tokens` per feature,
  configured on the server only; an answer cut off or stopped early is not
  used, saved or retried.
- [x] 4. Matching rules 3g.3 and the screenshot fixes (`071adba`):
  - the senses of scheduling;
  - vendor aliases;
  - what stated years are of;
  - related-area work transferable, never verified;
  - Strong needs confirmed experience;
  - thin profiles (unknown, not missing; hints);
  - unknowns in kinds;
  - the guidance sentence;
  - one material warning;
  - required and optional AI items;
  - repeated next steps hidden.
- [x] 5. Decision on dev (`bdca215`), with all 8 checks passing: keep.
  - false skill matches 26 -> 0;
  - incorrect experience claims 7 -> 1;
  - skill precision 0.883 -> 1.000, recall 0.850 -> 0.963;
  - nDCG@10 0.855 -> 0.899.
- [x] 6. Held-out, run once:
  - false matches 13 -> 0;
  - incorrect experience 2 -> 0;
  - nDCG@10 0.875 -> 0.873, P@5 0.40 -> 0.45, MRR 0.854 -> 0.885;
  - **RC15 -0.232**, over the dev limit: reported, not tuned.
- [x] 7. Two wording fixes found in the before/after screenshots
  (`3429e51`, `e070666`):
  - time in a role of unclear kind is no longer called time "in this
    area";
  - a single unshown skill is named in the singular.
  Every evaluation reproduces exactly.
- [x] 8. Docs, screenshots
  (`~/AI-Job-Agent-review/phase3g2-screenshots-2026-12-19-1504/`), the
  Phase 3 final report, the Phase 4 proposal, and the final bundle.

Open decisions and known limitations (the four decisions were made at
the Phase 3 closure, see the status at the top):

- **RC15 / HC08** (thin profiles): with no work history, postings asking
  for years are no longer pushed down. *Decided: keep "unknown"; a known
  limitation.*
- **Career areas from job titles only** (RC11/RJ40: a clinic front desk
  is shown as related, not verified).
- **Label disagreements, labels unchanged**: HC20 interview scheduling is
  legitimate; RC01/RJ29 is 35 vs 36 months.
- **Retired endpoints (410)**: external callers have not been ruled out;
  check access logs before removing the routes for good.
- **Output caps** are reasoned estimates; reasoning-token use is
  unmeasured (it needs an approved paid run).
- **SEO heading patch** still a proposal (failed the Phase 3G.1 rule).
- **Same author** for rules, data and labels; mocked AI only; no real
  phones, screen reader, Safari or Firefox.


## Phase 4A (2026-12-20): job discovery architecture and multi-source foundation

Branch `phase2-ui-redesign-sanitized`, local commits only (nothing pushed
or merged). Starting point: `e961229`.

Commits:
- `90278af`: frozen fixtures and the recorded pre-4A behaviour;
- `b8df317`: the provider architecture;
- `c0578b9`: test processes no longer read `.env`;
- `f571632`: the frontend states;
- `c5cb19d`: the benchmark and a validation speed-up;
- then the docs commit.

What was built (details: `docs/PHASE4A_DISCOVERY_ARCHITECTURE.md`):

- **`backend/services/discovery/`:**
  - a `JobProvider` interface;
  - one standard `JobPosting` record (only what the provider states; unknowns stay unknown; nothing inferred; no raw answers);
  - validation of untrusted answers;
  - provider failure kinds with safe messages;
  - an orchestrator with budgets (searches, results, pages, time, answer size, one request at a time per provider, providers in parallel, no retries), cancellation, partial results and independent provider failures;
  - adapters for Adzuna (the same requests as before), the sample jobs, and a fake provider that exists only in tests.
- **`job_discovery_service.py`:** now a thin compatibility layer. The endpoints and their answers are unchanged, except for additive fields: `data_kind`, `providers`, `partial` and `unusable_postings`. A second live search while one runs gets 409 `search_in_progress`.
- **Intentional behaviour changes** (section 7 of the architecture doc, each tested):
  - malformed answers give 502 instead of 500;
  - results without a usable title, or with an unsafe link, are not saved;
  - one posting per provider job id;
  - earlier searches' jobs are kept when a later search fails.
- **No schema change.** `search_details.source_record` sits in the existing JSON column and is left out of the matching fingerprint. All 11 Phase 3 evaluations reproduce exactly.
- **Frontend** (same design):
  - "Discovery incomplete" in the warning style, with the job board's message;
  - a note when results could not be used;
  - sample jobs marked as sample data;
  - source lines for live (not saved), saved and sample jobs;
  - no control for any provider that is not implemented.

Checks at the end:
- backend 2065 passed; frontend 514 passed; lint clean; build without a size warning;
- 11 of 11 evaluations exact;
- the real database unchanged (SHA-256 prefix `ef8938cc34fe9533`).
- **Browser review:** offline, with a scripted fake job board, at 1440, 820, 390 and 320 px. It covered 17 states (loading, errors, empty, partial, sample, live, saved): 192 checks and 68 page audits, all passing. The output is in `~/AI-Job-Agent-review/phase4a-screenshots-2026-12-20-0002/`.
- **Benchmark (100-5,000 jobs, old vs new):**
  - normalization takes about 9 µs more per result (validation);
  - persistence, matching and listing are unchanged;
  - the payload is 6% larger;
  - a pre-existing quadratic duplicate lookup is noted for Phase 4F.

Other docs:
- `docs/PROVIDER_INTEGRATION_GUIDE.md`: how to add an approved provider;
- `docs/PHASE4_FUTURE_PROVIDERS.md`: an offline checklist for Greenhouse, Lever, Ashby, USAJOBS, other APIs and employer feeds. Nothing was contacted and no capability is claimed;
- `docs/SANITIZED_COMMIT_MAP.md`: original to sanitized commit hashes.

Known limitations:
- no cross-source duplicate detection (Phase 4B);
- no pagination or server-side filtering at scale (Phase 4F);
- Adzuna descriptions are snippets;
- the Phase 3 display still labels Adzuna salaries as USD (unchanged assumption);
- no cancel button;
- `retrieved_at` is the first retrieval only;
- the Phase 3 limitations (see the closure decisions at the top).

Phase 4B was then approved and implemented (next section).

## Phase 4B (2026-12-20): duplicate detection, opportunity grouping and source preservation

Branch `phase2-ui-redesign-sanitized`, local commits only (nothing pushed
or merged). Starting point: `4ed9540`. Details:
`docs/PHASE4B_DUPLICATE_DETECTION.md`.

Commits:
- `12fe83e`: the frozen evaluation set, label guide and decision policy (before any rule), and the recorded Phase 4A duplicate behaviour;
- `f791e14`: policy amendment A1 (two clarifications, before any rule ran);
- `350b29c`: the duplicate engine (`backend/services/duplicates/`);
- `a843aaa`: the frozen decision on dev and the single held-out run;
- `8aa1881`: the app integration (upgrade, indexed lookups, sources kept, decisions, applications, trends);
- `7058f3a`: the Phase 4A display corrections A, B and C;
- `3234ced`: the frontend and the dashboard;
- `b0f55d1`: the grouping cache and one lookup connection per Find & Save;
- `1bf6d1e`: fixes found in the browser review (undo kept after a decision, badge, headline count);
- then the benchmark and docs commit.

What it does:
- **Three outcomes.** Confirmed (same provider job id, same stated requisition, same job-specific link, or a corroborated copy from another provider of the same employer) is shown as one card with every source. Possible is shown for the person to decide, never grouped automatically. Distinct stays separate. Title + company + location alone, or the description alone, never confirms.
- **Hard contradictions** keep postings apart: sample vs live, different requisitions, level, season, year, cohort, employment type, specialty, remote region, employer.
- **Sources kept.** A second provider's copy is saved as one more source (Phase 4A dropped it). Every source keeps its row, analysis and match; requirements are never combined. The posting shown follows a fixed order (the person's choice, the one in Applications, the employer's own system, a complete description...).
- **The person decides.** Group as one job, These are different jobs, Separate posting and Show this posting are stored actions, each undoable. Sample and live are never joined, and two applications are never grouped.
- **Integrity.** One application per opportunity (409 shows the existing one). Statuses and notes are never merged. D4 matching and ranking are identical with grouping on or off, and the number of sources never boosts a rank. The dashboard and trends count an opportunity once.
- **Database (additive).** Nine identity columns, six indexes and two decision tables. The upgrade is transactional and idempotent. Groups are computed on read and cached under a fingerprint of their inputs.
- **Corrections to Phase 4A:**
  - A: a run summary with its details folded away;
  - B: the partial-failure sentence, and Retry-After respected with no automatic retry;
  - C: salary shown with only the terms the source stated;
  - D: sample jobs never grouped with live ones;
  - E: gallery print CSS.

Evaluation (synthetic, same author; not independent): held-out precision
0.992 [0.970, 0.998], **recall 0.760 (target 0.85 not met)**, review
coverage 0.994, zero groups across conflicting requisitions or sample and
live. Automatic grouping is on (the gate passed); `JOB_AGENT_AUTOMATIC_GROUPING=0`
switches it off.

Checks at the end:
- backend 2150 passed; frontend 523 passed; lint clean; build without a size warning (index 408.44 kB, the review drawer a 4.7 kB lazy chunk);
- 11 of 11 historical evaluations exact, and the Phase 4B evaluation reproduces;
- the real database unchanged (SHA-256 prefix `ef8938cc34fe9533`).
- **Browser review:** offline, at 1440, 1024, 820, 390 and 320 px and 200% zoom, with fake providers. 296 checks and 138 page audits passed, with no page errors, no outside requests, no AI and no provider request on page load. The output is in `~/AI-Job-Agent-review/phase4b-screenshots-2026-12-20-0847/`.
- **Benchmark:** `docs/PHASE4B_DUPLICATE_DETECTION.md`, section 12.
  - Find & Save again: 3.60 s → 0.49 s at 5,000;
  - lookups indexed;
  - a cold list read costs about 14% more (grouping);
  - a Phase 3 matching-cache cliff above about 8,000 saved jobs predates 4B and is left for Phase 4F.

**Accepted by the owner on 2026-12-20** and pushed to
`origin/phase2-ui-redesign` (`e961229..c6ae6de`, a fast-forward, after a
privacy scan of all 16 outgoing commits). The report's review-coverage
wording was corrected at acceptance: 73 of the 75 missed held-out pairs
are shown as possible duplicates, and 2 are not (coverage 310/312; the
calculation is in `docs/PHASE4B_DUPLICATE_DETECTION.md`, section 3).

Owner decisions at acceptance:

1. **Automatic grouping stays enabled** with the current conservative
   rules (held-out recall 0.76 against a 0.85 target, precision 0.992).
2. **The possible-duplicate review load is accepted temporarily** and is
   a known limitation (about 38% of hard distinct pairs are shown as
   possible). The automatic grouping thresholds are **not** to be
   loosened to reduce it.
3. **Same provider, different job ids**, otherwise similar information:
   both postings are kept (shown as possible duplicates), as implemented.
4. **Remove-source control: deferred** until it can include clear
   confirmation and undo safeguards. Today `database.remove_discovered_job`
   exists, with no UI control.
5. **Salary: the unsupported "a dollar amount over 1,000 is an annual
   salary" assumption is to be removed in Phase 4C.** The original frozen
   evaluations are preserved, and changed results are reported
   separately.
6. **Trends keep their current behaviour** (the posting identity ignores
   location). Location-aware counting is future work.
7. **The improved Phase 4A gallery print layout is kept**, with its
   original backup (`gallery.before-print-css.html`).
8. **Stated salary amounts from all supported providers are to be
   stored in Phase 4C** (the Phase 4A gap in section 13).

Phase 4C was then authorized (next section).

## Phase 4C (2026-12-20): job freshness, availability and stated salary

**Implemented; waiting for the owner's review.** The commits are local
on `phase2-ui-redesign-sanitized` and are not pushed. Phase 4D has not
started.

**Full description:** `docs/PHASE4C_FRESHNESS_AND_SALARY.md`. The policy
is `backend/evaluation/ground_truth/phase4c_freshness_policy.md`, frozen
before any code.

**What it does:**
- **Age:** from the posting date the source states, never from the date
  this app found the job.
  - Cards say "Posted ...". A posting more than 30 UTC calendar days old
    gets an "Older posting" chip.
- **Availability, per source:**
  - **Closed** only on a stated closing date that has passed (a
    date-only date passes at noon UTC the next day), or on a stated
    closed status.
  - **May be closed** only after:
    - more than 14 days unseen;
    - 2 or more exhaustive, complete searches with the same signature,
      on 2 UTC days, that no longer return it;
    - no closing date ahead.
  - **Recently observed:** seen in a search within 14 days.
  - **Unknown** otherwise.
  - These never change availability: failed, partial, rate-limited,
    not-tried or limited searches, searches with different filters,
    runs that end in an error, and previews.
- **Opportunities (4B groups):** closed only when every source is. The
  source behind the statement is named. Each source keeps its own dates.
- **Salary:**
  - every provider's stated amounts are kept, with their wording (the 4A
    gap);
  - "$" keeps its sign with no currency;
  - no ">= 1,000 = per year" and no "k = per year";
  - "per day" is read;
  - nothing is converted;
  - a salary difference across sources is named (periods, currencies,
    amounts, terms stated by one source only).
- **Nothing visits a job link, nothing runs in the background, and no
  AI is used.**

**Storage (additive):**
- tables `discovery_searches` and `posting_observations`, written by
  Find & Save in one transaction;
- no column added, nothing backfilled. Old saved jobs have no "last
  seen" until a search returns them again.

**Clock:** every Phase 4C time comes from `services/clock.py`, so tests
can set it.

**Discover:**
- one chip per card, only for older / may be closed / closed;
- a "Dates and availability" section in the details;
- each source's dates and salary in the sources list;
- Posting date and Availability filters (off by default, with counts and
  chips);
- a time stated with a zone is shown in the reader's time zone, and a
  date alone exactly as written.

**Commits:**
- `63af4cb`: 4B closure decisions;
- `5137a3d`: freeze;
- `b56474a`: backend;
- `d4edccb`: Discover;
- `24983a1`: shorter list rows and the benchmark;
- `0c56ac7`: time zones in the UI;
- `d4d0468`: each source's date said once;
- the docs commit after these.

**Checks:**
- backend 2185 passed (the Phase 4B end was 2150);
- frontend 533 passed (523);
- lint clean; build without a size warning;
- all 12 historical evaluations reproduce;
- the Phase 4C matrix gives 53/53 scenarios and 65/65 checks, and the
  212 variants (run once) 212/212, with zero false closures, invented
  dates or invented salary terms;
- real database unchanged (`ef8938cc34fe9533`).

**Browser review:** offline, 6 widths, with before/after against 4B: 306
of 306 checks and 113 page audits passed. Output:
`~/AI-Job-Agent-review/phase4c-screenshots-2026-12-20-2329/`.

**Benchmark:** `docs/PHASE4C_FRESHNESS_AND_SALARY.md`, section 9. The
list response is 17% larger (warm list 5-16% slower), because each row
carries its freshness. Other paths are within noise.

**Decisions for the owner:** see the final report,
`~/AI-Job-Agent-review/PHASE4C_FINAL_REPORT.txt`.

## Phase 4C.1 (2026-12-21): date consistency and grouped posting accuracy

**Why:** the owner's review of Phase 4C found two display errors.
1. A grouped job's card and details showed the shown source's posting
   date, while its chip and filters used the earliest date across
   sources.
2. "N days ago" was counted in UTC beside a date shown in the reader's
   time zone.

**What changed:** see `docs/PHASE4C_FRESHNESS_AND_SALARY.md`, section 11.
- One posting date per job everywhere: for several sources, the earliest
  any source states, naming that source.
- The details list the earliest date, the shown source's date, and this
  app's dates apart.
- Day counts use the calendar the date is shown in. Only the date is
  shown when the reader's calendar and the frozen UTC rule disagree
  about the 30- or 14-day lines.
- A short, non-committal note when a job was first found before its
  current posting date.
- The cards' "today" moves at the reader's midnight.
- Backend: an additive `text` and `precision` on `earliest_posted`.

**Unchanged:** the frozen policy, the thresholds, the UTC rules behind
chips and filters, the Phase 4C matrix and every historical evaluation.

**Owner decisions recorded at the Phase 4C review (2026-12-21):**
1. A compact saved-job list representation is approved for future
   implementation. Full freshness evidence stays in the details; the
   contract amendment is to be documented and the gain benchmarked,
   without weakening the frozen evaluation.
2. The 14- and 30-day thresholds are kept.
3. The original Phase 3C.1 salary labels stay frozen. A separate,
   versioned salary evaluation for explicitly stated terms is approved.
4. Observation pruning is deferred to Phase 4F.
5. The time-zone-dependent `documents.test.js` is to be fixed in
   Phase 4D.
6. A safe GitHub push is approved after verification (Phase 4C together
   with 4C.1).

## Phase 4D (2026-12-22): source reliability, user controls, performance

**Status:** implemented and waiting for the owner's review; local
commits only. Details, results and decisions:
`docs/PHASE4D_SOURCE_RELIABILITY.md`.

**What changed:**
- **Manage sources** (Discover, beside the trends link): each source's
  facts as counts with units: saved postings, jobs, excerpts, links,
  repeats, possible reposts, posting warnings, dates and availability,
  and searches. There is no score, percentage or ranking. Anything
  unknown says "Not recorded". No link is visited, so none is called
  broken. Opening it reads only `GET /sources`.
- **Hide and show again**, per source, explained before it happens:
  - display only: the source's postings leave Discover, the Dashboard and trends;
  - nothing is deleted, Applications stay whole, and Find & Save still searches the source;
  - a job with another visible source stays visible;
  - "Show all sources" restores everything.
- **New tables:** `source_settings` and `provider_runs` (additive).
- **Compact list:** Discover reads `GET /discovered-jobs?view=compact`
  (contract `compact-1`). The full list (`full-1`) is unchanged.
- **Narrow cards** (below 480 px): the match label sits under the title.
- **`useToday.js`:** one "today" for the cards and the open details. It
  moves at midnight and after sleep or a hidden tab.
- **Availability explanations:** folded after the first sentence.
- **`documents.test.js`** passes in all six time zones.
- **A versioned salary evaluation** (labels 4d.1, dev and held-out). The
  reader is unchanged; its errors are listed for a later decision.

**Unchanged:** Phase 3 D4 ranking, every frozen policy and label set,
every historical evaluation, the Phase 4C list contract and runner, and
the privacy safeguards.

**Not done (later phases):** pagination, pruning and caching (4F);
new providers (4E).

## Phase 4D.1 (2026-12-22): salary accuracy, offline resilience, interface corrections

**Status:** implemented and waiting for the owner's review. Details,
results and disclosures: `docs/PHASE4D1_SALARY_AND_RESILIENCE.md`.

**The owner's Phase 4D decisions (2026-12-22):**
1. **List contract:** `compact-1` is Discover's default list; `full-1` stays
   for compatibility.
2. **Salary:** correct the unsupported salary readings and read more stated
   formats.
3. **Visibility:** source visibility stays separate from provider searching.
   Hiding a source never stops Find & Save searching it.
4. **Offline protection:** add failed-load protection to the Trends and
   Duplicate review drawers. Manage sources got it too.
5. **Later work:** pagination, observation pruning and broader caching stay
   in Phase 4F.
6. **Push:** the GitHub push of 4D and 4D.1 is authorized only if every
   acceptance criterion passes. It uses exactly
   `git push origin refs/heads/phase2-ui-redesign-sanitized:refs/heads/phase2-ui-redesign`:
   no force, no `--all` or `--mirror`, the original unsanitized branch
   never, no merge into main.

**What changed:**
- **The salary reader** (`services/pay_reader.py`, rules 4d1.1, then
  4d1.2). Every amount is one of:
  - this opening's pay (salary, stipend, one-time);
  - supplementary compensation (commission, bonuses, education assistance,
    relocation, allowances, premiums), kept apart;
  - not this job's pay (another role's, future pay, comparisons, tips).

  The four Phase 4D false claims are gone. Results:
  - dev 112/113, precision 1.0, recall 0.99;
  - the held-out set, run once with the frozen 4d1.1 reader: 112/116,
    precision 1.0, recall 0.978;
  - 0 invented currencies or periods.

  The evaluation is synthetic and written by the same author, so it is not
  independent validation.
- **The details** show supplementary amounts under their own names, "Not
  this job's pay" with a reason, and "Commission only". Unknowns are said
  ("currency not stated", "period not stated").
- **Manage sources:** "Link availability: Not checked" replaces "Confirmed
  broken: none".
- **The three Discover drawers** show Close and Try again when their code
  or data cannot load. Nothing retries on its own, and no change is ever
  sent twice.
- **Sort by** wraps inside the list panel at 320 px.

**Owner-visible changes of behaviour:**
- A stipend with no stated period no longer counts as a total (this
  reverses Phase 4C's scenario S14).
- A salary with no stated period says "(period not stated)".

**Unchanged:**
- Phase 3 D4 ranking and matching;
- every frozen policy and label set;
- every original result file (each reproduces with its own code);
- the database schema;
- the privacy safeguards.

**Not done (later phases):** new providers (4E); pagination, pruning and
caching (4F).

## Phase 4D.2 (2026-12-22/23): experience-level accuracy, requirement attribution, matching verification

**Status:** implemented and waiting for the owner's review. Local commits on
`phase2-ui-redesign-sanitized` only: nothing pushed, nothing merged, no
history rewritten. Details, results and disclosures:
`docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md`.

**Why:** the Phase 4D.1 review found "Our senior engineers earn $150,000 a
year" giving *Level: Senior* for a Data Analyst Intern posting. The old
reader took the first level word of any sentence and read every number of
years as the applicant's.

**What changed:**
- `services/experience_reader.py` (new):
  - the job title's level (11 values, from intern to director; a range is no level);
  - a level stated about the opening itself;
  - whose years a sentence states.
- Posting reader rules **4d2.1**:
  - the title first, then a statement about the opening, then the employment type;
  - conflicts recorded, not resolved;
  - required, preferred and "no experience" apart;
  - other people's and the organisation's years kept apart.
- Matching rules **4d2.1**:
  - the same level facts, and where the level comes from in the text;
  - a level conflict the reader recorded is said in the match details, never resolved (text only);
  - weights, formulas, preference rules and the ranking policy (3f.1, D4) unchanged.
  - A department manager ("Office Manager") is shown as a manager but has no matching level, as in 4D.1. Giving it level 5 dropped RC07's nDCG@10 from 0.995 to 0.605. This is a post-freeze deviation from the policy, and it is disclosed.
- "What the posting asks for" shows every level, "from the job title", "2 years preferred, not required", "No experience needed" and "Not clearly stated".

**Results:**
- held-out (111, run once with the frozen reader):
  - level accuracy 0.972 on clear cases;
  - required years precision 0.985, recall 1.0;
  - 0 false seniority, 0 senior roles lost;
  - **1 invented requirement (target 0, missed;** the original reader made the same error).
- original reader on the same set:
  - accuracy 0.491;
  - 16 false seniority, 10 invented years, 20 senior roles lost.
- Ranking:
  - every historical set keeps every order, nDCG@10 and MRR;
  - the 4D.2 set's mean nDCG@10 rose from 0.819 to 0.871.
- Pay readings are identical to 4D.1 on 935 postings.
- Performance against 4D.1: the posting reader +9% on experience-heavy texts (about 0.03 ms a posting); lists +2-3%; dashboard, details and trends +3-4%; Find & Save unchanged; sizes and memory unchanged.
- Same-author synthetic data: not independent validation.

**Rollback:** `git revert e2be15d d6e9b1a 60f0e09 4bc1766` (demonstrated in a clone at the final commit: the before results reproduce byte for byte, and every Phase 3-4D.1 evaluation gives its `2a64a9c` output).

**Next:** the owner's review. No push, no merge, no Phase 4E until asked.

## Phase 4D.2.1 (2026-12-23): alternative qualification accuracy and Phase 4D closure

**Status:** implemented, **not pushed**. The push was authorized only if
every condition passed, and the held-out acceptance criterion failed.
Phase 4D.2 (11 commits) and Phase 4D.2.1 remain local commits on
`phase2-ui-redesign-sanitized`; nothing was merged and no history was
rewritten. Details, results and disclosures:
`docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md`.

**The owner's decisions on the Phase 4D.2 review** (recorded in the
document, section 2):
1. the department-manager exception is kept, as a documented post-freeze change;
2. degree-or-experience alternatives are corrected (this phase);
3. the outdated-insight indicator is accepted, and saved insights are never regenerated automatically;
4. D4's treatment of unknown levels is kept, and the small entry-level drops (K01, K02, K08) go to 4F;
5. the 4D.2 held-out results and their disclosure stay, with a fresh validation set for 4D.2.1;
6. the taxonomy changes over the 3C.1 labels are accepted, with the original labels kept and misses documented;
7. the 4D.2 performance overhead is accepted;
8. a fresh salary evaluation is deferred, and the salary regression coverage kept;
9. a conditional push is authorized (not done: see Status).

**What changed (rules 4d21.1 for the reader, the experience reader and matching):**
- A degree with no level, substitution, combined paths, equivalent and combination paths are alternatives.
- Cumulative requirements and their tails stay required.
- "or a related field" is a field, not a path.
- "and/or" and ungrouped wording are unclear: they need confirmation and give no years.
- "a year of" is one year; "helps" is a preference for years; mentors' years are other people's.
- Matching meets the requirement through either path, counted once:
  - "Met through your qualifying degree." / "Met through your comparable experience.";
  - a gap only when every path is clearly not met;
  - otherwise "More information is needed to verify either qualification path." (never a gap; Strong needs it settled).
- An unrelated degree or one in progress does not qualify; equivalent experience is never decided.
- "Student position", never Internship, for a student assistant.
- The weights, formulas and ranking policy (3f.1, D4) are unchanged.

**Results:**
- Dev (64) and regression (20): clear-alternative accuracy 1.0 (4D.2 code: 0.48 and 0.333), 0 invented years (12 and 5), required years precision and recall 1.0.
- Applicants: dev 60/60 and held-out 60/60, 0 unsupported claims (4D.2 code: 0.633 and 0.65, with 7 and 4 unsupported claims).
- **Held-out postings (64, run once): clear-alternative accuracy 0.56 (target 0.95), 14 invented years** (4D.2 code: 0.28, 21). These are wordings the rules do not know; nothing was tuned afterwards.
- The 4D.2 sets are still at target; the exposed 4D.2 held-out set now reads F072, F045, F069 and F106 correctly.
- Ranking over 112 candidates: no nDCG@10 drop above 0.100. The largest is CE17 −0.053, because JE64 now correctly asks for its 3 years. There were 5 label changes, and the named candidates are unchanged.

**Performance against 4D.2:** lists, details, dashboard and trends +0-4%. The
posting reader is +3-5%, matching on qualification postings +10% (0.04 ms a
job), and Find & Save, sizes and memory are unchanged.

**Rollback:** `git revert d8e70dd 2fcfbec 5821e1a`. This was demonstrated
in a clone: the code is then identical to `a199e85`, and the 4D.2 records
reproduce.

**Next:** the owner's decision. The options are to accept with the
limitation and push, or to authorize a generalisation step measured on a new
validation set. No Phase 4E.

## Phase 4D.2.2 (2026-12-24): qualification generalisation and conservative requirement attribution

**Status:** implemented, **not pushed**, not merged; local commits on
`phase2-ui-redesign-sanitized` after `99ef84b`. The held-out acceptance
criteria were not all met; as the brief asks, this is documented and no
further correction was started. Details, results and disclosures:
`docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md`.

**The owner's decisions** (recorded in the document, section 2): rules
4d21.2; saved AI insights stay marked outdated and are never regenerated;
Strong requires alternatives to be resolved; an unresolved alternative needs
information, never an unsupported gap; the 4D.2.1 performance overhead is
accepted; the department-manager exception and unknown-level handling stay;
the D4 formulas and weights stay.

**What changed (rules 4d21.2 for the reader, the experience reader and matching):**
- `services/qualification_reader.py`: a compositional, deterministic reader:
  - normalisation with exact offsets;
  - clause units;
  - degree, years and owner entities;
  - relations: or-paths with conjuncts split for A AND (B OR C), substitution, conditions, questions, lead "Or" / "Alternatively", lists of paths;
  - validation: and/or, year-for-year and ungrouped wording are unclear;
  - a conservative fallback: an unread relation is unresolved and never gives unconditional years.
- Wider preferred and no-experience cue families. "Training is provided" alone never waives stated years.
- More framings of other people's and the organisation's years.
- Matching:
  - one explanation, "Experience is an alternative to the degree. There is no separate mandatory experience requirement.";
  - M1: a degree in progress meets a degree path only for an internship that does not ask for a completed degree, or with accepted enrolment;
  - unresolved statements need confirmation from the employer.
- Display: "Education or experience" (was "Degree or experience"). No Experience row contradicts it on any screen.
- Weights, formulas and the ranking policy (3f.1, D4) are unchanged.

**Results:**
- Dev (109), regression (75: the owner's examples and the 20 exposed 4D.2.1 misses) and the 4D.2.1 dev set: clear alternatives 1.0, required years precision and recall 1.0, 0 invented, 0 preferred made mandatory (the 4d21.1 code: 0.474 and 0.393).
- End-to-end dev (300): 0.917 (was 0.703), 0 false gaps (40), 0 false experience requirements (90), 1 unsupported claim (a frozen label disagreement, not relabelled).
- **Held-out (run once):**
  - clear alternatives 0.95 (target met; the 4d21.1 code: 0.417);
  - required-years precision 0.882 (target 0.98; 0.397);
  - recall 1.0;
  - 2 preferred made mandatory (3);
  - 4 invented years (33);
  - e2e 0.887 (0.703), 0 false gaps (42), 0 false experience requirements (110), 3 unsupported claims (4).
- Ranking over 112 candidates: no nDCG@10 drop above 0.100. All changes come from posting J40 ("2+ years" now read). The named candidates and CE17 are unchanged.
- Explanations (post-hoc diagnostic): 600/600 internally consistent (the 4d21.1 code: 270/600).

**Performance against 4D.2.1:**
- the posting reader +33-47%, matching +24-32%;
- cold lists +11-15%, dashboard +15-18%;
- warm views +14-22% from 10,000 postings;
- Find & Save +5%;
- sizes and memory unchanged.
- This is larger than the overhead accepted for 4D.2.1. A pre-check in the reader is recommended (not made after the freeze).

**Rollback:** see the document, section 12.

**Next:** the owner's review. No Phase 4E, and no automatic next correction.


## Phase 4D.2.3 (2026-12-24): qualification accuracy, safety and performance finalisation

**Status:** implemented, **not pushed**, not merged; local commits on
`phase2-ui-redesign-sanitized` after `af499b9` (`80728df` design, `617653a`
rules, `dbc0fe9` performance, `ea6c97a` freeze, `50268d4` held-out, then
records and documents). Held-out and performance targets were partly missed;
as the brief asks, this is documented, no correction was made after the
held-out run, and a safe continuation is recommended. Details:
`docs/PHASE4D23_QUALIFICATION_FINALIZATION.md`.

**What changed (reader, experience reader and matching 4d21.3; career areas 3g.3):**
- R1: years are required only with positive evidence (requirements section, obligation, years-first or label-first framing, a list item joined to another requirement). Soft wording makes them preferred. Anything else is "unconfirmed": shown as needing confirmation, never required, never a gap.
- R2: negated requirement words make experience optional.
- R3: company history and other people's years are not the applicant's.
- R4: a parenthetical with years is its own alternative.
- R5: fields from level-less degrees.
- R7: more substitutions.
- R10: hedged substitutions need confirmation.
- R8: "Completed degree ..." is shown.
- Matching:
  - M6 field rule: another known field is a gap; a related or unknown field needs confirmation;
  - M7: a role naming the job's occupation or kind of work counts when areas are unclear;
  - Strong needs verified required years and degree;
  - a security guard is not cybersecurity.
- The AI insight input carries the same qualification rows as every screen.
- Display: "Completed ...", "Degree", unconfirmed years.
- Performance with byte-identical output (2,722 postings compared with the rules-only commit): exact pre-checks, a per-posting years memo, clause spans kept per text, one union search for the relation cues.
- `test_application_lifecycle.py` uses a fixed clock (no midnight sensitivity).
- Weights, formulas and the ranking policy (3f.1, D4) are unchanged.

**Results:**
- Dev postings: every target 1.0.
- E2E dev (420): 0.926 (4d21.2: 0.693), 0 unsupported claims (20), 0 false gaps (26), 0 unsupported Strong (4), completed shown 42/42.
- Experience-only applicants: 30/30 dev, 29/30 on the exposed set (was 13/30).
- **Held-out (run once):**

  | Measure (target) | 4d21.3 | 4d21.2 code |
  |---|---|---|
  | T1 clear alternatives (≥ 0.95) | 0.936 | 0.808 |
  | T2 required-years precision (≥ 0.98) | 0.923 | 0.561 |
  | T3 recall (≥ 0.95) | 0.889 | 0.852 |
  | T4 invented years (0) | 2 | 18 |
  | T5 preferred made mandatory (0) | 0 (met) | 9 |
  | T6 unsupported claims (0) | 5 | 6 |
  | T7 false gaps (0) | 8 | 41 |
  | T8 unsupported Strong (0) | 1 | 1 |
- Ranking: no nDCG@10 drop above 0.100 (T9 met); 9 label changes, all explained.

**Performance against 4D.2.1 (targets):**
- met: Find & Save 0% (≤ 5%);
- borderline: lists +3–5% (≤ 5%);
- missed:
  - dashboard +6% (≤ 5%);
  - reader +33% on qualification texts, +16% on experience texts (≤ 10%);
  - matching +34% on qualification postings, +12% on experience postings (≤ 10%);
- memory and sizes unchanged.
- Against 4D.2.2, the dashboard, lists and warm views lost about two thirds of their overhead, and the reader about a third. Matching did not improve.

**Rollback:** see the document, section 13.

**Next:** the owner's review and decision (section 16 of the document). No Phase 4E, and no automatic next correction.

## Phase 4D.2.4 (2026-12-25): qualification safety finalisation and Phase 4D closure review

**Status:** implemented, **not pushed**, not merged; local commits on
`phase2-ui-redesign-sanitized` after `3c8dbd3` (`bdd5958` design, `5119404`
rules, `02269d8` freeze, `0881f70` held-out, `391dd7e` record pins and
benchmark, then documents). The owner chose option 2 of the 4D.2.3 report and
approved changing M7. Held-out targets T1-T7 were missed; as the brief asks,
this is documented, no rule changed after the held-out run, and a containment
step is proposed. Details: `docs/PHASE4D24_QUALIFICATION_SAFETY.md`.

**What changed (reader, experience reader and matching 4d21.4; career areas 3g.4; labels 4d24.1):**
- M7 (changed with the owner's approval): a role is verified experience only with evidence about the occupation or the work (its title, its own duty lines, or the same occupation within a broad area, `career_areas.OCCUPATIONS`). Otherwise "Related experience — needs confirmation.": never verified, never a gap by itself, never Strong. Pharmacy Cashier ≠ Medical Assistant, Warehouse Clerk ≠ Logistics Planner, IT Support ≠ Cybersecurity Analyst, a Security Guard is never cybersecurity.
- Other recognised work outside every career area (food service, trades, personal care, cleaning, driving, protective, grounds, craft); volunteer work is related, never ignored; an unreadable resume work history is never shown as missing years.
- R11 fields named around the degree; M8 an unread discipline is never met by the level alone; more field families.
- R12-R17: "Not degreed? Then ...", "Degree / N years" (unclear), waivers, "an equivalent combination", "N years plus a degree or comparable experience", a wider conservative fallback.
- Display: "Degree in IT" (acronyms per word, capitals kept).
- Weights, formulas and the ranking policy (3f.1, D4) are unchanged. No schema change.

**Results:**
- Development and every earlier set: T1-T5 1.0 on postings; e2e 0 claims, 0 false gaps, 0 unsupported Strong (one reported label-rule difference on the exposed 4D.2.3 set, EZ08-09). E2E dev (576): 0.938 (4d21.3: 0.722).
- **Held-out (run once; the same sets with the 4D.2.3 code in brackets):** clear alternatives 0.840 (0.707), precision 0.765 (0.657), recall 0.929 (0.821), invented years 8 (12), preferred made mandatory 2 (2), claims 4 (19), false gaps 30 (82), unsupported Strong 0 (0), false experience requirements 54 (108), decision accuracy 0.783 (0.616). The false gaps are on three postings with wordings the reader does not know; the claims are EW22 (an unread "X degree") and EW12-09 (a generic duty word).
- Ranking: no nDCG@10 drop above 0.100 (T9 met); 1 order change (HC25), 3 labels lower for related experience.
- Found in the browser review after the freeze (not fixed): two-sentence degree-or-experience alternatives lose the degree's level and field, so a degree in another field is shown as meeting the degree path.

**Performance:** within +2.4% of 4D.2.3 on every measure at 1,000 to 20,000 saved postings (target <= 5%: met); memory and sizes unchanged. Against 4D.2.1 the 4D.2.3 overheads remain (reader and matching about +35% on qualification postings, dashboard +6%). Phase 4F backlog (not implemented): `docs/PHASE4F_PERFORMANCE_BACKLOG.md`.

**Phase 4D closure:** section 15 of the document: close the open-ended qualification work at 4d21.4; before any release, a small structural containment step (what the reader cannot place needs confirmation); independent validation on anonymised real postings. **Phase 4E readiness:** section 16.

**Rollback:** see the document, section 13.

**Next:** the owner's review and decision. No Phase 4E, and no automatic next correction.

## Phase 4D FINAL (2026-12-25): qualification safety containment and Phase 4D closure

**Status:** implemented, **not pushed**, not merged; local commits on
`phase2-ui-redesign-sanitized` after `89a3a62`:
- `d5f6051` design, frozen first;
- `f83bf6c` safeguards;
- `98e1a83` display;
- `88a200a` freeze;
- `f11abad` challenge run;
- `7b638db` pins;
- `ec55b27` benchmark;
- then documents.

The owner kept 4D.2.4 as the foundation, approved safeguards (a)-(e), stopped
vocabulary expansion and deferred performance to 4F. Details:
`docs/PHASE4D_FINAL_CONTAINMENT.md`; closure:
`~/AI-Job-Agent-review/PHASE4D_CLOSURE_REPORT.txt`.

**What changed (rules 4d21.5; career areas 3g.4, labels 4d24.1, weights unchanged; no schema change):**
- A: an alternative's degree takes its level and field only from the adjacent sentence of the same qualification; an any-degree path is met only when the stated degree is (screenshot 9 fixed).
- B: an education requirement that cannot be read is kept with its wording: never met, never a gap, never Strong (EW22).
- C: a duty line counts only when it describes the activity, not its object ("Booked private events" is not event planning, EW12-09); otherwise related experience.
- D: a degree and years whose relation the posting does not place: met when both readings are met, a gap when neither is, otherwise needs confirmation; years never mandatory (EW02, EW11, EW28).
- E: descriptive years ("would strengthen your application", "is expected") are not mandatory.
- Display: "Related experience — needs confirmation" said once; field capitals kept.

**Results:**
- Development and earlier sets: identical to 4D.2.4 (T1-T8 met).
- Exposed 4D.2.4 sets (regression): claims 4 -> 0, false gaps 30 -> 0, invented years 8 -> 0, precision 0.765 -> 1.0, recall 0.929 unchanged, coverage 0.768 -> 0.695.
- **Challenge (run once; same author; 89a3a62 in brackets):** T1-T7 missed, T8 met. Claims 1 (14), false gaps 17 (32), invented years 5 (10), preferred-as-required 2 (4), recall 0.846 (0.923), decision accuracy 0.710 (0.675).
- Remaining claim class: noun-activity duty lines (XE07-09). Proposed fallback F1, not implemented: duty lines alone never verify.
- Ranking: 0 order, label or gap changes; 399 texts differ in field capitals only. Performance: within +5.0% of 4D.2.4.

**Next:** the owner's review and decision (accept 4d21.5, with or without F1; push or not; Greenhouse terms for 4E). No Phase 4E, and no automatic next correction.

## Phase 4D release preparation (2026-12-25): F1, temporary-folder cleanup, Phase 4D closure

**Status:** done; local commits on `phase2-ui-redesign-sanitized` after `65f5739`:
- `69fe44f` F1;
- `18e2e1c` F1 records;
- `e4f4b1e` temporary-folder cleanup;
- `ba0b0b5` the keep flag;
- `169fd72` benchmark;
- then documents.

The push was conditionally authorised (section 16 of the document). Not merged.
Details: `docs/PHASE4D_RELEASE_PREPARATION.md`.

**Owner decisions:**
1. keep 65f5739 as the foundation;
2. approve F1;
3. fix the temporary-directory leak;
4. accept the documented accuracy limitations;
5. close Phase 4D after verification;
6. conditional push;
7. no merge into main;
8. no Phase 4E.

**What changed:**
- **F1 (matching rules 4d21.6; reader 4d21.5, career areas 3g.4, labels 4d24.1, weights, formulas and ranking policy unchanged; no schema change):**
  - a role whose duty lines describe the work, but whose title or occupation does not, is related experience: status `transferable`, needs confirmation, "Related experience — needs confirmation.";
  - on a degree-or-experience requirement its path is "related", never "met";
  - for years of a skill, the unknown result names it as related experience;
  - a matching title or the same occupation still verifies, with enough documented time; time in a role is never time using a skill.
- **Temporary folders:** `backend/evaluation/tempdirs.py`, used by 16 scripts (18 `mkdtemp` calls).
  - Each folder is removed by the process that made it: at exit, after an exception, after Ctrl-C, and on SIGTERM or SIGHUP.
  - It never removes other folders. SIGKILL cannot be handled.
  - `JOB_AGENT_KEEP_TEMP=1` keeps the folders.
  - The test suite left 25 folders per run; now none.

**Results:**
- XE07-09 is no longer a claim. The four 4D.2.4 claims and the 30 false gaps stay fixed.
- 0 unsupported claims and 0 unsupported Strong on every set. No new false gap or false experience requirement. Every development target still met.
- Cost: 39 legitimate comparable-duties results need confirmation. e2e_dev decision accuracy 0.938 -> 0.911, coverage 0.912 -> 0.875.
- Ranking: 0 order, label, gap or nDCG@10 changes; 6 experience texts.
- Performance within +2.8% of 65f5739; memory and sizes unchanged.
- Remaining false gaps: 17 on the challenge set and 1 on the exposed 4D.2.3 set (EZ08-09), unchanged.

**Phase 4D:** closed (section 17 of the document). **Phase 4E:** may begin only when the owner instructs it; nothing was started.

**Rollback:** `git revert 18e2e1c 69fe44f` (F1); `git revert ba0b0b5 e4f4b1e` (cleanup).
