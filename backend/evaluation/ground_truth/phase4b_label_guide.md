# Phase 4B duplicate labels: how they were made

Frozen with the data, before any duplicate rule was written. Pinned by
SHA-256 in `test_phase4b_evaluation.py`; do not edit.

## What is labelled

- `dataset/duplicates_phase4b_dev.json` and
  `dataset/duplicates_phase4b_heldout.json`: **source postings**, as the
  app would store them (provider, provider job id, title, company,
  location, description, links, requisition id when the source states one,
  posting date, employment type, salary). No truth field is in them.
- `ground_truth/duplicates_phase4b_labels.json`:
  - `postings`: for every posting, the **opportunity** it was written from,
    its split, career area and case tags;
  - `pairs`: the labelled comparison pairs, each with `label`
    (`duplicate` / `distinct`), `ambiguous` (with the reason) and `cases`.

## Definitions

- **Opportunity**: one underlying opening (one hiring requisition, filled
  by one hiring process), whatever number of locations it lists. Two
  openings with the same title and text but separate requisitions are two
  opportunities.
- **Source posting**: one listing of an opportunity by one provider.
- **Duplicate pair**: two source postings of the same opportunity.
- **Distinct pair**: postings of different opportunities. Sample jobs are
  never the same as a live posting (sample data is not an opportunity),
  even when the text is copied.
- **Ambiguous**: a careful reader could not settle the pair from the two
  postings alone. Three kinds are flagged:
  1. a staffing agency's listing of an employer's opening (nothing in it
     verifies which employer it recruits for);
  2. a cancelled requisition recreated under a new number (a reader may
     call it the same role; by the definition above it is a new
     opportunity);
  3. two openings with identical title, location and text, when the two
     postings do not both show a requisition id.
  Ambiguous pairs keep their true label and are counted in every metric;
  results are also reported without them.

## How the truth is known

The set is synthetic and the labels come **from construction**: every
posting is rendered from a known opportunity by
`evaluation/make_duplicates_phase4b.py` (seed 4242). The opportunity
templates, hard cases and provider habits were written by hand, by the
same author who then wrote the duplicate rules. This is a same-author
evaluation: it shows the rules behave as designed on cases the author
thought of. It is not independent evidence about real job boards.

## The five simulated providers (fixed before any rule)

| Provider | Kind | Identifiers | Description | Habits |
|---|---|---|---|---|
| Aggregator A (`board_a`) | aggregator | its own ad id; its own redirect link with tracking parameters; never a requisition | a snippet (260-480 characters, often starting with the company introduction), marked partial | abbreviates titles (Sr., Admin, Rep...), sometimes upper case or other dashes; adds legal suffixes or drops accents in company names; "City, State name"; splits a multi-location opening into one ad per city; may state a salary without currency or period; reposts with a new ad id |
| Aggregator B (`board_b`) | aggregator | its own id and page; often the employer's application link (job page, alternative employer-site link, or the same with tracking parameters); passes the requisition through half the time; for employers without a job system, a generic careers page or a shared application form | full or partial (60%); 6% empty | lower-case or padded titles, "/" for dashes; legal suffixes; 6% the company's initials; "(Hybrid)" notes |
| Employer feed G (`feed_g`) | employer feed | job id and job page; requisition in 60% of openings | full, HTML | "Hybrid - City, ST"; reposts under a new job id with the same requisition |
| Employer feed L (`feed_l`) | employer feed | job id (UUID) and job page; application form = job page + `/apply`; requisition in 30% | full, plain text with bullets | "City, State, United States"; "&" for "and"; states employment type |
| Public board (`public`) | public board | control number, job page; announcement number as requisition (100%) | full | states salary with currency and period |

Each opportunity is published by its employer's own system (90% when the
employer has one), Aggregator A (60%) and Aggregator B (50%), and by at
least one provider.

## Hard cases built in

Separate teams with the same title and location; seasonal internships
(Summer vs Fall 2027); graduation cohorts (New Grad 2026 vs 2027);
junior vs senior; full-time vs internship; part-time; location-specific
openings from one template; remote openings restricted to different
countries; multi-location openings; cancelled and recreated requisitions;
identical-template openings; reposts with new links; agency listings;
different employers using the same template; company initials; Unicode
and punctuation variants; abbreviated titles; missing and truncated
descriptions; different salary statements; groups of three to five
postings; transitive conflicts (a snippet that fits two openings with
different requisitions).

## Which pairs are labelled

Within each split: every pair of postings of the same employer (the hard
pairs); every same-title pair involving an agency listing, a sample job
or a shared template of another employer; and a fixed one-in-seven sample
of same-title pairs across employers. Easy unrelated pairs (different
titles at different employers) are not labelled, so they cannot inflate
the results.

## Split

By company, in blocks of twelve (each block covers all twelve career
areas): no company, template or opportunity is in both splits. Agency
names and shared templates are split too.

| | Dev | Held-out |
|---|---|---|
| Postings | 409 | 399 |
| Opportunities | 189 | 180 |
| Companies | 24 | 24 |
| Labelled pairs | 3,815 | 3,657 |
| Duplicate pairs | 307 | 312 |
| Ambiguous pairs | 102 | 95 |
