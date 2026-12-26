# Phase 4F performance backlog (documented in Phase 4D.2.4; not implemented)

Phase 4D.2.4 made no performance rewrite (its brief: "No major rewrite"). These are the measured costs and the
bounded changes proposed for Phase 4F ("Search and scale" in `docs/PHASE4_PROPOSAL.md`). Each needs the owner's
approval first, an equivalence check (identical output before and after, as `evaluation/phase4d23_equivalence.py`
did) and a benchmark against the version before it. None changes a rule, a ranking weight or a formula.

Measurements: `backend/evaluation/results/phase4d23_benchmark.json` and `phase4d24_benchmark.json` (Apple M4,
16 GB, development inputs only). Caches that already exist (Phase 3G.1): `job_matching.job_for`, `match_saved`,
`candidate_for` (all in process memory).

| # | Item | Today | Proposal | Expected effect |
|---|---|---|---|---|
| 1 | **Reuse parsed requirements** | The built job view (`job_matching.job_for`: reading, requirements, alternatives, career areas) is cached in process memory per distinct posting text (6,144 entries, least recently used). It is lost on every restart, and collections above the cache size read postings again on every list request | Store the built view per posting and rules version (reader, matching, career areas), rebuilt only when the text or a version changes | Cold start and collections above 6,144 postings no longer re-read every posting |
| 2 | **Avoid repeated matching** | Compact matches are cached per profile in memory (8,192 entries, cleared when the profile changes or the process restarts); single-job views always match again in full (`detail=True`), and the M7 word stems and field families are worked out per match | Keep the detailed result for the open job per profile version; work out per-job matching inputs (field families, M7 stems, occupation sets) once when the job view is built | Job details, application preparation and the AI insight input stop recomputing the same match |
| 3 | **Cache deterministic results across restarts** | Every cache is in process memory | A persistent cache of compact matches keyed by posting hash, profile fingerprint and rules versions, invalidated by any of them; never for AI output | Dashboard and lists after a restart near the cost of a database read |
| 4 | **Pagination and large collections** | Discover and the lists load every saved posting in one response (measured up to 20,000), ranked over the whole collection on each request | Server-side order (D4 unchanged) and filters with pages; the 5,000-job budget of the roadmap | Response size and first paint independent of the collection size |
| 5 | **Dashboard and trends** | Counts and trends are worked out from all saved postings on each request | Incremental counters updated on save, hide, restore and status change; trends from those counters | Dashboard time flat with collection size |
| 6 | **Reader pattern scans** | The qualification reader runs several pattern families per clause (alternatives, conditions, fields, strength) | Merge the remaining per-clause scans into one pass per family, with the same output (equivalence check) | Reader time on qualification texts lower; no rule change |

Order of work proposed: 2 first (no new storage), then 1 and 4 (with the roadmap's search work), then 3 and 5, then 6. Rollback for each: revert its commit; the equivalence record shows nothing a person sees
changes.

## Added in Phase 4D FINAL: temporary folders left behind

The evaluations and benchmarks create temporary folders (`tempfile.mkdtemp` with prefixes such as `p4d-bench-`,
`phase4c-eval-`, `phase4d-`, `p4b-bench-`, `p4b-legacy-`, `p4a-record-`) and never remove them. About 9 GB had
accumulated by Phase 4D FINAL and filled the disk during a test run. Proposed: remove each folder when its run ends
(`tempfile.TemporaryDirectory` or a `finally`), keeping a flag to keep it for debugging. Not implemented.

**Fixed in the Phase 4D release preparation** (`backend/evaluation/tempdirs.py`; `docs/PHASE4D_RELEASE_PREPARATION.md`,
section 9):
- every folder is removed by the process that made it: at exit, after an exception, after Ctrl-C, and on SIGTERM or SIGHUP;
- `JOB_AGENT_KEEP_TEMP=1` keeps them;
- the test suite no longer leaves any (it left 25 per run).

Still open:
- SIGKILL and power cuts cannot be cleaned up after.
- Ctrl-C during a long test-client request (Find & Save of 20,000 postings) takes effect only when that request ends.
- Folders left by runs before the fix were not removed automatically; their prefixes are listed above. Remove them by hand when no run is active.
