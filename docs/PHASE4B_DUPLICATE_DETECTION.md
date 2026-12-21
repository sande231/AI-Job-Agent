# Phase 4B: duplicate detection, opportunity grouping and source preservation

Status (2026-12-20): implemented on `phase2-ui-redesign-sanitized`,
**accepted by the owner** with the decisions in section 14, and pushed to
`origin/phase2-ui-redesign` (`c6ae6de`).

Everything here runs locally: no AI, no provider request and no link is
visited. All data used to build and measure it is synthetic.

## 1. What was there before (Phase 4A)

| Place | Rule | Weakness found |
|---|---|---|
| Orchestrator, in one run | same lowercased link (query and fragment dropped), same title/company/location (spaces and case), or same provider + job id | a second provider's copy was **dropped with its source**; different jobs sharing a careers page, a job id in the query or fragment, or a link differing only in path case were dropped too |
| Find & Save | `LOWER(TRIM())` title/company/location, or the link base | full table scan per posting (5,000 saved: 3.57 s to find them all again); legal suffixes, accents, `Sr.` and non-ASCII case were not recognised; one employer's two openings with the same title were treated as one |
| Manual save | title/company/location → 409 | kept (an explicit rule the person sees) |
| Sample save | title/company/location | kept |
| Applications | discovered job id, link, or title/company/location | kept; Phase 4B adds one application per grouped opportunity |
| Trends | company + title + description (location ignored) | kept (frozen Phase 3F measurement); grouped opportunities now also count once |
| Matching fingerprint | excludes the provider record | unchanged |

The behaviour of Phase 4A was recorded before any rule was written
(`backend/test_data/duplicates/legacy_duplicates.json`, made by
`record_legacy_duplicates.py` on 4ed9540) and is replayed on today's code
by `test_phase4b_legacy.py`, which lists every intended difference.

## 2. Three outcomes

- **Confirmed**: the same opportunity. Shown as one card with every
  source. Only on strong evidence: the same provider job id; the same
  employer requisition number; the same job-specific link; or, between
  different providers of the same employer, an equal title (level,
  season, year, cohort, employment type and specialty included),
  compatible location, near-identical description, dates within 7 days,
  overlapping salaries, and no other opening it could belong to.
- **Possible**: some evidence, not enough. Shown to the person, never
  grouped until they decide.
- **Distinct**: different, or too little in common.

Title + company + location alone never confirms, and neither does the
description alone. Hard contradictions always keep postings apart:
sample against live, two different requisition numbers, a different
level/season/year/cohort/employment type/specialty, conflicting remote
regions, different employers. The full rules, thresholds and their
history are in `backend/evaluation/ground_truth/phase4b_decision_policy.md`.

## 3. The evaluation (frozen before any rule)

`backend/evaluation/make_duplicates_phase4b.py` (seed 4242) generated
808 synthetic postings of 369 opportunities from 48 invented employers,
through 5 simulated providers plus sample jobs, with 7,472 labelled pairs
across 12 career areas and 16 hard cases. The split is by employer
(dev 409 postings / held-out 399). The label guide, the split, the
metrics, the thresholds and the acceptance gate were committed (12fe83e)
before any duplicate rule existed. Their hashes are pinned in
`test_phase4b_evaluation.py`.

**Limitation:** the same author wrote the generator, the labels and the
rules. This is not an independent evaluation, and synthetic data is not
real provider data.

Development on dev only produced three implementation fixes (F1-F3) and
two disclosed rule changes (A2: an employer's own system lists separate
openings as separate postings; A3: a remote posting's region must match
or be unstated on both sides). Then the decision was frozen (`--decide`)
and the held-out set was run **once**:

| | Dev (decision) | Held-out (first and only run) |
|---|---|---|
| Precision (95% Wilson) | 0.991 [0.969, 0.998] | **0.992 [0.970, 0.998]** |
| Recall | 0.739 [0.688, 0.785] | **0.760 [0.709, 0.804]** |
| F1 | 0.847 | 0.860 |
| Review coverage (duplicates confirmed or shown as possible; see below) | 0.987 | 0.994 |
| TP / FP / FN | 227 / 2 / 80 | 237 / 2 / 75 |
| Without ambiguous pairs: precision / recall | 1.000 / 0.832 | 1.000 / 0.856 |
| Distinct pairs shown as possible (review load) | 1,303 of 3,508 (37%) | 1,295 of 3,345 (39%) |
| Groups across conflicting requisitions | 0 | 0 |
| Groups joining sample and live | 0 | 0 |
| Candidate recall (duplicate pairs compared at all) | 0.987 | 0.984 |

