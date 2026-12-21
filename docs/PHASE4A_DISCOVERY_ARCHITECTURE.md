# Phase 4A: job discovery architecture and multi-source foundation

Status: implemented on `phase2-ui-redesign-sanitized` (local commits, not
pushed). Phase 4B (cross-source duplicate detection) has not started.

Everything below was built and checked with synthetic data only:
- frozen Adzuna-shaped fixtures;
- the built-in sample jobs;
- a fake provider that exists only in tests.

No real provider was contacted, and no real database, resume, key or
`.env` file was read.

## 1. The discovery workflow before Phase 4A (audit, commit e961229)

### 1.1 From the button to the database

| Step | Where | What happened |
|---|---|---|
| 1 | `DiscoverJobsPage.jsx` | "Preview Live Jobs" calls `GET /jobs/live-preview`; "Find & Save Jobs" calls `POST /jobs/live-discover-and-save`. Both buttons are disabled while one runs (`busy`). Nothing runs on page load: the page only reads `GET /discovered-jobs` (saved jobs, local). |
| 2 | `main.py` | Builds the search plan from the saved profile: `search_plan_for(profile)` in `services/job_preferences.py`. |
| 3 | `job_preferences.py` | Plan: the preferred titles (or 4 default internship keywords), combined with the preferred locations and a remote search. At most `MAX_SEARCHES` = 4 searches. Filters: `full_time=1` and `what_exclude="intern internship"` only when Full-time is the only employment type. |
| 4 | `job_discovery_service.py` | Preview runs one Adzuna request (10 results). Find & Save runs the plan's searches, 1 result each, one after another. |
| 5 | Adzuna request | `GET https://api.adzuna.com/v1/api/jobs/us/search/1` with `app_id`, `app_key`, `results_per_page`, `what`, `content-type`, and when set, `where`, `full_time`, `what_exclude`. Timeout 20 s, no retry. |
| 6 | Normalization | An inline loop. Missing title -> "Unknown Position"; missing company -> "Unknown Company". Missing fields -> "". `search_details` holds the search, category, contract time/type, `created`, and the stated salary only (Adzuna's predicted salary is dropped). |
| 7 | Duplicates in a run | Normalized link (query and fragment dropped, lower case) or the same title/company/location. Results without a link are not saved. |
| 8 | Duplicates against saved jobs | `find_discovered_job` (title/company/location) or `find_discovered_job_by_url`. A known job is skipped. If its description changed, the text is updated and a saved AI analysis is marked outdated. |
| 9 | Persistence | `save_found_job`: status "Discovered", or "Needs review" when the text says too little. No AI call (since Phase 3E). |
| 10 | Matching and ranking | Each saved job is matched locally when shown (`job_matching`, D4 ranking in `job_ranking.py`). Nothing is stored. |
| 11 | Frontend state | `DiscoverJobsPage` holds tab, filters, sort, selection, live results, skipped jobs, last run, busy and error. `discoveryStore.js` keeps them in memory between pages. Only the filter and sort choices go to `localStorage`. |

### 1.2 Endpoints

| Endpoint | Source | Called by the page |
|---|---|---|
| `GET /jobs/live-preview` | Adzuna, 1 request | yes |
| `POST /jobs/live-discover-and-save` | Adzuna, up to 4 requests | yes |
| `GET /jobs/discover-preview` | sample jobs | no (API only) |
| `POST /jobs/discover-and-save` | sample jobs | no (API only) |
| `GET /discovered-jobs`, `GET /discovered-jobs/{id}` | the local database | yes |

### 1.3 Errors before Phase 4A

- No keys: `ServiceNotConfiguredError`, which returns 503 `job_search_not_configured`.
- Any `requests` exception (HTTP error, timeout, connection, invalid JSON) was caught by the global handler and returned 502 `job_search_error`, with one message for all of them. The handler never printed the exception, because its text contains the URL with the keys.

### 1.4 Weaknesses found (recorded in `backend/test_data/discovery/legacy_behaviour.json`)

1. **Malformed answers crashed with a 500 error:**
   - a JSON body that is not an object;
   - `results` that is not a list;
   - a result that is not an object.
2. **A posting with a null title crashed "Find & Save" with a 500 error** (database NOT NULL constraint). The preview showed it with no title.
3. **One failed search discarded every earlier result.** If search 2 of 4 hit a rate limit, the jobs from search 1 were lost and the whole request returned 502.
4. **Links were not checked.** `javascript:`, `ftp:`, `https://user:password@...` and relative links were saved and offered as "View Original Job". The frontend's `safeLink` blocked them on click, but they were stored.
5. **Nothing limited the size of an answer, a title or a description.** Control characters were saved as sent.
6. **Results with the same provider job id but different links were saved twice.**
7. **Every failure got the same message.** A rate limit, a rejected key and a timeout were indistinguishable for the person.
8. **No guard against two searches at once.** Two tabs, or a click during a running search, sent the requests twice.
9. **Discovery logic was tied to Adzuna.** Another source would have needed changes to the endpoints, the normalization and the duplicate rules.
10. **Test processes loaded `backend/.env`.** `config.py`, `ai_service.py` and `job_discovery_service.py` read it when imported. Network calls were blocked, but a real key could be in a test process's memory, and two tests passed only because of it (section 8).
11. **Scaling:** no pagination anywhere. Discover loads every saved job (section 10).

## 2. The new architecture

```
services/discovery/
  models.py        JobPosting: the standard record (what a provider states)
  validation.py    untrusted values -> text, links, dates, amounts (or None)
  errors.py        ProviderFailure kinds and their messages
  base.py          JobProvider interface, ProviderLimits, SearchQuery, ProviderPage
  orchestrator.py  run_discovery(): budgets, time, cancel, partial results, in-run duplicates
  registry.py      the providers this server offers: adzuna, sample
  providers/
    adzuna.py      Adzuna adapter (the same requests as before)
    sample.py      the three sample jobs
    fake.py        deterministic fake for tests (refuses to exist outside tests)
services/job_discovery_service.py   the old entry points, now on the orchestrator
```

The endpoints still call `search_internships` (preview) and
`search_multiple_internship_categories` (Find & Save). Those keep their
signatures and return the same job dictionaries, and now accept
`report={}` to receive what each provider did. Every name tests and
callers used is kept: `ADZUNA_APP_ID/KEY`, `ADZUNA_BASE_URL`,
`stated_salary`, `normalized_job_url`, `job_identity`,
`MAX_SEARCH_KEYWORDS`, and `requests` (the tests replace
`requests.get`).

## 3. The provider interface (`base.py`)

| Member | Meaning |
|---|---|
| `id` | unique lower-case identifier (`adzuna`, `sample`) |
| `display_name` | shown to the person |
| `kind` | `live`, `sample` or `test` |
| `configuration_status()` | `configured` / `not_configured` / `always_available`. It never reveals a value. |
| `configuration_log()` | which settings are missing (names only), for the server log |
| `supported_filters`, `supports_where` | the only parameters it may send. Anything else is refused before a request is made. |
| `supports_pagination`, `max_page_size` | paging capability |
| `description_is_partial` | the provider sends a snippet (Adzuna) |
| `limits` | `ProviderLimits` (section 6) |
| `fetch(query, page, page_size, timeout)` | one request. Every failure becomes a `ProviderFailure`. |
| `results_of(answer)` | the result list, and whether more pages exist |
| `normalize(raw, query, retrieved_at)` | a `JobPosting`, or None when the result is unusable |
| `search(...)` | `fetch` + `results_of` + `normalize`, with item and size checks |
| `describe()` | public facts, safe for the browser |

## 4. The standard job record (`models.py`)

`JobPosting` holds only what the provider states. **Nothing is
inferred**, and a field the provider does not supply stays `None`.

| Field | Adzuna | Sample | Notes |
|---|---|---|---|
| provider, provider_name, kind | adzuna / Adzuna / live | sample / Sample Jobs / sample | |
| provider_job_id | `id` | sample-1..3 | |
| posting_url | `redirect_url`, if a safe http(s) link | example.com link | `link_rejected` is set when an unsafe link was sent |
| application_url | None | None | not supplied |
| title | `title` (max 300 characters) | yes | without a usable title the result is unusable |
| company, location | `display_name`s | yes | missing -> None |
| country | `location.area[0]` | None | only as the provider states it |
| description | `description` (max 50,000 characters, `description_clipped`) | yes | control characters removed; text otherwise as sent |
| work_arrangement, experience_level | None | None | never read from the text here |
| employment_type | `contract_time`, as sent | None | not interpreted here |
| salary_min, salary_max | only when `salary_is_predicted` is "0"; positive finite numbers | None | Adzuna's estimates are not kept |
| salary_currency, salary_period | None | None | not stated per result |
| posted_at | `created`, if a valid ISO date | None | the raw value stays in `search_details.created`, as before |
| updated_at, expires_at | None | None | not supplied |
| retrieved_at | when this app received it | yes | |
| description_is_partial | True | False | |

**Provider facts vs local inferences.** The local engine's readings are
made later and say where they came from:
- `posting_facts` (work arrangement from the text, employment type from the title);
- `job_understanding` and `job_requirements` (each value carries `"source": "title" | "description" | "job_board"`);
- `job_matching`.

The record stays free of them.

**What is stored.** `to_discovered_job()` gives the dictionary the app has
always used. `search_details` keeps the pre-4A keys exactly, so matching
sees what it saw before, and adds `source_record`: the record's non-empty
standard fields, never the raw answer. For example:

```json
{"provider": "adzuna", "kind": "live", "provider_job_id": "4000000001", "country": "US",
 "employment_type": "full_time", "posted_at": "2026-12-02T08:00:00Z",
 "retrieved_at": "2026-12-19T12:00:00Z", "description_partial": true}
```

`job_matching.job_fingerprint` leaves `source_record` out, so the same
posting from two providers gets the same fingerprint and the same match
(tested). Saved jobs from before Phase 4A keep their fingerprints, and
all 11 Phase 3 evaluations reproduce exactly. Sample jobs are stored as
before (no `search_details`); their source is "Sample Jobs".

**No schema change.** `search_details` was already a JSON text column,
so no migration was needed.

## 5. Orchestration (`orchestrator.py`)

`run_discovery(providers, queries, page_size, budget=, cancel=, clock=, now=)`:

- **Provider selection:** the caller passes the providers. The endpoints pass Adzuna only. The fake provider is not in the registry, so no endpoint can select it.
- **Not configured:** reported, and no request is made.
- **One provider:**
  - its searches run in order, one request at a time;
  - at most `max_searches` searches and `max_pages_per_search` pages;
  - no retry;
  - it stops at its first failure.
- **Partial results:** what a provider returned before failing is kept, with status `partial`.
- **Several providers:** they run in parallel (`max_concurrent_providers`, default 2). One provider's failure never touches another's results. Jobs are combined in provider order, so the output is stable.
- **Time:** one deadline for the run. Each request's timeout is the provider's timeout or the time left, whichever is shorter. No request starts after the deadline (`out_of_time`).
- **Cancellation:** any object with `is_set()`, checked before every request. The endpoints have no cancel button yet; the hook exists for later phases.
- **Duplicates within a run:** the pre-4A rules (same normalized link, or same title/company/location), plus the same provider job id. Cross-source duplicate detection is Phase 4B.
- **Outcome per provider:** status (`ok`, `empty`, `partial`, or a failure kind), requests, results, unusable results, searches run and planned, and a safe message.

The endpoints add `data_kind` (`live` / `sample`), `providers`
(outcomes), `partial` and `unusable_postings` to their answers. All
four fields are additive.

**Sample data is never a fallback.** When the live search fails, the
endpoints return the error. No sample job is shown or saved instead
(tested).

## 6. Request budgets (`ProviderLimits`, `DiscoveryBudget`)

| Limit | Adzuna (default) | Ceiling | Before Phase 4A |
|---|---|---|---|
| searches per discovery | 4 | 10 | 4 (`MAX_SEARCHES`) |
| results per search | the caller's request; max 50 | 50 | caller's request (10 preview, 1 Find & Save) |
| pages per search | 1 | 5 | 1 |
| request timeout | 20 s | 60 s | 20 s |
| provider time per run | 90 s | 300 s | none (worst case 4 x 20 s) |
| run time (`DiscoveryBudget`) | 120 s | 300 s | none |
| concurrent requests per provider | 1 (fixed) | 1 | 1 |
| concurrent providers | 2 | 4 | n/a |
| retries | 0 (anything else is refused) | 0 | 0 |
| answer size | 5 MB | 10 MB | none |
| results per answer | 100 | 200 | none |
| results per run | 200 | 1,000 | none |

The defaults keep every current request unchanged. The limits are set
in code per provider; a value outside its ceiling raises an error when
the provider is created, instead of being applied. **No automatic
retries.** A failed request is reported, and trying again is the
person's choice.

**Live searches remain user-initiated.** The tests show that none of
these sends a provider request:
- page load (`GET /discovered-jobs`);
- the dashboard;
- opening a saved job;
- editing the profile;
- trends;
- local filters (browser only).

**One live search at a time.** A second search while one runs, whether
from a double click, a second tab, or Preview during Find & Save, gets
409 `search_in_progress` and sends nothing.

## 7. Behaviour changes on purpose

Everything else reproduces the recording, which was made on commit
e961229 from 21 frozen scenarios. That includes the same requests, same
jobs, same saved rows and same matches for the normal, empty, sample and
missing-`results` scenarios, and the same API answers for every HTTP
error, timeout, connection error and invalid JSON.
`test_phase4a_legacy.py` lists each change and checks that, where the
outcome changed, the requests sent did not.

| Change | Scenarios | Before | Now |
|---|---|---|---|
| Malformed answer | json_not_object, results_not_list | 500 internal_error | 502 job_search_error, reason `invalid_response` |
| Result that is not an object | non_dict_items | 500, nothing saved | the result is skipped and counted; the others are kept and later searches run |
| No usable title | missing_fields, null_fields | "Unknown Position" saved / 500 crash | unusable: not shown, not saved, counted |
| Unsafe link | invalid_values | saved and shown | no link (preview), not saved (Find & Save), `link_rejected` |
| Title over 300 characters | invalid_values | saved | unusable |
| Same provider job id twice | duplicate_ids | 2 saved | 1 |
| A later search fails | second_search_fails, third_search_times_out | 502, nothing saved | earlier jobs saved, `partial: true`, the failure named |
| Exception type inside the app | every failure | raw `requests` exception | `JobSearchError` / `ServiceNotConfiguredError` (same HTTP answers) |

New error details: a 502 answer now carries `details.reason`
(`auth_failed`, `rate_limited`, `timeout`, `invalid_response`,
`request_rejected`, `unavailable`) and `details.provider`, with a message
for each kind. The code stays `job_search_error` for compatibility. The
messages never promise that a request was free, and never claim "nothing
was saved" when earlier results were kept.

## 8. Privacy and security

- **Search parameters.** Only the search preferences the person chose for searching (titles, locations, the Full-time filter) reach the provider, as before. Tests put a name, email, phone, LinkedIn link, an excluded skill and the resume into the profile, then check every request parameter: none of them is sent. Resume text, notes, interview answers, insights, evidence choices, excluded skills and visa information are never read by discovery. Excluded keywords filter results locally; they are never sent.
- **Credentials.**
  - Read per request from the server environment through a callable, and passed only to the adapter.
  - Never logged, returned, stored in `search_details`, or put in an error: a failure carries only its kind.
  - Tests check, in all 21 scenarios, that the fake keys appear in none of the API answers, the logs (at DEBUG) or the saved rows. For the failure kinds (rejected key, timeout, connection error, invalid answer), they also check the outcome reports and the exceptions with their context.
  - Not-configured logs name the variables only.
- **Untrusted answers.**
  - Size limits on the answer, the result count, titles, short fields and descriptions; control characters removed.
  - Links accepted only as absolute http(s) with a host, no user name or password, no spaces, at most 2,048 characters.
  - Dates accepted only as valid ISO; amounts only as positive finite numbers.
  - The text is shown as text (React escapes it); markup is not interpreted.
- **No link is visited.** Phase 4A never follows a posting link.
- **Test processes no longer read `backend/.env`.** `config.py`, `ai_service.py` and `job_discovery_service.py` skip `load_dotenv` when `JOB_AGENT_TESTING=1`. Two tests had relied on the machine's real OpenAI key being loaded; they now set a fake key, and no assertion changed. The new test file also blocks sockets.
- **No AI.** Discovery needs no AI call, and none was added.

## 9. Frontend

The layout, colours and components are unchanged.
- **Incomplete runs.** The run summary says "Discovery incomplete" in the existing warning colours, with the job board's own message, how many searches finished, and that the jobs it returned were kept.
- **Left-out results.** The preview notice and the summary say when results could not be used (no title, or no safe link).
- **Sample jobs.** Their rows say "Sample job - not a live posting". The details' source line reads "Sample Jobs - sample data for trying the app, not a live posting".
- **Live results.** "Adzuna - live result, not saved".
- **Saved jobs.** The source line shows the source only.
- **Errors.** Errors keep the existing banner and "Try again", now with the kind-specific message.
- **Empty answers.** These keep the existing "No live listings found" state.
- **No new controls.** No control or text for any provider that is not implemented.

**Browser review.** It ran offline, with a scripted fake job board, at
1440, 820, 390 and 320 px. It covered 17 states: saved jobs with sample
jobs, the source lines, live preview, complete and incomplete Find &
Save, results left out, five error kinds, not configured, no saved jobs,
no live results, and loading. 192 checks and 68 page audits (overflow,
names, labels, ids, contrast) passed. See the folder
`phase4a-screenshots-2026-12-20-0002` in the review directory.

## 10. Performance

Measured with `evaluation/benchmark_phase4a.py`. Both versions ran on
this machine, with the same Python, the same synthetic inputs, a new
temporary database for each run, alternating by size, and 3 runs each
(medians). "Before" is commit e961229, extracted with `git archive`.

Synthetic Adzuna-shaped answers came from a fake `requests.get`, so no
network was used. The Phase 4A per-answer caps were lifted on the
benchmark's own provider objects, because the real limits (50 per search,
100 per answer) would stop these sizes. Times are in ms; "before -> after".

