# Adding a job provider (Phase 4A)

This guide shows how to add an authorized job source behind the provider
interface of `backend/services/discovery/`. **Do not start writing code
until the checks in step 0 are done and the project owner has approved
the provider.** No provider beyond Adzuna and the sample jobs is approved
today. `docs/PHASE4_FUTURE_PROVIDERS.md` lists what to verify for the
candidates.

## 0. Before any code

1. **Official documentation.** Read the provider's own API documentation. Use no unofficial endpoints, and no scraping.
2. **Terms of use.** Confirm that the terms allow this use: a personal job search tool, storing postings locally, and showing them. Record the version and date of the terms you read.
3. **Authorization.** Find out how keys are issued, and whether each user brings their own. Never use the person's job-site account or log in on their behalf.
4. **Rate limits and costs.** Find the documented limits and any price. Do not guess either; set the budgets (step 3) below the documented limits.
5. **Fields.** Check which fields the provider states: ids, links, dates, salary with currency and period, location, country, employment type. Fields it does not state stay unknown.
6. **Approval.** The project owner approves the provider in writing (issue or handoff note), including the budgets.

## 1. Fixtures first

- Write synthetic answers in the provider's documented shape under `backend/test_data/discovery/`. Use invented companies and `example.*` links; never copy a real posting.
- Cover these cases:
  - normal;
  - empty;
  - missing fields;
  - null fields;
  - invalid dates, amounts and links;
  - duplicate ids;
  - a body that is not JSON, not an object, or has no result list;
  - HTTP 401, 403, 429, 5xx;
  - timeout;
  - connection error;
  - a later page failing.
- Freeze them: pin their hash in a test.

## 2. The adapter

Create `backend/services/discovery/providers/<id>.py` with a `JobProvider`
subclass:

```python
class ExampleProvider(JobProvider):
    id = "example"                      # unique, lower case
    display_name = "Example Jobs"
    kind = KIND_LIVE
    supported_filters = frozenset({...})  # only documented parameters
    supports_where = True
    supports_pagination = True
    max_page_size = 50
    description_is_partial = False
    limits = ProviderLimits(...)        # below the documented rate limits

    def __init__(self, credentials):    # a callable, read per request
        ...
    def configuration_status(self): ...  # never return or log a value
    def configuration_log(self): ...     # setting names only
    def fetch(self, query, page, page_size, timeout): ...
    def results_of(self, answer): ...
    def normalize(self, raw, query, retrieved_at): ...
```

Rules for each method:

- **`fetch`**
  - Use `requests.get` (the tests replace it) with `timeout=timeout`. No session that retries, and no retry loop.
  - Map every failure to a `ProviderFailure` kind: `failure_for_http_status` for HTTP errors, `TIMEOUT`, `UNAVAILABLE`, `INVALID_RESPONSE`. Raise it `from None`, and never include the exception text, the URL or the parameters: they can contain credentials.
  - Decode real responses with `decode_json(response.content, name, limits.max_response_bytes)`.
- **`normalize`**
  - Use `validation.py` for every value: `clean_text` (with the size limits), `safe_url`, `iso_datetime`, `positive_number`, `provider_id_text`.
  - Return `None` when there is no usable title.
  - Fill only fields the provider states. Never infer work arrangement, seniority, employment type, salary, currency, sponsorship or eligibility from text; the local engine does its own reading later.
  - Put provider-specific values the rest of the app already reads into `source_values` only if needed. Keep raw answers out.
- **Credentials:** keep them server-side, read through a callable, and never put them in `search_details`, logs, errors or answers.
- **Phase 4B, duplicate detection:**
  - Set `source_type` on the class: `aggregator` for a board that lists other sites' postings, `employer_feed` for an employer's own applicant system, `public_board`. Pass it to `JobPosting(source_type=self.source_type)`.
  - Fill `requisition_id` only from a field the provider documents as the employer's requisition number. Never parse it out of text, and never build one.
  - Fill `application_url` when the provider gives the employer's own posting link. It is compared as text and never visited.
  - Give a stable `provider_job_id`: a repeat of the same id from the same provider is skipped, while a different id is kept as another posting.
  - On HTTP 429 or 503, pass the `Retry-After` header to `failure_for_http_status(status, name, retry_after)` (parsed with `errors.parse_retry_after`). The orchestrator then sends nothing to the provider before that time. Never retry.
- **Phase 4C, freshness and salary:**
  - Fill `posted_at` (UTC) and `posted_text` (the value as written, through `validation.stated_text`) only from the provider's own posting-date field. Never use the retrieval time as a posting date.
  - Fill `expires_at` / `expires_text` only from a documented closing or expiry field, and `stated_status` only through `validation.stated_status` (open/closed words). Anything else stays `None`, so availability stays unknown.
  - Fill `salary_min`, `salary_max`, `salary_currency` and `salary_period` only when the provider states them, plus `salary_text` for its wording. Never infer a currency from "$" or a period from an amount, and never convert.
  - Set `supports_pagination` and report `has_more` truthfully. A search counts as exhaustive (and can support "may be closed") only when the provider says no more pages exist, fewer results came back than were asked for, and nothing was cut.

- **Phase 4D, source facts:**
  - The orchestrator records each provider's part of a Find & Save run (`provider_runs`): its start time, outcome, failure kind and counts. Report failures through `ProviderFailure` kinds only. A provider's error text is never stored or shown.
  - `source_type` also names the source's type in Manage sources ("Job board", "Employer's job system", "Public job board").
  - Facts about a source are counts of what it sent (short excerpts, missing or unusable links, repeats, search outcomes). They are kept apart from what the postings say. Nothing scores a provider, and nothing checks a link: never add a live link check.
  - A new provider appears in Manage sources once a run searched it or a posting from it is saved. The person can hide it there; hiding never stops it being searched.

## 3. Budgets

Set `ProviderLimits`:
- `max_searches`;
- `max_results_per_search`;
- `max_pages_per_search`;
- `request_timeout_seconds`;
- `max_seconds`;
- `max_response_bytes`;
- `max_items_per_response`;
- `max_results_per_run`.

`max_retries` must stay 0 and `max_concurrent_requests` must stay 1. The
dataclass refuses anything else, and anything above its ceilings.

## 4. Register it

Add it to `registry.build_providers()` and `LIVE_PROVIDER_IDS`. Do this
only after approval. Phase 4A has no provider choice in the page; adding
one is a separate, approved change. Never register the fake provider.

## 5. Tests (all offline)

- The contract test in `test_phase4a_discovery.py` (parametrized over providers).
- Normalization of every fixture: unknowns stay `None`, unsafe links are rejected, nothing is inferred.
- Each failure kind and its message. No credential in answers, logs, saved rows, outcomes or exceptions.
- Budgets: searches, pages, results per run, time, no retry.
- Partial results, and independence from other providers (with the fake provider).
- The same posting from this provider and another gets the same match.
- No request on page load, dashboard, job details, profile edits or trends.
- Sockets blocked (`no_sockets` fixture), so nothing can leave the machine.

## 6. Documentation

Update:
- `docs/PHASE4A_DISCOVERY_ARCHITECTURE.md` (field table);
- `docs/PRIVACY.md` (what is sent);
- `docs/TESTING.md`;
- the handoff.

Record the terms version you reviewed and the approval.