**How review coverage is calculated** (`confusion()` in
`evaluation/phase4b_duplicates.py`; policy section 8). Each labelled pair
gets its *final* outcome from the groups: "confirmed" when both postings
end in the same group, "possible" when their two groups are linked as
possible duplicates, otherwise "distinct". This is not the pair's own
classification: a group conflict can turn a confirmed pair into a possible
link, and two postings never compared with each other can still be grouped
or linked through other postings of their groups. Review coverage is the
share of duplicate-labelled pairs whose outcome is confirmed or possible.
Held-out: (237 grouped + 73 possible) / 312 = 0.9936. Of the 75 missed
pairs, 55 were classified possible, 17 confirmed but kept apart by a group
conflict (all 17 shown as possible) and 3 never compared (1 still shown as
possible through its groups; 2 agency listings not shown at all, the only
uncovered pairs). Dev: (227 + 76) / 307 = 0.987.

**Gate:** automatic grouping is enabled because held-out precision is at
least 0.99 and both safety counts are zero. **The recall target (0.85)
was not met** (0.760): reported, not hidden. Most misses are by design:
all 35 agency re-listings (an agency names itself, not the employer) and
reposted openings with a new requisition number are left for the person
to decide, and "Remote" against "Remote - US" is not confirmed (A3).
The two held-out false positives are both ambiguous by design (one
recreated requisition, one identical template used by separate teams);
on dev both were recreated requisitions.

Automatic grouping can be switched off with
`JOB_AGENT_AUTOMATIC_GROUPING=0`: then only the person's own decisions
group postings, and every automatic match is shown as a possible
duplicate instead.

## 4. Normalization (`backend/services/duplicates/normalize.py`)

- **Employer:** Unicode folded, `&`/`and`, legal suffixes (Inc, LLC, Ltd,
  Corp, GmbH...) and a leading "The" removed. An alias table exists but
  is empty: no company is assumed to be another. Initials are a weaker
  relation (allowed only with a matching link or requisition).
- **Title:** abbreviations expanded (`Sr.` → senior, `Eng.` →
  engineer...). Levels, numbered levels, seasons, years, new-grad
  cohorts, employment type, arrangement and specialty are kept as facts
  that must agree.
- **Location:** cities with state codes, arrangement (remote / hybrid /
  on-site), remote region, country; several cities in one posting.
- **Links:** scheme, host case, default ports, trailing slashes, tracking
  parameters (`utm_*`, `gclid`, Adzuna's `se`/`v` on Adzuna only) and an
  `/apply` suffix removed. Path case, job-id parameters and job-id
  fragments are kept. Careers pages and shared forms are never evidence.
  A provider can declare link patterns. **Links are compared as text and
  never visited.**
- **Identifiers:** provider job ids are scoped to their provider, and
  requisition numbers to their employer. A requisition number is used
  only when the source states one in its own field. **None is ever
  invented or read out of text.**
- The original values are kept. Only comparison keys are derived.

## 5. Description similarity (`text.py`)

HTML stripped and unescaped; sentences that appear in several of one
employer's postings (boilerplate, equal-opportunity statements, company
introductions) are dropped. A partial excerpt is compared by
containment, after removing a cut-off last word and a truncated last
sentence. The comparison uses word 3-shingles (Jaccard, containment).
MinHash was not needed: candidate blocks keep comparisons small (3,335
dev pairs compared), and exact shingle sets are cheaper and explainable.
Every pair keeps its reasons in plain words.

## 6. Groups (`grouping.py`)

Order-independent, so the same groups come out whatever the provider
order (tested by shuffling). The steps:

1. Start from the person's "same job" decisions and identifier links.
2. A group whose members contradict each other loses its automatic links
   (they become possible).
3. Corroborated links are added only when the posting fits exactly one
   group.
4. A final conflict check.
5. Possible links between groups are kept for review.

The person's "different jobs" decision always keeps two postings apart,
and their "same job" decision always joins them, except sample with live.

Groups are **computed when read** from the saved postings and the
person's decisions. Nothing about an automatic group is stored, so a rule
change, a removed posting or an undone decision cannot leave a stale
group behind.

## 7. Source preservation and the representative posting

- A copy of a saved posting from **another provider is now saved as one
  more source** (Phase 4A dropped it). A repeat from the **same**
  provider is still skipped: the same job id, the same job-specific link,
  or, when the provider sends no id, the same title/company/location.
- Same provider, different job ids, same title/company/location: both
  are kept and shown as possible duplicates (Phase 4A discarded one).
- Every source keeps its own row, description, analysis and match.
  Requirements are never combined across sources.
- The posting shown for a group follows this order: the person's choice;
  the one linked to an application; the employer's own system; a complete
  description over an excerpt; a job-specific link; more content; the
  earlier date; the lower id. The match shown is that posting's own, and
  the page says which source it came from.
- Removing a source (`database.remove_discovered_job`) deletes that row
  and the decisions naming it; the other sources and every application
  stay. There is no "remove source" button yet (a decision for the
  owner).

