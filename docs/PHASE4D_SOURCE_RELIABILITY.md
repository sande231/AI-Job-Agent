# Phase 4D: source reliability, transparency, user controls and performance

> **Phase 4D.1 (2026-12-22):** the owner accepted Phase 4D with corrections.
> The salary reader, the link wording, the drawers' offline protection and
> the 320 px sort were corrected in Phase 4D.1. See
> `docs/PHASE4D1_SALARY_AND_RESILIENCE.md`. The text below describes Phase
> 4D as reviewed.

Status: implemented, tested and documented on `phase2-ui-redesign-sanitized`.
Waiting for the owner's review. Nothing has been pushed or merged, and
Phase 4E has not started.

Phase 4D answers three questions about where saved jobs come from, using
only what this app already saved and recorded:

- **What do I know about each source?** Counts with their units: postings
  saved, jobs, short excerpts, missing or unusable links, repeats,
  possible reposts, posting warnings, dates and availability, and each
  source's search history. There is no score, percentage, ranking or fraud
  claim. Anything not recorded says "Not recorded", never zero. No link is
  ever visited, so none is ever called broken.
- **Can I stop seeing a source?** Yes. "Hide from my lists" removes its
  postings from Discover Jobs, the Dashboard and job trends. Nothing is
  deleted, Applications stay whole, Find & Save still searches the
  source, and "Show again" brings everything back.
- **Can the list be lighter?** Discover now reads a compact list: one row
  per job with the fields a card needs. Full details load when a job is
  opened, as before.

It also fixes the narrow-card layout at 320-430 px, makes the open
details move at midnight with the cards, and fixes the time-zone-dependent
`documents.test.js`. A separate, versioned salary evaluation is run
against the unchanged reader.

## 1. Start state and baseline

- **Branch and commits:** `phase2-ui-redesign-sanitized` at c3bc26c, tracking `origin/phase2-ui-redesign`; `main` at 55ef9ab; clean tree; noreply author address.
- **Backup:** `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261221-234345.before-phase4d.bundle`. Before any change it was verified ("is okay"), restore-tested in a mirror clone, checked with fsck (no errors), and compared: every branch tip and every branch's tracked files matched. Every earlier backup is kept.
- **Baseline:**
  - backend 2187 passed;
  - frontend 542, passing in UTC, New York, Los Angeles and Kathmandu, and 541/542 in Pago Pago and Kiritimati (`documents.test.js`, section 9);
  - every historical evaluation reproduced: the 12 Phase 3 files, Phase 4B, the 4C salary changes, the 4C matrix and its 212 variants.
- **Real database:** `backend/applications.db` was never opened. Its SHA-256 (ef8938cc…5ab250) was the same at the start and at the end.

### Why the Phase 4C.1 before/after screenshots showed different totals

The 4C.1 "before" and "after" galleries showed different recommended
totals (17 vs 19), "other saved" totals (9 vs 10) and possible-duplicate
counts (2 vs 6). The cause is the harness, not the code:
- both seed logs are identical (30 postings, 26 jobs, 2 to review);
- the "after" desktop run took its browser Find & Save step before the comparison shots. That step made 10 browser provider requests (2 to the job board), saved 3 new jobs and 1 more source, and the database then held 34 postings;
- the "before" run took only the comparison steps, on the 30-posting seed;
- "Seen Dec 21" against "Seen Dec 20" came from the seed's "now", taken from each backend's own start time (06:07 against 06:20 UTC), on either side of midnight in New York.

The grouping and counting code was not at fault. The Phase 4D harness
fixes the time (2026-12-21 17:00 UTC) for the data, the app's clock and
the browser's clock. "Before" and "after" take the same steps, in the same
order, before any step that changes data.

## 2. The policy and the matrix, frozen before the code

Commit 4afbe32 froze the following before any Phase 4D rule existed:
- `backend/evaluation/ground_truth/phase4d_reliability_policy.md` (rules 4d.1);
- the scenario matrix `evaluation/dataset/reliability_phase4d.json` (33 scenarios over every required area, each count worked out by hand) and its generator;
- the API-level runner `evaluation/phase4d_reliability.py`;
- the Phase 4C.1 schema `test_data/legacy_schemas/14_c3bc26c.sql`.

