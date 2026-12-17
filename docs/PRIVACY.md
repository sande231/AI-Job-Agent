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

The AI never receives your name, preferred name, email, phone, address,
city, region, country, LinkedIn/GitHub/portfolio/website links,
credential IDs or job preferences. Work authorization, sponsorship,
salary, relocation and demographic or disability answers are not stored
in the profile at all. You answer those per application.

The Privacy section of the Profile page shows the same lists. They come
from the code (`PRIVACY_FACTS` in `frontend/src/profileWorkspace.js` and
`AI_PROFILE_FIELDS` in `backend/services/ai_candidate.py`).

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

## Repository hygiene

`.gitignore` excludes `.env` files, `*.db` and its side files,
`credentials.json`, `token.json`, backups, ZIP files and the
`backend 2/` folder. Test fixtures use synthetic names and the reserved
`example`/`test` email domains.
