# Phase 3G — reliability, evidence accuracy and display consistency

Phase 3G corrected the findings of the Phase 3F review. The ranking
evaluation, the claim probes and the timing are in
`docs/PHASE3G_EVALUATION.md`. The per-feature privacy limits are in
`docs/PRIVACY.md` ("Feature-specific limits (Phase 3G)").

Every result below was measured with mocked AI (a fake client or a mock
HTTP transport), synthetic people and jobs, temporary databases and
outbound network blocked. **Nothing here measures a real model.**

---

## 1. Unintended spending

### Inventory of AI paths

All of them go through one client factory, `ai_service.client_for(feature)`.

| Feature | Endpoint | Confirmation |
| --- | --- | --- |
| Cover letter and tips | `POST /applications/{id}/generate-materials` | `confirm=true` (new in 3G) |
| Cover letter (documents) | `POST /applications/{id}/documents/generate-cover-letter` | `confirm=true` (new) |
| Form answers | `POST /applications/{id}/form-assistance` | `confirm=true` (new) |
| Practice questions | `POST /applications/{id}/interview-questions/generate` | `confirm=true` (new) |
| Thank-you note | `POST /interviews/{round_id}/thank-you/generate` | `confirm=true` (new) |
| Profile summary | `POST /profile/summary/suggest` | `confirm: true` in the body (already in 3F) |
| AI career insights | `POST /discovered-jobs/{id}/career-insights` | `confirm=true` plus the dialog's `consent` key (3G) |
| Old interview preparation (deprecated) | `POST /applications/{id}/interview-prep` | `confirm=true` (new) |
| Old one-step analysis (deprecated) | `POST /discovered-jobs/{id}/reanalyze` | `confirm=true` (new) |
| Old one-step match (deprecated) | `POST /ai-match` | `confirm=true` (new) |

Free actions stay free:
- opening a job or a page;
- reading a saved insight, or reusing a current one (0 requests);
- removing an insight;
- local matching, explanations, guidance and trends.

### What changed

- **No automatic paid retries.** The SDK default (`max_retries=2`) sent a
  429 three times. The mock-transport test proved this with the installed
  openai 3.0.0 on httpx2. Every client now has `max_retries=0`.
- **Bounded timeouts.** Each feature has its own timeout (60–120 s) and
  the connect timeout is 10 s.
- **Distinct errors:**
  - a real upstream timeout is **504 `ai_service_timeout`** and says the
    request may still be billed;
  - other cases have their own codes: `ai_service_not_configured`,
    `ai_credits_exhausted` (quota), `ai_service_busy` (rate limit),
    `ai_service_unavailable`, and `ai_response_invalid` (unusable answer).
- **Deliberate confirmation.** Every paid endpoint answers
  `400 confirmation_required` without `confirm=true`. In the UI every paid
  button opens a dialog first, including the application drawer's
  "Generate cover letter & tips", which had no dialog before. A manual
  retry is a new confirmed action.
- **At most one send per action.** A second request for the same action
  while one runs gets `409 generation_in_progress`. This covers double
  clicks and concurrent duplicates.
- **Insight consent.**
  - The dialog shows a key for exactly what would be sent. Sending
    without it is `400 consent_required`.
  - If the profile, the evidence choices, the exclusions or the posting
    changed, the server answers `409 consent_outdated` with the new
    summary, and the dialog asks again.
  - A late answer is never saved if the job or the insight was removed or
    changed while the request ran (`insight_not_saved_changed`).
- **Credit notes** sit beside Generate, Regenerate and Get insights.
  Remove says "Free - no AI request".

### Compatibility impact (legacy callers)

The repository's own frontend sends `confirm=true` everywhere.
A script or older client that called these endpoints without it now gets
`400 confirmation_required` and spends nothing. No endpoint was removed.

### Tests

- `backend/test_phase3g_ai_spending.py` drives the installed SDK through
  a mock HTTP transport. It checks:
  - zero sends on cancel or cache reuse;
  - one send per confirmed action on timeout, 429, 5xx, a malformed reply,
    a double click and concurrent duplicates;
  - that a failure keeps earlier output;
  - that late replies are not saved after a removal or change.

---

## 2. One reading of a posting's requirements

The structured requirement groups from the matcher are now used
everywhere:
- the card;
- the detail summary;
- the posting section;
- guidance, insights and trends.

The Northwind Apps "Backend Developer Intern" example (3F views 01 and 05):

