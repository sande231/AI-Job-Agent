# Phase 4D.2.1 qualification policy (labels 4d21.1)

Written and committed **before** any reader or matching rule changes (the
Phase 4D.2.1 evaluation design commit). It defines what the posting reader
should record about degree-or-experience alternatives, cumulative
requirements, preferred experience and unclear wording, how an applicant
meets such a requirement, the labels of the Phase 4D.2.1 sets, and the
acceptance criteria. The same author writes the policy, the labels, the sets
and the code: the results are not independent validation.

## 1. Scope

In scope:
- degree-or-experience alternatives;
- cumulative degree-and-experience requirements;
- unclear wording;
- preferred experience;
- other people's years and the organisation's history (kept from 4D.2);
- whether an applicant meets each of these.

Out of scope (unchanged from 4D.2):
- the experience-level taxonomy;
- skill groups ("Python or Java");
- degree levels outside an alternative;
- the D4 ranking policy, weights and formulas;
- salary, duplicates, freshness and source visibility.

## 2. Definitions

- **Education option:** a degree with a level (`associate`, `bachelor`,
  `master`, `phd`), or a degree with no level (`any`): "a degree", "a college
  degree", "a university degree", "a degree in IT".
  - It may name fields ("in Computer Science").
  - "Equivalent education" or "an equivalent qualification" is an education
    option too.
- **Experience option:** a number of years, possibly with a kind ("relevant",
  "comparable", "related", "professional", "IT support"). Or one of:
  - `equivalent`: "equivalent experience", with no number;
  - `combination`: "an equivalent combination of education and experience".
    The app cannot verify this one.
- **Path:** one way to qualify. It is a set of options that must all be met:
  - "a master's degree with two years of experience" is one path with two options;
  - "or four years of related experience" is another path.
- **Alternative:** two or more paths, where at least one path holds an
  experience option and at least one path holds an education option. Any one
  path satisfies the requirement.
- **Cumulative:** an education option AND years of experience, both required.
  The years are an unconditional requirement.
- **Unclear:** degree-or-experience wording whose paths cannot be determined
  reliably. Examples:
  - "and/or";
  - "X and Y or Z" with no punctuation that shows the grouping.

  The original text is kept and the requirement needs confirmation. **No
  unconditional years are recorded** for it.

## 3. Reading rules (labels follow these)

R1. **"X or Y"**, where one side is education and the other is experience, or
    the reverse ("Four years of related experience or a bachelor's degree"),
    is an alternative. The degree may have no level ("A degree in IT, or 3
    years of comparable work experience" gives paths `[any]` and `[3 years]`).

R2. **Substitution** is an alternative. The degree path is the education the
    posting states elsewhere, or `any` when none is stated. Wordings:
    - "In lieu of a degree, four years of experience";
    - "Two years of experience may substitute for the education requirement";
    - "N years of experience in place of a degree";
    - "Without a degree, N years of ...";
    - "N years of experience will be accepted instead of a degree".

R3. **Combined paths.** A comma before "or" separates paths. "with", "plus" or
    "and" inside a path combines options: "A master's degree with two years of
    experience, or a bachelor's degree with four years" gives
    `[master + 2 years]` and `[bachelor + 4 years]`. A bare number of years in
    the second path ("with four years") is years of experience.

R4. **Cumulative.** Education and years joined by "and", "plus", "with",
    "together with", "along with", "in addition to" or "as well as", with no
    experience path offered as an alternative, are both required.

R5. **"A degree or equivalent education, together with three years of
    professional experience"**: the education is a choice (a degree or an
    equivalent), and the 3 years are unconditional. This is cumulative, not
    an alternative, because no experience path replaces the education.

R6. **Not every "or" is a degree-or-experience alternative:**
    - "Python or Java" is a skill group;
    - "a bachelor's or master's degree" is education only;
    - "three or more years" is a range.

R7. **Unclear** (section 2) is recorded as unclear. "Bachelor's degree or an
    equivalent combination of education and experience" is an alternative
    with a `combination` path.

R8. **Preferred.** Years with a preference cue are preferred, never required:
    - "preferred", "a plus", "nice to have", "desirable", "an advantage",
      "a bonus", "ideally", "helpful";
    - "A year of experience would be a plus" (a year = 1).

    "Experience is helpful but not required": no years at all, and
    experience optional. "Previous internship experience is desirable":
    internship experience preferred.

R9. **Other people's years and the organisation's history** are never the
    applicant's requirement (the 4D.2 rule):
    - "Our analysts average 12 years";
    - "founded 25 years ago".

R10. **Ordinary years** ("3+ years of experience with SQL required") stay
     unconditional requirements.

## 4. Meeting an alternative (applicant matching)

Each path is evaluated from the applicant's own evidence. Each path is met,
not met (the evidence is complete and shows it is not met), or unknown.

**Education option:**
- **Met:** a completed degree, or one saved without a status as before, at
  or above the level. `any` is met by any degree, associate or above.
  - When the option names fields, the degree's field must be one of them or
    in the same family.
  - An unknown field leaves the option unknown.
  - A clearly different field is **not met**: an unrelated degree never
    qualifies.
- **Degree in progress:** not met, because an expected degree is not a
  completed one. The exceptions are an internship-level job (as in 3G) and a
  posting that accepts current students.