| Jobs | Normalize one answer | 4-search plan (with dedupe) | Find & Save, all new | Find & Save again (all known) | Local matching, cold | GET /discovered-jobs, cold / warm | Payload |
|---|---|---|---|---|---|---|---|
| 100 | 0.4 -> 1.2 | 0.6 -> 1.4 | 574 -> 576 | 33 -> 34 | 50 -> 51 | 226 -> 234 / 29 -> 29 | 341 -> 363 KB |
| 500 | 11.8 -> 16.5 | 2.7 -> 17.6 | 2,902 -> 2,871 | 143 -> 156 | 218 -> 219 | 1,103 -> 1,123 / 106 -> 110 | 1,708 -> 1,815 KB |
| 1,000 | 16.3 -> 25.0 | 17.7 -> 26.7 | 5,976 -> 5,884 | 317 -> 350 | 428 -> 430 | 2,194 -> 2,249 / 203 -> 210 | 3,417 -> 3,630 KB |
| 5,000 | 50.1 -> 94.3 | 58.0 -> 104.5 | 33,906 -> 34,311 | 3,114 -> 3,573 | 2,167 -> 2,178 | 11,049 -> 11,256 / 982 -> 1,023 | 17,105 -> 18,169 KB |

Peak memory (tracemalloc) at 5,000 jobs:
- Find & Save: 270 -> 285 MB;
- the list: 173 -> 182 MB.

