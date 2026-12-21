# Phase 4C policy: freshness, availability, expiration and salary

Written and frozen **before** any Phase 4C rule was implemented (with the
test matrix `evaluation/dataset/freshness_phase4c.json`, its generator
`evaluation/make_freshness_phase4c.py` and the runner
`evaluation/phase4c_freshness.py`). Rules version: `4c.1`.

Principles:
- Only what a source states, or what this app observed itself, is used.
- Unknown stays unknown.
- Nothing is visited, fetched or crawled.
- Nothing runs in the background.
- No request is sent without the person starting a search.

## 1. Facts kept per source (one saved posting = one source)

All times are stored and compared in UTC (ISO 8601 with `Z`).

| Fact | Meaning | Origin |
|---|---|---|
| First discovered | When this app first received the posting in a search | This app (the retrieval time) |
| Last successfully observed | The latest time a search returned the posting | This app |
| Posting date | The date the source states the posting was published | The source only |
| Closing date | The date the source states applications close | The source only |
| Stated status | "open" / "closed" when the source states it in a documented field | The source only |
| Availability evidence | The latest evidence used for availability: its kind, origin and time | Derived from the facts above |

- **Never invented.** A posting date is never taken from the discovery
  time. "First discovered" is never shown as a posting date.
- **Existing rows (before Phase 4C).** First discovered comes only from
  the row's own recorded retrieval time (`source_record.retrieved_at`,
  Phase 4A and later); otherwise it is unknown. Last observed is unknown
  (NULL) until a search returns the posting again: a recorded retrieval
  is not proof that it was not seen later. Posting and closing dates come
  only from the row's own stored source values. No observation history is
  backfilled.
- **Stated text and precision.** A stated date is kept as the source
  wrote it, together with its precision:
  - `datetime`: a time with a UTC offset;
  - `no_time_zone`: a time without an offset;
  - `date`: a date only.
  
  A value that is not a valid ISO date is unknown.
- **Preview searches** record nothing and change no saved record.

## 2. Observations and searches

- An **observation** is recorded when a Find & Save search returns a
  posting that becomes, or already is, a saved source. It holds the time,
  the provider, the search signature, and what the source stated then
  (posting date, closing date, status).
- A **search signature** identifies one search: the provider, the search
  words, the place, the filters and the requested page size. It is
  normalized: case, spaces and filter order do not matter. A change of
  preferences or filters gives a different signature.
- Each search of a run is recorded with:
  - its signature and time;
  - its status: `complete` (every request of the search succeeded),
    `failed`, or `not_tried` (the provider stopped, was not set up, or
    asked to wait);
  - whether it was **exhaustive**: complete, the provider said no more
    pages exist, fewer results came back than were asked for, and no
    budget cut the results.
- A run that ends in an error (no usable posting came back and a search
  failed: the page shows the error) records nothing, not even a search of
  that run that completed. This is the conservative reading of a run the
  person saw fail.
- Being returned is positive evidence, whatever happened to the other
  searches of the run. A failed, partial, rate-limited, not-tried or
  non-exhaustive search is never evidence that a posting is missing.

## 3. Availability (per source)

Evaluated at a given time `now`, in this order; the first that applies
wins.

1. **Closed** (`closed`), explicit only:
   - the latest stated closing date has passed:
     - a `datetime` value has passed when `now` is later than it;
     - a `date` or `no_time_zone` value has passed only once that date has
       ended in every time zone: `now >= date + 1 day, 12:00 UTC`;
   - or the source's latest stated status is closed or expired.
   
   The evidence names the source and the stated value.
2. **Possibly closed** (`possibly_closed`), conservative. All of these
   must hold:
   - not observed for more than **14 days** (exactly 14 days is still
     recently observed, rule 3);
   - after the last observation, at least **2 exhaustive, complete
     searches** with a signature that had returned this posting before
     did not return it;
   - those searches fall on at least **2 different UTC days**;
   - no stated closing date lies in the future.
   
   It is never "closed": the page says it may be closed, that the link was
   not checked, and which searches it is based on.
3. **Recently observed** (`recently_observed`): last observed at most
   **14 days** before `now`.
4. **Unknown** (`unknown`): everything else, including:
   - a saved posting never observed by this version;
   - a posting not observed for more than 14 days without the evidence
     of rule 2;
   - sample jobs (sample data is never observed by a live search);
   - jobs saved by hand.

**Evidence time** (used to name a supporting source):
- for a closing date, the moment it passed (as in rule 1);
- for a stated status, the observation that stated it;
- for absence, the latest search that did not return the posting;
- for an observation, its time.

Ties go to the lower saved job id.

