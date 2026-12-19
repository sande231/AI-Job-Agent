# Real-model evaluation plan (proposal - not run)

Status: **a proposal only.** No paid request was made in Phase 3G.1. Every
figure about the AI's behaviour so far comes from fixed (mocked) answers:
they show what this server's checks do with that wording, not how a real
model writes. This plan says how a small, capped real-model run could be
done if, and only if, it is approved. Prices are not given here on purpose:
they must be read from the provider's pricing page on the day of the run.

## 1. Model

- The code sends every AI feature to one model, `AI_MODEL = "gpt-5"`
  (`backend/services/ai_service.py`), through the OpenAI Responses API, with
  `max_retries=0` and per-feature timeouts (60-120 s).
- The run evaluates that configured model only. Trying another model is a
  separate approval.
- The model name the provider returns (`response.model`) is stored with
  each result, so a later run can tell whether the model changed.

## 2. What would be measured

| Question | Feature | How |
|---|---|---|
| Does a real answer pass the claim checks without unsupported claims reaching the screen? | AI career insights | Each item: kept, replaced by the facts, or rejected (logged by the server); then a person reads every kept item against the candidate's profile |
| Is useful advice kept? | AI career insights | The same reading: was a correct, specific item rejected or replaced? |
| Do writing features stay within the profile? | Cover letter, summary, practice questions | A person marks each sentence: supported by the profile / not supported / neutral |
| Privacy on the wire | All six features | The logged request payload checked for left-out skills, ignored evidence, names, contact details, location and other never-send fields (already tested with a fake transport; repeated because a real run is the real path) |
| Privacy in answers | All | A left-out skill named in an answer (the server already flags it) |
| Cost and time | All | Token usage from the response's `usage` field; wall time; timeouts |

## 3. Data

- Synthetic only: the Phase 3G.1 development candidates (HC01-HC18) and
  their postings, plus the student "Sam Example" profile used in the
  screenshots. No real resume, application or email.
- The held-out candidates (HC19-HC30) are not used unless approved: they
  were run once and are kept for a later engine change.
- Each request is made through the normal endpoints with the normal
  privacy preparation, so the run measures what a user would send.

## 4. Requests (proposed)

| Stage | What | Requests |
|---|---|---|
| 0 | Dry run with the fake transport: the exact payloads, their full sizes (instructions plus input) and a tokenizer count; nothing paid | 0 |
| 1 | Career insights for 12 candidate-posting pairs (at least one per career area group, including 2 with left-out skills and 2 with ignored evidence) | 12 |
| 1 | Cover letters 4, summaries 4, practice question sets 4 | 12 |
| 2 (only if stage 1 passes the stop rules and is approved again) | The same 12 insight pairs once more, to see how much answers vary | 12 |
| | **Maximum** | **36** |

## 5. Token estimate

- Measured input sizes from the fake transport in the screenshot run (the
  `input` text only, without the separate instructions): career insights
  2,264-2,294 characters, a cover letter 2,625 characters. At a rough four
  characters per token that is about 600-700 input tokens per request
  before the instructions. Stage 0 replaces this with exact counts.
- Output is the unknown part. The server rejects an insight answer longer
  than 24,000 characters, and a reasoning model can bill reasoning tokens
  that never appear in the answer.
- **Phase 3G.2 update:** a per-feature output cap (`max_output_tokens`) is
  now sent with every request. It was added as its own change (`0023a23`;
  the reasons for each number are in `docs/PHASE3G2_CORRECTIONS.md`,
  section 6): career insights 6,000, a cover letter 8,000. So the worst
  case per request is known: input tokens + the cap. An answer cut off at
  the cap is reported and never used or retried.
- Budget formula, filled in on the day:
  `worst case = requests x (measured input tokens + output cap)`.

## 6. Cost method (no prices invented)

- Cost per request = input tokens x input price + output tokens (including
  reasoning tokens) x output price, using the token counts the provider
  reports in `usage` and the prices on the provider's pricing page on the
  run day, recorded with the date and the page address.
- A timed-out or failed request is counted at its worst case (input + output
  cap): whether it was billed is unknown, and the app never says it was free.
- The report gives tokens first and money second, so the figures stay
  checkable when prices change.

## 7. Spending cap

- Two independent caps:
  1. **In the runner**: stops before sending when the next request could
     push the worst-case total over the approved token budget, and after the
     approved number of requests, whichever comes first.
  2. **At the provider**: a monthly budget or hard limit on the project's
     key, set by you in the provider's dashboard (this app cannot set it).
- The dollar figure for both is yours to choose after reading the current
  prices; it is not proposed here.

## 8. Pass criteria (frozen before the run)

Written down and committed before the first paid request, like the Phase
3G.1 decision rule:

- Privacy: no never-send field and no left-out skill in any request: **0**.
- Unsupported claims shown to the user (person's reading): **0** in stage 1.
- Useful items wrongly rejected: reported, with each one explained.
- Writing features: every unsupported sentence listed; none are fixed in the
  same phase as the run.

The same person wrote the checks and would read the answers, so the reading
is not independent. A blind second reader for a sample (someone who does not
know which answers the checks kept) is recommended.

## 9. Privacy

- Synthetic profiles only; the run never opens the real database or resume.
- The API key stays in the backend's environment on your machine; the runner
  never prints it, and it never reaches the frontend or the results.
- Payloads and answers are saved locally under the review folder, with the
  same redaction checks as the test suite (no emails, phones or outside
  links) before anything is written.
- The provider's data retention for your account is a setting on your side;
  please check it before approving.

## 10. Stop conditions (checked after every request)

Stop the whole run, send nothing more, and report:

- any never-send field or left-out skill found in a request;
- any authentication, permission or quota error;
- two timeouts, or three failures of any kind;
- reported tokens for one request above twice the stage 0 estimate plus cap;
- the runner's token budget reached;
- anything unexpected in the response format.

## 11. No retries, no duplicates

- The client already sends with `max_retries=0`.
- The runner sends one request at a time and writes a ledger line (pair id,
  feature, time) **before** sending; on restart it refuses any id already in
  the ledger, so a crash or a second start cannot send it twice.
- No loop on failure: a failed or timed-out request is recorded as such and
  never sent again in that run.

## 12. Approvals needed before anything is sent

1. Running a paid evaluation at all.
2. The model (`gpt-5` as configured, or another).
3. The request count (stage 1: 24; stage 2: 12 more) and the token budget.
4. The output-token caps (section 5): implemented in Phase 3G.2; approve
   the numbers, or change them through server configuration, before a run.
5. The dollar cap, chosen by you from the current price page, and the
   provider-side limit, set by you.
6. Who runs it: the key is yours, so you would start the run yourself.
7. Whether the held-out candidates may be used.
8. Where results are kept, and whether a second reader takes part.

## 13. What the results could and could not show

24 to 36 answers from one model on one day describe that model on that day.
They can show whether the checks hold up on real wording and how often good
advice is lost. They cannot show that the model is reliable in general, and
they must not be presented as an accuracy figure.
