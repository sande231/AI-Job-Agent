# Phase 4D.1 salary evaluation: policy (labels version 4d1.1)

Written and committed **before** any change to the salary reader. The
Phase 4D guide (`phase4d_salary_label_guide.md`, labels 4d.1), its two
sets and its results stay exactly as they are; this is a new, separate
evaluation.

## 0. The three sets

| Set | Cases | What it is |
|---|---|---|
| `dev` | 107 postings + 6 multi-source | New cases written for Phase 4D.1. The reader may be tuned on these. |
| `heldout` | 110 postings + 6 multi-source | New cases written at the same time as `dev`, with different occupations, wording and currencies. Run **once**, after the reader is frozen. Never used for tuning. |
| `regression` | the 60 postings + 10 multi-source of Phase 4D (both of its sets), relabelled under this policy | Examples already seen in Phase 4D (its held-out set was inspected). They are regression checks for the corrections, **not** a fresh held-out set. |

All three are synthetic and written by the same author as the reader.
High scores are evidence that the stated rules are followed, not an
independent measure of real postings.

## 1. What is a statement

A **statement** is one amount (or range) of money that the posting states
as compensation **for this opening**, either in the source's salary fields
(`provider`) or in the posting's text (`description`).

Each statement has:

| Field | Value |
|---|---|
| origin | `provider` or `description` |
| kind | one of the kinds in section 2 |
| min, max | numbers as written. A single amount: min = max. "up to X", "max X": min = null, max = X. "at least X", "minimum X", "from X" (no upper end), "X+": min = X, max = null. "Starting pay/salary is X", "starts at X": a single amount (min = max = X). "50k" = 50000; "1.5k" = 1500; cents kept (22.50); Indian grouping "6,00,000" = 600000; "12 lakh" = 1200000. Amounts written in words are out of scope and not labelled. |
| currency | an ISO code only when the text states it: a code before or after the amount (USD, CAD, AUD, GBP, EUR, INR, NZD, SGD, CHF, JPY, PHP, NGN, ...), an unambiguous sign (`US$` USD, `C$`/`CA$` CAD, `A$`/`AU$` AUD, `NZ$` NZD, `S$` SGD, `HK$` HKD, `€` EUR, `£` GBP, `₹` INR, `₱` PHP, `₦` NGN, `₩` KRW), or an unambiguous word ("US dollars" USD, "Canadian dollars" CAD, "Australian dollars" AUD, "euros" EUR). Otherwise **null**: `$` alone, "dollars" alone, `¥` (yen or yuan), "Rs."/"rupees" (several countries), "pounds" alone, "kr". The posting's location never supplies a currency. |
| period | `hour`, `day`, `week`, `month` or `year` when stated next to the amount or as its label ("per hour", "/hr", "an hour", "hourly", "Hourly wage: 24 USD", "day rate", "per day", "daily", "weekly", "monthly", "per month", "/mo", "a year", "annual", "annually", "per annum", "p.a.", "each year", "every month"). `total` when the text says one amount covers the whole internship, program, season, term or academic year, or is paid once ("for the summer", "for the 12-week program", "one-time", "lump sum"). Otherwise **null**: never inferred from the size of the amount, and periods outside this list ("every two weeks", "per quarter", "per article", "per word", "per mile", "per closed account") are null. A period that belongs to another amount in the sentence ("paid weekly", "annual bonus") is not this amount's period. |

## 2. Kinds

