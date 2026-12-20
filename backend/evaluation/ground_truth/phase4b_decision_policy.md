# Phase 4B duplicate decision policy, metrics and acceptance criteria

Written and committed with the frozen evaluation data, **before any
duplicate rule was implemented**. Pinned by SHA-256 in
`test_phase4b_evaluation.py`. Any later change is an amendment: dated,
justified on development data only, recorded at the end of this file
(the original text stays), and made before the held-out run.

## 1. Classifications

Every compared pair of source postings gets one of:

- **CONFIRMED**: strong evidence of the same opportunity. Confirmed pairs
  may be grouped automatically (section 6).
- **POSSIBLE**: meaningful similarity without enough evidence. Both stay
  visible; the person may review them.
- **DISTINCT**: evidence of different openings, or too little similarity.

When evidence is insufficient or contradictory, the result is POSSIBLE or
DISTINCT, never CONFIRMED.

## 2. Normalized facts used

Each posting is normalized locally (no network, no AI, no candidate data):

- **Employer key**: Unicode NFKC, accents removed, case-folded, "&" ->
  "and", punctuation removed, a leading "the" and trailing legal suffixes
  removed (inc, incorporated, llc, ltd, limited, corp, corporation, co,
  company, plc, lp, llp, pllc, gmbh, group). Documented aliases (an
  approved list, empty by default) map to one key. Relations between two
  employers: **same** (equal keys or a documented alias), **initials**
  (one is the initials of the other: never treated as the same employer),
  **agency** (one is a staffing agency by its name: staffing, recruiting,
  recruitment, talent, personnel, workforce), **different**.
- **Title**: NFKC, accents removed, case-folded, punctuation -> space,
  approved abbreviations expanded (sr, jr, eng, engr, mgr, admin, asst,
  coord, rep, spec, tech, dev, swe, "&"), roman level numbers -> digits.
  Work-arrangement words in a title (remote, hybrid, onsite) move to the
  location facts. Kept apart as **distinguishing features**: level
  (intern, junior, senior, staff, principal, lead, manager, director,
  level numbers), season, year, graduation cohort, employment markers
  (part-time, temporary, contract, seasonal), and specialization (a team
  or specialty after a separator such as "-", ",", "/", "(" or "for").
  The rest is the **core title**.
- **Location**: cities with their state (state names -> abbreviations),
  country, arrangement (remote / hybrid / onsite / unknown), remote region,
  multiple locations, unknown.
- **Links**: the original link is kept. A separate comparison key:
  lower-case host, default port removed, a single trailing slash removed,
  known tracking parameters removed (utm_*, gclid, dclid, fbclid, msclkid,
  mc_cid, mc_eid, _hsenc, _hsmi, igshid, yclid, ref, referrer, trk, and
  Adzuna's se and v on Adzuna's own host), other query parameters kept,
  a fragment kept when it looks like a route or contains a digit, an
  application-form suffix (/apply, /application) after a job page removed.
  Path case is kept. A link is **job-specific** when it contains a job
  identifier (a path segment with four or more digits, a UUID, a long hex
  id, or a query parameter that names a job id) and is not a generic page
  (careers, jobs, apply, join-us, openings, opportunities, employment,
  search pages with no identifying parameter). Providers may declare
  patterns that turn their links into posting identifiers (for example a
  job id that appears in two link shapes); none are declared for live
  providers in Phase 4B. Links are never visited.
- **Identifiers**: provider job ids are scoped by provider (never compared
  across providers). Requisition ids are scoped by employer key and used
  only when the source states one. Nothing is invented.
- **Description**: HTML tags and entities removed, normalized as text;
  generic boilerplate sentences removed (equal opportunity, accommodation,
  benefits, background check, apply-now lines); a sentence that appears in
  postings of three or more different core titles of the same employer is
  that employer's boilerplate and removed. Content tokens -> word
  3-shingles. Measures: Jaccard, and containment of the shorter in the
  longer (for snippets).

## 3. Hard contradictions

Any of these makes a pair DISTINCT, whatever else matches:

- different kinds (sample vs live);
- the same employer and two stated requisition ids that differ;
- a level, season, year, graduation cohort or employment marker stated in
  both titles and different, or a level stated in one title only (junior,
  senior, staff, principal, lead, manager, director, intern);