Their hashes are pinned in `test_phase4d_evaluation.py`. One author
wrote the policy, the matrix and the code, so this is a specification
test, not an independent evaluation.

### Units, denominators and windows (rules 4d.1)

| Fact | Unit | Counted over | Window |
|---|---|---|---|
| Saved postings | posting | the source's saved postings | all time |
| Jobs | job (Phase 4B group) | groups containing one of its postings | all time |
| Jobs also listed by another source | job | those groups with a posting of another source | all time |
| Full description / short excerpt / no description | posting | its saved postings | all time |
| Web address / no link / not a complete address / not offered as a link / application link | posting | its saved postings | all time |
| Confirmed broken | always 0 | - | this app never visits a link (Phase 4D.1: no longer shown; the drawer says "Link availability: Not checked") |
| Not checked | posting | postings with any link | - |
| Same job again from this source / also from another / possible duplicates | posting | its saved postings | current groups |
| Posted again with a later date (confirmed) | posting | grouped postings of the same source where a sibling states an earlier date (the later one counts) | current groups |
| Date may have changed (possible) | posting | the stated date moved later between observations, or first found on an earlier UTC day than the date stated now | all observations |
| Posting warnings: instructions aimed at AI tools, too little information | posting | its saved postings (Phase 3B checks of the text) | current text |
| Posted in the last 30 days / over 30 / not stated | posting | its saved postings | the 4C rule (UTC calendar days) |
| Availability (recently seen, possibly closed, closed, unknown; closed here but listed elsewhere) | posting | its saved postings | the 4C rules |
| Runs: recorded, complete, partial, failed, asked to wait, outcome not recorded | Find & Save run | runs that searched this source | all time |
| Searches planned / finished / failed / not tried | search | those runs | all time |
| Requests sent; results received, unusable, without a link | request / result | Phase 4D runs only (`null` if there are none) | all time |
| Last successful search, last failed or partial run, last time a posting was seen | time | - | - |

- **Postings, not observations.** A posting found again is the same saved posting. It is never counted as new.
- **Results, not postings.** "Results received" counts what the source sent, so repeats count again there.
- **Provider limits and employer information are kept apart.** Excerpts, links, repeats and search outcomes describe what the source sent. Warnings, dates and closings describe what the posting says. The drawer keeps these in separate sections.
- **Sample data** is never searched. Its search facts are `null` ("never searched").

### Source keys and names

A source is the posting's provider id (Phase 4B identity: `adzuna`,
`board_b`, `employer_feed`, ...). Hand-added jobs are `manual`, and the
built-in sample jobs are `sample`. The name shown is the one on the
source's latest saved posting. The type comes from the posting's record
(`aggregator`, `employer_feed`, `public_board`), falls back to Phase 4B's
legacy table for Adzuna and sample jobs, and is otherwise "Source type
not recorded".

## 3. Implementation

### Backend

- **`database/source_settings.py` (new):**
  - two additive tables (section 6): the person's hidden sources, and one outcome row per provider per Find & Save run;
  - hide and restore use `BEGIN IMMEDIATE` and an upsert.
- **`services/discovery/orchestrator.py`:** each provider outcome also records its start time and the results it dropped for a missing or unsafe link. These stay on the server; the public outcome sent to the page is unchanged.
- **`POST /jobs/live-discover-and-save`:**
  - records each provider's outcome after every run, including a run that ends in an error (502). Phase 4C still records no search and no observation for such a run;
  - the run summary gains `hidden.saved_postings`: the new postings that came from a hidden source.
- **`services/source_reliability.py` (new):**
  - every fact, in one pass over the saved postings, with the evidence behind each count;
  - the Phase 3B text checks are cached by a digest of the text;
  - each source's search history comes from the Phase 4D run records, plus the Phase 4C search records for runs from before Phase 4D ("outcome not recorded").