## 8. Database (additive, transactional, idempotent)

New `discovered_jobs` columns, derived from each row's own fields and
provider record: `identity_key`, `legacy_url_key`, `link_key`, `provider`,
`provider_job_id`, `requisition_id`, `employer_key`, `title_key`,
`identity_version`. Six indexes. Two new tables: `duplicate_actions` (one
per decision, with `undone_at`) and `duplicate_pair_decisions`.

The upgrade adds missing columns (tolerating a concurrent start), then
fills every row not yet at this normalization version in **one
transaction**. An interrupted upgrade leaves nothing half-filled, and the
next start finishes it. See `docs/MIGRATIONS.md`.

The Find & Save, manual and sample duplicate lookups use the indexes and
give **exactly the Phase 4A answers**. A randomized test compares them
with the old full-scan SQL (case, spaces, accents, `%` and `_` in links).

## 9. API

- `GET /discovered-jobs`: every saved posting as before, plus
  `duplicates` per job (`opportunity_id`, `representative`, `sources`,
  `possible_duplicates`, `grouped_by_you`) and a top-level
  `duplicate_summary`.
- `GET /discovered-jobs/{id}`: plus `duplicates` with each source (why it
  is grouped), the possible duplicates (why), and the opportunity's
  application if any.
- `GET /duplicates/review`, `GET /duplicates/actions`.
- `POST /duplicates/group` and `/different` (`job_ids`, 2-20, distinct,
  positive), `/separate` and `/representative` (`job_id`).
- `POST /duplicates/actions/{id}/undo`.
- Refusals: sample with live; postings linked to two different
  applications (grouping would mix application history).
- `POST /discovered-jobs/{id}/apply`: when another source of the same
  opportunity is already in Applications → 409
  `opportunity_already_in_applications`, naming that application.
- A grouping decision never changes a saved posting, an analysis, a
  match, a rank or an application.

## 10. Matching, ranking, counting

D4 matching and ranking are unchanged. With grouping on or off, every
posting's local match is identical (tested), and the number of sources
never enters a score or a rank. The dashboard and trends count a grouped
opportunity once. An opportunity already in Applications through any
source is not an open job.

## 11. Phase 4A display corrections

- **A:** the Find & Save response has a `run_summary` with:
  - searches planned, finished, failed and not tried;
  - postings received, unusable, repeated, without a link, already saved,
    other sources of saved jobs, found together, and new jobs.

  The page shows one line and folds the counts under "Show details".
- **B:** a partial failure says the postings found were kept and nothing
  was retried. A provider's `Retry-After` (seconds or an HTTP date,
  capped at 24 h) is kept in memory, and no request is sent to that
  provider before then.
