"""
Test support (Phase 3G.1): saved analyses from the retired one-step AI
analysis.

POST /discovered-jobs/{id}/reanalyze and POST /ai-match were retired in
Phase 3G.1 (410 Gone). Databases from earlier versions still hold the
analyses they saved, and the app must keep showing them (read-only), mark
them outdated and keep them through moves, restarts and status changes.
Tests of that reading need such an analysis in the database:
save_old_analysis() writes one exactly the way the retired endpoint wrote
it (the same validation, evidence checks, columns and recommendation
status), from a reply the test gives. No AI client is involved.
"""

import json

from database import database
from services import ai_service, match_policy
from services.analysis_checks import verify_analysis
from services.job_analysis import analysis_columns


def old_analysis(main_module, job, reply, model="gpt-5-mini-2025-08-07"):
    """(analysis, checks) for a reply, as the retired endpoint checked it; analysis_failed when unusable."""
    text = reply if isinstance(reply, str) else json.dumps(reply)
    analysis = ai_service.clean_analysis(ai_service._parse_json_object(text))
    if analysis["analysis_failed"]:
        return analysis, None
    analysis["analysis_model"] = model or ai_service.AI_MODEL
    profile = main_module.load_candidate_profile()
    return verify_analysis(analysis, profile, job["title"], job["description"])


def save_old_analysis(main_module, job_id, reply, model="gpt-5-mini-2025-08-07"):
    """Write the analysis the retired endpoint would have saved for this reply; returns the checks."""
    job = database.get_discovered_job_by_id(job_id)
    analysis, checks = old_analysis(main_module, job, reply, model)
    if analysis["analysis_failed"]:
        raise ValueError("the reply is not a usable analysis")
    profile = main_module.load_candidate_profile()
    context = main_module.analysis_context(profile)
    database.update_discovered_job_analysis(
        job_id=job_id,
        expected_revision=job["analysis_revision"],
        system_status=match_policy.recommendation_status(
            analysis.get("match_score"), reliable=checks["reliable"], needs_review=checks["injection_suspected"]),
        **analysis_columns(analysis, profile["resume_text"], job["description"],
                           profile_hash=context["profile_hash"], checks=checks),
    )
    return checks
