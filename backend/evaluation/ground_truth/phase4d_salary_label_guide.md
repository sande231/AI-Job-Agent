# Phase 4D salary evaluation: label guide (labels version 4d.1)

Frozen before any case was run. A separate, versioned evaluation of
**explicitly stated** compensation, approved at the Phase 4C review
(owner decision 3). The Phase 3C.1 labels stay frozen and unchanged; this
evaluation does not replace them. The salary reader is not changed in
Phase 4D: this measures the 4c.1 reader as it is.

## 1. What is labelled

A **statement** is one amount or range of pay that the posting states for
this job, either in the source's own salary fields ("provider") or in the
posting's text ("description").

Each statement is labelled with:

| Field | Value |
|---|---|
| origin | `provider` (the source's salary fields) or `description` (the text) |
| kind | `salary` (pay for work: hourly, salary, wage) or `stipend` (the text calls it a stipend) |
| min, max | numbers as stated; a single amount has min = max; "50k" is 50000; cents are kept (22.50) |
| currency | an ISO code only when the posting states one: a code (USD, CAD, EUR, GBP, AUD, INR, ...) or an unambiguous sign (`€` EUR, `£` GBP, `US$` USD, `C$`/`CA$` CAD, `A$` AUD, `₹` INR). `$` alone is **null**: several currencies use it. The posting's location never supplies a currency. |
| period | `hour`, `day`, `week`, `month` or `year` when the posting states it ("per hour", "/hr", "hourly", "a year", "annually", "per annum", "monthly", "weekly", "per day"); `total` when the text states that one amount covers the whole internship, program or term ("for the summer", "for the 10-week program", "one-time", "lump sum"); otherwise **null**. A period is never inferred from the size of the amount. |

Statements are listed in the order the reader is expected to report them:
the provider statement first (if any), then description statements in
the order they appear in the text.

## 2. What is not a statement

- Bonuses, signing bonuses, commissions, relocation, equity, tuition
  reimbursement, allowances for equipment, and benefits - even with an
  amount. A role paid only by commission has **no** statement.
- Numbers that are not pay: team or company size, years of experience,
  revenue or funding ("$5M"), counts ("100+ clients"), course numbers,
  postal codes, phone numbers, "401(k)", dates, hours per week, GPA.
- "Unpaid", "no compensation", "volunteer": no statement.
- "Competitive pay", "pay based on experience", "paid internship" without
  an amount: no statement.
- A salary the text says belongs to another job ("our senior engineers
  earn $150,000"): no statement.

## 3. Several sources of one job (conflict cases)

A conflict case has two or more saved postings of one job. The label is
the expected difference, comparing each source's first statement, in this
order: `periods_differ` (two stated periods differ), `currencies_differ`
(two stated currencies differ), `amounts_differ`, `terms_not_stated_by_every_source`
(same amounts; a currency or period stated by one source only), or `null`
(no difference, or fewer than two sources state pay). Nothing is combined
or converted.

## 4. Measures (computed separately, dev and held-out apart)

For each set:

- **Statements**: labelled, predicted, matched (by position within origin),
  missed (labelled, not predicted) and unsupported (predicted, not labelled).
- **Amount accuracy**: matched statements whose min and max both equal the label.
- **Currency accuracy** and **period accuracy**: matched statements whose
  value equals the label (null included).
- **Unsupported inferences** (the errors that matter most): a currency
  or period given where the label is null, and every unsupported statement.
- **Missed facts**: a currency or period labelled but given as null.
- **Wrong values**: both given, different.
- **Kind accuracy**.
- **Conflict accuracy** on conflict cases.
- **Cases fully correct**.

Every disagreement is listed with the case, the field, the label and the
reading. Failed cases stay in the results.

## 5. Procedure

1. This guide and both case sets (dev and held-out, written by hand
   with different wording) are committed before the runner reads them;
   their hashes are pinned in `test_phase4d_salary_labels.py`.
2. No change to the reader is made in Phase 4D. Had one been made, it could
   only have used the dev set; the held-out set is read once.
3. Results go to `results/phase4d_salary.json`; `--check` reproduces them.