- **C:** a salary shows only the currency and period the source stated
  ("52,000 – 61,000 (stated by employer; currency and period not stated)").
  - The Phase 3 values that the frozen evaluations score stay as they
    were (job-board amounts as annual US dollars, labels D14 and J44),
    now marked `assumed` so the page does not present them as stated.
  - The "$ amount over 1,000 means per year" reading of description text
    is a Phase 3C rule scored by frozen evaluations. It is marked as
    assumed but not removed (needs the owner's approval).
- **D:** sample jobs never group with live ones (hard contradiction,
  refused manually too).
- **E:** the screenshot gallery has print CSS: headings kept with their
  screenshots, no clipping, no blank pages.

## 12. Performance

How it was measured:
- `backend/evaluation/benchmark_phase4b.py` ran the Phase 4A commit (a
  `git archive` copy of 4ed9540) and Phase 4B one after the other, on the
  same machine, with the same Python and the same synthetic inputs;
- the median of 3 runs below 10,000 postings, one run from 10,000;
- the results are in `backend/evaluation/results/phase4b_benchmark.json`;
- each size also saves a 10% second-board copy of the postings.

Phase 4A → Phase 4B, in ms unless stated:

| Measure | 1,000 | 5,000 | 10,000 | 20,000 |
|---|---|---|---|---|
| Find & Save again (every posting already saved) | 353 → 109 | **3,596 → 494 (7.3×)** | 11,757 → 972 | 41,925 → 1,935 (21.7×) |
| Find & Save, all new | 6,213 → 5,879 | 35,911 → 29,283 | 83,518 → 58,718 | 214,201 → 117,671 |
| One duplicate lookup (title/company/location; link) | 0.36; 0.45 → 0.17; 0.17 | 1.07; 1.54 → 0.17; 0.17 | 1.96; 2.91 → 0.17; 0.17 | 3.82; 5.76 → 0.17; 0.17 |
| GET /discovered-jobs, cold caches | 676 → 777 | 3,420 → 3,897 | 6,914 → 7,807 | 13,850 → 15,903 |
| GET /discovered-jobs, warm | 231 → 247 | 1,114 → 1,183 | 6,817 → 6,954 | 13,866 → 14,174 |
| GET /discovered-jobs size (kB) | 3,966 → 4,152 | 19,855 → 20,789 | 39,717 → 41,590 | 79,492 → 83,260 |
| GET /discovered-jobs/{id} | 35 → 46 | 128 → 180 | 4,886 → 4,992 | 9,757 → 9,959 |
| GET /dashboard | 35 → 41 | 131 → 157 | 4,926 → 4,957 | 9,777 → 9,878 |
| POST /job-trends | 43 → 49 | 178 → 203 | 8,900 → 8,947 | 17,786 → 17,869 |

Phase 4B only:

| | 1,000 | 5,000 | 10,000 | 20,000 |
|---|---|---|---|---|
| Grouping computed from scratch | 105 | 468 | 952 | 1,850 |
| Grouping read again (cached) | 26 | 93 | 199 | 339 |
| GET /duplicates/review | 31 | 101 | 218 | 367 |
| Upgrade of a Phase 4A database / again | 40 / 0.7 | 260 / 1.6 | 537 / 2.6 | 1,039 / 4.6 |

Query plans: the old lookups were `SCAN discovered_jobs`; the new ones are
`SEARCH discovered_jobs USING COVERING INDEX idx_discovered_identity` and
`idx_discovered_legacy_url` (asserted by a test).

What changed and why:

- **Find & Save again is 7.3× faster at 5,000** (goal: 5×), and 21.7× at
  20,000. Three changes did it:
  - indexed lookups instead of two table scans per posting;
  - one read connection for the run instead of one per lookup;
  - the same answers as before (a randomized test compares them with the
    old SQL).

  Of the remaining 0.49 s, about 0.18 s is FastAPI encoding the 6.7 MB
  answer, whose shape is unchanged since Phase 4A (paging is Phase 4F).
- **Saving new postings** is also faster at scale, because the per-posting
  scans were quadratic overall.
- **Reads that show groups** compute them once and reuse them while their
  inputs are unchanged:
  - the cache key is a BLAKE2 fingerprint of the engine's records, the
    person's decisions (in order), representative choices, application
    links and the automatic switch;
  - an equal fingerprint gives an equal answer (tested), so nothing has
    to be invalidated, and any change by any write path computes again;
  - without the cache, a job's details took 538 ms at 5,500 postings;
    with it, a cached read takes 93 ms (load and fingerprint included).
- **Remaining costs:**
  - a cold list read costs about 14% more (the cold grouping);
  - the answers are about 5% larger (the `duplicates` facts);
  - peak memory for the list is about 20% higher (the comparison features).
- **A cliff that predates 4B:** at 10,000 postings and more, details, the
  dashboard and trends take 5-18 s in both versions alike. The Phase 3
  matching caches hold 6,144 jobs and 8,192 results, so above that size
  every read computes matches again. This is left for Phase 4F, together
  with paging (no Phase 3 rule or cache size was changed here).
- The benchmark postings are spread over 97 companies that share four
  description templates. At large sizes the shared sentences count as each
  employer's boilerplate, so no copy is corroborated: they are shown as
  possible duplicates instead (the "0 grouped" at 5,000 and more). This
  benchmark measures cost, not accuracy (accuracy: section 3).

## 13. Limitations

- The rules and the evaluation data share one author, and the data is
  synthetic.
- Recall is 0.76: many true duplicates are left as "possible" for the
  person. About 38% of hard distinct pairs are shown as possible, which
  is a real review load in a large saved list. **Known limitation,
  accepted temporarily by the owner (decision 2); the automatic grouping
  thresholds must not be loosened to reduce it.**
- Groups are computed in memory over all saved postings, then reused
  while their inputs are unchanged. A computation from scratch takes about
  1.9 s at 20,000 postings (section 12). Paging and server-side filtering
  remain Phase 4F.
- No delete-source control in the UI (deferred by the owner until it can
  include clear confirmation and undo safeguards, decision 4).
- Retry-After waits live in memory and are forgotten on restart (no
  request is sent automatically either way).
- Only Adzuna is a live provider today, so cross-provider copies arise
  only from future providers or manual entries.
- Found in the browser review, approved for Phase 4C (decision 8; it predates 4B):
  `JobPosting.source_record()` keeps a provider's stated salary currency
  and period but not the amounts. Only Adzuna's amounts reach the saved
  job (through its own `source_values`), so another provider's stated
  salary is not displayed yet.
- A grouping cache entry is the last computation only: in a server with
  several worker processes, each keeps its own.

## 14. Owner decisions at acceptance (2026-12-20)

Phase 4B was accepted with these decisions:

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

The final report (`~/AI-Job-Agent-review/PHASE4B_FINAL_REPORT.txt`,
section 29 and its addenda) records the same decisions, the review
coverage reconciliation and the push.
