# Phase 4D.2.2 qualification policy (labels 4d22.1)

Written and committed **before** any reader or matching rule of Phase 4D.2.2
changes (the Phase 4D.2.2 evaluation design commit). It extends the Phase
4D.2.1 policy (`phase4d21_qualification_policy.md`, labels 4d21.1), which is
kept unchanged with its sets, labels, results and acceptance criteria.

The reader and matching rules this policy evaluates are versioned **4d21.2**.

**Same author.** One author writes the policy, the labels, every set and the
code. No independent labelling process was available, so the results are not
independent validation. The author also wrote the fresh held-out set before
the rules, and therefore knows its wording; section 8 lists what was done to
limit that.

## 1. Failure taxonomy (the audit, before any fix)

The 20 Phase 4D.2.1 held-out misses were reproduced with the 4d21.1 code:
- clear alternatives 14/25;
- required years precision 16/30 and recall 16/18;
- preferred years recall 3/6;
- 14 invented unconditional years;
- 1 preferred requirement made mandatory.

These 20 cases are now **exposed regression cases**, never fresh validation.

| Case | Wording (abridged) | Where it fails | Root cause |
|---|---|---|---|
| QH009 | "A doctorate; alternatively, a master's degree and four years …" | clause boundary; alternative recognition | ";" ends the clause and "alternatively" is not a connector, so the two paths are never joined; the 4 years become required |
| QH010 | "A degree is expected … Three years of hands-on work can replace the degree requirement." | alternative recognition (adjacent sentences); numerical experience extraction | "can replace" is not a substitution cue; a substitution must sit in one sentence; "hands-on work" is not read as experience for an option |
| QH014 | "An MBA or 7 years …" | degree recognition | MBA is not a degree word, so the "or" has no education side |
| QH016 | "Possess a four-year degree; four years of related work may be substituted for it." | clause boundary; alternative recognition | the substituted object is "it" (the degree of the previous clause); the substitution pattern needs the word degree or education |
| QH018 | "Paths to qualify: master's + 1 year; bachelor's + 3 years; or 6 years" | alternative recognition | "+" is not "and"; paths separated by ";" in a list ending "; or" are not joined |
| QH019 | "Applicants lacking a degree need 5 years …" | alternative recognition (conditional) | "lacking a degree" is not a condition the reader knows ("without a degree" was) |
| QH020 | "No degree? Two years … also qualifies." | sentence splitting; alternative recognition (adjacent sentences) | the question ends a sentence; the condition and the years are in two sentences |
| QH021 | "A relevant degree (or 3 years' comparable experience) is required." | alternative recognition (parentheses) | "(or" is not a connector |
| QH022 | "Graduates with a bachelor's degree or professionals with four years …" | alternative recognition | the "unclear" rule counted the people's "with" as joining two options |
| QH023 | "We require a degree in IT; however, 3 years … may be accepted in place of it." | clause boundary; alternative recognition | "however" splits the clause; "in place of it" refers to the degree through "it" |
| QH033 | "Bachelor's degree with a minimum of 2 years …" | numerical experience extraction | the word before "minimum" ("a") is taken for a duration word ("a year"), so the years are dropped |
| QH036 | "BS and/or 4 years …" | degree recognition | "BS" before "and" is not a degree word, so the and/or has no education side |
| QH037 | "Experience may be substituted for education on a year-for-year basis." | alternative recognition | a substitution with no number of years is not recognised as unclear |
| QH041 | "Bonus points for 2 years of startup experience." | numerical experience extraction | "for" before the number is taken for a duration ("for 2 years"), so the years are dropped |
| QH043 | "A year in a customer-facing role is a plus." | numerical experience extraction | only "a year of" is one year; a role, not the word experience |
| QH046 | "We'd love to see 2+ years …" | requirement strength | "love to see" is not a preference cue: preferred years became mandatory |
| QH049 | "With 50 years in business, we know the region." | qualification ownership | "in business" is not recognised as the organisation's history |
| QH050 | "Work next to specialists who bring 20 years …" | qualification ownership | "next to" is not a preposition the rule knows, and the people have no determiner |
| QH053 | "Learn from veterans with 15 years …; a degree or 2 years … is required." | qualification ownership | "veterans" is not in the fixed person list; the alternative itself was right |
| QH061 | "A minimum of 6 years' experience …" | numerical experience extraction | as QH033: "A minimum of" is dropped because of the "a" before it |

