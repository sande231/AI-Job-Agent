# Privacy

AI Job Agent is a local app. Your data lives in `backend/applications.db`
on your computer. The app has no accounts, no analytics and no tracking.
It contacts outside services in only three cases:

| Service | When | What is sent |
| --- | --- | --- |
| OpenAI | Only after you press an AI button and confirm it | See "What the AI receives" below |
| Adzuna | When you search for live jobs on Discover | The search words and your Adzuna app keys; no profile data |
| Gmail | Only if you set it up (`credentials.json`) | Reads job-related mail; sends reports and reminders only if `ENABLE_EMAIL_SCHEDULER=true` |

The app never applies to jobs, contacts employers or sends email by
itself. The email scheduler is off unless you turn it on.

## What the AI receives

Only when you confirm an AI action:

- Your resume text, with your name, email, phone, location and links
  removed.
- Headline, summary, education, expected graduation, skills, experience,
  projects, certifications and spoken languages.
- For job and application actions: the job's title, company and
  description.
- For interview questions: the interview format you entered (the round
  name is not sent).
- For the summary suggestion only: the draft summary you typed and asked
  it to rewrite, redacted the same way.

The AI never receives your name, preferred name, email, phone, address,
city, region, country, LinkedIn/GitHub/portfolio/website links,
credential IDs or job preferences. Work authorization, sponsorship,
salary, relocation and demographic or disability answers are not stored
in the profile at all. You answer those per application.