- **No readable education record:** unknown.

**Years option:**
- **Met:** verified roles in the job's area, with exact dates, add up to the
  years. For general years ("professional experience"), any role counts.
- **Not met:** the work history is complete (every role has exact dates; no
  related, transferable or unclear-area role could add up to the years), and
  it adds up to less.
  - A profile with education but no work history has 0 years. That is not
    met, unless the profile is thin, which leaves it unknown (3G.2).
- **Unknown:** roles in a related area or transferable roles that would add up
  (these need the employer's confirmation), roles with unclear dates, or a
  thin profile.

**Other options:** `equivalent` and `combination` are always unknown. The app
does not decide what counts as equivalent.

**Outcome of the requirement:**
- **met** if any path has every option met. The path shown is a degree-only
  path when one is met ("Met through your qualifying degree"), then an
  experience-only path ("Met through your comparable experience"), then a
  combined path. The requirement counts **once**, whatever number of paths are
  met.
- **not_met** if every path has an option that is not met. This is a gap, as
  an unmet degree is today.
- **needs_information** otherwise ("More information is needed to verify
  either qualification path"). This is never a gap.

A **cumulative** requirement is met when both parts are met, not met when
either part is not met, and needs information otherwise.

## 5. Labels

**Posting cases:** `dataset/qualification_phase4d21_{dev,regression,heldout}.json`.

```
"expected": {
  "structure": "alternative" | "cumulative" | "unclear" | "plain",
  "paths": [[option, ...], ...] | null,      # alternatives only; order-insensitive
  "clear": true | false,                     # a clearly stated alternative (criterion Q2)
  "required_years": number | null,           # unconditional years
  "preferred_years": number | null,
  "optional": true | false | null,           # "helpful but not required", "no experience required"
  "targeted": "no_unconditional_years" | "keep_years" | null
}
option := {"degree": "associate"|"bachelor"|"master"|"phd"|"any"}
        | {"years": number}
        | {"experience": "equivalent"|"combination"}
        | {"education": "equivalent"}
```

**Applicant cases:** `dataset/qualification_phase4d21_applicants_{dev,heldout}.json`.
- Each case is a posting and a synthetic candidate, with the expected outcome
  (`met` | `not_met` | `needs_information`).
- For `met` alternatives, the path is also expected (`degree` | `experience`
  | `combined`).
- The expected outcome is computed by the section 4 rule from the
  candidate's declared facts, which are written next to the candidate.

## 6. Measures and acceptance criteria

- **Q1. F072 is fixed.** The regression case R-F072 ("A degree in IT, or 3
  years of comparable work experience.") reads as an alternative with paths
  `[any]` and `[3 years]`, and no unconditional years.
- **Q2. Clearly stated alternatives:** at least **0.95** correct, on dev,
  regression and the fresh held-out set.
  - Correct means the structure is alternative and the set of paths is
    exactly the labelled one.
  - Degree level or `any`, years, and equivalent or combination options are
    compared. Fields and experience kinds are not.
- **Q3. Invented unconditional years:** **0** in the targeted regression
  cases (`targeted: "no_unconditional_years"`). Reported for dev and
  held-out.
- **Q4. Legitimate requirements kept:**
  - required-years precision **≥ 0.98** and recall **≥ 0.90**, on dev and
    held-out;
  - **0** lost years in the cumulative regression cases (`targeted:
    "keep_years"`).
- **Q5. Preferred never mandatory:** 0 preferred-years cases read as required
  years, on every set. Preferred recall is reported.
- **Q6. Unsupported qualification claims:** **0**. An applicant case shown
  as met when the expected outcome is not_met or needs_information is an
  unsupported claim. Applies to dev and held-out.
- **Q7. Applicant-level accuracy** (outcome, and path when met): reported,
  on dev and held-out.
- **Q8. Unknown and unclear:**
  - unclear cases read as unclear or as needing confirmation: reported;
  - an unclear case with unconditional years counts as invented years.
- **Q9. Phase 4D.2 stays at target.**
  - The 4D.2 dev and regression experience sets still meet their targets.
  - The exposed 4D.2 held-out set is re-read as a regression set, and its
    differences from the recorded 4D.2 results are listed.
- **Q10. Ranking.**
  - Every ranking set is compared with the 4D.2 record: orders, labels,
    gaps and preference conflicts.
  - Any nDCG@10 drop above 0.100 is investigated.
  - K01, K02, K08, RC07, HC15, CE20, RC15, HC08 and RC11 are checked by name.

## 7. Protocol

1. This policy, the sets, their labels and the runner are committed first.
   The before results (Phase 4D.2 code, `a199e85`) for dev and regression
   are recorded in the same phase, before any rule changes.
2. **Rules are tuned on dev and regression only.**
   - The runner reads the held-out files only in `--heldout-once` and
     `--heldout-original`.
   - Every other mode refuses them.
   - No exploratory script reads them.
3. The reader and matching are frozen, and their dev and regression results
   are recorded and committed.
4. The held-out sets are run **once**. Nothing is tuned after that.
5. The 4D.2 code is run on the held-out sets afterwards, for comparison.
6. Any change after the freeze is disclosed with its reason.