**Reappearing.** A later observation always counts: a posting returned
again is recently observed, and absence evidence counts only searches
after the latest observation. A newly stated closing date or status
replaces the earlier one (the latest observation's statement is used). A
posting still returned after its own stated closing date stays **closed**
(the source's date), and the evidence notes that it was still listed.

## 4. Posting age (per source)

From the stated posting date only, in whole UTC calendar days (the date
of a `datetime` value in UTC; the stated date for `date` and
`no_time_zone` values):
- `recent`: 0 to 30 days;
- `older`: more than **30 days**;
- `unknown`: no usable stated date, or a date in the future (more than 1
  day ahead, which allows for time zones). A future date is shown as
  stated, with a note, and never used as "recent".

## 5. One state for a card (per source)

`closed` > `possibly_closed` > `older_posting` (age `older`) >
`recently_observed` > `unknown`. The card shows the first that applies;
the details always show every fact.

## 6. Grouped opportunities (Phase 4B groups)

Every source keeps its own facts, availability and age. Nothing is copied
between sources. For the opportunity:

- **Availability:**
  - `recently_observed` if any source is;
  - else `unknown` if any source is unknown;
  - else `possibly_closed` if any source is possibly closed;
  - else `closed` (every source is closed).
  
  One closed source never closes an opportunity that another source still
  lists. The opportunity names the source supporting its statement:
  - for `recently_observed`, the source observed most recently;
  - for `closed` and `possibly_closed`, the source with the latest
    evidence.
- **Age:** from the **earliest** stated posting date among the sources.
  The opportunity has existed at least that long, and a later repost
  never makes it look newly posted.
- **Card state:** the same precedence as section 5, on the opportunity's
  availability and age.
- Freshness never changes:
  - grouping decisions or the representative posting;
  - an application, its status, notes or materials;
  - matching or ranking (D4 unchanged).

## 7. Salary

- **Stored for every provider:** the stated minimum, maximum, currency,
  payment period and, when the source gives it, its original salary
  wording (max 200 characters). This fixes the Phase 4A gap.
- **Currency:**
  - an ISO 4217 code stated by the source, or written in the text
    (`USD`, `US$`, `CAD`...);
  - the unambiguous symbols `€` (EUR) and `£` (GBP);
  - `$` alone is kept as the symbol `$`, with no currency code: it is used
    by several currencies.
  - Nothing is guessed from location, from the job board, or from the
    size of the amount.
- **Payment period:**
  - stated hourly, daily, weekly, monthly or annual (and their
    spellings) only;
  - otherwise unknown, with the original wording kept;
  - "stipend" with no period is a total;
  - **an amount of 1,000 or more is no longer read as annual;**
  - "k" (thousands) says nothing about the period.
- **No conversion:** hourly pay is never turned into an annual figure,
  or the reverse, and no currency is converted.
- **Conflicts across sources:** each source's salary is kept and shown
  separately, with its source. When two sources state different terms,
  the page says how they differ. Only stated terms are compared, and the
  first that applies is named:
  - `periods_differ`: both state a period, and the periods differ;
  - `currencies_differ`: both state a currency, and the currencies differ;
  - `amounts_differ`: the amounts differ;
  - `terms_not_stated_by_every_source`: the amounts agree, but one source
    states a currency or period that another does not. This is shown as a
    difference, not resolved by guessing.
  
  The page never picks one salary.
- **Frozen evaluations.** The Phase 3 job readers (`job_understanding`,
  `job_requirements`) are changed by these rules. The original datasets,
  labels, first runs and frozen results stay as they are. The current
  results files are kept under the old rules' name
  (`*_rules_3c1_2.json`), regenerated under the new rules, and every
  changed value is listed in a before/after file.

## 8. What the page says

- Provider dates and this app's dates are always labelled differently:
  - "Posted Dec 7, 2026 (stated by Adzuna)";
  - "First found by this app Dec 18";
  - "Last seen in a search Dec 20".
- Availability is shown with its basis, never as a guarantee:
  - "Seen in a search 2 days ago (Board B)";
  - "May be closed: not returned by 2 complete searches on Dec 1 and Dec 5
    that listed it before. The link was not checked";
  - "Closed: Employer Careers Feed states a closing date of Dec 1, 2026".
- Filters for posting date (recent, older, not stated) and availability
  are off by default: every saved job stays visible.
- Unknown availability is not repeated as a warning on every card.

## 9. Acceptance

- Every expectation in the frozen matrix holds.
- Zero postings declared closed without explicit source evidence.
- Zero `possibly_closed` states from a failed, partial, rate-limited,
  not-tried, non-exhaustive or different-signature search.
- Zero posting dates taken from discovery times.
- Zero salary currencies or periods that the source did not state.
- The metamorphic variants (all times shifted, time zones re-expressed,
  provider order reversed, ids renamed) give the same outcomes. They are
  run **once**, after the base matrix passes.
- Every historical evaluation is either unchanged or listed in the salary
  before/after file with the reason.
- The same author wrote the policy, the matrix and the code. This is a
  specification test, not an independent evaluation.