- The required qualifications are Python or Java, Django or Flask, and
  Docker: **3 required qualifications naming 5 technologies**. AWS and
  Redis are **2 preferred skills**.
- Matched: **2 of 3, through Python and Flask**:
  - the summary says "2 of 3 required qualifications are matched:
    Python (for Python or Java) and Flask (for Django or Flask)";
  - the card says "Matched: Python · Flask", never Java or Django;
  - the posting section header says "3 required (5 technologies) ·
    2 preferred".
- Required and preferred guidance stay separate. Preferred evidence is
  labelled "Preferred qualification with evidence".

Covered by tests: any-of, at-least-N, aliases and duplicates
(`test_phase3g_display.py`, `phase3g.test.js`, fixture `display_3g.json`).

Other display corrections:

- **Preference notes follow the chosen mode at once.** The notes cover
  flexible, strict, warn and exclude. Confirmed strict conflicts stay
  under Other saved > Filtered out, and unknown details stay visible.
- **The ranking note states the step applied.** For example: "sorted with
  Good jobs instead of with Strong jobs… its exact place depends on your
  other jobs". It never promises a list position.
- **No experience claim when no years were asked.** The text says only
  what was compared.
- **Trends** separate skills required outright from skills accepted as an
  option. Example: "6 postings require Python and 2 more accept it as an
  option".
  - Counts are deduplicated within a posting.
  - An alternative already met another way is not shown as a gap.
  - One-off skills show their actual frequency ("1 of 13 postings
    requires it") instead of "Often required".
  - A scope note explains the count, for example 13 postings against the
    visible lists. It covers recommended and filtered jobs, jobs moved to
    Applications, merged reposts and skipped jobs.
- **Earlier AI analyses are collapsed by default.** This applies both in
  job details and in Applications. No internal phase names appear in user
  copy.

---

## 3. Evidence, privacy and consent

### Claims checked against the words of each sentence (insights rules 3g.1)

New reasons an item is left out:
- posting options credited as a whole ("your Python or Java experience");
- projects called jobs;
- the hiring company described as a past employer;
- overstated responsibilities;
- unsupported personal praise and testimonials;
- figures that are not in the cited facts;
- job or company details the posting does not state ("within a small
  team").

Conditions, questions to ask and requests for figures are not claims.

### Templates instead of free text for statements about the candidate

On fresh wording frozen before its first run, the free-text checks missed
11 of 24 unsupported items (`docs/PHASE3G_EVALUATION.md` §2).

So in "fit", "relevant" and "resume emphasis", statements about the
candidate are now **written by the app from the cited facts**, for
example "Python or Java: met through Python - Course Planner (Academic
project)". Only advice sentences keep the AI's wording.

The role overview shows what the posting states beside it
("From the posting:").

Northwind result:
- the overview with "within a small team" is left out;
- the two "options credited as a whole" fit claims are left out;
- the evidence line names Python and Course Planner, never Java or
  Django.

### Consent dialog

The dialog is shorter. It still states, before anything is sent:
- the cost (one request, not retried, Cancel sends nothing);
- what is sent and what is never sent, including skills left out of
  matching and ignored evidence;
- storage (saved until removed; removal is free);
- that AI text can be wrong and the checks cannot catch every mistake.

### Privacy fixes found by the new payload tests

`backend/test_phase3g_payload.py` reads the serialized HTTP body. The
tests put synthetic markers in free text and in structured fields:
sensitive personal information, an excluded skill and ignored evidence.

- The SDK's DEBUG log contained the whole payload. The `openai`, `httpx`,
  `httpx2` and `httpcore` loggers are now kept at WARNING.
- Rejected AI wording is no longer stored. Only the reason is kept.
- SQLite `secure_delete` is on, so removed insights are overwritten in
  the database file. A test checks the file bytes.
- **Documented limit:** the exclusions apply to insights only. The cover
  letter still sends the resume text, which can contain an excluded skill
  or an ignored project line. See the table in `docs/PRIVACY.md`.

---

## 4. Not covered

- No real model was called. Everything above holds for mocked answers and
  for the checks' behaviour on the probe sets.
- The checks cannot catch every unsupported claim. The templates remove
  free text where it matters most, at the cost of shorter, plainer
  wording.
- The phone layout and the 200% zoom were checked in headless Chrome only.
  No real device, screen reader or second browser was used. Safari
  automation needs a setting that was not changed.