If you typed such a detail into free text anyway (for example "Need
visa sponsorship" in your resume or career objective), that sentence is
replaced with `[personal detail removed]` before anything is sent. This
covers work authorization, visas and sponsorship, citizenship and
immigration status, and salary expectations. The filter is narrow on
purpose, so "Built a salary dashboard" stays.

The AI also never receives application notes, saved application
answers, interview notes, interviewer details, meeting links, round
names or practice answers.

The Privacy section of the Profile page shows the same lists. They come
from the code (`PRIVACY_FACTS` in `frontend/src/profileWorkspace.js` and
`AI_PROFILE_FIELDS` in `backend/services/ai_candidate.py`).

Since Phase 3B, the job match request keeps the rules separate from your
data. The rules go in the system instructions. Your profile and the
posting are sent as JSON data, marked as untrusted, never as
instructions. The answer must follow a fixed schema. The request uses
`store=False`. A match analysis never guesses your citizenship, visa
status, work authorization, sponsorship need, nationality, disability,
age, gender or similar traits. Any sentence in the AI's answer that does is
removed, and the page says so. What the posting itself says about
eligibility (clearance, citizenship, work authorization, sponsorship) is
quoted word for word, with the note "This app does not assess whether it
applies to you." To tell whether an analysis is outdated, the app stores
SHA-256 fingerprints of the resume, profile facts and job description, not
copies of the text. See [PHASE3B_RELIABILITY.md](PHASE3B_RELIABILITY.md).

Phase 3C adds "What the posting asks for" to Job Details:

- It is read from the posting's text by fixed rules on your computer: no
  AI, nothing stored.
- It uses only the posting, never your resume or profile.
- It does not repeat or interpret the eligibility statements.

Phase 3C.1 shows the posting's eligibility statements inside that section
(work authorization, sponsorship, citizenship, clearance, export control,
CPT/OPT, enrollment):

- The posting's exact words are shown, with "This describes the posting.
  The app does not judge whether it applies to you."
- Nothing is compared with you, and nothing about your status is asked,
  inferred or stored.
- When a posting contradicts itself (for example on sponsorship), both
  sentences are shown and neither is treated as the answer.

AI text is a draft. A guard removes whole sentences that claim things
your profile does not support (for example, years of experience or
skills you have not listed). Written drafts (summary, cover letter,
answers, interview answers) are shown for you to edit and are saved
only when you save them. A job match analysis is saved as the AI's
assessment, labelled as AI.

## What the browser keeps

- `localStorage` only holds display choices: list or calendar view,
  sort order, collapsed panels and remembered filters.
- Unsaved text (profile edits, private answers, interview notes,
  practice answers) stays in the page's memory only. It is never written
  to `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, cookies
  or the address bar. If you leave or reload with unsaved text, the app
  asks first.

## Resumes

- The uploaded PDF is read and then discarded. Only the extracted text
  is stored.
- A new upload waiting for review keeps its text until you apply or
  discard it.
- For previous uploads only the file name, size, date and your decision
  are kept. Removing your resume deletes its text. (Uploads decided
  before Phase 2F may still have their text until then.)

## Resume understanding (Phase 3D)

- The Resume understanding section in Profile & Resume is built on this
  computer from the saved resume text and your profile, each time you
  open it. No AI call is made, nothing is sent anywhere, and no second
  copy of the resume or of the evidence is stored.
- The only new stored value is your review choices (Looks right /
  Ignore), kept as item ids and times without any resume text
  (`resume_profiles.evidence_review`). They are cleared when you remove
  your resume, and without the text there is no evidence to show.
- What the AI receives is unchanged. Evidence sections, quotes and review
  choices are not added to any AI request. Adding a record from the view
  changes your profile facts exactly as typing it would.
- Nothing about citizenship, immigration status or work authorization is
  inferred from education, location, names or languages. Salary and
  private answers are never used to infer skills.
- Logs from the evidence endpoints and uploads contain no resume text
  (tested with logging at DEBUG level).
- PDFs are read with pypdf only. There is no OCR and no outside document
  service; a scanned resume is explained, not uploaded anywhere.

## Job matching (Phase 3E)

- Matching and ranking run on this computer by fixed rules
  (`services/job_matching.py`). No AI request is made to match, rank,
  label or explain a job. Opening Discover, the Dashboard, a job or an
  application makes no AI request (tested for every page).
- Discovering jobs makes no AI request either: new jobs are saved and
  matched locally. Job searches still go to Adzuna, as before, and carry
  only the search words.
- **Your job preferences are never sent to any AI.** All nine are used
  in matching, on this computer only. The app never rewrites them.
- The only new stored value is `matching_exclusions`: the names of the
  skills you chose to leave out of matching. Results, labels and
  evidence are worked out when asked for. They are kept only in memory,
  cleared when your profile or resume changes, and never written to the
  database. List responses carry no resume quotes.
- An optional AI analysis still asks first. Its dialog lists what is
  sent and what is not. Ignoring evidence or excluding a skill applies to
  matching only: the resume text sent with a confirmed AI analysis is
  the redacted resume as uploaded, and the dialog says so.
- Eligibility statements (sponsorship, work authorization, clearance,
  citizenship) are quoted from the posting and never assessed. Nothing
  about residency, citizenship, visa needs or immigration status is
  inferred from education, location, names or languages. A preferred
  location is treated as a preference, never as where you live.
- No geocoding, maps or outside place service is used.
- Logs from matching, the dashboard and the exclusion endpoint contain
  no resume text and no preferences (tested with logging at DEBUG
  level).

## Job explanations and AI career insights (Phase 3F)

- **Free and local:** the explanation, the "Preparing for this job"
  guidance, the trends and the strict/flexible preference modes make no
  AI request and send nothing anywhere.
- **Optional AI career insights:** one request, for one job, only after a
  confirmation dialog that lists what is sent and what is never sent.
  - Never retried, and never regenerated by itself.
  - It sends **structured facts**, not resume text:
    - skills with how they are supported;
    - projects and roles as *kind + skills*;
    - education as *level, field, status*;
    - requirements with this app's result;
    - the job description with contact, visa, eligibility and salary
      sentences removed.
  - Names of projects, employers and schools, dates, contact details,
    location, preferences, application and interview material, excluded
    skills and ignored evidence are not sent.
- Only the checked answer is stored, with fingerprints and versions. The
  request is not stored, and the provider is asked not to store it.
  - Insights are removed with the job, with the resume, one at a time,
    or all at once.
- AI text never changes a label, the ranking, the resume, the profile,
  preferences or an application status.
- Details and the full matrix:
  [PHASE3F_PRIVACY_AND_COST.md](PHASE3F_PRIVACY_AND_COST.md).
- Strict preference modes (`preference_modes`) are stored with the
  profile and never sent to any AI.

## Feature-specific limits (Phase 3G)

> **Superseded in Phase 3G.1** for the "Not applied" row below: every AI
> feature now applies matching exclusions and ignored evidence. See "One
> privacy preparation for every AI feature (Phase 3G.1)" further down. The
> table is kept as the Phase 3G record.

The rules are not the same for every AI feature. Each feature keeps to
its own contract, checked on the bytes the installed SDK would send
(`backend/test_phase3g_payload.py`, a mock HTTP transport):

| Feature | What it sends | Matching exclusions and ignored evidence |
|---|---|---|
| AI career insights | Structured facts only (skills with their support, projects and roles as kind + skills, education as level/field/status), requirements with this app's result, the posting with contact, visa, eligibility and pay lines removed | **Applied**: an excluded skill or an ignored item is never credited. The posting may still name the skill: that is the employer's text, not a claim about you |
| Cover letter (document and drawer), form answers, practice questions, the deprecated interview preparation, job match analysis, profile summary | Your resume text with contact details removed and personal-circumstance sentences replaced, plus confirmed profile facts | **Not applied**: these send your redacted resume text, so a skill you left out of matching, or a line you marked "ignore", can still be in it. Exclusions and "ignore" are matching choices |
| Thank-you note | Job title, company, interview type only | Nothing about you is sent |

Every feature, without exception, never sends the values in the list
above (name, contact details, location, links, preferences, work
authorization and visa details, salary, demographic answers, private
application answers, interview notes, interviewer details, meeting links,
saved answers).

Logs, errors, storage and deletion (Phase 3G):
- **Logs:** the SDK's DEBUG logging, which would print the full request,
  is kept at WARNING, so even a DEBUG logging setup writes no payload.
  Error logs name the endpoint and the error type only.
- **Errors:** messages are fixed sentences. No AI text, no payload.
- **Storage:** an insight stores only the checked text and the reasons
  items were left out. The words of a rejected item are not stored,
  because they could hold a private value the AI echoed.
- **Deletion:** the database overwrites deleted rows in its file
  (`PRAGMA secure_delete`), so a removed insight does not linger in free
  pages.

What these checks do not prove: they test this app's code with synthetic
values. They cannot show what an AI provider does with a request once it
receives it. The request asks the provider not to store it
(`store=False`).

## One privacy preparation for every AI feature (Phase 3G.1)

Every AI feature that says anything about you - AI career insights, the
cover letter, form answers, practice questions and the profile summary -
goes through one preparation (`services/ai_candidate.py`,
`prepare_candidate`) before anything is sent:

| Choice you made | What the AI is told |
|---|---|
| A skill left out of matching (or removed from the profile) | Taken out of the resume text, the profile facts, the skill list and a draft summary. Found with the skill catalogue's own reader (aliases, capitals, punctuation, longest name first: leaving out Java never touches JavaScript); a skill the catalogue does not know is matched as a whole phrase |
| An evidence item marked "Ignore" | That skill is taken out of that sentence only; other evidence for it, and other skills in the same sentence, stay |
| Neither | The text is unchanged |

- **Checked again before sending.** If anything you left out is still
  there, nothing is sent: there is no fallback to the raw resume text.
- **Counts, not names.** The confirmation dialog says, for example, "Taken
  out before sending: 1 skill you left out and 1 evidence item you marked
  Ignore. The AI is not told what was taken out." The AI is never told
  which skills or items were taken out.
- **The posting is separate.** A job description may still name a skill you
  left out: that is the employer's text, not a claim about you.
- **Consent matches the request.** The dialog's free preview returns a key
  for exactly what would be sent. If your choices change between the
  preview and the confirmation, nothing is sent and the dialog asks again.
  An answer that arrives after such a change, or after the application was
  deleted, is not used or saved.
- **Saved material is flagged, never rewritten.** A saved cover letter,
  answer or practice question written before a privacy change is marked
  "Affected by privacy changes"; if it names a skill you left out since, it
  says so. Nothing is changed or deleted automatically.
- **Thank-you notes** still send only the job title, company and interview
  type.
- **Retired:** `POST /discovered-jobs/{id}/reanalyze`, `POST /ai-match` and
  the one-step `POST /applications/{id}/interview-prep` answer 410 Gone and
  read or send nothing.

Tested on the serialized request body for every feature
(`backend/test_ai_privacy_matrix.py`, `backend/test_phase3g1_privacy.py`).
The same limit as before applies: these tests show what this app sends,
not what a provider does with it.

## Output limits (Phase 3G.2)

- Every AI request carries a server-side output-token cap
  (`max_output_tokens`). The caps are set on the server only and are
  listed in `docs/PHASE3G2_CORRECTIONS.md`, section 6.
- An answer cut off at the cap, or stopped early for another reason, is
  not used, saves nothing and is not retried. The message says the
  provider may still count it as a used request.
- What is sent and never sent is unchanged. Confirmation, consent keys,
  duplicate-request protection and time limits are unchanged and are
  tested next to the caps (`backend/test_phase3g2_ai_limits.py`).

## Job discovery providers (Phase 4A)

- **Sent to a job provider:**
  - the search words from the titles the person chose for searching (or the default internship searches);
  - the preferred location;
  - the Full-time filter.

  This is the same as before Phase 4A. Everything else in the profile stays on the server. Tests fill the profile with a name, email, phone, links, an excluded skill and a resume, and check every request parameter.
- **Never sent to a provider:**
  - resume text, name, contact details;
  - notes, interview answers, AI insights;
  - evidence choices, excluded skills (they filter results locally);
  - citizenship or visa information.
- **Provider keys:**
  - stay on the server: read per request and passed only to the adapter;
  - never logged, returned to the browser, stored with a saved job, or put in an error message. A provider error carries only its kind (for example `rate_limited`), never the provider's error text, which can contain the request URL with the keys;
  - tests check answers, logs, saved rows, outcome reports and exceptions.
- **Provider answers are untrusted:**
  - size limits;
  - only safe http(s) links kept;
  - control characters removed;
  - dates and amounts validated;
  - nothing inferred, and nothing stored raw.

  The app never visits a posting link by itself.
- **Live searches only when the person asks.** Nothing searches on page load, the dashboard, job details, profile edits or trends. Only one live search runs at a time.
- **Sample jobs are labelled as sample data**, and are never shown in place of a failed live search.
- **Test isolation.** Automated test processes (`JOB_AGENT_TESTING=1`) no longer read `backend/.env`, so no real key or address is loaded into a test run.

See `docs/PHASE4A_DISCOVERY_ARCHITECTURE.md`, section 8.

## Duplicate detection (Phase 4B)

- **Entirely local:**
  - postings are compared on the server by fixed rules;
  - no AI request, no provider request, and no posting link is visited, fetched or followed to check identity (links are compared as text);
  - tests block sockets and the AI client.
- **No candidate data is used:** duplicate decisions read only the saved postings and the person's own grouping decisions. The profile, resume, notes and applications never enter a comparison (an application only decides which posting is shown, and blocks grouping two applications together).
- **Decisions stay on this computer:** `duplicate_actions` holds job ids, the kind of decision and times. Nothing is logged except counts.
- **Untrusted input:**
  - request bodies are validated (2-20 distinct positive ids, unknown fields refused);
  - posting text is treated as text (HTML stripped for comparison, never rendered);
  - only http(s) links are offered to the person, opened in a new tab with `noopener noreferrer`.
- **Provider waits:** a provider's `Retry-After` is kept in memory only (seconds, no answer text).

## Freshness and availability (Phase 4C)

- **Local records only:**
  - `discovery_searches` keeps, per Find & Save search, its time, provider, outcome and a signature: the person's own search words, place and filters, already kept with saved jobs since Phase 2;
  - `posting_observations` keeps which saved posting a search returned, and the dates and status the source stated.

  Nothing about the person's profile, resume or applications is stored there.
- **Never sent to the browser:**
  - the search records and the internal `_observed_in` tags are removed before every response (tested);
  - pages receive only the derived dates, availability and the sentence explaining them.
- **No link is ever visited:**
  - "may be closed" comes only from this app's own complete searches, and the page says the link was not checked;
  - nothing runs in the background;
  - a preview records nothing.
- **Logs:** no search words, signatures or posting text are logged by Phase 4C code.
- **Salary:** each source's stated salary is shown as stated. Nothing about the person (expected pay, for example) is used or stored.

## Source facts and hidden sources (Phase 4D)

- **Local records only:**
  - `provider_runs` keeps, per provider per Find & Save run, its time, outcome, failure kind and counts. No search words, no posting text, no link, no provider error text and nothing about the person;
  - `source_settings` keeps which sources the person hid. Nothing else.
- **Reading facts contacts no one:** GET /sources and its evidence are worked out from saved rows and records. No job source is contacted, no link is visited and no AI is called (tested; the matrix counts provider calls and HTTP requests on every read).
- **Links are described, never offered:** the evidence lists a posting's title, company and what was found ("The link contains a user name or password. It is not offered as a link."). A link is never repeated there, so a password or script in one is never shown.
- **No judgement of people or employers:** counts with units only. No score, no percentage, no ranking, no fraud claim. A warning is about a posting's text.
- **Hidden sources:** hiding changes only what Discover Jobs, the Dashboard and trends show. A card never names a hidden source or shows its link, date or salary. Details say how many hidden sources a job has, never which. Applications always stay whole.
- **The compact list sends less:** one row per job with the fields a card needs. Descriptions and stored search details now reach the browser only for a job that is opened.

## Salary reading, links and drawers (Phase 4D.1)

- **Pay is read on this server from the saved posting text.** Nothing is sent
  anywhere and no AI is called. The readings are not stored.
- **Links:** this app does not automatically visit job links. Manage sources
  says "Link availability: Not checked" and never implies that a link works.
- **Drawers that fail to load:** a message with Close and Try again. Nothing
  is sent on its own, and Try again only reads again; no change is sent twice.
  Nothing is reported anywhere when a drawer fails.

## Experience reading (Phase 4D.2)

- **Levels and years are read on this server from the saved posting text.**
  Nothing is sent anywhere, no AI is called, and the readings are not stored.
- Nothing about the person changed: the profile, the resume and the privacy
  exclusions from matching are the same.

## Alternative qualifications (Phase 4D.2.1)

- **Degree-or-experience alternatives are read and compared on this server**
  from the saved posting text and the person's own profile. Nothing is sent
  anywhere, no AI is called, and the results are not stored.
- The comparison never claims a qualification the profile does not show:
  "More information is needed to verify either qualification path" when
  the evidence is incomplete, and equivalent experience is never decided.

## Qualification generalisation (Phase 4D.2.2)

- Qualification statements are still read and compared on this server only,
  with no AI, no cloud language service and no new dependency; nothing is
  stored or sent.
- A statement the reader cannot interpret reliably is quoted from the posting
  and marked as needing confirmation from the employer: it is never counted as
  met and never as a gap, so no qualification is claimed for the person.

## Qualification finalisation (Phase 4D.2.3)

- Still read and compared on this server only, with no AI and no new
  dependency.
- The AI insight request (sent only after the person confirms) now also
  carries the qualification rows the screens already show: the requirement
  as written and this app's result, such as "Completed degree in IT or 1
  year of experience." and "Met through your qualifying degree.". No new
  kind of personal data is added: the degree level, field and status, and
  the roles, are already among the candidate facts the request carries.

## Qualification safety (Phase 4D.2.4)

- Still read and compared on this server only, with no AI and no new
  dependency.
- Matching now also reads the duty lines of each work role (from the
  resume or the profile) to decide whether a role describes the kind of
  work a posting's years name. They stay inside matching: the evidence
  API, the screens and the AI insight request carry the same role facts as
  before (title, organisation, kind and duration), never the duty lines.
- The match sentences may say "Related experience — needs confirmation."
  and name the role's title, which the screens already showed.

## Qualification safety containment (Phase 4D FINAL)

- No new data is read or sent. Duty lines still stay inside matching.
- An education requirement the reader could not read is quoted from the
  posting (the posting's own words), as other unread requirements already
  were.

## Conservative experience fallback (Phase 4D release preparation)

- No new data is read or sent. Duty lines still stay inside matching; a duty-only role is shown as related experience
  that needs confirmation, never as verified experience.
- Evaluation temporary folders (synthetic data only) are now removed at exit by the process that made them; nothing
  outside them is ever removed.

## How Phase 2G checked this

Checked with synthetic data, a fake AI and outbound network blocked:

- Opening every page and section, without pressing an AI button, sent
  only GET requests to the local backend and no AI prompts.
- Typed drafts appeared in no request and in none of the browser
  storages listed above.
- After two confirmed AI actions, neither prompt contained the
  synthetic email, phone, links, city, region, full name, job URL or
  any typed draft.
- The backend log contained none of those values.

## How Phase 2G.1 checked this

`backend/test_ai_privacy_matrix.py` triggers each AI feature on its own,
with a fake AI that records the exact request. The synthetic profile
plants every sensitive value both in fields and inside free text (the
uploaded resume text and the career objective). The features covered
are the summary suggestion, the cover letter (document and drawer
versions, with resume suggestions), form answers, interview practice
questions, the thank-you note, the deprecated one-shot interview
preparation and the job match analysis.

| Checked in every payload | Result |
| --- | --- |
| Name, preferred name, email, phone (also ones found only in the resume text) | Not sent |
| City, region, country, LinkedIn, GitHub, personal website | Not sent |
| Visa, sponsorship, work authorization, salary expectation (in the resume text or career objective) | Not sent since Phase 2G.1 (sent before) |
| Job preferences (titles, locations, industries, technologies, excluded keywords, career areas) | Not sent |
| Application notes, saved application answers | Not sent |
| Interview notes, interviewer details, meeting link, round name, practice answers | Not sent |
| Drafts not saved, apart from the summary draft you ask to rewrite | Not sent (the browser check in Phase 2G also found them in no request or storage) |
| What the contract allows (skills, education, projects, job title and company, interview type) | Sent |

Exactly one AI request is made per confirmed action, and opening pages
makes none. For the six text features (summary, cover letter, resume
suggestions, form answers, interview suggestions, thank-you note), an
invented achievement in the AI's reply is removed with a warning. A
valid technical explanation and the user's own fact in the same reply
are kept word for word.

## Repository hygiene

`.gitignore` excludes `.env` files, `*.db` and its side files,
`credentials.json`, `token.json`, backups, ZIP files and the
`backend 2/` folder. Test fixtures use synthetic names and the reserved
`example`/`test` email domains.
