# Phase 4D FINAL: qualification safety containment policy

Frozen before any safeguard is implemented. Every earlier policy, dataset, label, target and result stays as it is
(`phase4d24_qualification_policy.md`, labels 4d24.1, and everything before it). Labels for every set, including the new
challenge sets, are **4d24.1**. This is a bounded containment step approved by the owner (section 15 of
`docs/PHASE4D24_QUALIFICATION_SAFETY.md`, safeguards (a)-(e), with the owner's refinements). It is not a redesign and
adds no open-ended vocabulary: each safeguard is structural (what the reader or matching does when it cannot place a
statement).

Code under evaluation: the Phase 4D.2.4 code (`89a3a62`, rules 4d21.4, career areas 3g.4) as the baseline; the
safeguards as rules **4d21.5** (posting reader and matching). Ranking policy D4 (3f.1), weights, formulas, penalties
and filters are not changed.

## 1. The failures addressed (all exposed)

| Safeguard | Exposed examples | Cause (4d21.4) |
|---|---|---|
| A. Degree requirement kept in an alternative | 4D.2.4 browser review, top-10 screenshot 9: "Bachelor's degree in IT. Not degreed? Then four years of help desk experience." and "Associate degree in Networking. Degree requirement waived for applicants with sufficient experience." (a Music graduate shown "Met through your qualifying degree"); development postings DV009, DV010, DV042, DQ067, DQ078 (a degree path without the field the posting names) | the alternative built from the second sentence takes its degree path from that sentence only (any degree, no field) |
| B. Unresolved education requirement | EW22-02, -16, -17 ("Instructional Technology degree, and four years of instructional design experience": 3 unsupported claims) | a degree written without article or level is not read at all, so the requirement disappears |
| C. Actual work activity | EW12-09 ("Booked private events" counted as event planning years: 1 unsupported claim) | the activity word of the kind of work ("planning") is in the list of generic words, so only the object ("event") had to match |
| D. False mandatory experience | EW02 ("… is our standard; … is an accepted alternative"), EW11 ("… are exempt from the associate degree requirement"), EW28 ("Short of a degree? Then four years … is the bar"): 30 false gaps, 54 false experience requirements; postings QW005-QW008, QW066, QW125 (6 of the 8 invented mandatory years) | the relation between the degree and the years is not read, so the years become mandatory |
| E. Preferred experience protected | QW071 ("… would strengthen your application"), QW077 ("… is welcome"): 2 invented years, both preferred years made mandatory | a sentence that starts with the years, or sits under a requirements heading, is read as required whatever its verb |

## 2. The safeguards (rules 4d21.5)

- **A. Degree details of an alternative.** An alternative's degree path keeps the level, field and completion status
  its own words give. When its own words give no level or field (an "any degree" path built from a condition such as
  "Not degreed?", a waiver such as "Degree requirement waived", or a reference such as "the degree"), they are taken
  only from an education requirement that demonstrably belongs to the same qualification: the adjacent sentence before
  it in the same statement, or, for an explicit reference ("the degree", "this requirement"), the posting's single
  degree statement when it has exactly one. Never from an unrelated education fact. When the path still has no level
  or field while the posting names a more specific required degree elsewhere, a degree in the applicant's profile meets
  that path only if it also meets the posting's named degree; otherwise the path needs confirmation. The experience
  path is unchanged and still meets the requirement when the evidence supports it.
- **B. Unresolved education requirement.** A required statement (under a requirements heading, with requirement
  wording, or a list item that starts with the degree) that names a degree, is not negated or a comparison, and yields
  no degree reading at all keeps the posting's words and is shown as needing confirmation: never met, never a gap,
  and it blocks Strong (M9). A separately established alternative still decides the requirement.
- **C. Work activity.** A duty line counts as evidence of a kind of work only when it states the activity of that kind
  of work (an activity word, "planning", "management", "coordination", "design", "support", "administration",
  "operations", "analysis", "development", "engineering", "services" or any "-ing" activity, appears in the duty as an
  activity: "planned", "managed", "coordinating"), not only the thing the work is about ("Booked private events" is not
  event planning). When uncertain, the role is related experience ("Related experience — needs confirmation."), as M7.
  Titles and the occupation table (M7 b and d) are unchanged.
- **D. Degree and years in one statement.** When a degree and years appear in the same sentence (or in a question about
  a degree followed by years), and the statement is not read as an alternative, condition, cumulative list or nested
  requirement, the relation decides:
  - joined by a clear cumulative word (and, plus, with, as well as, along with, in addition to, combined with, coupled
    with, together with, alongside, on top of), by list punctuation only, or with a requirement verb on the years' side:
    both required (unchanged);
  - otherwise, when the words between them carry a predicate of their own (a copula or modal: is, are, was, were, be,
    would, will, may, might, can, could, shall) and the years' side has no requirement verb, or when the degree is asked
    about in a question ("…a degree?") followed by years: **unresolved** (the posting's words kept, "needs
    confirmation", never required years, never a gap).
- **E. Descriptive years.** Years whose clause is a descriptive sentence (the years are the subject of a copula or
  modal predicate, or the sentence carries such a predicate after the years) with no requirement verb in the clause
  are unconfirmed (or preferred when a preferred cue says so), even when the sentence starts with the years or sits
  under a requirements heading. Bare list items ("Five years of X experience"), clear obligations ("is required",
  "must", "minimum", "at least", "you have") and imperatives stay required. The loss of required-years recall is
  measured on every set.

**Consistency.** The safeguards act on the reading and the match rows, which are the single source for Discover cards,
job details, Applications, application preparation, the AI insight input and the ranking inputs. No uncertain
mandatory qualification produces a verified qualification, Strong alignment, mandatory years or a gap.

**Display.** The existing design is kept. The words "needs confirmation" are shown once on the Experience row when
the experience text says "Related experience — needs confirmation." (the tag carries it). Degree fields keep their
capitals in every education sentence.

## 3. Sets

- **Development and regression (read freely):** every set of the Phase 4D.2.4 runner (4D.2.4 development, every
  earlier set, the exposed 4D.2.1-4D.2.3 held-out sets), plus the **exposed 4D.2.4 held-out sets**
  (`qualification_phase4d24_heldout.json`, `qualification_phase4d24_e2e_heldout.json`, read from their own files, never
  changed, labels as frozen). These are regression now: correcting them does not show that the safeguards generalise.
- **Named regression cases:** screenshot 9 and the second two-sentence posting (unit tests); EW22, EW12-09, EW02, EW11,
  EW28; the 4 held-out claims (EW12-09, EW22-02, -16, -17); the 30 false gaps; the 8 invented mandatory-year postings
  (QW005-QW008, QW066, QW071, QW077, QW125); the 2 preferred-as-required postings (QW071, QW077). Before and after are
  reported per case.
- **Challenge (same author, written before the safeguards):** `qualification_phase4dfinal_challenge.json` (36
  postings) and `qualification_phase4dfinal_e2e_challenge.json` (14 structures x 18 applicants = 252), by
  `make_qualification_phase4dfinal_challenge.py`: new occupations, fields and wording for each of the five structures,
  plus plain requirements whose years must stay mandatory and clear alternatives that must stay clear. No 8-word
  sequence is shared with any other set (checked). Read only by `--challenge-once` (the frozen code, once) and then
  `--challenge-original` (the `89a3a62` code, once). **Not independent:** the author of the safeguards wrote these
  cases knowing the five structures; they check against fitting the exposed examples word for word, nothing more.

## 4. Protocol

1. This policy, the challenge sets, the runner and the `89a3a62` baseline on the development and regression sets are
   committed before any safeguard is implemented.
2. The safeguards are implemented; development and regression sets (including the exposed 4D.2.4 held-out sets) may
   be read freely.
3. The implementation is frozen (a commit recording the development and regression results, the ranking comparison
   and the historical records) before the challenge run.
4. The challenge sets are run **once** with the frozen code, then once with the `89a3a62` code. No rule changes after.
5. Results are reported as they are. Historical targets (T1-T9 of the 4D.2.4 policy) are unchanged; a missed target is
   reported as missed, on the set where it was missed, and is never relabelled. If unsupported claims remain, a
   conservative display fallback is proposed (not implemented).

## 5. Measures

As the Phase 4D.2.4 policy section 7 (T1-T9 and every reported measure), on every set, plus:
- per named case: the shown outcome, problems and label before and after;
- the cost of the safeguards: required-years recall, met correctly recognised (e2e), coverage and uncertainty rate,
  before and after, on every set;
- the related-experience explanation (`related_shown`, 0/44 on the 4D.2.4 held-out set) reported separately; it is a
  limitation of the occupation table, not one of the five safeguards.

Performance: every major workflow within +5% of Phase 4D.2.4 (`89a3a62`), same inputs, same machine.