Both are about 5% more, from the provider record.

A first full run gave the same picture. The `safe_url` change below came
between the two runs; only normalization moved, from 100.0 to 94.3 ms at
5,000.

**What changed, and why:**

- **Normalization and orchestration are about 1.5 to 2.5 times slower per result.**
  - At 5,000 results it takes 94 ms instead of 50 ms: about 9 µs more per result. The extra time is the point of the change: link validation (`urlsplit`), text cleaning with size limits, date and amount validation, and building the standard record.
  - Profiling showed a per-character whitespace check in `safe_url` as the largest single part. It was replaced by an equivalent regular expression (`\s` is exactly `str.isspace()`, checked for every code point).
  - A real discovery handles at most 10 results (preview) or 4 (Find & Save). That is under 0.2 ms more, against a network request of hundreds of milliseconds.
  - At 500 results the "before" plan time (2.7 ms) is lower than its own normalization time (11.8 ms). At that size, the small timings are dominated by run-to-run noise.
- **"Find & Save again" is 5-15% slower.**
  - Profiling at 2,000 jobs shows the duplicate checks themselves cost the same (0.76 s in both versions).
  - At 5,000 the gap grows because the existing duplicate lookup (`find_discovered_job`) has no usable index: `LOWER(TRIM(...))` comparisons scan the whole table, one connection per job. Re-finding N saved jobs is therefore quadratic, and the rows are now about 6% wider.
  - This lookup predates Phase 4A. Fixing it needs an index or a lookup by provider job id (an additive migration), which is left for Phase 4F.