**Pay for this opening** (the only kinds that may be shown as the job's pay):

- `salary`: wage or salary for doing this job (hourly, daily, weekly, monthly, annual, or no stated period), including a pay band, a location's rate and a shift's rate.
- `stipend`: the text calls the job's own pay a stipend (an internship, fellowship or program stipend).
- `one_time`: a single payment for taking part in this opening that is not called a bonus ("a one-time payment of €2,000", "a $5,000 lump sum"). Period `total`.

**Supplementary compensation for this opening** (kept, shown apart, never as the job's pay):

- `commission`: commission amounts.
- `bonus`: a bonus that is not a signing or performance bonus (holiday, year-end, annual, retention, referral, completion, exam bonus).
- `signing_bonus`: sign-on or signing bonus.
- `incentive`: a performance bonus or incentive (performance, safety, quarterly incentive).
- `on_target`: on-target earnings (OTE): base plus expected variable pay, not guaranteed.
- `education_assistance`: money paid to or reimbursed to the employee for education: tuition reimbursement or assistance, course, licensing or certification fees, student-loan repayment, a scholarship to the employee.
- `relocation`: relocation assistance, package, payment or reimbursement.
- `allowance`: money for a stated purpose (equipment, laptop, home office, internet, phone, housing, meals, groceries, transport, uniforms, mileage, wellness, learning budget), including a "stipend" for such a purpose ("a $1,500 housing stipend" is an allowance).

**Not statements** (no label):

- Pay of another job or of other employees ("our senior engineers earn $150,000", "Branch managers earn up to $90,000"), and a pay band given for a different role in a posting that lists several roles.
- Future pay: after conversion, a return offer, graduation, placement, certification, a raise or "within three years".
- Comparisons and averages ("10% above the regional average of $44 per hour", "the industry median is $48,000"), and a person's previous income.
- The value of a benefit or of training ("health coverage valued at $7,000", "training valued at $8,000"), and amounts billed to clients.
- Tips or gratuity estimates.
- Company revenue, sales, funding, valuation, budgets, ad spend, contract or project values, sales quotas, prices, ticket values, scholarships given to people who are not the employee.
- Unrelated numbers: counts, hours, years, GPA, percentages, phone numbers, addresses, dates, 401(k).
- "Unpaid", "volunteer", "competitive pay", "based on experience", "paid internship" with no amount, commission or bonuses with no amount.

**Ownership:** when a posting lists several roles with their own pay, a statement is labelled only for the role whose name appears in this job's title. When it is unclear whom an amount is for, there is no label (an unlabelled reading counts against the reader).

**Commission only:** a case is labelled `commission_only: true` when the text says the role has no base pay or is paid only by commission ("commission only", "commission-only", "100% commission", "straight commission", "no base salary/pay"). "Commission-based" alone is not enough. Commission amounts in such a case are `commission` statements; no `salary` is labelled.

## 3. Several sources of one job (multi-source cases)

The expected difference compares each source's first **pay** statement
(`salary`, `stipend` or `one_time`; supplementary amounts are not
compared), in this order: `periods_differ`, `currencies_differ`,
`amounts_differ`, `terms_not_stated_by_every_source`, or `null`. Nothing is
combined or converted (the Phase 4C rule).

## 4. How readings are compared with labels

- Provider statements are paired by order.
- Description statements are paired by **where they are in the text**: a
  label carries `span`, the exact text of the amount as written (it occurs
  once in the posting); a reading is paired with the first unpaired label
  whose span overlaps the reading's own quoted text.
- A reading with no pair is **unsupported**; a label with no pair is
  **missed**.

## 5. Measures (each set apart)

- **Cases fully correct**: every statement paired with all fields equal,
  nothing unsupported or missed, `commission_only` equal, and (multi-source)
  the difference equal.
- **Statement precision** = paired readings / readings. **Statement
  recall** = paired labels / labels.
- **Amount**, **currency**, **period** and **compensation-type (kind)
  accuracy** over paired statements.
- **Unsupported salary attribution**: readings of a pay kind (`salary`,
  `stipend`, `one_time`) that are unsupported or paired with a
  supplementary label. Reported with the case and the amount.
- **Invented currencies / periods**: paired readings with a currency or
  period where the label has none.
- **Commission-only accuracy** and **multi-source accuracy**.
- **Previously identified false salary claims**: in the regression set,
  pay-kind readings on Phase 4D's D14 (commission), D18 (senior
  engineers), H18 (full-time analysts after graduation) and H29 (tuition
  reimbursement).

## 6. Targets (development set)

| Measure | Target |
|---|---|
| Cases fully correct | at least 90% |
| Statement precision | at least 98% |
| Statement recall | at least 85% |
| Invented currencies | 0 |
| Invented periods | 0 |
| Previously identified false salary claims | 0 |

Accurate attribution comes first. Precision must not be reached by not
reading legitimate pay: recall is reported next to it. Every missed target
is reported.

## 7. Procedure

1. This policy, the generator, all three sets and the runner are committed
   before the reader is changed; their hashes are pinned in
   `test_phase4d1_salary_evaluation.py`.
2. The reader is tuned on `dev` (and checked on `regression`) only.
3. The reader is frozen (a commit; its rules version is recorded).
4. `heldout` is run once with `--heldout-once`, which refuses to run a
   second time. Its result is committed as it came out; no change follows
   from it.
5. `--check` reproduces every recorded result. Every disagreement is listed.
