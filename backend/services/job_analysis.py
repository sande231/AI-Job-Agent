"""
Saved AI job analyses - one place for the rules.

- What counts as a usable analysis (only those are ever saved).
- What is stored with it: when it was made, which model made it, and
  fingerprints of the resume text, job description and confirmed
  profile facts it was based on.
- Whether a saved analysis is complete, only a score (older jobs), or
  missing - and whether it may be outdated.
- Which saved analysis belongs to an application.

Reading never calls the AI. A missing analysis is reported as missing,
never filled in or guessed.
"""

import hashlib
import re
from datetime import datetime, timezone

from services.job_preferences import posting_facts, preference_fit
from services.job_requirements import extract_requirements
from services.match_policy import ANALYSIS_VERSION, category_label, match_category
from services.posting_checks import eligibility_statements


# Statuses reported for a discovered job's saved analysis.
ANALYSIS_COMPLETE = "complete"      # breakdown + details saved
ANALYSIS_SCORE_ONLY = "score_only"  # older job: only match_score saved
ANALYSIS_NONE = "none"              # nothing saved

RESUME_CHANGED = "resume_changed"
JOB_DESCRIPTION_CHANGED = "job_description_changed"
PROFILE_CHANGED = "profile_changed"
RULES_CHANGED = "analysis_rules_changed"

# What the user sees about a job's analysis (Phase 3B), one of:
STATE_NOT_ANALYZED = "not_analyzed"
STATE_VALID = "valid"
STATE_INSUFFICIENT = "insufficient_information"
# STATE_FAILED is not stored: the screen shows it after a request
# returned an error (services/ai_service.py never saves a failed answer).
STATE_FAILED = "failed"
STATE_OUTDATED = "outdated"
STATE_UNVERIFIED = "unverified"

# analysis_issue kind (stored JSON {kind, reason, at}). A failed or
# unverified AI answer is never stored at all: the request returns an
# error and the job is left exactly as it was.
ISSUE_INSUFFICIENT = "insufficient_information"

FINGERPRINT_COLUMNS = (
    "analysis_resume_hash",
    "analysis_job_hash",
    "analysis_profile_hash",
)

DETAIL_FIELDS = (
    "matching_skills",
    "missing_skills",
    "strengths",
    "gaps",
    "improvement_suggestions",
    "recommendation",
    "explanation",
)


def fingerprint(text):
    """
    SHA-256 of the text with whitespace normalized, so re-extracting
    the same PDF (or extra spaces/newlines) does not count as a change.
    Only this hash is stored with an analysis, not the text.
    """
    normalized = re.sub(r"\s+", " ", text or "").strip()

    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def is_usable_analysis(analysis):
    """True only for a successful, validated analysis (see ai_service)."""
    return (
        isinstance(analysis, dict)
        and analysis.get("analysis_failed") is False
        and "error" not in analysis
        and isinstance(analysis.get("score_breakdown"), dict)
        and len(analysis["score_breakdown"]) > 0
    )


def analysis_columns(
    analysis, resume_text, job_description, profile_hash=None, checks=None,
):
    """
    The database values for a usable analysis, ready to pass to
    save_discovered_job_to_db() or update_discovered_job_analysis().
    Raises ValueError for anything else, so a failed or empty answer
    can never be written over a saved analysis. checks: the evidence
    checks (services/analysis_checks.py), stored with it.
    """
    if not is_usable_analysis(analysis):
        raise ValueError("Refusing to save an unusable AI analysis")

    return {
        "match_score": analysis["match_score"],
        "score_breakdown": analysis["score_breakdown"],
        "matching_skills": analysis.get("matching_skills", []),
        "missing_skills": analysis.get("missing_skills", []),
        "strengths": analysis.get("strengths", []),
        "gaps": analysis.get("gaps", []),
        "improvement_suggestions": analysis.get(
            "improvement_suggestions", []
        ),
        "recommendation": analysis.get("recommendation", ""),
        "explanation": analysis.get("explanation", ""),
        "analyzed_at": now_utc(),
        "analysis_model": analysis.get("analysis_model"),
        "analysis_resume_hash": fingerprint(resume_text),
        "analysis_job_hash": fingerprint(job_description),
        "analysis_profile_hash": profile_hash,
        "analysis_version": ANALYSIS_VERSION,
        "analysis_checks": checks,
        "analysis_issue": None,
    }


def issue(kind, reason):
    """A stored note on why there is no (new) analysis."""
    return {"kind": kind, "reason": reason, "at": now_utc()}


def analysis_status(job):
    breakdown = job.get("score_breakdown")

    if isinstance(breakdown, dict) and breakdown:
        return ANALYSIS_COMPLETE

    if job.get("match_score") is not None:
        return ANALYSIS_SCORE_ONLY

    return ANALYSIS_NONE


def outdated_reasons(
    job, current_resume_text, profile_hash=None, profile_updated_at=None,
):
    """
    Why a saved analysis may be outdated, or None when it cannot be
    known (analysis saved before fingerprints existed, or no resume).
    An empty list means the analysis matches the current resume, job
    description and confirmed profile facts.

    profile_hash: fingerprint of the profile facts the AI is given now
    (see services/ai_candidate.py). profile_updated_at: when those
    facts last changed - used for analyses saved before profile
    fingerprints existed.
    """
    resume_hash = job.get("analysis_resume_hash")
    job_hash = job.get("analysis_job_hash")
    # Made with earlier matching rules (or before versions were stored):
    # known to be outdated even when nothing else can be compared.
    rules_changed = job.get("analysis_version") != ANALYSIS_VERSION

    if not resume_hash or not job_hash or current_resume_text is None:
        return [RULES_CHANGED] if rules_changed else None

    reasons = []

    if resume_hash != fingerprint(current_resume_text):
        reasons.append(RESUME_CHANGED)

    if job_hash != fingerprint(job.get("description")):
        reasons.append(JOB_DESCRIPTION_CHANGED)

    if _profile_changed(job, profile_hash, profile_updated_at):
        reasons.append(PROFILE_CHANGED)

    if rules_changed:
        reasons.append(RULES_CHANGED)

    return reasons


