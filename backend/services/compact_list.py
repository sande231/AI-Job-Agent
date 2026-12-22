"""
Phase 4D: the compact saved-job list (GET /discovered-jobs?view=compact,
list contract "compact-1"; the owner approved it at the Phase 4C review).

The full list (no "view", contract "full-1") is unchanged: every visible
saved posting with every field, as Phase 4C froze it. The compact list:
- one row per visible opportunity: the posting shown for it (the other
  sources are listed in the job's details, as before);
- only what a card, its label, sorting, filtering, freshness and the
  saved-tab choice need; the description, the stored search details, the
  saved AI analysis text and the full freshness evidence stay in
  GET /discovered-jobs/{id};
- the same values for every field it keeps: each kept field is the full
  row's field, or a subset of the full row's dictionary (a test compares
  them, and compares what the page derives from both).
Opening a job reads its details once, as before: no extra request per row.
"""

LIST_CONTRACTS = {"full": "full-1", "compact": "compact-1"}

ROW_KEYS = (
    "id", "title", "company", "location", "source", "status", "match_score",
    "analysis_status", "analysis_state", "analysis_outdated", "analysis_checks",
    "matching_skills", "missing_skills", "eligibility_statements", "preference_fit", "posting_facts",
)

MATCH_KEYS = (
    "rules_version", "label", "label_text", "technical_label", "excluded", "excluded_by", "filtered",
    "filtered_by", "warned_by", "flexible_conflicts", "career", "level", "experience_needs_confirmation",
    "review", "preference_conflicts", "soft_preference_mismatches", "eligibility_topics", "location_note",
    "reasons", "insufficient", "job_skills", "matched_skills", "rank", "tied_with_next",
)
COVERAGE_KEYS = ("basis", "text", "preferred_text", "review_text")
REQUIRED_KEYS = ("total", "covered", "verified", "review")

FRESHNESS_KEYS = ("availability", "age", "state", "source")
STATED_KEYS = ("date", "precision", "text", "source", "in_future", "passed")
OPPORTUNITY_KEYS = ("availability", "age", "state", "sources")
EARLIEST_KEYS = ("date", "precision", "text", "source", "job_id")
DUPLICATE_KEYS = ("opportunity_id", "representative", "sources", "possible_duplicates", "grouped_by_you")


def _pick(value, keys):
    if not isinstance(value, dict):
        return value
    return {key: value[key] for key in keys if key in value}


def compact_match(match):
    if not isinstance(match, dict):
        return match
    out = _pick(match, MATCH_KEYS)
    coverage = match.get("coverage")
    if isinstance(coverage, dict):
        out["coverage"] = _pick(coverage, COVERAGE_KEYS)
        if isinstance(coverage.get("required"), dict):
            out["coverage"]["required"] = _pick(coverage["required"], REQUIRED_KEYS)
    return out


def compact_freshness(fresh):
    if not isinstance(fresh, dict):
        return fresh
    out = _pick(fresh, FRESHNESS_KEYS)
    out["posted"] = _pick(fresh.get("posted"), STATED_KEYS)
    return out


def compact_opportunity(fresh):
    if not isinstance(fresh, dict):
        return fresh
    out = _pick(fresh, OPPORTUNITY_KEYS)
    if "earliest_posted" in fresh:
        out["earliest_posted"] = _pick(fresh["earliest_posted"], EARLIEST_KEYS)
    return out


def compact_row(job):
    """A full list row (describe_job + local match + duplicates + freshness) in compact form."""
    row = _pick(job, ROW_KEYS)
    row["local_match"] = compact_match(job.get("local_match"))
    row["freshness"] = compact_freshness(job.get("freshness"))
    row["opportunity_freshness"] = compact_opportunity(job.get("opportunity_freshness"))
    row["duplicates"] = _pick(job.get("duplicates"), DUPLICATE_KEYS)
    return row
