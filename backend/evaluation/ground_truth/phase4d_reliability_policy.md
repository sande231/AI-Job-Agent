# Phase 4D policy: source reliability facts and source visibility

Rules version: **4d.1**. Written and frozen (with the scenario matrix
`evaluation/dataset/reliability_phase4d.json`, its generator and the runner
`evaluation/phase4d_reliability.py`) **before any Phase 4D rule existed**.
The same author wrote this policy, the matrix and the code: this is a
specification test, not an independent evaluation.

## 0. Principles

1. **Facts with counts, never a score.** No trust score, reputation
   percentage, grade, colour rating or ranking of sources. A count is shown
   with its unit and its denominator ("3 of 40 saved postings").
2. **Unknown stays unknown.** A fact this app has no record of is reported
   as not recorded (`null`), never as zero and never guessed.
3. **No claim beyond the evidence.** Nothing calls a source fraudulent,
   unreliable or untrustworthy. A link is never called broken: this app
   never visits job links, so no link is known to be broken.
4. **Nothing is fetched.** Computing the facts, opening Manage Sources,
   hiding or restoring a source never contacts a provider, visits a link or
   calls an AI. Only a Find & Save the person starts contacts providers.
5. **Provider limitations apart from employer information.** Facts about
   what a source sent (excerpts, links, search outcomes, repeats) are kept
   apart from what the postings themselves say (warnings in the text,
   stated dates and closings).
6. **Repeated observations are never new jobs.** A posting found again by a
   later search is the same saved posting; it is counted once.
7. **Hiding is display only.** It never deletes or changes a saved posting,
   an application, an interview, a document, a note, a match, a grouping
   decision or any search or observation record, and it never stops
   Find & Save from searching that provider.

## 1. Units