- **`services/source_visibility.py` (new):** the display layer over the Phase 4B groups. With nothing hidden, every answer is the Phase 4B one.
- **Endpoints (all local; none contacts a provider, visits a link or calls the AI):**
  - `GET /sources`: every source with its facts, whether it is hidden, and what hiding it would do;
  - `GET /sources/{key}/evidence?fact=...`: up to 25 postings behind one count (title, company and what was found);
  - `POST /sources/{key}/hide`, `POST /sources/{key}/restore`, `POST /sources/restore-all`. A source with no posting, run or setting gets 404.
- **`GET /discovered-jobs`:**
  - leaves out hidden sources' postings;
  - adds `visibility` (hidden sources, hidden postings, all hidden) and `list_contract`;
  - `?view=compact` gives the compact list (section 5).
- **Details, the Dashboard, job trends and duplicate review** use the same visibility layer (section 4).

### Frontend

- **Manage sources** (`components/discover/ManageSourcesDrawer.jsx`, `sources.js`):
  - opened from a link beside "What your saved jobs ask for", and loaded only when opened;
  - each source shows its name, type, a one-line summary, and folded sections: Saved postings, Links, Duplicates and reposts, Posting warnings, Posting dates and availability, Searches. Every count has its unit and a one-line explanation;
  - "Show postings" loads the evidence for a count. It contains no links;
  - "Hide from my lists" and "Show again" each confirm first, saying what will happen; "Show all sources" appears when any source is hidden;
  - it is a modal dialog: focus moves in, Escape closes it, and focus returns to the opener;
  - it has loading, error (with Try again), empty and all-hidden states. If its code cannot be loaded (offline), a small message replaces it.
- **Discover:**
  - reads the compact list. A job's details show their skeleton until its full record loads;
  - a note says how many postings are hidden, and "Every source is hidden" has its own empty state with the way back;
  - the run summary says how many new postings came from a hidden source.
- **Narrow cards (below 480 px):** the card's column joins the card's grid, so the match label moves directly under the title. The title, company, date and source keep the card's width, and card text is at least 12 px. Wider layouts are unchanged (the desktop grid rule is untouched, and the before/after geometry is compared in section 8).
- **One shared today** (`useToday.js`): the cards and the open details read the same "today".
  - It moves at the next local midnight or the next UTC midnight, whichever comes first. The UTC boundary matters because the frozen rules behind chips and filters count UTC days.
  - It also checks the day when the page becomes visible, gets focus or is shown again (after sleep, or a background tab, where timers are delayed).
  - One timer for every reader, and none while nothing reads it. No polling, no network.
- **Availability explanations:** the first sentence is shown, and "More about availability" opens the rest (more detail, the other sources, the found-before-posted note). The text is in the page, folded.

## 4. Hidden sources: what changes where

| Place | With a source hidden |
|---|---|
| Discover lists, counts, tabs, filters and sorting | its postings are left out. A job with another visible source stays, shown through the person's chosen posting or the Phase 4B representative if visible, else the best visible one by the Phase 4B order. Restoring brings back the original choice |
| A card | counts only visible sources; dates, pay, link and name come only from visible sources (the earliest date too) |
| A job's details | the hidden sources are not listed; `hidden_sources` says how many, never which |
| A hidden source's own posting | can still be opened by its id (for example from Applications) |
| Dashboard | counts and top jobs without hidden postings |
| Job trends | without hidden postings, except the Applications scope (every application) |
| Duplicate review | pairs involving a hidden posting are not shown |
| Find & Save | still searches the source and saves its new postings (kept hidden); the summary says how many |
| Applications, interviews, documents, notes, match evidence, grouping decisions, search and observation records | unchanged and never hidden |
| Ranks | computed over every saved posting, as before. Hiding never moves a visible job's rank |
| Hiding itself | never automatic; explained before it happens; repeated requests change nothing; `restore-all` is the way back from "every source hidden" |

## 5. The compact list contract (amendment to the Phase 4C list contract)

The owner approved a compact list at the Phase 4C review (decision 1).