- specializations stated in both titles and different;
- remote openings restricted to different regions;
- different employers (relation "different").

## 4. Decision procedure (in order)

1. Hard contradiction -> **DISTINCT**, with its reason. Exception: a
   strong identifier (C1-C3) with only a title-wording or employer-wording
   difference that is not a hard contradiction -> **POSSIBLE**.
2. **C1** same provider and same provider job id; **C2** same employer
   (relation "same") and the same stated requisition id; **C3** the same
   job-specific link key (posting or application link, either side),
   employers "same" or "initials" -> **CONFIRMED**, provided the core
   titles are equal (after normalization). With unequal core titles ->
   **POSSIBLE** ("same link / same requisition, but the titles differ").
   Different city locations do not block C2 or C3 (one requisition may
   list several places).
3. **C4 corroborated details** -> **CONFIRMED** when ALL hold:
   - different providers;
   - employer relation "same";
   - equal core titles and equal distinguishing features;
   - compatible locations: the same city, one side's cities within the
     other's, or both remote with no differing region; arrangement may be
     stated by one side only;
   - description evidence: both complete with at least **60** content
     tokens and content-shingle Jaccard at least **0.90**; or one partial
     (or shorter) with at least **20** content tokens whose shingles are
     at least **0.90** contained in the other's;
   - both posting dates stated and at most **7** days apart;
   - salaries, when both stated as numbers, overlap;
   - uniqueness (section 6): the posting fits exactly one group by C4.