- **The Discover payload is 6% larger**, about 0.2 KB per job, from `source_record`.
- **Persistence, matching and listing are unchanged** (within 1-4%).

**Scaling limits for Phase 4F** (all present before Phase 4A):
- Find & Save writes about 7 ms per new job (one commit and one match each);
- a cold `GET /discovered-jobs` takes about 11 s at 5,000 saved jobs (warm: about 1 s) and returns about 18 MB;
- the duplicate lookup is quadratic;
- Adzuna is fetched one page per search.

Phase 4F should:
- page and filter on the server;
- add an indexed duplicate lookup;
- batch the saves.

The orchestrator already supports pages (`max_pages_per_search`, up to 5)
and caps results per run.

Reproduce:
`JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase4a OUT.json [--backend=DIR] --sizes 100,500,1000,5000 --runs 3`.
`--backend` points at a `git archive` copy of the commit before Phase 4A.

## 11. Remaining limitations (carried into Phase 4B and later)

**Update (Phase 4C):**
- The currency/period assumption and the "no freshness tracking" gap are resolved.
- Every provider's stated salary is kept in the source record, and `posting_facts` no longer says USD.
- The orchestrator records every planned search and which searches returned each posting.
- See `docs/PHASE4C_FRESHNESS_AND_SALARY.md`.