def _profile_changed(job, profile_hash, profile_updated_at):
    saved_hash = job.get("analysis_profile_hash")

    if saved_hash:
        return bool(profile_hash) and saved_hash != profile_hash

    # Older analysis (no profile fingerprint): only a profile edit made
    # after it counts. Both are ISO-8601 UTC strings from now_utc().
    analyzed_at = job.get("analyzed_at")

    return bool(
        profile_updated_at
        and analyzed_at
        and str(profile_updated_at) > str(analyzed_at)
    )


def describe_job(
    job, current_resume_text, profile_hash=None, profile_updated_at=None,
    preferences=None, with_requirements=False,
):
    """
    A discovered job for the API: the saved row plus
    - analysis_status: complete / score_only / none
    - analysis_outdated: True / False / None (unknown)
    - outdated_reasons: list of reasons ([] when current, None unknown)
    The fingerprints themselves are not returned.
    """
    described = {
        key: value
        for key, value in job.items()
        if key not in FINGERPRINT_COLUMNS
    }

    status = analysis_status(job)
    described["analysis_status"] = status

    reasons = (
        outdated_reasons(
            job, current_resume_text, profile_hash, profile_updated_at,
        )
        if status != ANALYSIS_NONE
        else None
    )

    described["outdated_reasons"] = reasons
    described["analysis_outdated"] = (
        None if reasons is None else len(reasons) > 0
    )

    state = analysis_state(job, status, reasons)
    described["analysis_state"] = state
    # One score policy (services/match_policy.py). No label at all for a
    # missing, failed, insufficient or unverified analysis.
    category = (
        match_category(job.get("match_score"))
        if state in (STATE_VALID, STATE_OUTDATED)
        else None
    )
    described["match_category"] = category
    described["match_label"] = category_label(category)
    described["analysis_checks"] = job.get("analysis_checks") or None
    described["analysis_issue"] = job.get("analysis_issue") or None
    # What the posting itself says about sponsorship, authorization,
    # citizenship or clearance - quoted, never inferred about anyone.
    described["eligibility_statements"] = eligibility_statements(job.get("description"))

    # match / conflict / unknown per job preference (never guessed).
    described["preference_fit"] = preference_fit(job, preferences or {})
    described["posting_facts"] = posting_facts(job)

    # What the posting asks for (Phase 3C), read from its own text. Shown
    # for one job at a time; it does not change the score or the ranking.
    if with_requirements:
        described["requirements"] = job_requirements(job)

    return described


def job_requirements(job):
    return extract_requirements(
        job.get("title") or "", job.get("description") or "",
        job.get("search_details") if isinstance(job.get("search_details"), dict) else None,
        job.get("location"),
    )


def analysis_state(job, status, reasons):
    """One of the STATE_* values (see describe_job)."""
    issue_kind = (job.get("analysis_issue") or {}).get("kind")
    checks = job.get("analysis_checks") or {}

    if status == ANALYSIS_NONE:
        if issue_kind == ISSUE_INSUFFICIENT:
            return STATE_INSUFFICIENT
        return STATE_NOT_ANALYZED

    if checks.get("reliable") is False:
        return STATE_UNVERIFIED

    if reasons:
        return STATE_OUTDATED

    return STATE_VALID


def is_current_analysis(
    job, current_resume_text, profile_hash=None, profile_updated_at=None,
):
    """
    A complete analysis known to match the current resume, job and
    confirmed profile facts.
    """
    return (
        analysis_status(job) == ANALYSIS_COMPLETE
        and (job.get("analysis_checks") or {}).get("reliable") is not False
        and outdated_reasons(
            job, current_resume_text, profile_hash, profile_updated_at,
        ) == []
    )


def _normalized(value):
    return (value or "").strip().lower()


def find_job_for_application(application, discovered_jobs):
    """
    The discovered job an application came from, or None.

    1. The stored link (discovered_job_id), set when a job is moved.
    2. Applications moved before that link existed: the discovered job
       with the same job URL, or else the same title, company and
       location - but only if it was moved to Applications (status
       "Saved", or "Applied" from older versions) and exactly one job
       matches. Never a guess between
       several candidates.
    """
    by_id = {job["id"]: job for job in discovered_jobs}
    linked_id = application.get("discovered_job_id")

    if linked_id is not None:
        return by_id.get(linked_id)

    moved = [
        job for job in discovered_jobs
        if job.get("status") in ("Saved", "Applied")
    ]

    url = _normalized(application.get("job_url"))

    if url:
        matches = [job for job in moved if _normalized(job.get("job_url")) == url]

        if len(matches) == 1:
            return matches[0]

        if matches:
            return None

    matches = [
        job for job in moved
        if _normalized(job.get("title")) == _normalized(application.get("title"))
        and _normalized(job.get("company")) == _normalized(application.get("company"))
        and _normalized(job.get("location")) == _normalized(application.get("location"))
    ]

    return matches[0] if len(matches) == 1 else None