By origin:
- **Alternative recognition:** 10 (QH009, 010, 016, 018, 019, 020, 021, 022, 023, 037).
- **Clause boundaries:** 3, overlapping (QH009, 016, 023).
- **Sentence splitting:** 1 (QH020).
- **Degree recognition:** 2 (QH014, 036).
- **Numerical experience extraction:** 5 (QH010, 033, 041, 043, 061).
- **Requirement strength:** 1 (QH046).
- **Qualification ownership:** 3 (QH049, 050, 053).
- **Matching:** 0. When the reader found the alternative, the applicant matching was right: 60/60 held-out applicants.
- **User-facing explanations:** 0 of the 20, but the 4D.2.1 screenshots show a contradiction. The match details say "The posting does not ask for a number of years." directly above "Degree in IT or 3 years of comparable experience." (section 6).

The common causes:
1. Fixed word lists where a family of wordings was needed: connectors, substitution verbs, conditions, person nouns, preference phrases and degree names.
2. A relation could only be read inside one clause of one sentence.
3. Unclear readings were decided from words ("with") instead of from the qualification items.
4. Numerical extraction used the word before a qualifier ("a minimum") instead of before the number.
5. **No fallback.** Whenever the relation was not recognised, the years became an unconditional requirement.

## 2. Scope

In scope:
- everything in the 4d21.1 policy;
- conditional requirements ("Applicants lacking a degree need …", "No degree? …");
- relations across adjacent sentences and adjacent bullets;
- enumerated paths ("one of the following");
- nested A AND (B OR C);
- the conservative fallback;
- requirement strength of years (required, preferred, optional);
- ownership of years;
- applicant matching of degree status (completed, in progress, expected, enrolment);
- the consistency of the explanation shown.

Out of scope (unchanged):
- the experience-level taxonomy;
- skill groups ("Python or Java");
- the D4 ranking policy, weights and formulas;
- salary, duplicates, freshness, source visibility and the compact list;
- certificates as qualification options. A certificate path is not modelled: a sentence offering one is read for its degree and years only, and the evaluation sets do not label certificate paths.

## 3. Logical structures (labels)

A qualification statement is one of:

| Structure | Meaning | Example |
|---|---|---|
| `alternative` | two or more paths, at least one with education and one with experience; any complete path satisfies | "A degree in IT, or 3 years of comparable work experience." |
| `cumulative` | education AND years, both required | "Bachelor's degree with at least two years of experience." |
| `nested` | a required part AND an alternative: A AND (B OR C) | "Three years of SQL experience, plus a bachelor's degree or equivalent experience." |
| `unclear` | degree-or-experience wording whose paths cannot be determined reliably | "and/or"; "X and Y or Z" with nothing to show the grouping; "year-for-year" substitution |
| `plain` | no degree-or-experience relation; years, if any, are read by their strength | "Five years of relevant experience required." |

Notes:
- A **path** is a set of options that must all be met: `[master + 2 years]`.
- (A AND B) OR (C AND D) and A OR B OR C are alternatives with combined or several paths.
- A **conditional** requirement ("Candidates without a degree must have five years") and **substitution** ("Three years of work can replace the degree") are alternatives. The degree path is the education the posting states (in the same or an adjacent sentence), or `any` when none is stated.
- **Never combine options from different paths.** "A master's degree and two years, or a bachelor's degree and four years" is `[master + 2]` or `[bachelor + 4]`. It is never "a bachelor's with two years".
- **Education-only choices inside an alternative are one education option at the lowest level:** "A bachelor's or master's degree, or 4 years" gives `[bachelor]` or `[4 years]`.
- **For `nested`,** the required part's years are unconditional required years, and the alternative is labelled with its paths. Punctuation must show the grouping (", plus", ", and also", "in addition to"). Without it, "A and B or C" is `unclear` (as in 4d21.1).

## 4. Reading rules

The 4d21.1 rules R1-R10 stay. Phase 4D.2.2 adds:

**Alternatives and relations**

**G1. Connector families.** These join paths:
- "or", "either … or", ", or", "; or";
- "alternatively", "or else", "otherwise";
- a parenthesised "(or …)";
- the items of a list introduced by "one of the following", "any of the following" or "either of the following", whether in a sentence or as bullets under the lead line.

These join options inside one path: "and", "with", "plus", "+", "along with", "together with", "combined with", "and at least".

In an enumeration ("A; B; or C", "A, B, or C"), every separator takes the final connector.

**G2. Substitution families** (experience replaces education):
- "in lieu of", "in place of", "instead of";
- "may substitute for", "may be substituted for", "as a substitute for";
- "can replace", "may replace";
- "will be accepted in place of", "may be accepted instead of";
- "counts toward the degree", "may satisfy the degree requirement".