- **Duplicates:**
  - across sources: only the exact rules (link, title/company/location, provider id), which is Phase 4B;
  - against saved jobs: still title/company/location or link (no provider-id lookup, and no unique index).
- **Pagination and scale:**
  - Adzuna is fetched one page per search, as before;
  - Discover loads every saved job in one answer, which is about 6% larger, 0.2 KB per job, with the provider record (section 10);
  - server-side paging and filtering are Phase 4F.
- **Currency and period.** Adzuna's salaries have no currency or period per result. The standard record leaves them unknown, but the Phase 3 display (`posting_facts`) still labels Adzuna salaries as USD, as it always has. This assumption is carried over, not new.
- **Cancellation.** It exists in the orchestrator, but the page has no cancel button. A request that is running finishes, or times out after at most 20 s.
- **No freshness tracking.** `retrieved_at` is the first retrieval; re-finding a job does not update it. Freshness is Phase 4C.
- **Phase 3 limitations remain unchanged:**
  - years stay "unknown" without work history (RC15, HC08);
  - career areas come from titles only;
  - month counts include the first and last month;
  - same-author evaluation data;
  - mocked AI only.

## 12. Phase 4B readiness

**Update (2026-12-20): Phase 4B is implemented** (see
`docs/PHASE4B_DUPLICATE_DETECTION.md`). Two Phase 4A behaviours changed
on purpose:
- a second provider's copy is kept as another source, no longer dropped;
- postings from one provider with different job ids are no longer
  dropped for sharing a title, company and location, a careers page, or
  a link that differs only in its query, fragment or path case.

