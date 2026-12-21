# Phase 4C: job freshness, availability and stated salary

Status: accepted by the owner (2026-12-21) after review, with the
Phase 4C.1 corrections in section 11 (date consistency and grouped
posting accuracy). Both are on `phase2-ui-redesign-sanitized`. Phase 4D
has not started.

Phase 4C answers three questions for every saved job, using only what a
source states and what this app observed in its own searches:

- **How old is it?** From the posting date the source states, never from
  the date this app found it.
- **Is it still open?** Closed only on explicit evidence: a stated
  closing date that has passed, or a stated closed status. "May be
  closed" only after repeated complete searches stop returning it. Never
  from a limited, failed or changed search.
- **What does it pay?** Each source's salary as that source states it,
  kept apart from the others. A currency or period is never guessed, and
  nothing is converted.

Nothing visits a job link, nothing runs in the background, and no search
is sent unless the person starts it.

## 1. The policy, frozen before the code

`backend/evaluation/ground_truth/phase4c_freshness_policy.md` was written
and committed (5137a3d) before any Phase 4C rule existed. The same commit
froze:
- the test matrix (`evaluation/dataset/freshness_phase4c.json`: 53
  scenarios, 65 checks) and its generator;
- 212 metamorphic variants (all times shifted 137 days; offsets
  re-expressed at +05:30; provider order reversed with ids renamed; all
  three together);
- the API-level runner (`evaluation/phase4c_freshness.py`).

Their hashes are pinned in `test_phase4c_evaluation.py`. The same author
wrote the policy, the matrix and the code. This is a specification test,
not an independent evaluation.

### Thresholds

| Rule | Value |
|---|---|
| Recently observed | last seen in a search at most 14 days ago |
| Older posting | stated posting date more than 30 UTC calendar days ago |
| Future posting date | more than 1 day ahead: shown as stated, age unknown |
| Closed | a stated closing date has passed, or the source states it is closed |
| Date-only (or no-zone) closing date D | passed at D+1 12:00 UTC (D has ended in every time zone) |
| Possibly closed | more than 14 days unseen, **and** at least 2 exhaustive, complete searches with a signature that returned it before, on at least 2 UTC days, did not return it, **and** no stated closing date ahead |
| Unknown | everything else (including sample jobs, and saved jobs not seen since this app began recording searches) |

**Card state precedence:** closed > possibly closed > older posting >
recently observed > unknown.

**Opportunity (a Phase 4B group):**
- availability: recently observed if any source is; else unknown if any
  source is; else possibly closed if any source is; else closed (every
  source closed);
- the source the statement rests on is named;
- age: from the earliest stated posting date among its sources.

### What never changes availability