- **`GET /discovered-jobs` (`list_contract: "full-1"`):** unchanged. Every visible saved posting with every field, as Phase 4C froze it, so the frozen Phase 4C runner still reads it. The two added keys are `visibility` and `list_contract`.
- **`GET /discovered-jobs?view=compact` (`"compact-1"`):** one row per visible job, the posting shown for it. Each row keeps:
  - `id, title, company, location, source, status, match_score, analysis_status, analysis_state, analysis_outdated, analysis_checks, matching_skills, missing_skills, eligibility_statements, preference_fit, posting_facts`;
  - `local_match`: what the label, coverage, career areas, level, conflicts, filters, review flags, reasons, skills and rank need. Left out: `explanation` and `guidance`;
  - `freshness`: availability, age, state, source and the stated posting date (with `in_future`/`passed`). Left out: the closing date, first and last seen, and the evidence;
  - `opportunity_freshness`: availability, age, state, sources, earliest posted date. Left out: the supporting posting and the counts by availability;
  - `duplicates`: opportunity id, representative, sources, possible duplicates, grouped by you. Left out: the list of member ids.

Everything left out is in `GET /discovered-jobs/{id}`, which the page
reads once when a job is opened, as before. No per-row request was added.

- **Consistency:**
  - a backend test checks that each compact row is a subset of its full row, value for value;
  - a frontend test derives the cards from both lists and requires identical cards (apart from the left-out fields), filter options and sort orders, and identical card HTML in six zones;
  - both tests use this backend's own output (`frontend/src/testing/fixtures/phase4d_lists.json`, regenerated with `UPDATE_FIXTURES=1`);
  - that test found one omission (the stated date's `in_future`/`passed` flags), which was fixed before commit.
- **Deferred to Phase 4F:** pagination, pruning and caching.

## 6. Database and migrations

Additive only (see `docs/MIGRATIONS.md`):
- `source_settings`: one row per source hidden or restored;
- `provider_runs`: one row per provider per run, with no personal data and no provider text;
- one index.

Nothing is backfilled. A run from before Phase 4D is known only from its
search records, so its requests and results stay unknown.

**Tested:** upgrades from populated Phase 4C.1 databases (three times;
rows and applications unchanged; new tables empty), a restart (the hidden
setting stays), six threads hiding and restoring at once (one row per
source, no error), and repeated migrations. Nothing is pruned.

## 7. Evaluation

### Source reliability matrix (rules 4d.1)

`results/phase4d_reliability.json`: **33/33 scenarios, 609/609 checks.**
Acceptance counts: broken-link claims 0, lost rows 0, provider requests
on any read 0, application changes 0, rank changes 0, hidden-source leaks
0. No scenario was changed after the freeze.

**Negative tests:** six forbidden behaviours were put into the app on
purpose, and the frozen matrix caught every one (each test runs the
whole matrix in a separate process):
- postings found again counted as new;
- a missing link called broken;
- hiding that deletes;
- a hidden source still shown;
- applications hidden with their source;
- unknown counts shown as zero.

### Salary (labels version 4d.1)

The guide `ground_truth/phase4d_salary_label_guide.md` and two hand-written
sets (dev 35, held-out 35, different wording, every required area in
both) were frozen in 55b8ca2 before the reader was run on any case. The
reader was not changed in Phase 4D, and the held-out set was read once.
The Phase 3C.1 labels are unchanged.

| Measure | Dev | Held-out |
|---|---|---|
| Cases fully correct | 28/35 | 28/35 |
| Statements matched / missed / unsupported | 20 / 4 / 2 | 19 / 5 / 2 |
| Amount (matched) | 20/20 | 19/19 |
| Currency (matched) | 19/20 | 19/19 |
| Period (matched) | 20/20 | 19/19 |
| Kind (matched) | 20/20 | 19/19 |
| Currency or period given where none was stated | 0 | 0 |
| Conflicts between sources | 5/5 | 5/5 |

**Every disagreement** (also in the results file):
- **Missed (an amount stated but not read):**
  - D01 "22 USD per hour" and H01 "Hourly wage: 24 USD": an amount written before its code;
  - D08 "INR 25,000", H07 "AUD 65,000" and H08 "₹40,000": currencies outside the reader's list;
  - D24 "19 to 23 dollars" and H24 "between 15 and 18 dollars": ranges in words;
  - D28 "a one-time payment of €2,000" and H28 "a lump sum of $5,000": lump sums.
- **Wrong currency:** D07 "A$30": read as no currency (should be AUD). This is a missed fact, not an invention.
- **Unsupported (a statement where the guide has none):**
  - D14 commission income ("top performers earn up to $2,000 a month in commission");
  - D18 and H18 another job's salary ("Our senior engineers earn $150,000 a year"; "Full-time analysts here start at $85,000 a year after graduation");
  - H29 tuition reimbursement ("Tuition reimbursement up to $5,250 per year").

These are the errors that matter most: a person could read them as this
job's pay. They are reported here and left for a later, approved change
to the reader.

## 8. Performance

`evaluation/benchmark_phase4d.py` compares a `git archive` copy of Phase
4C.1 (c3bc26c) with Phase 4D. `benchmark_phase4d_frontend.mjs` measures
the page's own list code on the full and compact lists that the 4D backend
returned.

**Method:**
- the same synthetic Adzuna-shaped answers as the Phase 4A-4C benchmarks, with 10% extra copies from a second source. These rarely group, because the cross-aggregator rule needs a shared identifier, so the compact list has about as many rows as the full one: its gain is fewer fields per row, not fewer rows;
- the same machine (Apple M4, 16 GB) and the same Python 3.14.4; Node 25.9;
- run one after the other (Phase 4D, then 4C.1), with no browser or test running at the same time;
- the median of 3 runs below 10,000 saved postings, and one run from 10,000;
- "cold" means the matching and grouping caches were cleared first; "warm" means read again at once;
- peak memory comes from a second cold read under `tracemalloc`;
- the frontend figures are medians of 3 runs, rendering with `renderToHtml` (no browser layout).

Results are in `evaluation/results/phase4d_benchmark.json`. Each cell of
the first table reads Phase 4C.1 → Phase 4D. Differences of a few percent
are within run-to-run noise. Phase 4D ran first, so its small advantage
is probably order, not code.

| Measure | 100 | 1,000 | 5,000 | 10,000 | 20,000 |
|---|---|---|---|---|---|
| Find & Save, all new (ms) | 614 → 586 (-5%) | 6,054 → 5,848 (-3%) | 30,320 → 29,581 (-2%) | 60,768 → 59,178 (-3%) | 121,846 → 118,615 (-3%) |
| Find & Save again (ms) | 22.3 → 22.0 (-1%) | 116 → 116 (+0%) | 536 → 537 (+0%) | 1,054 → 1,041 (-1%) | 2,107 → 2,082 (-1%) |
| Full list, cold (ms) | 93.2 → 89.9 (-4%) | 816 → 805 (-1%) | 4,094 → 4,063 (-1%) | 8,182 → 8,121 (-1%) | 16,621 → 16,419 (-1%) |
| Full list, warm (ms) | 39.5 → 38.0 (-4%) | 281 → 278 (-1%) | 1,363 → 1,355 (-1%) | 7,467 → 7,419 (-1%) | 15,051 → 14,973 (-1%) |
| Full list size (KB) | 486 → 486 (+0%) | 4,858 → 4,858 (+0%) | 24,314 → 24,314 (+0%) | 48,642 → 48,642 (+0%) | 97,374 → 97,374 (+0%) |
| Full list peak memory (MB) | 5.74 → 5.74 (+0%) | 53.2 → 53.2 (+0%) | 257 → 257 (+0%) | 468 → 468 (+0%) | 870 → 870 (+0%) |
| Details (ms) | 8.54 → 8.08 (-5%) | 49.3 → 48.7 (-1%) | 186 → 193 (+4%) | 4,995 → 4,966 (-1%) | 9,998 → 9,922 (-1%) |
| Dashboard (ms) | 69.8 → 67.0 (-4%) | 568 → 562 (-1%) | 2,880 → 2,850 (-1%) | 5,835 → 5,804 (-1%) | 11,663 → 11,537 (-1%) |
| Trends (ms) | 5.77 → 5.69 (-1%) | 50.5 → 50.8 (+1%) | 209 → 211 (+1%) | 8,892 → 8,800 (-1%) | 17,800 → 17,612 (-1%) |
| Duplicate review (ms) | 3.34 → 3.46 (+4%) | 32.1 → 32.2 (+0%) | 108 → 110 (+2%) | 215 → 219 (+2%) | 387 → 399 (+3%) |
| Grouping, cold (ms) | 19.7 → 19.4 (-1%) | 108 → 105 (-2%) | 475 → 470 (-1%) | 944 → 937 (-1%) | 1,865 → 1,858 (-0%) |

| Phase 4D only | 100 | 1,000 | 5,000 | 10,000 | 20,000 |
|---|---|---|---|---|---|
| Compact list, cold (ms) (vs full) | 81.5 (-9%) | 727 (-10%) | 3,640 (-10%) | 7,359 (-9%) | 14,746 (-10%) |
| Compact list, warm (ms) (vs full) | 29.6 (-22%) | 197 (-29%) | 952 (-30%) | 6,490 (-13%) | 13,246 (-12%) |
| Compact list size (KB) (vs full) | 234 (-52%) | 2,371 (-51%) | 11,922 (-51%) | 23,851 (-51%) | 47,746 (-51%) |
| Compact list peak memory (MB) (vs full) | 4.62 (-20%) | 42.1 (-21%) | 202 (-21%) | 341 (-27%) | 578 (-34%) |
| Manage sources: GET /sources, cold (ms) | 23.3 | 127 | 569 | 2,054 | 4,138 |
| GET /sources, warm (ms) | 15.5 | 49.1 | 196 | 400 | 821 |
| GET /sources size (KB) | 2.40 | 2.40 | 2.40 | 2.40 | 2.40 |
| GET /sources peak memory (MB) | 1.96 | 15.5 | 70.2 | 140 | 281 |
| Evidence for one count (ms) | 15.2 | 47.3 | 191 | 387 | 798 |
| Hide a source (ms) | 18.6 | 61.2 | 248 | 502 | 999 |
| Compact list with it hidden, cold (ms) | 80.6 | 705 | 3,608 | 7,246 | 14,561 |
| Show it again (ms) | 19.2 | 64.2 | 270 | 531 | 1,056 |

| Frontend, full → compact | 100 | 1,000 | 5,000 | 10,000 | 20,000 |
|---|---|---|---|---|---|
| JSON.parse (ms) | 0.99 → 0.48 | 9.06 → 4.73 | 46.0 → 23.3 | 91.2 → 47.3 | 200 → 94.6 |
| Cards derived (ms) | 0.64 → 0.52 | 5.86 → 4.71 | 32.7 → 20.4 | 61.4 → 44.7 | 107 → 83.0 |
| Heap after deriving (MB) | 0.40 → 0.66 | 9.93 → 6.69 | 49.6 → 33.7 | 99.1 → 67.3 | 198 → 135 |
| Filter options (ms) | 0.14 → 0.11 | 0.86 → 0.78 | 5.29 → 5.52 | 11.8 → 10.9 | 27.0 → 25.4 |
| Filter (ms) | 0.05 → 0.04 | 0.21 → 0.19 | 1.21 → 0.81 | 2.20 → 2.05 | 4.63 → 4.36 |
| Every sort (ms) | 0.19 → 0.16 | 2.12 → 1.97 | 9.97 → 9.90 | 18.8 → 18.7 | 38.1 → 40.4 |
| Render the list (ms) | 19.4 → 19.7 | 39.8 → 36.3 | 165 → 158 | 330 → 465 | 825 → 824 |


**What this shows:**
- **No regression on any existing path.** Every Phase 4C.1 measure is within -5% to +4%, and the full list is byte-for-byte the same size: its two added keys are about 100 bytes.
- **The compact list is half the size** (-51%). Its peak memory is 20-34% lower; it is about 10% faster cold and 12-30% faster warm. In the page, `JSON.parse` takes half the time, deriving the cards 20-40% less, and the heap after deriving is about a third smaller.
  - Filtering, sorting and rendering do not change, because they use the same card fields.
  - One render at 10,000 (465 ms against 330 ms) is a single outlier between the two equal sizes either side; the three runs varied by that much.
- **The cost that remains is the number of rows,** not their size: about 15 s cold for 22,000 postings. Pagination, pruning and caching are Phase 4F.
- **Manage sources** is one read of 2.4 KB whatever the number of postings: 0.1 s cold at 1,000 postings, 0.6 s at 5,000 and 4.1 s at 20,000 (0.8 s warm). It is computed only when the drawer is opened, never with the list. Hiding or showing a source again takes under 0.3 s up to 5,000 postings.
- **Not measured:** a real browser's layout and paint for very long lists, slow devices, and network transfer time.

## 9. `documents.test.js` in every zone

- **Cause:** the document library shows a document's update time in the reader's zone (`formatTimestamp`), as it should. The test's fixture time is 2026-12-16T10:00:00+00:00, and the test expected "Updated Dec 16, 2026" everywhere. In Pacific/Pago_Pago (UTC-11) that instant is Dec 15, 11:00 PM; in Pacific/Kiritimati (UTC+14) it is Dec 17, 12:00 AM.
- **Fix:** the test renders the section in each of the six zones and expects that zone's own date and time, written out in the test. The production code is unchanged. Nothing was skipped or loosened: one zone-independent match became six exact ones.
- **Result:** the whole frontend suite passes in UTC, America/New_York, America/Los_Angeles, Asia/Kathmandu, Pacific/Pago_Pago and Pacific/Kiritimati.

## 10. Browser and accessibility checks

Output: `~/AI-Job-Agent-review/phase4d-review-2026-12-22-0029/`
(gallery, audit log, network records, harness).

**Setup:**
- headless Chrome through the DevTools protocol, with one fresh temporary backend per width and scenario;
- synthetic data. Adzuna's adapter runs against a scripted fake job board with fake keys; the employer feed and Board B are the test-only fake provider;
- outbound network blocked, no job link visited, no AI;
- one fixed time for the data, the app's clock and the browser's clock (2026-12-21 17:00 UTC);
- "before" is Phase 4C.1 (c3bc26c, `git archive`) on the same data, taking the same steps in the same order before any step that changes data.

**Coverage:**
- widths 1440, 1024, 820, 430, 390, 375, 360 and 320 px, and 200% zoom (a 1440 x 900 window, 720 CSS px);
- no saved jobs, at desktop and phone width;
- the midnight check in America/New_York and Pacific/Kiritimati;
- before and after at 1440, 390 and 320 px.

**Results:**
- **511 of 511 checks passed, and 178 of 178 page audits**: visible labels, names on buttons, contrast, text size and horizontal overflow;
- 178 screenshots;
- 0 outbound connections, and no fake key in any file or log;
- browser provider requests: none except the two deliberate Find & Save runs (10 requests each, 2 to the job board).

**What was checked:**
- **Manage sources:**
  - opening it reads only `GET /sources`, and no provider is contacted;
  - it is a labelled modal dialog, and focus moves in;
  - no score, percentage or rating words, and no links;
  - links are never called broken, and every count has a unit;
  - sections open from the keyboard (Enter);
  - every button is at least 24 x 24 px;
  - the evidence names postings without links;
  - Escape closes it and focus returns to "Manage sources";
  - no sideways scrolling at any width or at 200% zoom.
- **Hiding:**
  - explained before it happens, with focus on Cancel;
  - the list notes the hidden postings, and no card or detail names the hidden source;
  - the grouped Payments job stays, through its other sources;
  - the Dashboard never names the hidden source, and the application from Board B stays in Applications;
  - Find & Save says a new posting came from a hidden source, and the job board's 429 left the run partial and not retried;
  - every source hidden leads to its own empty state, and Show all sources brings everything back, including "Available through 3 sources".
- **States:**
  - loading (a held request);
  - error with Try again (a failed request);
  - offline after the drawer was used once (the server error message);
  - offline before it was ever opened (the new "could not open" message with one Close button, and the page still works);
  - no sources yet.
- **Narrow cards:**
  - the label is under the title at 430-320 px;
  - the title uses 72-80% of the card's width (before: 28% at 320 px, 42% at 390 px);
  - no card text is under 12 px, and nothing overflows;
  - no blank space under a card's text. This check found a blank band of about 70 px under every narrow card (the company mark spans 30 grid rows, each with a 3 px gap), and it was fixed (95351b0). The same run found the card's 11 px lines, now 12 px (8a95fc3).
  - At 1440 px the card geometry is identical to Phase 4C.1, and the screenshot differs only by the new "Manage sources" link and a 3 px scroll indicator.
- **One shared today:**
  - with the page's clock 25 s before midnight in New York and in Kiritimati, the card and the open details both went from "8 days ago" to "9 days ago" with no reload;
  - the only request meanwhile was the app's existing connection check;
  - after a one-day jump without the timer running (as after sleep), showing the page again moved both on at once (10 days).
- **Folded availability:** "More about availability" with `aria-expanded`, false then true.
- **Regression:** Dashboard, Applications, Interviews and Profile are pixel-identical to Phase 4C.1 at 1440 px (no source hidden). A job's details differ only in the folded availability explanation.

**Not covered:** no real device, Safari, Firefox or screen reader was used.
Touch was emulated by width only. The time zones and the clock were
emulated.

## 11. Tests and changed assertions

- **Backend:** 2229 passed (2187 at the start). New files:
  - `test_phase4d_evaluation.py` (the freeze);
  - `test_phase4d_sources.py` (32);
  - `test_phase4d_salary_labels.py` (5).
- **Frontend:** 555 passed in each of the six zones (542 at the start, failing in two zones). New: `phase4d.test.js` (13).
- **Lint and build:** clean.

**Changed assertions (each with its reason):**
1. `test_populated_migrations.py`: 14 legacy schemas (was 13). The Phase 4C.1 schema was added.
2. `test_matching_baseline.py`: the reserved-example-domain allowance also covers the Phase 4D files, which simulate several providers (it covered the 4B and 4C files). Every link in them is still a reserved example domain.
3. `frontend/src/testing/fixtures/matching_3e.json` (regenerated from the backend): the full list gained `list_contract: "full-1"` and `visibility` (no hidden sources). Nothing else changed.
4. `documents.test.js`: one zone-independent "Updated Dec 16, 2026" became six zone-specific expectations (section 9).

No other existing assertion changed.

## 12. Limitations

- **Not an independent evaluation:** one author wrote the policy, the matrix, the salary labels and the code.
- **Facts are only as good as the records.** Runs from before Phase 4D have no outcome, request or result counts ("Not recorded"). A posting saved before Phase 4C has no observations.
- **"Possible repost" is a hint, not proof.** It comes only from stated dates and this app's own first-found time.
- **The salary reader** misses amounts written before their code, currencies outside USD/CAD/EUR/GBP, ranges in words and lump sums. It reports commission income, other jobs' salaries and tuition reimbursement as pay (section 7). It was measured, not changed.
- **The compact list is lighter but not paginated.** Every visible job is still listed and rendered (pagination, pruning and caching are Phase 4F).
- **The source list grows with every provider.** There is no per-source search switch; hiding is display only, as specified.
- **Only Manage sources survives a failed code load.** The Trends and Review drawers (Phase 3/4B) still have no such guard, because the app has no error boundary.
- **No real-device, Safari or screen-reader testing:** headless Chrome only, with emulated widths, zoom and time zones.
- **Seen, not changed (from before Phase 4D):** at 320 px the "Sort by" box runs slightly past the list panel's edge (the panel clips it; the page does not scroll sideways). It is the same in Phase 4C.1.

## 13. Decisions for the owner

1. Accept the compact list (`compact-1`) as the page's list, keeping the full list (`full-1`) for compatibility and the frozen 4C runner.
2. Whether the salary reader's unsupported statements (commission, another job's salary, tuition reimbursement) and missed formats should be fixed in a later phase, using only the dev set, with the held-out set read once afterwards.
3. Whether hidden sources should ever affect searching (for example a separate "don't search" switch). As specified, hiding is display only.
4. Whether the Trends and Review drawers should get the same failed-load guard as Manage sources (or an app-wide error boundary).
5. Pagination, pruning and caching stay in Phase 4F.
6. Push approval after review (Phase 4D is local only).