The replaced object may be:
- a degree word ("the degree", "the degree requirement", "education", "the education requirement");
- or a pronoun ("it", "this requirement") that refers to the education stated in the same sentence or the previous one.

**G3. Condition families** (no degree, so years):
- "without a degree", "lacking a degree", "who lack a degree";
- "who do not have a degree", "with no degree";
- "non-degreed";
- "if you do not have a degree";
- "in the absence of a degree";
- "No degree?" followed by a sentence with years and an acceptance word ("qualifies", "is acceptable", "also works", "will be considered").

**G4. Adjacent statements.** A relation may join:
- two clauses of one sentence ("; however", "; alternatively");
- two adjacent sentences, or two adjacent bullets.

The second must point back: a substitution with a pronoun or "the degree", a condition, a leading "Or" / "Alternatively", or the first ending in "or".

**G5. People framing is not a joiner.** "Graduates with a bachelor's degree or professionals with four years of experience" is an alternative.

**G6. Not every "or".**
- "Computer science or a related field" is a field.
- "Python or Java, plus two years of experience" is a skill group plus required years.
- "Remote or hybrid" is a work arrangement.
- "A bachelor's or master's degree" is education only.
- "Three or more years" is a range.

**G7. Unclear.**
- "and/or" between education and experience.
- Ungrouped "X and Y or Z", where one side holds two items joined without a comma.
- A substitution with no number of years ("on a year-for-year basis", "Experience may be substituted for education"), unless it names "equivalent experience".

**Degrees and years**

**G8. Degree names.**
- bachelor's, BA, BS, BSc, B.A., B.S., "four-year degree", "undergraduate degree": `bachelor`.
- master's, MA, MS, MSc, MBA, "graduate degree": `master`.
- doctorate, doctoral, PhD, Ph.D.: `phd`.
- associate, "two-year degree": `associate`.
- "a degree", "a college degree", "a university degree", "a relevant degree": `any`.
- A high-school diploma or GED is not a degree.

**G9. Years.**
- Digits, written numbers ("six"), "a year" / "one year", "N+", "N or more", "two (2)".
- Possessive "years'" and hyphenated "five-year" when it modifies experience or a track record. "A four-year degree" is never years of experience.
- Words before the number decide a duration ("for", "in", "within" before "2 years" with no experience after it), never words before a qualifier ("a minimum of", "at least").
- "Bonus points for 2 years of experience" is a preference for 2 years.

**Strength and ownership**

**G10. Strength comes before the number.**
- Preferred cues include those of 4d21.1, plus "bonus points", "would love to see", "we'd love", "would be beneficial", "beneficial" and "a strong plus".
- Optional: "no prior experience is necessary", "helpful but not required", "experience is optional", "training is provided".
- "Training is provided" alone never removes a stated number of required years.

**G11. Ownership.** Years belong to someone else when they hang on a third party:
- a person or group that is not the applicant, joined by "with", "who have", "who bring", "bringing" or "averaging", after a verb or preposition ("learn from", "work next to", "report to", "join", "alongside");
- "Our ___ average …";
- the organisation's history: "N years in business", "N years of service", "operating for N years", "founded", "established".

"Developers with 5+ years of experience are encouraged to apply" stays the applicant's: an applicant cue ("apply", "you", "candidates", "must", "required") decides.

**G12. Conservative fallback.** When years sit in a sentence with an education item and an alternative, substitution or condition cue, and the relation cannot be read reliably:
- the years are **not** an unconditional requirement;
- the statement is kept;
- the requirement is recorded as unclear (needs confirmation, "could not be interpreted reliably").

The same applies when years sit next to a third party the rules cannot attribute. Unrelated clearly mandatory years elsewhere stay. The unknown rate is measured separately, so the fallback cannot buy precision unseen.

## 5. Meeting a requirement (applicant matching)

The 4d21.1 section 4 rule stays, with:

**M1. Completed degree.** A degree in progress (or one expected in the future) meets an education option only when:
- the posting accepts current enrolment in its own words ("currently enrolled", "in progress", "pursuing", "students graduating by …"); or
- the job is internship-level and the posting does **not** explicitly ask for a completed degree ("completed", "hold", "earned", "conferred", "graduated").

An internship alone never turns an unfinished degree into a completed one. A future graduation date is never treated as passed.

**M2. Once.** One requirement counts once, whatever number of paths are met.

**M3. Not met** only when the evidence establishes that **every** applicable path is unmet. Otherwise it needs information (never a gap). A preferred alternative is never a gap.

**M4.** An unclear or unresolved requirement needs confirmation. It is never a gap and never a met qualification.

