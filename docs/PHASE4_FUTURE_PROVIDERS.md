# Future job providers: an offline assessment (Phase 4A)

**Status: an offline checklist, not an integration plan.** No provider
below was contacted, and no website or documentation was opened while
writing this. Nothing here states a provider's current capabilities,
permissions, limits or prices: each one must be verified from the
provider's **official** documentation and terms before any work starts
(`docs/PROVIDER_INTEGRATION_GUIDE.md`, step 0), and approved by the
project owner.

No scraping, no automated login, and no use of the person's accounts, for
any provider.

## What must be verified for every provider

| Topic | Question to answer from official sources | Why it matters here |
|---|---|---|
| Official documentation | Is there a published, supported API or feed for job postings? Which version? | Only documented interfaces are used. |
| Authorization | Is a key needed? Who issues it, to whom (the app, each user, each employer)? | Keys stay server-side; never the person's own job-site login. |
| Terms of use | May a personal job-search tool fetch, store and show postings? Are attribution, caching limits or link-back rules required? Is any use prohibited? | Decides whether it can be used at all; storage rules affect `search_details`. |
| Rate limits | Documented limits per minute/day; behaviour when exceeded (HTTP 429? headers?) | Budgets must stay below them (`ProviderLimits`); no automatic retries. |
| Credentials | How are they sent (header, parameter)? Can they appear in URLs? | Redaction: credentials in URLs need extra care in errors. |
| Job fields | Provider job id, title, company, location, country, description (full or snippet), posting link, application link, dates (posted, updated, expires), salary with currency and period, employment type, remote flag | Fills `JobPosting`; anything not stated stays unknown. |
| Geographic coverage | Which countries/regions; is location structured? | Location preferences and the "country" field. |
| Internship coverage | Are internships and early-career roles listed and identifiable? | The app's main audience. |
| Application links | Is there a direct application link separate from the posting link? Are links stable? | `application_url`, duplicate detection (4B). |
| Posting freshness | Are posting/updated/expiry dates given? Can a closed posting be recognised? | Phase 4C freshness; never claim a job is open. |
| Sponsorship information | Is it a structured field, free text, or absent? | Only quoted, never inferred (as since Phase 3); the app never infers a person's eligibility. |
| Potential costs | Free, paid, or tiered? Who pays? | A paid source needs its own approval and budget; prices are never assumed. |
| Data use | Does the provider require deleting stored postings after a time? | Retention rules for saved jobs. |

## Candidates

For each: what kind of source it appears to be (to be confirmed), what to
verify first, and how it would fit.

### Greenhouse (employer job boards)

- **To confirm:** whether employers' public job boards are offered through an official, documented job board API, and the terms for third-party tools reading them.
- **Verify first:**
  - whether access is per employer (one board per company) rather than a search across employers. A per-employer source would mean "official employer career feeds" (below), not a search engine;
  - rate limits and attribution requirements;
  - which fields exist (dates, location, departments, salary).
- **Fit:** an adapter per configured employer board, with searching done locally on the fetched postings. The person would choose the employers; nothing is fetched without their action.

### Lever (employer job postings)

- **To confirm:** whether an official, documented postings API exists for employers' public postings, and its terms for third-party readers.
- **Verify first:** per-employer access, rate limits, field availability (team, location, commitment, application link), and whether listing responses include full descriptions.
- **Fit:** as for Greenhouse: per employer, local search, user-chosen employers only.

### Ashby (employer job boards)

- **To confirm:** whether employers' public job boards are available through an official, documented API, and under which terms.
- **Verify first:** the same per-employer, terms, limits and fields questions. Also whether compensation data is structured, and whether it may be shown.
- **Fit:** as above.

### USAJOBS (United States federal jobs)

- **To confirm:** the official search API, how keys are issued and to whom, required request headers, and the terms of use.
- **Verify first:**
  - rate limits;
  - which fields are structured (pay grade and range, period, location, opening and closing dates, who may apply);
  - internship and student programme coverage.
  - Eligibility statements (for example, who may apply) must only be quoted, never used to infer the person's eligibility.
- **Fit:** a search provider like Adzuna (keywords plus location), with the person's own key if the terms require it.

### Additional authorized job search APIs

- **To confirm, per candidate:** that it is an official API whose terms allow this use, not an unofficial scraper or reseller.
- **Verify first:** everything in the table above, especially costs (some search APIs are paid), and whether results are the provider's own postings or aggregated from others (duplicates across sources: Phase 4B).
- **Fit:** search providers behind the same interface, each with its own budget.

### Official employer career feeds

- **To confirm, per employer:** that the employer publishes a feed (for example an official XML/JSON job feed) and permits automated reading. A careers page without a feed is **not** a source: no scraping.
- **Verify first:** the feed's stability, update frequency, fields, and any stated usage rules.
- **Fit:** a "feed" provider configured per employer by the person, fetched only on their action, searched locally.

## Recommended order (for the owner's decision)

1. Phase 4B (duplicates), using the fake provider. It needs no new source.
2. Verify, offline from official documentation, one search provider
   (for example USAJOBS for federal roles) and one employer-board
   provider. Present the findings, terms and budgets for approval before
   any adapter is written.
3. Add the approved providers one at a time, each behind the existing
   interface, with frozen fixtures first and no live requests in tests.