| Unit | Meaning |
|---|---|
| saved posting | one row of `discovered_jobs` (one source's copy of a job) |
| opportunity | a Phase 4B group of saved postings (one job, possibly several sources) |
| provider run | one provider's part of one user-started Find & Save run |
| search | one planned search (words, place, filters, page size) of a provider run |
| provider request | one request sent to the provider (a search may need several pages) |
| observation | one saved posting returned by one search (Phase 4C) |

## 2. What a source is

- A saved posting's source is its provider id: the `provider` of its stored
  source record (Phase 4A and later), else the source name of a row saved
  before Phase 4A (`Adzuna` → `adzuna`, `Sample Jobs` → `sample`), else
  `manual` (added by hand).
- A provider run's source is its provider id.
- **Listed sources:** every source with at least one saved posting or at
  least one recorded provider run, plus every hidden source.
- The display name is the source name of its most recently saved posting,
  else the provider's display name recorded with its runs.
- The source type comes from the stored source record (`aggregator` = job
  board, `employer_feed` = employer's job system, `sample`, `manual`);
  else the type Phase 4B gives a source name saved before Phase 4A
  (`adzuna` = job board, `sample`), `manual` for postings added by hand;
  else `unknown`.
- `sample` is sample data, never a live source: its search history is not
  applicable (`null`), and its postings' availability stays unknown.

## 3. Posting facts (unit: saved posting; denominator: the source's saved postings; window: every saved posting now)

| Fact | Definition |
|---|---|
| `saved` | saved postings of the source |
| `opportunities` | opportunities with at least one saved posting of the source |
| `shared_opportunities` | of those, opportunities that also have a saved posting of another source |
| `description.missing` | the description is empty after removing HTML and spaces |
| `description.partial` | not missing, and the source record marks it as an excerpt or as cut to the size limit (`description_partial` or `description_clipped`) |
| `description.complete` | neither missing nor partial: **the text as the source sent it**, not a judgement that it is complete |
| `links.valid` | the posting link is an absolute http(s) link with a host and no user name or password (structure only) |
| `links.missing` | no posting link and no application link |
| `links.unsafe` | a link with a scheme other than http or https (for example `javascript:`, `data:`, `file:`), or with a user name or password |
| `links.invalid` | a link that is neither valid nor unsafe (not an absolute link) |
| `links.confirmed_broken` | always `0`: no link is ever checked. Shown as "Not checked", never as a claim that links work |
| `links.not_checked` | postings with any link (`valid + unsafe + invalid`) |
| `links.application_link` | postings whose source stated a separate application link |

`valid + missing + unsafe + invalid = saved`. A posting with only an
application link counts by that link.

## 4. Duplicates and reposts (unit: saved posting of the source)

Phase 4B grouping is used as it is; nothing here groups or separates.

| Fact | Definition |
|---|---|
| `duplicates.same_source` | postings in an opportunity with **another posting of the same source** |
| `duplicates.other_sources` | postings in an opportunity that also has a posting of another source (the same job listed elsewhere: not a defect) |
| `duplicates.possible` | postings whose opportunity has at least one possible duplicate (Phase 4B "possible", not grouped) |
| `reposts.confirmed` | postings in an opportunity with another posting **of the same source** whose stated posting date is earlier (the later copy is counted; the first is not) |
| `reposts.possible` | postings not counted as confirmed whose source now states a later posting date than at an earlier observation, or that this app first found on an earlier UTC day than the posting date the source now states (the Phase 4C.1 note) |

A repost is never claimed from a title, company or description alone.

## 5. Posting warnings (unit: saved posting; employer information as relayed)

The Phase 3B checks on the posting's own text, unchanged:

| Fact | Definition |
|---|---|
| `warnings.instructions_to_ai` | `posting_checks.suspicious_sentences(description)` finds at least one sentence |
| `warnings.too_little_information` | `posting_checks.description_quality(title, description)` says not sufficient (missing descriptions included) |
| `warnings.postings` | postings with at least one of the two |

Evidence (section 9) quotes the sentence or gives the reason.

## 6. Age and availability (unit: saved posting; window: now; Phase 4C rules 4c.1, unchanged)

| Fact | Definition |
|---|---|
| `age.recent` / `age.older` / `age.not_stated` | the posting's own Phase 4C age: stated date within 30 UTC days / more than 30 / no usable stated date |
| `availability.recently_observed` / `possibly_closed` / `closed` / `unknown` | the posting's own Phase 4C availability |
| `availability.closed_explicitly` | equals `closed` (Phase 4C closes only on a stated closing date or a stated closed status) |
| `availability.conflicting` | postings that are closed while another posting of their opportunity, of another source, is not closed |

Sample postings count under `unknown`. The 14- and 30-day thresholds are
the frozen Phase 4C ones.

## 7. Search history (provider runs and searches; window: every run this app recorded)

| Fact | Definition |
|---|---|
| `runs.recorded` | provider runs this app recorded: Phase 4D outcome records, plus Phase 4C runs known only from their search records (one run per provider and start time) |
| `runs.complete` | every planned search finished |
| `runs.partial` | at least one search finished and at least one failed or was not tried |
| `runs.failed` | no search finished (failed, not configured, rate-limited or waiting) |
| `runs.rate_limited` | runs whose failure was the provider limiting requests or asking to wait (a subset of partial or failed) |
| `runs.outcome_not_recorded` | Phase 4C runs: their failure kind was not recorded |
| `searches.planned` / `complete` / `failed` / `not_tried` | planned searches by outcome |
| `requests.sent` | provider requests of Phase 4D runs; `null` when no Phase 4D run is recorded |
| `results.received` / `unusable` / `without_link` | results of Phase 4D runs: received, not a usable posting, and dropped for a missing or unsafe link; `null` when no Phase 4D run is recorded |
| `last_successful_search` | the latest time a search of this source finished, or `null` |
| `last_failure` | the latest run that did not finish every search: its time and failure kind (`null` kind when not recorded) |
| `last_observed_posting` | the latest observation of a posting of this source, or `null` |

Rules:
- A Find & Save that **ended in an error** (every provider failed) is
  recorded as provider runs too. Phase 4C still records no search and no
  observation for it, so availability is unchanged.
- A preview and the sample jobs record no provider run.
- Postings found again are observations, never new saved postings.

## 8. Source visibility

- A person may **hide** or **restore** a listed source. The setting is kept
  in the database and survives restarts. Restoring brings everything back
  as it was.
- Hidden: the source's saved postings are not shown in Discover's lists,
  counts, filters and summaries, the Dashboard's recommended jobs and
  counts, trends (except the Applications scope) or the possible-duplicate
  review.
- **An opportunity with another visible source stays shown** through a
  visible posting: the representative is the person's choice or the
  Phase 4B representative when visible, otherwise the best-ranked visible
  posting by the Phase 4B order. Its card counts only visible sources, its
  dates and availability come from visible postings, and no hidden
  source's name, date, link or salary appears on it. Its details may say
  how many of its sources are hidden, never which.
- An opportunity whose every source is hidden is not listed.
- **Applications and Interviews are never hidden.** A job in Applications
  stays there whatever its source; opening it works.
- Hiding never changes a match or a rank: the visible postings keep their
  ranks and relative order.
- **All sources hidden:** the lists are empty and say so, with the number
  of hidden postings and a way to restore all sources.
- Find & Save still searches every configured provider. Postings from a
  hidden source are saved and stay hidden; the run summary says how many.
- No source is hidden automatically, for any count.

## 9. Evidence

For each count of sections 3-6 the person can list the postings behind it
(up to a limit, with the total): id, title, company, and the detail (the
quoted sentence, the link's scheme, the stated dates). A link is never
made clickable in this list.

## 10. Acceptance (the matrix)

- Exact counts in every deterministic scenario.
- Zero lost rows: hiding and restoring leave every table's rows equal.
- Zero broken-link claims (`links.confirmed_broken` is always 0).
- Zero provider requests from reading sources, opening evidence, hiding
  or restoring.
- Zero application changes from hiding or restoring.
- Zero ranking changes for visible postings.
- Negative checks: deliberately wrong behaviour (counting a found-again
  posting as new, calling a missing link broken, deleting on hide, leaking
  a hidden source on a card, hiding an application) must be caught.