**M5. Strong alignment** needs every required qualification alternative to be met: needs-information keeps a job out of Strong (4D.2.1, kept).

## 6. Explanations

- A posting with alternative experience shows **one** explanation:
  - "Education or experience";
  - the requirement in the posting's terms ("Degree in IT or 3 years of comparable experience.");
  - the outcome: "Met through your qualifying degree." / "Met through your comparable experience." / "More information is needed to verify either qualification path."
- No generic "The posting does not ask for a number of years." where a path asks for years. Where the experience row is kept, it says: "Experience is an alternative to the degree. There is no separate mandatory experience requirement."
- An unresolved statement says that it could not be interpreted reliably and needs confirmation, and quotes the posting.
- The same requirement and outcome must appear wherever they are shown. Counts must not disagree.

## 7. Sets and labels

**Posting sets** (`dataset/qualification_phase4d22_*.json`): the 4d21.1 label fields, plus:
- `structure` may be `nested`;
- `paths` holds the alternative's paths for `nested` too;
- `required_years` holds the unconditional years (for `nested`, those of the required part);
- `conditional: true|false`: a conditional or substitution alternative.

| Set | What it holds | Role |
|---|---|---|
| `dev` | ≥ 100 new postings | tuning allowed |
| `regression` | the 4D.2.1 regression set, the owner's Phase 4D.2.2 examples word for word, and the 20 exposed held-out misses | tuning allowed; targeted |
| `exposed_4d21` | the complete exposed 4D.2.1 held-out set (64), read from its own file | the reproduced baseline and its changes; never fresh validation |
| `4d21_dev` | the 4D.2.1 dev set | regression |
| `heldout` | ≥ 100 fresh postings, ≥ 50 of them clear alternatives | run once |

**End-to-end applicant sets** (`dataset/qualification_phase4d22_e2e_{dev,heldout}.json`):
- 30 or more posting structures per split, each with the ten candidate kinds of the 4D.2.1 brief.
- The posting is given as **raw text only**. The runner reads it with the posting reader, matches it and checks the texts shown.
- A pre-parsed structure is never passed in.
- The expected outcome comes from the section 5 rule, applied to the candidate's declared facts and the labelled structure.

## 8. Protocol

1. This policy, the sets, their labels, the runner and the 4d21.1 code's results (dev, regression, exposed, e2e dev) are committed before any rule changes.
2. **Held-out isolation:**
   - The held-out sets are written by their own generator module (`make_qualification_phase4d22_heldout.py`). It is not imported by the dev generator, the runner's development modes or any exploratory tool.
   - The runner reads the held-out files only in `--heldout-once` and `--heldout-original`.
   - Development output never prints held-out examples, labels or predictions.
3. Dev and held-out are written in different sentence frames and vocabulary. A test checks that no dev or regression posting shares an 8-word sequence with a held-out posting.
4. Rules are tuned on dev and regression only. The rules are then frozen, and their dev and regression results recorded and committed.
5. The held-out sets are run **once**. Nothing is tuned after that.
6. The 4d21.1 code is then run on the held-out sets for comparison.
7. If a target is missed, the misses are documented and implementation stops. No new set is generated to replace a failed one.

## 9. Measures and acceptance criteria

The 4d21.1 targets stay as they are:
- **A1.** Clear alternative accuracy **≥ 0.95** on dev, regression and held-out. Correct means:
  - the structure is alternative (or nested);
  - the set of paths is exactly the labelled one;
  - the required years equal the label.
- **A2.** Required-years precision **≥ 0.98** and recall **≥ 0.90**, on dev and held-out.
- **A3.** **0** preferred requirements read as mandatory, on every set.
- **A4.** **0** invented unconditional years in the targeted regression cases.
- **A5.** **0** unsupported applicant qualification claims (shown as met when the expected outcome is not met or needs information), e2e dev and held-out.
- **A6.** **0** lost years in cumulative cases (`keep_years`). F072 stays fixed. The Phase 4D.2 sets stay at target (seniority).
- **A7.** No unexplained material ranking regression: every candidate nDCG@10 drop above 0.100 is investigated. The previously named candidates and CE17 are checked by name.

Also reported, with exact counts and denominators:
- preferred-years recall;
- conditional coverage;
- the unknown rate (cases read as unclear that are not labelled unclear);
- ambiguous recognition;
- invented years on every set;
- e2e:
  - decision accuracy;
  - correctly met, correctly not met and correct needs-information;
  - unsupported credit;
  - false experience requirements;
  - false gaps;
  - unsupported Strong;
  - explanation consistency;
  - posting-level structure accuracy;
- each remaining error with its cause.