The orchestrator also respects a provider's `Retry-After`, and its
outcome reports `received`, `searches_failed` and `retry_after_seconds`.

Phase 4B can build on what 4A provides:
- one record per posting with provider id and job id;
- an orchestrator that merges providers in a stable order, with a single place for duplicate rules;
- the fake provider for cross-source test cases;
- the frozen-fixture method.

What 4B needs first:
- a frozen, hand-labelled duplicate set and a written decision rule;
- the decision on whether merging hides or only groups postings (proposal section 5).

## 13. Phase 4C additions (2026-12-20)

- **`JobPosting`:** adds `posted_text`, `expires_text`, `stated_status` and `salary_text` (stated values as written).
- **`source_record()`:** adds `salary_min`, `salary_max`, `salary_text`, `posted_text`, `expires_text` and `status`. The matching fingerprint still excludes the source record.
- **`ProviderOutcome.searches`:** one record per planned search, each with:
  - its signature;
  - its status (`complete`, `failed` or `not_tried`);
  - `exhaustive`, `received` and the time.
- **`DiscoveryResult`:**
  - `search_records()`;
  - `summary()["search_records"]`, which stays on the server.
- **Find & Save jobs** carry `_observed_in`, the signatures that returned them. The endpoint stores it and strips it from every response.
- **Times:** the orchestrator's times come from `services/clock.py`.