- A search that failed, timed out, was rate-limited, or was not tried.
- A search that was limited: the provider said more pages exist, as many
  results came back as were asked for, or a run limit cut the results.
  Find & Save asks Adzuna for one result per search, so an Adzuna search
  is exhaustive only when it returns nothing at all (Adzuna's count 0).
  In practice, absence evidence for an Adzuna posting needs two such
  empty searches on two UTC days; this is the conservative outcome, by
  design.
- A search with different words, place, filters or page size.
- A run that ended in an error (the page showed the error).
- A preview.

## 2. What is stored

Two additive tables, created at start-up (`database/freshness.py`).
**No column was added to `discovered_jobs`**, and no existing row is
changed.

| Table | One row per | Columns |
|---|---|---|
| `discovery_searches` | planned search of a Find & Save run | searched_at (UTC), provider, signature, status (complete / failed / not_tried), exhaustive, received, page_size |
| `posting_observations` | saved posting returned by a search | discovered_job_id, search_id, signature, observed_at, stated_posted, stated_closes, stated_status (as the source wrote them at that time) |

Find & Save writes both in one transaction, after saving, and only when
the run did not end in an error. The preview and the sample jobs never
write.

**Per-source facts** are worked out when a page asks (`services/freshness.py`):
- first discovered: the earliest of the row's own recorded retrieval
  time (`source_record.retrieved_at`, Phase 4A and later) and its first
  observation;
- last seen: the latest observation, or **unknown**: a saved job from
  before Phase 4C has none until a search returns it again, and none is
  invented;
- the stated posting date, closing date and status: from the latest
  observation, else from the row's own saved provider values (for a row
  from before Phase 4A, Adzuna's `created`).

A stated date keeps its text and its precision:
- `datetime`: a time with a zone, dated in UTC;
- `no_time_zone`: a time without a zone, dated as written;
- `date`: a date only.

The page shows a date-only value as written in every time zone.

**The clock** (`services/clock.py`): every Phase 4C time comes from
`clock.utc_now()`, including the orchestrator's retrieval time, so tests
and evaluations set a fixed time.

## 3. Searches and observations (orchestrator)

`run_discovery` records every planned search in `ProviderOutcome.searches`,
available as `DiscoveryResult.search_records()` and in
`summary()["search_records"]`. Each record holds the provider, the
signature, the status and whether the search was exhaustive.

The signature normalizes the provider, the words, the place, the filters
and the page size (case, spaces and filter order do not matter).

Each job dictionary of a Find & Save run carries `_observed_in`, the
signatures of the searches that returned it, merged when a repeat is
removed. This key is removed before any response, and the search records
are never sent to the browser. Tests check both.

## 4. Multiple sources (Phase 4B integration)

- Each saved posting keeps its own facts. Nothing is copied between the
  sources of an opportunity.
- One closed source never closes an opportunity that another source
  still lists. The opportunity names the source behind its statement:
  - the most recently seen source, when one was seen recently;
  - otherwise, the source with the latest evidence.
- Freshness never changes grouping decisions, the posting shown,
  applications, statuses, notes, materials, matching or ranking. The D4
  rules are untouched.

## 5. Salary

**The Phase 4A gap is fixed.** Every provider's stated amounts are kept
in the source record, with their currency, period and wording
(`salary_min`, `salary_max`, `salary_text`). Before this, only Adzuna's
amounts survived.

`services/salary.py` gives the statements of each source:
- the source's own fields;
- pay read from the posting's text (`origin: "description"`).

Each statement records:
- the currency: an ISO code only when stated (a code, or the unambiguous
  signs €, £, US$, C$);
- the sign as written (`$` is kept as a symbol: several currencies use
  it);
- the period: hour, day, week, month or year, `total` for a stipend
  without a period, or none when not stated;
- the wording.

When the sources state different terms, the difference is named:
1. `periods_differ`: both state a period, and the periods differ;
2. `currencies_differ`;
3. `amounts_differ`;
4. `terms_not_stated_by_every_source`: the same amounts, but terms stated
   by one source only.

The page shows every source's statement with its source and never picks
one.

**The Phase 3 readers stopped guessing** (`job_understanding` rules
3c1.2 → 4c.1, `job_requirements`, `posting_facts`):

| Before (3c1.2) | Now (4c.1) |
|---|---|
| "$" in a US posting = USD (marked "assumed") | "$" kept as the symbol; currency not stated |
| 1,000 or more, or "k", = per year (marked "assumed") | period not stated |
| job board amounts = USD, per year above 1,000 | neither stated |
| `posting_facts` salary currency always "USD" | the stated currency, else none |
| (no daily period) | "per day" / "daily" read |

Matching and ranking do not use salary. Their results are unchanged
(every historical evaluation reproduces; see section 7).

## 6. Discover

- **Card:**
  - one chip, only for an *older posting*, a job that *may be closed*,
    or a *closed* one, based on the opportunity's state;
  - nothing for unknown availability, so no warning repeats on every
    card;
  - the age reads "Posted …" (the source's date). An older posting shows
    its date beside the chip;
  - Phase 4C.1: for a job with several sources, the date is the earliest
    any source states (the date its chip and filters use), naming that
    source when it is not the one shown. "N days ago" counts calendar days
    in the calendar the date is shown in (section 11).
- **Details, "Dates and availability":**
  - the posting and closing dates "stated by" the source. A time written
    with its zone is shown in the reader's time zone; a date alone, or a
    time without a zone, is shown exactly as written;
  - "First found by this app" and "Last seen in a search";
  - one sentence saying what availability is based on. "May be closed"
    always adds "The link was not checked.";
  - for several sources, which source the opportunity's statement rests
    on;
  - the days of the "may be closed" searches are labelled as UTC dates,
    because the rule counts UTC days.
- **Sources list:** each source's own dates, and the salary it states,
  with the salary difference named.
- **Filters:** Posting date (last 30 days / over 30 days / not stated)
  and Availability (seen in the last 14 days / may be closed / closed /
  unknown).
  - Off by default: every saved job stays listed.
  - Counts per choice and removable chips.
- **Existing design:** no new colors, sidebar, typography or navigation.
  Semantic markup throughout: section with a heading, `dl` for the
  dates, fieldsets for the filters.

## 7. Evaluation

| Run | Result |
|---|---|
| Phase 4C matrix (`results/phase4c_freshness.json`) | 53/53 scenarios, 65/65 checks; false closures 0, missed closures 0, false or missed "may be closed" 0, closed without explicit evidence 0, invented posting dates 0, invented salary terms 0 |
| Metamorphic variants, run once (`results/phase4c_freshness_variants.json`) | 212/212 scenarios, 260/260 checks; the same zeros |
| Mutation checks (not committed; run by hand) | each deliberate rule break was caught: absent days 1 (F11), older at 29 days (F18-F20), recent at 13 days (F13), "$" = USD (S08), date-only closing at midnight UTC (F06), limited searches counted (F09, F25), failed searches counted (F09, F15, F25) |
| Historical evaluations (11 + Phase 4B) | all reproduce; `run_baseline` and `phase3c1` reproduce their regenerated current files |

The variants ran on b56474a. A later commit only shortened the list
response, and the base matrix still reproduces exactly after it.

**Salary before and after** (`results/phase4c_salary_changes.json`,
`evaluation/phase4c_salary_changes.py`). The frozen Phase 3C.1 labels
record the Phase 3C convention ("USD" for "$", "year" for large
amounts). They are unchanged, so the honest readings now score lower
against them:

| Measure | 3c1.2 | 4c.1 |
|---|---|---|
| Dev jobs, compensation fully correct | 17/17 | 0/17 |
| Held-out jobs | 17/17 | 1/17 |
| Dev salary snippets | 10/10 | 4/10 |
| Held-out salary snippets | 9/9 | 4/9 |
| Phase 3C regression set, salary field | 44/44 | 42/44 (J05, J44) |

Every one of these differences was classified. In each case the currency
or the period is not stated in the text, while the label assumed USD or
per year:

| Set | Currency only | Currency and period | Period only |
|---|---|---|---|
| Dev jobs | 13 | 4 | 0 |
| Dev salary snippets | 4 | 2 | 0 |
| Held-out jobs | 10 | 3 | 3 |
| Held-out salary snippets | 3 | 1 | 1 |

None differs in amount or kind, and no reading is wrong about something
the text states. The period-only cases were checked by hand: their texts
("Salary: $160,000 – $190,000", "Starting salary $52,000", ...) state no
period.

**Preserved files:**
- the 3c1.2 current results are kept as `phase3c1_results_rules_3c1_2.json`
  and `phase3c1_evaluation_rules_3c1_2.json` (hash-pinned);
- the first runs and frozen results are untouched.

## 8. Changed assertions (each commented in the test with the old value)

| Test | Change | Reason |
|---|---|---|
| `test_job_understanding.py` pay table, bonus case, details case | currency `None` for "$"; `None` period for "$80k–$110k" and "$120,000 – $140,000"; rules version `4c.1`; two cases added (US$ per week, per day) | "$" and large amounts no longer guessed |
| `test_phase3c_requirements.py` | "$180,000 - $220,000." period `None` | not stated |
| `test_phase4b_corrections.py` | `posting_facts` currency `None`; job board terms `None` and no "assumed" | no guess at all now (was: guess kept and marked) |
| `test_job_preferences.py` | salary currency `None` | same |
| `test_phase4a_discovery.py` | saved source-record keys allow the 4C keys | new stated fields |
| `test_job_analysis.py` (4 comparisons) | Discover-only keys (`freshness`, `opportunity_freshness`, `salary`, `source_freshness`) excluded where Find & Save or Applications responses are compared with Discover details | these facts are shown in Discover only |
| `test_matching_baseline.py` | 4C files may use reserved example domains, like 4B's | multi-source data |
| `test_populated_migrations.py` | 13 schemas (adds `13_c6ae6de.sql`); seeded 4B rows get their identity columns the way 4B start-up gives them | a 4B database never lacks them |
| `test_phase3e_api.py`, `test_phase3g_display.py` | fixtures built at a fixed clock (2026-12-01 12:00 UTC, their reference month) | ages depend on the date |
| frontend `phase3c1.test.js` | "$115,000 – $135,000 per year (currency not stated)" | "$" alone |
| frontend `discover.test.js` | "Posted 5 days ago" | the age is the source's posting date |
| frontend `discover.test.js` "list row shows the essentials", `phase4c.test.js` "a card shows one chip" (Phase 4C.1) | run with the time zone set to UTC; no assertion changed | their times were written for UTC, and "N days ago" now counts the reader's calendar days |
| `test_phase4c_freshness.py` (Phase 4C.1) | none changed | `earliest_posted` gained two keys; the test reads `job_id` only |

No test was removed, and no threshold or label was changed.

## 9. Performance

`evaluation/benchmark_phase4c.py` compares a `git archive` copy of Phase
4B (c6ae6de) with Phase 4C:
- the same synthetic Adzuna-shaped answers, on the same machine and
  Python, run one after the other;
- the median of 3 runs below 10,000 saved postings, one run from 10,000;
- each size also includes 10% extra copies from a second source.

Results are in `evaluation/results/phase4c_benchmark.json`. Each cell
reads Phase 4B → Phase 4C. Differences of a few percent are within
run-to-run noise.

| Measure | 100 | 1,000 | 5,000 | 10,000 | 20,000 |
|---|---|---|---|---|---|
| Searches alone (ms) | 1.8 → 2.1 (+14%) | 32.5 → 35.3 (+8%) | 129 → 142 (+10%) | 224 → 251 (+12%) | 466 → 514 (+10%) |
| Find & Save, all new (ms) | 587 → 579 (-1%) | 5,989 → 5,893 (-2%) | 29,947 → 29,435 (-2%) | 60,070 → 59,069 (-2%) | 120,416 → 118,478 (-2%) |
| Find & Save again, all saved (ms) | 19.9 → 22.2 (+11%) | 107 → 116 (+8%) | 498 → 534 (+7%) | 967 → 1,047 (+8%) | 1,931 → 2,146 (+11%) |
| List, cold (ms) | 87.9 → 92.0 (+5%) | 775 → 809 (+4%) | 3,893 → 4,078 (+5%) | 7,784 → 8,130 (+4%) | 15,697 → 16,366 (+4%) |
| List, warm (ms) | 34.1 → 39.2 (+15%) | 245 → 282 (+15%) | 1,181 → 1,372 (+16%) | 6,933 → 7,295 (+5%) | 14,138 → 14,911 (+5%) |
| List size (KB) | 415 → 486 (+17%) | 4,152 → 4,857 (+17%) | 20,789 → 24,315 (+17%) | 41,590 → 48,642 (+17%) | 83,260 → 97,374 (+17%) |
| List peak memory (MB) | 5.3 → 5.7 (+8%) | 48.9 → 53.2 (+9%) | 236 → 257 (+9%) | 426 → 468 (+10%) | 785 → 870 (+11%) |
| Details (ms) | 6.8 → 8.3 (+21%) | 45.5 → 48.0 (+5%) | 180 → 185 (+3%) | 4,984 → 4,967 (-0%) | 9,971 → 10,026 (+1%) |
| Dashboard (ms) | 6.1 → 6.2 (+2%) | 41.0 → 41.9 (+2%) | 155 → 159 (+3%) | 4,950 → 4,935 (-0%) | 9,874 → 9,831 (-0%) |
| Trends (ms) | 5.6 → 5.9 (+6%) | 48.2 → 50.3 (+4%) | 201 → 205 (+2%) | 8,913 → 8,899 (-0%) | 17,828 → 17,792 (-0%) |
| Grouping, cold (ms) | 18.7 → 19.5 (+5%) | 105 → 105 (+0%) | 470 → 471 (+0%) | 947 → 954 (+1%) | 1,851 → 1,865 (+1%) |
| Duplicate review (ms) | 3.2 → 3.4 (+5%) | 30.1 → 31.9 (+6%) | 101 → 103 (+3%) | 215 → 221 (+3%) | 372 → 383 (+3%) |
| Freshness of every posting (4C, ms) | 1.8 | 30.0 | 110 | 233 | 414 |
| Observation rows after the runs (4C) | 200 | 2,000 | 10,000 | 20,000 | 40,000 |
| Start-up upgrade (4C, ms) | 1.7 | 2.0 | 2.0 | 2.3 | 2.4 |

**Regressions, reported as measured:**
- **The list response is 17% larger** (83 MB → 97 MB at 20,000). Every
  row carries its freshness and its opportunity's freshness.
  - The warm list read is 5-16% slower, and the list's peak memory 8-11%
    higher.
  - The cold list read is 4-5% slower.
- **Find & Save of already-saved postings is 7-11% slower:** the run
  records each search and each returned posting in one extra
  transaction.
- **The searches alone are 8-14% slower**, because they keep the search
  records: about 50 ms at 20,000 postings.
- The details of a job at 100 saved postings went from 6.9 to 8.3 ms
  (about 1.5 ms for the per-source freshness and salary). From 1,000
  postings up, the difference is within noise.

**Unchanged** (within noise): saving new postings, the details from 1,000
up, the dashboard, trends, grouping and duplicate lookups. Working out
the freshness of every saved posting takes 0.4 s at 22,000 postings, and
the start-up upgrade 2 ms.

**Why the list was not trimmed:** the frozen API contract (section 1)
says the list and the details give the same `freshness`, and the frozen
runner checks it. A compact list form would change a frozen evaluation,
so it was left for the owner to decide. Server-side pagination (Phase
4F) removes most of the list's size in any case.

**Carried over:** the 4B matching-cache cliff above about 8,000 saved jobs
(details, dashboard and trends at 10,000 and 20,000) is unchanged. It is
left for Phase 4F with pagination.

## 10. Limitations

- **Adzuna gives no closing date or status, and with one result per
  search its searches are exhaustive only when they return nothing.** For
  today's only live provider, availability is in practice "recently
  observed" or "unknown". "May be closed" needs a provider whose searches
  can return everything, or searches that return nothing.
- **The age of an Adzuna posting depends on Adzuna's `created` date.**
  That date may be a re-listing date; this app cannot tell.
- **Observations grow by one row per posting per run.** There is no
  pruning yet (4F, with pagination).
- **The description reader still recognizes a fixed set of currency
  signs and codes.** Other currencies stay "not stated".
- **The frozen Phase 3C.1 labels encode the old convention.** Their
  compensation scores fall for that reason alone (section 7). The labels
  were not changed.
- **This is not an independent evaluation:** one author wrote the
  policy, the matrix and the code.
- **No real-device or screen-reader testing** was performed.

## 11. Phase 4C.1: date consistency and grouped posting accuracy

The owner's review found two genuine errors in how Discover showed
posting dates. Both were display errors: the frozen policy, its
thresholds, the stored dates and every evaluation result are unchanged.

### What was wrong

1. **Grouped jobs used two different dates.** The chip and the filters
   used the opportunity's earliest stated date (correct: the frozen
   rule). The card's "Posted …" and the details used the shown source's
   own date. One job read "Posted Dec 9, 2026 · Older posting" and was
   listed under "Posted over 30 days ago", while the details never
   mentioned the Nov 11 date that made it older.
2. **The count and the date were in different calendars.** Since the
   Phase 4C time-zone fix, a stated time with its zone is shown in the
   reader's time zone, but "N days ago" was still counted from the UTC
   date. In New York at noon, a posting stated at 02:00 UTC on Dec 7 read
   "Posted Dec 6, 2026 · 13 days ago"; Dec 6 to Dec 20 is 14 days.

### What changed (Discover only)

- **One posting date per job.** For several sources it is the earliest
  any source states; otherwise the posting's own. Used by the card, the
  details header, the chip, the filters and the "Newest" sort. When it
  comes from a source other than the one shown, that source is named:
  - the details header: "Posted Nov 11, 2026 (earliest source: Board B)";
  - the card: "Posted Nov 11, 2026" on its facts line, and "Available
    through 2 sources · earliest date from Board B" on its sources line.
    The facts line is limited to two lines, which would cut the name off.
- **Details, "Dates and availability", for several sources:**
  - "Earliest posting date (all sources)", stated by …;
  - "This source's posting date", stated by …;
  - "First found by this app" and "Last seen in a search", as before.

  Each source's own dates are kept and still listed in the sources list.
- **Calendar days.** "N days ago" is the number of calendar days from the
  date as shown to today, both in the same calendar: the reader's for a
  stated time with its zone, the date as written for a date alone (never
  moved between time zones). Daylight saving changes nothing, because
  only calendar dates are compared.
- **No conflicting count.** The UTC rule decides the chip and the
  filters. Whenever the reader's calendar and the UTC rule fall on
  different sides of the 30-day line, in either direction, only the date
  is shown, without "N days ago". This also applies beyond 30 days, and
  to a date in the future. Likewise, "over 14 days ago" in the
  availability sentence is said only when the reader's calendar agrees.
- **First found before the posting date.** When this app first found a
  job on an earlier day than the date its source now states, the details
  say: "This job was first found before its current posting date. The
  source may have updated or reposted it." Nothing claims a repost.
  - For a date alone, the day must be earlier both in UTC and in the
    reader's calendar, since such a date has no zone.
  - Sample jobs never show the note.
- **Today moves at midnight.** The cards' "today" is refreshed at the
  reader's midnight by one timer, with no network request.
- **Backend (additive):** the opportunity's `earliest_posted` also
  carries the date as its source wrote it (`text`, `precision`), so the
  page can show it in the same calendar as every other stated date. The
  date, source, job id and age are unchanged.

### What did not change

- The frozen policy (rules version 4c.1), the 14- and 30-day thresholds,
  and the UTC age and availability rules behind the chips and filters.
- The Phase 4C matrix (53/53 scenarios, 65/65 checks), the salary file,
  and all 12 historical evaluations reproduce exactly.
- Each source's stated dates; no date was changed or invented.

### Tests

- `backend/test_phase4c1_dates.py` (2 tests): the earliest date keeps
  its written text and precision; a single posting has none.
- `frontend/src/phase4c1.test.js` (9 tests). Every time-zone test runs
  in UTC, America/New_York, America/Los_Angeles, Asia/Kathmandu,
  Pacific/Pago_Pago and Pacific/Kiritimati. They cover:
  - grouped card, chip, filters, sort and details;
  - card and header agreement;
  - date-only values;
  - midnight, daylight saving (Nov 1, 2026 and Mar 14, 2027), month,
    leap-year (Feb 29, 2028) and year boundaries;
  - the 14- and 30-day lines in both directions;
  - the first-found note.
- The whole frontend suite was run in each of the six zones. The only
  failure is the known `documents.test.js` one at UTC-11 and UTC+14,
  left for Phase 4D.

### Screenshot data (the second observation)

The Phase 4C screenshots showed jobs "first found" weeks before their
posting date. That came from the synthetic fixtures, not the app: the
fake providers returned postings dated in December in runs whose clock
was set to November. The Phase 4C.1 harness instead:
- places every date relative to the run;
- lets a provider return a posting only once its stated date has come;
- adds one explicit repost scenario (first found 40 days ago with a date
  42 days ago; today the source states 2 days ago).

Only that scenario is first found before its posting date.

### Browser review

Offline, in headless Chrome, at 6 widths (1440, 1024, 820, 390, 320
and 200% zoom). Time zones were emulated on desktop in all six zones
above, and on phone in Pago Pago. Before and after were taken against
a `git archive` copy of the Phase 4C commit on the same seeded data.

- **Checks:** 485 of 485 passed, and 190 page audits found no issue.
  No outbound connection was made.
- **Counts:** in every zone, the count shown equals the reader's
  calendar days, computed in the check apart from the app.
- **Midnight:** a card moved from "6 days ago" to "7 days ago" at the
  reader's midnight without a reload. The only request meanwhile was the
  app's existing 30-second connection check to its own backend.
- **Not checked:** at 320 px the card's facts line is limited to two
  lines, which hides the posting date on long cards, as it did in
  Phase 4C. The details show it.

Output: `~/AI-Job-Agent-review/phase4c1-screenshots-2026-12-21-0106/`.

### Limitations

- The details panel reads the clock when it is drawn; only the cards
  have the midnight timer. Opening the details again after midnight
  shows the new count.
- A date written without a zone cannot be placed in any one calendar. It
  is shown and counted as written, and the first-found note for it needs
  an earlier day in both UTC and the reader's calendar.
- The app's existing 30-second connection check to its own backend
  continues as before; the midnight refresh adds no request.