4. **POSSIBLE** when the employer relation is "same", "initials" or
   "agency" and any of: core-title token Jaccard at least **0.5**; content
   Jaccard at least **0.50**; containment at least **0.70** with at least
   15 content tokens on the shorter side. Different city locations with a
   description Jaccard at least 0.80 are POSSIBLE ("similar description,
   different locations").
5. Otherwise **DISTINCT**.

Title, company and location alone never confirm. Description similarity
alone never confirms. C4 requires identity, text and date to agree, and
uniqueness.

## 5. Candidate generation

Only plausible pairs are compared. Blocks: provider + job id; requisition
+ employer; each link key; employer + core title; employer + sorted core
title tokens; employer + each of the three smallest description-shingle
hashes; core title + city (for agency and template cases). A block larger
than 200 postings is skipped and counted. Pairs outside every block are
DISTINCT ("not compared"). Candidate recall is measured on every true
duplicate pair.

## 6. Groups

Deterministic, independent of input order:

1. Components of C1-C3 edges and the person's "same" decisions.
2. A component with an internal conflict (a hard contradiction between
   any two members other than different city locations, a requisition
   conflict, or the person's "different" decision) loses all its automatic
   edges: its pairs become POSSIBLE. Person's "same" decisions are kept.
3. C4 edges are added only for a posting whose C4 edges all point to one
   component (uniqueness). A component that would then hold a conflict
   loses its C4 edges.
4. Any POSSIBLE pair across two final groups marks the groups as possible
   duplicates of each other.
5. The person's "different" decision between two postings always keeps
   them apart; their "same" decision always joins them (sample and live
   are never joined).

## 7. Representative posting (display only)

In order: the person's choice; a posting linked to an application; a
provider that declares itself the employer's own feed; a complete
description over a partial one; a job-specific application link; more
content tokens; the earlier posting date; the lower saved id. The match
shown for a group is the representative's own local match, labelled with
its source. Requirements are never combined across postings. The number
of sources never affects ranking.

## 8. Metrics

On the labelled pairs of a split, with the final group outcome of each
pair (same group -> confirmed; possible link -> possible; else distinct):

- confirmed precision, recall, F1 (positive = duplicate), with Wilson 95%
  intervals; true positives, false positives, false negatives;
- review coverage: duplicate pairs that are confirmed or possible;
- review burden: distinct pairs marked possible;
- the same with and without ambiguous pairs; per provider pair; per
  career area; with an incomplete description (partial or empty) on
  either side; per case tag;
- group level, over every posting pair of the split: pair-counting
  precision and recall of the groups; incorrectly combined opportunities
  (groups holding more than one opportunity); incorrectly separated
  opportunities (opportunities with two or more postings spread over more
  than one group);
- safety counts over every group: groups joining postings with
  conflicting stated requisition ids of one employer; groups joining
  sample and live postings;
- candidate recall over every true duplicate pair of the split.

## 9. Acceptance criteria (held-out, first run)

1. Confirmed precision >= **0.99**.
2. Confirmed recall >= **0.85** (all labelled duplicate pairs).
3. Zero groups across conflicting stated requisition ids.
4. Zero groups joining sample and live postings.

Checked by tests, not by this evaluation: zero loss of source records,
zero loss of application data, zero strict-preference violations
introduced by grouping, zero AI or provider requests.

**Gate.** Automatic grouping is enabled only if criteria 1, 3 and 4 pass
on the held-out run. If any fails, confirmed pairs are shown as possible
duplicates (no automatic grouping) and the failure is reported. If only
criterion 2 fails, automatic grouping stays enabled (it is precise) and
the recall shortfall is reported; the missed duplicates remain visible for
review.

## 10. Procedure

1. Commit this file, the label guide, the data and the evaluation script
   before any rule (done with this commit).
2. Implement the rules. Evaluate on dev; dev may be inspected freely.
   Any change to a threshold or rule after this commit is an amendment
   (section 11).
3. Freeze the decision (`--decide` writes the dev results once).
4. Run the held-out set once (`--heldout-first-run`), keep its file
   unchanged, and report it whatever it shows.

## 11. Amendments

**A1 (2026-12-20, two clarifications of ambiguous text, written while
implementing, before any rule had run on any data):**

1. Step 4, different cities. A pair whose locations are different cities
   (both known, no city in common) is POSSIBLE only through the
   description rule (content Jaccard at least 0.80); the title rule of
   step 4 does not apply to it. Otherwise it is DISTINCT. (Read with
   section 3's "location-specific openings" this was the intent; the text
   allowed both readings.)
2. C4 uniqueness. In each C4 pair, uniqueness is checked for the posting
   with the less complete description (partial before complete, then
   fewer content tokens): the posting being attached must fit exactly one
   group by C4. Checking it on the complete side as well would refuse the
   common case of one employer posting listed twice by an aggregator;
   checking either side alone would let a snippet that fits two openings
   attach through the opening's side.

**Development history (2026-12-20, dev split only; the held-out split was
not opened).** First run of the implementation: precision 0.985, recall
0.635 (TP 195, FP 3, FN 112).

Implementation fixes (the code did not do what this policy says; found by
reading dev errors, so they are dev-informed):

- F1. Uniqueness counted the starting components of a posting's C4
  partners; "fits exactly one group" means partners joined to each other
  (by identifiers or C4) count as one group. Three postings of one opening
  linked only by C4 were all refused.
- F2. A heading such as "What you will do:" is its own sentence whether a
  source wrote it as a paragraph or ran it into the next line (sentence
  split at ":"). Formatting differences made it boilerplate on one side
  only.
- F3. The cut-off last sentence of a partial description that begins one
  of the employer's repeated sentences (a truncated company introduction)
  is that boilerplate too.

After F1-F3: precision 0.952, recall 0.779 (TP 239, FP 12, FN 68).

**A2 (2026-12-20, rule change on dev evidence).** Group consistency: two
postings from the same employer feed or public board (an employer's own
system) with different provider job ids are a conflict in a group unless
an identifier edge (C1-C3) joins them directly. Why: an employer's own
system lists separate openings as separate postings; without this, C4
chains through aggregator copies joined openings written from an
identical template (9 of the 12 false positives). Dev: precision 0.952 ->
0.987, recall 0.779 -> 0.766.

**A3 (2026-12-20, rule change on dev evidence).** C4 location: two remote
postings are compatible only when they state the same region or neither
states one (for a remote opening the region is its location; one side's
silence is not agreement). Why: "Remote" joined "Remote (Canada only)".
Dev: precision 0.987 -> 0.991, recall 0.766 -> 0.739.

Dev after A3 (the decision): precision 0.991 (TP 227, FP 2; both false
positives are the ambiguous recreated-requisition case), recall 0.739,
review coverage 0.987. Without ambiguous pairs: precision 1.000, recall
0.832. No further change before the held-out run.
