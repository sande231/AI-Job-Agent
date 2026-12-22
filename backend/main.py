from fastapi import Body, FastAPI, UploadFile, File, Query, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from fastapi.middleware.cors import CORSMiddleware
import hashlib
import io
import json
import logging
import os
import sqlite3
import threading

import openai
from contextlib import asynccontextmanager, contextmanager
from datetime import date
from typing import Optional

logger = logging.getLogger(__name__)

from services.email_service import (
    build_application_report,
    build_interview_reminder,
    send_email,
    get_recent_emails,
)

from services.reminder_service import (
    is_within_24_hours,
    get_hours_until_interview,
)

from services.scheduler_service import (
    start_scheduler,
    stop_scheduler,
    scheduler,
)

from config import (
    get_notification_email,
    is_email_scheduler_enabled,
)

from errors import (
    BadRequestError,
    ConflictError,
    ExternalServiceError,
    GoneError,
    NotFoundError,
    ServiceNotConfiguredError,
    ServiceTimeoutError,
    ValidationFailedError,
    ai_claims_unsupported,
    ai_response_unusable,
    ai_service_timeout,
    application_not_found,
    ApiError,
    discovered_job_not_found,
    register_error_handlers,
    resume_required,
)

from pypdf.errors import PyPdfError

from services.date_extractor import (
    extract_interview_date,
    normalize_interview_date,
)

from services.job_discovery_service import (
    get_sample_internships,
    search_internships,
    search_multiple_internship_categories,
)
from services.job_preferences import (
    posting_facts,
    shown_posting_facts,
    preference_fit,
    search_plan_for,
)

PREFERENCE_FIELDS = (
    "preferred_job_titles", "employment_types", "preferred_locations",
    "work_arrangements", "preferred_industries",
)
from services.resume_parser import extract_text_from_pdf
from services.job_matcher import analyze_job
from services.application_matcher import match_email_to_application
from services.ai_service import (
    USER_INPUT_REQUIRED,
    generate_application_materials,
    generate_application_form_answers,
    generate_interview_questions,
    generate_thank_you_note,
    suggest_profile_summary,
    generate_career_insights,
)
from services import match_policy
from services.posting_checks import description_quality
from services.duplicates import service as duplicates
from services.duplicates.service import existing_source_posting
# Phase 4C: freshness, availability and per-source salary.
from services import clock as app_clock
from services import freshness as freshness_rules
from services import salary as salary_rules
from services.discovery.orchestrator import OBSERVED_IN
from database import freshness as freshness_db
# Phase 4D: source reliability facts, source visibility and the compact list.
from database import source_settings as sources_db
from services import compact_list
from services import source_reliability
from services.source_visibility import Visibility, source_key_of
from services.ats_detector import detect_ats_platform
from services.apply_adapters import get_adapter_for_url

from services.candidate_profile import (
    CONTACT_FIELDS,
    apply_import,
    completeness,
    content_change_count,
    extract_profile_from_resume,
    has_changes,
    import_changes,
    load_candidate_profile,
    public_profile,
    remove_resume,
    save_first_resume,
    save_profile_section,
    save_v2_section,
    EvidenceItemNotFound,
    EvidenceRecordAlreadyInProfile,
    add_evidence_record,
    review_evidence_item,
    TooManyMatchingExclusions,
    matching_exclusions,
    set_matching_exclusion,
)
from services.candidate_evidence import candidate_evidence
from services import career_areas, career_insights, job_explanation, job_matching, job_ranking, job_trends
from models.profile_edit import (
    SECTION_MODELS, EvidenceAddRecord, EvidenceReviewDecision, MatchingExclusionChange, PersonalSection,
    ResumeImportDecision,
)
from models.profile_records import V2_SECTION_MODELS, SummarySuggestionRequest
from services.claim_guard import guard_lines, guard_personal_claims, replacement_warning
from services.ai_candidate import private_values_for_ai
from services.skill_catalog import catalog as skill_catalog
from services.privacy import restore_personal_details
from services.ai_candidate import (
    CandidatePreparationError,
    ai_profile_fingerprint,
    mentions_left_out_skills,
    prepare_candidate,
    privacy_fingerprint,
)

from services.email_classifier import (
    is_job_related_email,
    classify_job_email,
)
from models.discovered_job import DiscoveredJob
from models.insights import TrendsRequest
from models.duplicates import DuplicateJobRequest, DuplicateJobsRequest
from models.ai_requests import AiRequestPreview
from database import career_insights as insights_db
from models.profile import Profile
from models.match_request import MatchRequest
from models.application import (
    AppliedDateUpdate,
    Application,
    MarkApplied,
)
from models.status_update import StatusUpdate
from models.interview_update import InterviewUpdate
from models.notes_update import NotesUpdate
from models.materials import (
    ChecklistUpdate,
    DocumentCreate,
    DocumentRestore,
    DocumentUpdate,
    GenerateCoverLetter,
)
from database import materials as materials_db
from database import interviews as interviews_db
from services import interviews as interview_rules
from models.interviews import (
    GenerateQuestions,
    InterviewChecklistUpdate,
    QuestionCreate,
    QuestionUpdate,
    RoundCancel,
    RoundCreate,
    RoundUpdate,
    StarterQuestions,
    SyncDate,
)
from services.application_materials import (
    CHECKLIST_ITEMS,
    MaterialsValidationError,
    checklist_progress,
    clean_content,
    document_title,
    job_fingerprint,
    outdated_reasons,
    profile_fingerprint,
    validate_checklist,
    validate_document,
    check_no_placeholders,
    validate_review_state,
)

from database.database import (
    create_database,
    save_application_to_db,
    get_applications_from_db,
    get_application_by_id,
    update_application_status,
    delete_application_from_db,
    create_resume_profile_table,
    create_resume_imports_table,
    get_pending_resume_import,
    ProfileVersionConflict,
    get_resume_profile_from_db,
    resolve_resume_import,
    save_resume_import,
    list_resume_imports,
    get_application_summary,
    get_upcoming_events,
    create_processed_emails_table,
    is_email_processed,
    mark_email_as_processed,
    update_application_interview_date,
    get_upcoming_interviews,
    create_interview_reminders_table,
    is_interview_reminder_sent,
    mark_interview_reminder_sent,
    create_discovered_jobs_table,
    save_discovered_job_to_db,
    get_discovered_jobs_from_db,
    lookup_connection,
    discovered_job_exists,
    find_discovered_job,
    find_discovered_job_by_url,
    get_discovered_job_by_id,
    update_discovered_job_status,
    record_duplicate_action,
    duplicate_actions,
    undo_duplicate_action,
    update_discovered_job_description,
    update_application_notes,
    mark_application_applied,
    update_application_applied_date,
)
from services.application_lifecycle import (
    APPLIED,
    NOT_SUBMITTED_STATUSES,
    SAVED,
    SUBMITTED_STATUSES,
    application_statistics,
    can_mark_as_applied,
    email_status_change,
    is_submitted,
    review_applications,
)
from services.job_analysis import (
    ISSUE_INSUFFICIENT,
    describe_job,
    issue,
    find_job_for_application,
    fingerprint,
    now_utc,
)


@asynccontextmanager
async def lifespan(app):
    """
    Start-up and shut-down (FastAPI's lifespan; replaces the deprecated
    on_event hooks, same behaviour). The tables are created or upgraded
    when this module is imported (see below), so they always exist
    before the scheduler starts. start_scheduler() does nothing unless
    ENABLE_EMAIL_SCHEDULER=true and never adds its jobs twice.
    """
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(lifespan=lifespan)


# Must come BEFORE CORSMiddleware so error responses keep CORS headers.
register_error_handlers(app)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

create_database()
create_resume_profile_table()
create_resume_imports_table()
create_processed_emails_table()
create_interview_reminders_table()
create_discovered_jobs_table()
materials_db.create_application_materials_tables()
interviews_db.create_interview_tables()
insights_db.create_career_insights_table()


# =========================================================
# HELPERS - raise a standard API error when something is missing
# =========================================================

def require_application(application_id):
    application = get_application_by_id(application_id)

    if application is None:
        raise application_not_found(application_id)

    return application


def require_discovered_job(job_id):
    job = get_discovered_job_by_id(job_id)

    if job is None:
        raise discovered_job_not_found(job_id)

    return job


def require_candidate_profile():
    """
    The complete saved profile (with "resume_text") or 400.

    Always read from the database, so every feature sees the same
    profile and nothing is lost when the backend restarts.
    """
    profile = load_candidate_profile()

    if profile is None or not profile["resume_text"].strip():
        raise resume_required()

    return profile


def privacy_not_guaranteed():
    """422: the privacy preparation could not be guaranteed, so nothing is sent (Phase 3G.1)."""
    return ValidationFailedError(
        "This app could not take every skill you left out of matching and every evidence item you marked "
        "Ignore out of what would be sent, so nothing was sent. Review those choices in Profile & Resume "
        "(Resume understanding) and try again.",
        code="privacy_preparation_failed",
    )


def prepared_candidate(profile, draft="", headline=None):
    """
    What any AI feature may be told about the candidate (Phase 3G.1,
    services/ai_candidate.prepare_candidate): redacted resume and profile
    facts with excluded skills and ignored evidence taken out. 422 - and
    nothing sent - when that cannot be guaranteed; never the raw text.
    """
    try:
        return prepare_candidate(profile, draft=draft, headline=headline)
    except CandidatePreparationError:
        raise privacy_not_guaranteed()


def resume_text_for_ai(profile):
    """
    What every AI feature is told about the candidate: the resume text
    without name, contact details, location and links, plus the profile
    facts the candidate confirmed - with the skills left out of matching
    and the evidence marked Ignore taken out (Phase 3G.1).
    """
    return prepared_candidate(profile)["text"]


def candidate_text_for_ai(profile):
    """The permitted candidate text, used as support by the claim guards (never the raw resume)."""
    return resume_text_for_ai(profile) if profile else ""


def analysis_context(profile):
    """
    What a saved analysis is compared with to decide whether it may be
    outdated: the resume text and the confirmed profile facts.
    """
    if profile is None:
        return {"current_resume_text": None}

    return {
        "current_resume_text": profile["resume_text"],
        "profile_hash": ai_profile_fingerprint(profile),
        "profile_updated_at": profile.get("ai_profile_updated_at"),
        # For "fits your preferences" labels (never sent to the AI).
        "preferences": {key: profile.get(key) for key in PREFERENCE_FIELDS},
    }


def current_analysis_context():
    """analysis_context() of the saved profile - never raises or calls AI."""
    return analysis_context(load_candidate_profile())


def describe_saved_job(job_id, context=None):
    job = get_discovered_job_by_id(job_id)

    if context is None:
        context = current_analysis_context()

    return describe_job(job, **context, with_requirements=True)


# ---------------------------------------------------------
# Local matching (Phase 3E): no AI, nothing stored, worked out when asked
# ---------------------------------------------------------

def local_candidate(profile=None):
    """
    (candidate, key) for local matching. Without a profile, an empty
    candidate (every job is "Not enough information"). Never calls the AI.
    """
    if profile is None:
        profile = load_candidate_profile() or {}
    return job_matching.candidate_for(profile)


def _posted_at(job):
    return (job.get("search_details") or {}).get("created") or None


def _public_match(result):
    return {key: value for key, value in result.items() if not key.startswith("_")}


def local_matches(jobs, candidate=None):
    """
    {job id: compact local match with "rank"} for these jobs, ordered by
    services/job_ranking.py. The same jobs give the same answer on every
    page (Discover, Dashboard, job details).
    """
    candidate, key = candidate or local_candidate()
    items = []
    for job in jobs:
        result = dict(job_matching.match_saved(candidate, key, job))
        items.append((job["id"], _posted_at(job), result))
    job_ranking.rank(items)
    return {job_id: _public_match(result) for job_id, _, result in items}


def local_match_detail(job, candidate=None):
    """The full explanation for one job (single-job views only)."""
    candidate, key = candidate or local_candidate()
    return _public_match(job_matching.match_saved(candidate, key, job, detail=True))


def saved_job_match_detail(job_id):
    """One saved job's full local match, with the same rank the list gives it (every view agrees)."""
    candidate = local_candidate()
    saved = get_discovered_jobs_from_db()
    matches = local_matches(saved, candidate)
    job = next(item for item in saved if item["id"] == job_id)
    detail = local_match_detail(job, candidate)
    detail.update({key: matches[job_id][key] for key in ("rank", "tied_with_next")})
    # Phase 3F: the free local explanation and guidance (fixed templates
    # over the results above; no AI, nothing sent).
    detail["explanation"] = job_explanation.explain(detail)
    detail["guidance"] = job_explanation.guidance(candidate[0], detail, job_matching.job_for(job)[0])
    return detail


def matching_info(profile=None):
    """Which rules produced the local matches (shown as 'how this is worked out')."""
    return {
        "rules_version": job_matching.MATCHING_RULES_VERSION,
        "policy_version": job_ranking.POLICY_VERSION,
        "catalog_version": job_matching.CATALOG_VERSION,
        "local_only": True,
        "uses_ai": False,
    }


def with_local_match(described, matches):
    described["local_match"] = matches.get(described["id"])
    return described


def contact_fields_for_forms(profile):
    """
    The candidate's saved contact details for an application form,
    filled in locally (never by the AI). Anything not saved is marked
    USER INPUT REQUIRED instead of being guessed.
    """
    fields = {}
    missing = []

    for field in ("name",) + CONTACT_FIELDS:
        value = profile.get(field)

        if value:
            fields[field] = value
        else:
            fields[field] = USER_INPUT_REQUIRED
            missing.append(field)

    return fields, missing


def job_context_text(application):
    """What the AI may mention but never claim as the candidate's past."""
    return "\n".join(str(application.get(key) or "") for key in ("title", "company", "description"))


def guarded_materials(materials, profile, application, supported=None):
    """
    Cover letter and resume suggestions without unsupported personal
    claims (whole sentences removed), plus a warning for the user. The
    support is the permitted candidate text that was sent (Phase 3G.1), so
    an excluded skill or ignored evidence never counts as support.
    """
    supported = candidate_text_for_ai(profile) if supported is None else supported
    context = job_context_text(application)
    removed = []
    result = dict(materials)

    if isinstance(result.get("cover_letter"), str):
        result["cover_letter"], gone = guard_personal_claims(result["cover_letter"], supported, context)
        removed.extend(gone)

    if isinstance(result.get("resume_suggestions"), list):
        lines = [str(item) for item in result["resume_suggestions"] if str(item).strip()]
        # Suggestions speak to the candidate: "you" is the candidate.
        result["resume_suggestions"], gone = guard_lines(lines, supported, context, second_person=True)
        removed.extend(gone)

    warning = replacement_warning(removed)
    return result, [warning] if warning else []


def guarded_form_answers(answers, profile, application, supported=None):
    """
    Suggested form answers without unsupported personal claims. Answers
    marked for the user's own input (USER_INPUT_REQUIRED) are untouched.
    """
    supported = candidate_text_for_ai(profile) if supported is None else supported
    context = job_context_text(application)
    removed = []

    def guard(value):
        if isinstance(value, str):
            if value == USER_INPUT_REQUIRED:
                return value
            text, gone = guard_personal_claims(value, supported, context)
            removed.extend(gone)
            return text
        if isinstance(value, list):
            # An item that was nothing but an unsupported claim goes away.
            return [item for item in (guard(entry) for entry in value) if not (isinstance(item, str) and not item.strip())]
        if isinstance(value, dict):
            return {key: guard(item) for key, item in value.items()}
        return value

    result = guard(answers) if isinstance(answers, dict) else answers
    warning = replacement_warning(removed)
    return result, [warning] if warning else []


def require_usable_ai_result(result):
    """502 if the AI's answer could not be parsed."""
    if result.get("analysis_failed") or "error" in result:
        raise ai_response_unusable()

    return result


# ---------------------------------------------------------------------------
# Phase 3G: paid AI requests need a deliberate confirmation, and one action
# sends at most one request (no automatic retries - services/ai_service.py).
# ---------------------------------------------------------------------------

def require_paid_confirmation(confirm, action):
    """
    400 confirmation_required, before anything is sent, unless the caller
    confirmed (confirm=true). Every paid endpoint calls it, including the
    deprecated ones; a manual retry is a new action and needs it again.
    """
    if not confirm:
        raise BadRequestError(
            f"{action} uses AI credits (one request) and needs your confirmation first. Nothing was sent.",
            code="confirmation_required",
        )


_paid_running = set()
_paid_running_lock = threading.Lock()


@contextmanager
def one_paid_request(key):
    """One request per action at a time: a double click or a duplicate call gets 409, never a second paid request."""
    with _paid_running_lock:
        if key in _paid_running:
            raise ConflictError("The same AI request is already running. Wait for it to finish - nothing extra was sent.",
                                code="generation_in_progress")
        _paid_running.add(key)
    try:
        yield
    finally:
        with _paid_running_lock:
            _paid_running.discard(key)


# ---------------------------------------------------------------------------
# Phase 3G.1: what each AI writing feature sends, shown before it is
# confirmed, and a consent key for exactly that content. If what would be
# sent changes between the confirmation and the send (profile, privacy
# choices, the job), nothing is sent and the dialog asks again; if it
# changes while the AI is answering, the answer is not used or saved.
# ---------------------------------------------------------------------------

AI_NEVER_SENT = (
    "Your name, email, phone, location and profile links",
    "Your job preferences",
    "Work authorization, visa, salary and demographic answers",
    "Application notes, saved answers, interview notes, interviewer details and meeting links",
    "Skills you left out of matching and evidence you marked Ignore",
)

AI_WRITING_FEATURES = {
    "cover_letter": {"action": "Generating a cover letter", "candidate": True, "job": "full",
                     "storage": "Saved as a new version of this application's cover letter. Earlier versions and your edits are kept."},
    "materials": {"action": "Generating a cover letter and tips", "candidate": True, "job": "full",
                  "storage": "Shown here only. Nothing is saved."},
    "form_answers": {"action": "Drafting form answers", "candidate": True, "job": "full",
                     "storage": "Shown for you to review. Nothing is saved until you save it."},
    "practice_questions": {"action": "Suggesting practice questions", "candidate": True, "job": "full",
                           "storage": "Added to your practice questions. Existing questions and answers stay as they are."},
    "thank_you": {"action": "Drafting a thank-you note", "candidate": False, "job": "title",
                  "storage": "Shown as a draft only. It is not saved and never sent."},
    "summary": {"action": "Suggesting a summary", "candidate": True, "job": None,
                "storage": "A suggestion only. Your summary does not change until you save it."},
}


def ai_request_for(feature, profile, application=None, interview_type="", draft="", categories=None):
    """
    Exactly what one AI writing request would send (inputs), the privacy
    preparation it used and its consent key. No AI call.
    """
    spec = AI_WRITING_FEATURES[feature]
    inputs = {"feature": feature}
    prepared = None
    if spec["candidate"]:
        if feature == "summary":
            prepared = prepared_candidate(profile, draft=draft, headline=(profile or {}).get("headline") or "")
            inputs.update(candidate=prepared["text"], draft=prepared["draft"], headline=prepared["headline"])
        else:
            prepared = prepared_candidate(profile)
            inputs["candidate"] = prepared["text"]
    if application is not None and spec["job"]:
        inputs["job"] = {"title": application.get("title") or "", "company": application.get("company") or ""}
        if spec["job"] == "full":
            inputs["job"]["description"] = application.get("description") or ""
    if interview_type:
        inputs["interview_type"] = interview_type
    if categories:
        inputs["categories"] = list(categories)
    key = hashlib.sha256(json.dumps(inputs, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:20]
    return {"feature": feature, "inputs": inputs, "prepared": prepared, "consent_key": key}


def describe_ai_request(request):
    """What the confirmation dialog shows: counts and kinds, never the text itself."""
    feature, inputs, prepared = request["feature"], request["inputs"], request["prepared"]
    spec = AI_WRITING_FEATURES[feature]
    sent = []
    if "candidate" in inputs:
        sent.append("Your resume text and profile facts, without your name, contact details, location or links")
    if feature == "summary":
        sent.append("Your summary draft (also if it is not saved yet)")
    if "job" in inputs:
        sent.append("This job's title, company and description" if "description" in inputs["job"]
                    else "This job's title and company")
    if "interview_type" in inputs:
        sent.append("The interview type (not the round name)")
    privacy = None
    if prepared is not None:
        removed = prepared["removed"]
        left, ignored = removed["skills_left_out"], removed["items_ignored"]
        parts = []
        if left:
            parts.append(f"{left} skill{'s' if left != 1 else ''} you left out")
        if ignored:
            parts.append(f"{ignored} evidence item{'s' if ignored != 1 else ''} you marked Ignore")
        privacy = {"skills_left_out": left, "items_ignored": ignored,
                   "text": (f"Taken out before sending: {' and '.join(parts)}. The AI is not told what was taken out."
                            if parts else "Skills you leave out of matching and evidence you mark Ignore are taken out "
                                          "before sending. You have none at the moment.")}
    return {"feature": feature, "requests": 1, "retried_automatically": False,
            "cost": "Uses AI credits: one request when you press Send. It is not retried automatically. Cancel sends nothing.",
            "sent": sent, "never_sent": list(AI_NEVER_SENT) if prepared is not None else
            ["Anything from your resume or profile", *AI_NEVER_SENT[2:4]],
            "privacy": privacy, "storage": spec["storage"], "consent_key": request["consent_key"]}


def require_ai_consent(consent, request):
    """400 without a consent key, 409 when what would be sent changed since the dialog (nothing is sent)."""
    if not consent:
        raise BadRequestError("Review what would be sent and confirm it first. Nothing was sent.",
                              code="consent_required", details=[{"request": describe_ai_request(request)}])
    if consent != request["consent_key"]:
        raise ConflictError("What would be sent has changed since you confirmed (your profile, your privacy "
                            "choices or this job changed). Review it and confirm again. Nothing was sent.",
                            code="consent_outdated", details=[{"request": describe_ai_request(request)}])


def ai_result_still_current(request, rebuild):
    """
    After the AI answered: the answer belongs to what was sent. If the
    record was removed, or the profile, privacy choices or job changed
    while it ran, the answer is not used or saved (409).
    """
    message = ("{what} while the AI was answering, so the answer was not used or saved. The request may still "
               "count as used. Nothing was sent again.")
    try:
        now = rebuild()
    except ApiError:
        raise ConflictError(message.format(what="Something this request used was removed or changed"),
                            code="ai_result_discarded")
    if now["consent_key"] != request["consent_key"]:
        raise ConflictError(message.format(what="Your profile, your privacy choices or this job changed"),
                            code="ai_result_discarded")


def require_notification_email():
    to_email = get_notification_email()

    if to_email is None:
        raise ServiceNotConfiguredError(
            "Email notifications are not set up on the server yet "
            "(no notification address configured).",
            code="notification_email_not_configured",
        )

    return to_email


@app.get("/")
def home():
    return {
        "message": "Welcome to AI Job Agent"
    }


@app.get("/about")
def about():
    return {
        "project": "AI Job Application Agent",
        "version": "1.0",
        "purpose": "Help users find and manage job applications",
    }


@app.get("/profile")
def profile():
    saved_profile = load_candidate_profile()

    if saved_profile is not None:
        return public_profile(saved_profile)

    raise NotFoundError(
        "No resume profile yet. Upload a PDF resume to create one.",
        code="profile_not_found",
    )


@app.get("/profile/completeness")
def profile_completeness():
    """
    The completeness of the saved profile, or of an empty one when there
    is none yet - the same criteria either way, so an empty profile shows
    "0 of 11" rather than nothing. Reads only.
    """
    saved_profile = load_candidate_profile()
    return {
        "has_profile": saved_profile is not None,
        "completeness": completeness(saved_profile or {}),
    }


def profile_changed_elsewhere():
    return ConflictError(
        "Your profile was changed in another tab or window after you "
        "opened it, so these edits were not saved. Copy anything you "
        "need, then load the latest version and try again.",
        code="profile_changed_elsewhere",
    )


# The version of the profile an edit started from (GET /profile
# "version"). Required, so an edit can never silently overwrite a
# newer profile saved from another tab.
EXPECTED_VERSION = Query(..., ge=0, le=2_000_000_000)


@app.put("/profile/sections/{section}")
def update_profile_section(
    section: str,
    body: dict = Body(...),
    expected_version: int = EXPECTED_VERSION,
):
    """
    Save one profile section (personal, professional, skills,
    preferences). Every field of the section must be sent; an empty
    value clears an optional field. Unknown fields are refused (422),
    so sensitive answers can never be stored in the profile.
    409 if the profile changed since expected_version.
    Never calls the AI.
    """
    model = SECTION_MODELS.get(section) or V2_SECTION_MODELS.get(section)

    if model is None:
        raise NotFoundError(
            "Unknown profile section.",
            code="profile_section_not_found",
        )

    try:
        validated = model.model_validate(body)
    except ValidationError as error:
        raise RequestValidationError(error.errors())

    try:
        if section in SECTION_MODELS:
            changed = save_profile_section(section, validated.model_dump(), expected_version)
        else:
            # Phase 2F sections (identity, summary, education, experience,
            # projects, certifications, skillset, job_preferences).
            changed = save_v2_section(section, validated, expected_version)
    except ProfileVersionConflict:
        raise profile_changed_elsewhere()

    return {
        "message": (
            "Profile saved." if changed else "No changes to save."
        ),
        "section": section,
        "changed_fields": changed,
        "profile": public_profile(load_candidate_profile()),
    }


@app.get("/skills/catalog")
def skills_catalog():
    """Known skills for searchable suggestions (no AI, no database),
    each with the category it is shown under by default."""
    from services.profile_records import default_skill_category

    return {"skills": [
        {**item, "category": default_skill_category(item["name"])}
        for item in skill_catalog()
    ]}


def require_pending_import(import_id):
    pending = get_pending_resume_import()

    if pending is None or pending["id"] != import_id:
        raise ConflictError(
            "This resume upload is no longer waiting for review. "
            "Refresh the page.",
            code="resume_import_not_pending",
        )

    return pending


def describe_pending_import(pending):
    changes = import_changes(pending["extracted"])
    return {
        "import_id": pending["id"],
        "filename": pending["filename"],
        "created_at": pending["created_at"],
        "file_size": pending.get("file_size"),
        **changes,
        # Real content differences only (same values and records already
        # in the profile are not counted).
        "change_count": content_change_count(changes),
    }


@app.get("/profile/resume-import")
def pending_resume_import():
    pending = get_pending_resume_import()

    if pending is None:
        raise NotFoundError(
            "No uploaded resume is waiting for review.",
            code="resume_import_not_found",
        )

    return describe_pending_import(pending)


@app.post("/profile/resume-import/{import_id}/apply")
def apply_resume_import(
    import_id: int,
    decision: ResumeImportDecision,
    expected_version: int = EXPECTED_VERSION,
):
    """
    Use the reviewed resume: its text replaces the saved resume text,
    and only the changes the user ticked are applied to the profile.
    409 if the profile changed since the review was shown.
    """
    pending = require_pending_import(import_id)
    edits = validated_import_edits(decision.edited_fields)

    try:
        applied = apply_import(
            pending["resume_text"],
            pending["extracted"],
            decision.accept_fields,
            [item.model_dump() for item in decision.accept_skills],
            expected_version=expected_version,
            accept_items=[item.model_dump() for item in decision.accept_items],
            edited_fields=edits,
            file_info={"filename": pending.get("filename"), "size": pending.get("file_size")},
        )
    except ProfileVersionConflict:
        raise profile_changed_elsewhere()

    resolve_resume_import(import_id, "applied", now_utc())

    return {
        "message": "New resume saved. Only the changes you chose were applied.",
        "applied_fields": applied,
        "profile": public_profile(load_candidate_profile()),
    }


def validated_import_edits(edited_fields):
    """'Edit manually' values, checked with the Personal section's rules."""
    if not edited_fields:
        return []

    current = load_candidate_profile() or {}
    body = {field: current.get(field) for field in PersonalSection.model_fields}
    body["name"] = body.get("name") or "Placeholder Name"
    body["email"] = body.get("email") or "placeholder@example.com"

    for edit in edited_fields:
        body[edit.field] = edit.value

    try:
        cleaned = PersonalSection.model_validate(body).model_dump()
    except ValidationError as error:
        raise RequestValidationError(error.errors())

    return [{"field": edit.field, "value": cleaned[edit.field]} for edit in edited_fields]


@app.post("/profile/resume-import/{import_id}/discard")
def discard_resume_import(import_id: int):
    """Keep the current resume and profile exactly as they are."""
    require_pending_import(import_id)
    resolve_resume_import(import_id, "discarded", now_utc())

    return {
        "message": "The new resume was discarded. Nothing was changed.",
    }


@app.get("/profile/resume")
def profile_resume():
    """
    The resume on file: the text extracted from the uploaded PDF and the
    file's details. The original file itself is never stored, so it
    cannot be shown or downloaded. Earlier uploads are listed without
    their text. Reads only.
    """
    saved = load_candidate_profile()

    if saved is None:
        raise NotFoundError(
            "No resume profile yet. Upload a PDF resume to create one.",
            code="profile_not_found",
        )

    return {
        **public_profile(saved)["resume"],
        "text": saved.get("resume_text") or "",
        "uploads": list_resume_imports(),
        "supported_formats": ["PDF"],
        "max_file_size": MAX_RESUME_BYTES,
    }


@app.post("/profile/resume/remove")
def remove_profile_resume(confirm: bool = False, expected_version: int = EXPECTED_VERSION):
    """
    Remove the saved resume text. Every profile field stays as it is.
    Needs confirm=true. Saved analyses may be flagged as outdated.
    """
    if not confirm:
        raise BadRequestError(
            "Removing the resume text needs confirmation. Your profile fields are kept.",
            code="confirmation_required",
        )

    if load_candidate_profile() is None:
        raise NotFoundError("No resume profile yet.", code="profile_not_found")

    try:
        remove_resume(expected_version)
    except ProfileVersionConflict:
        raise profile_changed_elsewhere()
    # Phase 3F: saved AI career insights are built from the resume's
    # evidence; they go with it.
    note_insight_removal()
    insights_db.delete_all()

    return {
        "message": "The resume text was removed. Your profile fields were not changed.",
        "profile": public_profile(load_candidate_profile()),
    }


@app.get("/profile/evidence")
def profile_evidence():
    """
    Resume understanding (Phase 3D): what the saved resume and the profile
    show - skills with the exact words that support them, the experience
    timeline with durations, education, projects, certifications and the
    items that need a look. Read on this server from the saved text: no
    AI call, nothing sent anywhere, nothing stored. Reads only.
    """
    saved = load_candidate_profile()

    if saved is None:
        raise NotFoundError(
            "No resume profile yet. Upload a PDF resume to create one.",
            code="profile_not_found",
        )

    return candidate_evidence(saved)


@app.post("/profile/evidence/review")
def review_profile_evidence(body: EvidenceReviewDecision, expected_version: int = EXPECTED_VERSION):
    """
    Confirm or ignore one item of the Resume understanding view, or undo
    that choice. Only the item id and the choice are stored. An ignored
    item stays ignored when the same resume is read again. Never calls
    the AI and never changes the profile's facts.
    """
    if load_candidate_profile() is None:
        raise NotFoundError("No resume profile yet.", code="profile_not_found")

    try:
        review_evidence_item(body.item, body.decision, expected_version)
    except ProfileVersionConflict:
        raise profile_changed_elsewhere()

    return {"message": "Saved.", "evidence": candidate_evidence(load_candidate_profile()),
            "profile": public_profile(load_candidate_profile())}


@app.post("/profile/evidence/add")
def add_profile_evidence(body: EvidenceAddRecord, expected_version: int = EXPECTED_VERSION):
    """
    Add one record found in the saved resume (a role, project, education
    entry or earned certification) to the profile as a new record. Existing
    records are never changed or merged; one already in the profile word
    for word is refused (409). The record can be edited afterwards like
    any other.
    """
    if load_candidate_profile() is None:
        raise NotFoundError("No resume profile yet.", code="profile_not_found")

    try:
        kind = add_evidence_record(body.item, expected_version)
    except EvidenceItemNotFound:
        raise NotFoundError("That record is no longer in your saved resume.", code="evidence_item_not_found")
    except EvidenceRecordAlreadyInProfile:
        raise ConflictError("This record is already in your profile, or the list is full.", code="evidence_record_exists")
    except ProfileVersionConflict:
        raise profile_changed_elsewhere()

    return {"message": "Added to your profile. You can edit it like any other record.", "kind": kind,
            "evidence": candidate_evidence(load_candidate_profile()),
            "profile": public_profile(load_candidate_profile())}


@app.post("/profile/matching/exclusions")
def change_matching_exclusion(body: MatchingExclusionChange, expected_version: int = EXPECTED_VERSION):
    """
    Leave one skill out of local job matching, or bring it back (Phase
    3E). The skill stays in the profile and the resume is not changed;
    only the list of excluded skills is. No AI call.
    """
    if load_candidate_profile() is None:
        raise NotFoundError("No resume profile yet.", code="profile_not_found")

    try:
        exclusions = set_matching_exclusion(body.skill, body.action, expected_version)
    except TooManyMatchingExclusions:
        raise ConflictError("The list of skills left out of matching is full.", code="matching_exclusions_full")
    except ProfileVersionConflict:
        raise profile_changed_elsewhere()

    saved = load_candidate_profile()
    return {
        "message": ("Left out of job matching. You can bring it back at any time." if body.action == "exclude"
                    else "Used in job matching again."),
        "matching_exclusions": exclusions,
        "evidence": candidate_evidence(saved),
        "profile": public_profile(saved),
    }


@app.post("/ai/requests/preview")
def preview_ai_request(body: AiRequestPreview):
    """
    Phase 3G.1: what one AI writing request would send, the privacy
    choices applied to it and where the result goes - for the confirmation
    dialog. Never calls the AI and costs nothing. The returned consent_key
    must be passed back (consent=...) with the request itself; if anything
    that would be sent changes in between, the request is refused with
    409 consent_outdated and nothing is sent.
    """
    feature = body.feature
    if feature not in AI_WRITING_FEATURES:
        raise ValidationFailedError("Unknown AI feature.", code="invalid_feature")
    if feature == "summary":
        profile = load_candidate_profile()
        if profile is None:
            raise NotFoundError("No profile yet. Add your details or upload a resume first.", code="profile_not_found")
        return {"request": describe_ai_request(ai_request_for("summary", profile, draft=body.text or ""))}
    if feature == "thank_you":
        if body.round_id is None:
            raise ValidationFailedError("Choose the interview the note is for.", code="round_required")
        item, application = require_round(body.round_id)
        request = ai_request_for("thank_you", None, application,
                                 interview_type=INTERVIEW_TYPE_LABELS.get(item["interview_type"], ""))
        return {"request": describe_ai_request(request)}
    if body.application_id is None:
        raise ValidationFailedError("Choose the application first.", code="application_required")
    application = require_application(body.application_id)
    profile = require_candidate_profile()
    if feature == "practice_questions":
        categories, interview_type = question_request_inputs(body.application_id, body.categories, body.round_id)
        request = ai_request_for(feature, profile, application, interview_type=interview_type, categories=categories)
    else:
        request = ai_request_for(feature, profile, application)
    return {"request": describe_ai_request(request)}


@app.post("/profile/summary/suggest")
def suggest_summary(body: SummarySuggestionRequest = Body(default=SummarySuggestionRequest())):
    """
    Uses AI credits: one request, only with confirm=true. Returns a
    suggested summary - nothing is saved, and the current summary is
    never changed here. The AI gets the candidate material without the
    name, contact details, location, links or job preferences.
    Unsupported personal claims are replaced with placeholders.
    """
    if not body.confirm:
        raise BadRequestError(
            "Asking the AI for a summary uses AI credits and needs your confirmation.",
            code="confirmation_required",
        )

    saved = load_candidate_profile()

    if saved is None:
        raise NotFoundError(
            "No profile yet. Add your details or upload a resume first.",
            code="profile_not_found",
        )

    request = ai_request_for("summary", saved, draft=body.text or "")
    candidate_text, draft = request["inputs"]["candidate"], request["inputs"]["draft"]

    if not candidate_text.strip() and not draft.strip():
        raise BadRequestError(
            "Add some education, skills, experience or projects first, so the suggestion has facts to use.",
            code="not_enough_profile",
        )
    require_ai_consent(body.consent, request)

    with one_interview_request(("summary", 0)):
        result = suggest_profile_summary(candidate_text, draft, request["inputs"]["headline"])
    ai_result_still_current(request, lambda: ai_request_for("summary", load_candidate_profile(), draft=body.text or ""))

    if result.get("error"):
        raise ai_response_unusable()

    if interview_rules.sensitive_topics(result["summary"]):
        raise ai_response_unusable()

    # Unsupported personal claims are removed sentence by sentence; the
    # user's own draft counts as support.
    suggestion, replacements = guard_personal_claims(result["summary"], f"{candidate_text}\n{draft}")
    warning = replacement_warning(replacements)

    if not (suggestion or "").strip():
        raise ai_claims_unsupported()

    return {
        "suggestion": suggestion,
        "warnings": [warning] if warning else [],
        "stored": False,
        "message": "A suggestion only - your summary is unchanged until you save it.",
    }


@app.post("/profile")
def create_profile(profile: Profile):
    return {
        "message": "Profile received successfully",
        "profile": profile,
    }


@app.post("/match-job", deprecated=True)
def match_job(request: MatchRequest, response: Response):
    """
    Deprecated keyword matcher (no screen uses it). Whole-word skill
    matching since Phase 3B. Phase 3G.1: POST /ai-match is retired, so the
    successor is adding the job to Discover (POST /discovered-jobs), whose
    free local match replaces both. Kept for older API clients.
    """
    response.headers["Deprecation"] = "true"
    response.headers["Link"] = '</discovered-jobs>; rel="successor-version"'

    if not request.profile.skills:
        raise ValidationFailedError(
            "Add at least one skill to the profile before matching.",
            details=[{
                "field": "profile.skills",
                "message": "List must contain at least one skill",
            }],
        )

    analysis = analyze_job(
        request.job.description,
        request.profile.skills,
    )

    return {
        "message": "Job matched successfully",
        "candidate": request.profile.name,
        "title": request.job.title,
        "company": request.job.company,
        **analysis,
    }


@app.post("/applications")
def save_application(application: Application):
    save_application_to_db(
        application.title,
        application.company,
        application.description,
        application.status,
        application.job_url,
        application.match_score,
        application.location,
        application.date_applied,
        application.interview_date,
        application.deadline,
        application.notes,
    )

    return {
        "message": "Application saved to database",
        "application": application,
    }


@app.get("/applications")
def get_applications():
    saved_applications = get_applications_from_db()
    discovered_jobs = get_discovered_jobs_from_db()

    for application in saved_applications:
        job = find_job_for_application(application, discovered_jobs)

        # The discovered job whose saved AI analysis belongs to this
        # application (None = added manually / no saved analysis).
        application["analysis_job_id"] = job["id"] if job else None

    return {
        "total_applications": len(saved_applications),
        "applications": saved_applications,
    }



@app.get("/applications/status-review")
def review_application_statuses():
    """
    Read-only report of applications whose saved status or dates may
    be wrong (e.g. jobs an older version marked 'Applied' when they
    were only moved from Discover Jobs). Nothing is changed.
    """
    applications = get_applications_from_db()
    discovered_jobs = get_discovered_jobs_from_db()

    linked_jobs = {
        application["id"]: find_job_for_application(
            application,
            discovered_jobs,
        )
        for application in applications
    }

    return review_applications(applications, linked_jobs)


@app.get("/applications/{application_id}/analysis")
def get_application_analysis(application_id: int):
    """The saved AI analysis of the job an application came from."""
    application = require_application(application_id)
    job = find_job_for_application(
        application,
        get_discovered_jobs_from_db(),
    )

    if job is None:
        raise NotFoundError(
            "There is no saved AI analysis for this application. "
            "It was probably added manually, not from Discover Jobs.",
            code="analysis_not_found",
        )

    described = describe_job(job, **current_analysis_context(), with_requirements=True)
    # Phase 3E: the local match, worked out now (the application's own
    # status, notes and materials are never changed by it).
    described["local_match"] = saved_job_match_detail(job["id"])
    # Phase 3F: the same link the job details carry (every view agrees).
    described["application"] = application_link(job["id"], described["local_match"].get("guidance"))

    return {
        "application_id": application_id,
        "discovered_job_id": job["id"],
        "job": described,
        "matching": matching_info(),
    }


@app.post("/applications/{application_id}/generate-materials")
def generate_application_materials_endpoint(application_id: int, confirm: bool = False, consent: Optional[str] = None):
    """
    Uses AI credits: one request, only with confirm=true (Phase 3G; earlier
    callers that sent no confirmation now get 400 and nothing is sent) and
    the consent key from the preview (Phase 3G.1). The result is returned
    only - nothing is stored.
    """
    application = require_application(application_id)
    require_paid_confirmation(confirm, "Generating a cover letter and tips")
    saved_profile = require_candidate_profile()
    request = ai_request_for("materials", saved_profile, application)
    require_ai_consent(consent, request)

    with one_paid_request(("materials", application_id)):
        materials = require_usable_ai_result(
            generate_application_materials(
                resume_text=request["inputs"]["candidate"],
                job_title=application["title"],
                company=application["company"],
                job_description=application["description"],
            )
        )
    ai_result_still_current(request, lambda: ai_request_for("materials", require_candidate_profile(),
                                                            require_application(application_id)))

    materials, claim_warnings = guarded_materials(materials, saved_profile, application, request["inputs"]["candidate"])
    # e.g. sign the cover letter with the saved name - done here,
    # after the AI call, so the AI never saw it.
    materials = restore_personal_details(materials, saved_profile)

    return {
        "message": "Application materials generated successfully",
        "warnings": claim_warnings,
        "application_id": application_id,
        "title": application["title"],
        "company": application["company"],
        "materials": materials,
    }



# ---------------------------------------------------------------------------
# Phase 3G.1: retired endpoints. Each was deprecated, no page has called it
# since Phase 3F (or 2G), and each spent AI credits. They are kept as
# guarded routes so an old local script gets a clear answer instead of a
# bare 404: 410 Gone, the replacement named, nothing read, nothing sent to
# the AI, nothing changed. Saved analyses from the old endpoints stay
# readable (read-only) everywhere they were shown. docs/MIGRATIONS.md and
# docs/PHASE3G1_PRIVACY.md describe the retirement.
# ---------------------------------------------------------------------------

RETIRED_ENDPOINTS = {
    "reanalyze": ("The one-step AI job analysis was retired in Phase 3G.1. Use the local match on the job's details "
                  "(no AI) and, if you want it, the optional AI career insights there. Saved analyses are still shown."),
    "ai-match": ("The one-step AI match of a pasted posting was retired in Phase 3G.1. Add the job to Discover to see "
                 "its local match (no AI) and the optional AI career insights."),
    "interview-prep": ("The one-shot AI interview preparation was retired in Phase 3G.1. Use the interview "
                       "preparation workspace: practice questions (optional AI) and the checklist."),
}


def retired_endpoint(name, response):
    raise GoneError(RETIRED_ENDPOINTS[name] + " Nothing was sent to the AI and nothing changed.",
                    details=[{"retired": name, "since": "3G.1"}])


@app.post("/applications/{application_id}/interview-prep", deprecated=True, status_code=410)
def generate_interview_prep(application_id: int, response: Response):
    """Retired in Phase 3G.1 (410 Gone, nothing sent). The interview preparation workspace replaces it."""
    retired_endpoint("interview-prep", response)



FORM_ASSISTANCE_STATUSES = NOT_SUBMITTED_STATUSES  # Saved, Preparing


@app.post("/applications/{application_id}/form-assistance")
def generate_form_assistance(application_id: int, confirm: bool = False, consent: Optional[str] = None):
    """Uses AI credits: one request, only with confirm=true (Phase 3G) and the preview's consent key (Phase 3G.1)."""
    application = require_application(application_id)

    # Checked before anything else, so no AI request is ever made for
    # an application that is already submitted, closed or withdrawn.
    if application["status"] not in FORM_ASSISTANCE_STATUSES:
        raise ConflictError(
            "Form assistance is only available while you are preparing "
            "an application (status Saved or Preparing). This one is "
            f"marked {application['status']}.",
            code="form_assistance_not_available",
        )

    require_paid_confirmation(confirm, "Drafting form answers")
    saved_profile = require_candidate_profile()
    request = ai_request_for("form_answers", saved_profile, application)
    require_ai_consent(consent, request)

    with one_paid_request(("form-assistance", application_id)):
        answers = require_usable_ai_result(
            generate_application_form_answers(
                resume_text=request["inputs"]["candidate"],
                job_title=application["title"],
                company=application["company"],
                job_description=application["description"],
            )
        )
    ai_result_still_current(request, lambda: ai_request_for("form_answers", require_candidate_profile(),
                                                            require_application(application_id)))

    answers, claim_warnings = guarded_form_answers(answers, saved_profile, application, request["inputs"]["candidate"])
    answers = restore_personal_details(answers, saved_profile)
    contact_fields, missing_contact_fields = contact_fields_for_forms(
        saved_profile
    )

    return {
        "message": "Application form assistance generated successfully",
        "application_id": application_id,
        "title": application["title"],
        "company": application["company"],
        "contact_fields": contact_fields,
        "missing_contact_fields": missing_contact_fields,
        "answers": answers,
        "warnings": claim_warnings,
    }


@app.put("/applications/{application_id}/status")
def change_application_status(
    application_id: int,
    update: StatusUpdate,
):
    # StatusUpdate already checked the value (422 if not allowed).
    new_status = update.status
    application = require_application(application_id)
    current_status = application["status"]

    if new_status == current_status:
        return {
            "message": f"Status is already {new_status}.",
            "application_id": application_id,
            "previous_status": current_status,
            "new_status": new_status,
            "unchanged": True,
        }

    # Applying is its own explicit action, which records the date.
    if (
        current_status in NOT_SUBMITTED_STATUSES
        and new_status in SUBMITTED_STATUSES
    ):
        raise ConflictError(
            "You have not marked this job as applied yet. Use "
            "'Mark as Applied' first so the application date is "
            "recorded.",
            code="mark_as_applied_first",
        )

    # Back to Saved/Preparing = "I have not applied": the application
    # date no longer applies (returned so the change is visible).
    cleared_date_applied = None

    if (
        new_status in NOT_SUBMITTED_STATUSES
        and application.get("date_applied")
    ):
        cleared_date_applied = application["date_applied"]
        update_application_applied_date(application_id, None)

    updated_rows = update_application_status(
        application_id,
        new_status,
    )

    if updated_rows == 0:
        raise application_not_found(application_id)

    return {
        "message": "Application status updated successfully",
        "application_id": application_id,
        "previous_status": current_status,
        "new_status": new_status,
        "cleared_date_applied": cleared_date_applied,
    }


@app.post("/applications/{application_id}/mark-applied")
def mark_as_applied(
    application_id: int,
    update: Optional[MarkApplied] = None,
):
    """
    The user says they applied (themselves, on the employer's site).
    Only updates the tracker - nothing is ever submitted from here.
    """
    application = require_application(application_id)

    if not can_mark_as_applied(application):
        raise ConflictError(
            (
                "This application is already marked as submitted "
                f"(status: {application['status']})."
                if is_submitted(application)
                else "Only Saved or Preparing jobs can be marked as "
                f"applied (status: {application['status']})."
            ),
            code="already_applied",
        )

    date_applied = (
        update.date_applied
        if update is not None and update.date_applied
        else date.today().strftime("%Y-%m-%d")
    )

    # The UPDATE re-checks the status, so a double click changes
    # nothing the second time.
    if mark_application_applied(application_id, date_applied) == 0:
        if get_application_by_id(application_id) is None:
            raise application_not_found(application_id)

        raise ConflictError(
            "This application was already marked as applied.",
            code="already_applied",
        )

    return {
        "message": (
            "Marked as applied. Nothing was submitted to the "
            "employer - this only updates your tracker."
        ),
        "application_id": application_id,
        "previous_status": application["status"],
        "status": APPLIED,
        "date_applied": date_applied,
    }


@app.put("/applications/{application_id}/applied-date")
def correct_applied_date(
    application_id: int,
    update: AppliedDateUpdate,
):
    """Correct the date of an application that was submitted."""
    application = require_application(application_id)

    if not is_submitted(application):
        raise ConflictError(
            "This job is not marked as applied yet. Use 'Mark as "
            "Applied' to record when you applied.",
            code="not_applied_yet",
        )

    if update_application_applied_date(
        application_id,
        update.date_applied,
    ) == 0:
        raise application_not_found(application_id)

    return {
        "message": "Application date updated",
        "application_id": application_id,
        "previous_date_applied": application.get("date_applied"),
        "date_applied": update.date_applied,
    }

@app.put("/applications/{application_id}/notes")
def update_application_notes_endpoint(
    application_id: int,
    update: NotesUpdate,
):
    updated_rows = update_application_notes(
        application_id,
        update.notes,
    )

    if updated_rows == 0:
        raise application_not_found(application_id)

    return {
        "message": "Application notes updated successfully",
        "application_id": application_id,
        "notes": update.notes,
    }

@app.delete("/applications/{application_id}")
def delete_application(application_id: int):
    # Its saved materials (documents, versions, checklist) are deleted in
    # the same transaction; the frontend says so before asking to confirm.
    documents = materials_db.count_documents(application_id)
    interview_rounds = interviews_db.count_rounds(application_id)
    deleted_rows = delete_application_from_db(
        application_id
    )

    if deleted_rows == 0:
        raise application_not_found(application_id)

    return {
        "message": "Application deleted",
        "application_id": application_id,
        "deleted_documents": documents,
        "deleted_interviews": interview_rounds,
    }


# =========================================================
# APPLICATION MATERIALS (Phase 2D)
# Documents (cover letter, resume suggestions, professional answers),
# their versions and the preparation checklist. Private answers are never
# accepted here (see models/materials.py and application_materials.py).
# =========================================================

PREPARATION_STATUSES = NOT_SUBMITTED_STATUSES  # Saved, Preparing

# Applications with an AI generation running right now (one at a time
# per application: a double click or a second tab cannot pay twice).
_generating = set()
_generating_lock = threading.Lock()


def require_preparation_open(application, action="change materials"):
    """Writes are only allowed while the application is Saved / Preparing."""
    if application["status"] not in PREPARATION_STATUSES:
        raise ConflictError(
            f"You can only {action} while an application is Saved or Preparing. "
            f"This one is marked {application['status']}; its saved documents stay viewable.",
            code="preparation_closed",
        )


def materials_error(error):
    return ValidationFailedError(error.message, code=error.code, details=error.details)


def current_fingerprints(application):
    profile = load_candidate_profile()
    return {
        "profile": profile_fingerprint(profile),
        "job": job_fingerprint(application),
        "privacy": privacy_fingerprint(profile) if profile else None,
        # Phase 3G.1: shown to the candidate only (never sent anywhere).
        "_profile": profile,
    }


def describe_document(document, fingerprints):
    """A stored document for the API, with 'may need review' reasons."""
    def version_out(version):
        return {
            "version": version["version"],
            "content": version["content"],
            "source": version["source"],
            "restored_from": version["restored_from"],
            "created_at": version["created_at"],
            "updated_at": version["updated_at"],
            "outdated_reasons": outdated_reasons(version, fingerprints["profile"], fingerprints["job"],
                                                 fingerprints.get("privacy")),
            # Phase 3G.1: skills the candidate has since left out that this
            # text still names (for them to review; nothing is deleted).
            "mentions_left_out_skills": mentions_left_out_skills(version["content"], fingerprints.get("_profile")),
        }

    current = document.get("current")
    result = {
        "id": document["id"],
        "application_id": document["application_id"],
        "doc_type": document["doc_type"],
        "slot": document["slot"],
        "title": document["title"],
        "review_state": document["review_state"],
        "current_version": document["current_version"],
        "revision": document["revision"],
        "version_count": document["version_count"],
        "created_at": document["created_at"],
        "updated_at": document["updated_at"],
        "current": version_out(current) if current else None,
    }

    if "versions" in document:
        result["versions"] = [version_out(version) for version in document["versions"]]

    return result


def document_conflict(error):
    return ConflictError(
        "This document was changed in another tab or window since you opened it. "
        "Your text has not been saved: copy it, reload the document, then apply your changes again.",
        code="document_conflict",
        details={"revision": error.revision, "updated_at": error.updated_at},
    )


def load_document(application_id, document_id, fingerprints):
    try:
        return describe_document(materials_db.get_document(application_id, document_id), fingerprints)
    except materials_db.DocumentNotFound:
        raise NotFoundError("This document does not exist for this application.", code="document_not_found")


@app.get("/applications/{application_id}/documents")
def list_application_documents(application_id: int):
    application = require_application(application_id)
    fingerprints = current_fingerprints(application)

    return {
        "application_id": application_id,
        "editable": application["status"] in PREPARATION_STATUSES,
        "documents": [describe_document(document, fingerprints) for document in materials_db.list_documents(application_id)],
    }


@app.get("/applications/{application_id}/documents/{document_id}")
def get_application_document(application_id: int, document_id: int):
    application = require_application(application_id)
    return load_document(application_id, document_id, current_fingerprints(application))


@app.post("/applications/{application_id}/documents", status_code=201)
def create_application_document(application_id: int, body: DocumentCreate):
    application = require_application(application_id)
    require_preparation_open(application, "save documents")

    try:
        doc_type, slot, content = validate_document(body.doc_type, body.slot, body.content)
        review_state = validate_review_state(body.review_state)
        if review_state == "reviewed":
            check_no_placeholders(content)
        versions = []

        if body.ai_original is not None and body.ai_original.strip():
            # The AI original must pass the same checks; if it does not,
            # only the user's (checked) text is kept.
            try:
                _, _, original = validate_document(doc_type, slot, body.ai_original)
                if original != content:
                    versions.append((original, "ai"))
            except MaterialsValidationError:
                pass

        versions.append((content, "user"))
    except MaterialsValidationError as error:
        raise materials_error(error)

    fingerprints = current_fingerprints(application)

    try:
        document_id = materials_db.create_document(
            application_id, doc_type, slot, document_title(doc_type, slot), versions, review_state, fingerprints,
        )
    except materials_db.DocumentExists as error:
        raise ConflictError(
            "This document already exists for this application. Open it and save a new version instead.",
            code="document_exists",
            details={"document_id": error.document_id},
        )

    return load_document(application_id, document_id, fingerprints)


@app.put("/applications/{application_id}/documents/{document_id}")
def update_application_document(application_id: int, document_id: int, body: DocumentUpdate):
    application = require_application(application_id)
    require_preparation_open(application, "edit documents")
    fingerprints = current_fingerprints(application)

    try:
        existing = materials_db.get_document(application_id, document_id)
    except materials_db.DocumentNotFound:
        raise NotFoundError("This document does not exist for this application.", code="document_not_found")

    try:
        content = None
        if body.content is not None:
            _, _, content = validate_document(existing["doc_type"], existing["slot"], body.content)
        review_state = validate_review_state(body.review_state) if body.review_state is not None else None
        if review_state == "reviewed":
            check_no_placeholders(content if content is not None else (existing.get("current") or {}).get("content"))
    except MaterialsValidationError as error:
        raise materials_error(error)

    try:
        materials_db.update_document(
            application_id, document_id, body.expected_revision,
            content=content, review_state=review_state, new_version=body.new_version, fingerprints=fingerprints,
        )
    except materials_db.DocumentConflict as error:
        raise document_conflict(error)

    return load_document(application_id, document_id, fingerprints)


@app.post("/applications/{application_id}/documents/{document_id}/restore")
def restore_application_document(application_id: int, document_id: int, body: DocumentRestore):
    application = require_application(application_id)
    require_preparation_open(application, "restore versions")
    fingerprints = current_fingerprints(application)

    try:
        materials_db.restore_version(application_id, document_id, body.version, body.expected_revision)
    except materials_db.DocumentNotFound:
        raise NotFoundError("That version does not exist for this document.", code="document_not_found")
    except materials_db.DocumentConflict as error:
        raise document_conflict(error)

    return load_document(application_id, document_id, fingerprints)


@app.delete("/applications/{application_id}/documents/{document_id}")
def delete_application_document(application_id: int, document_id: int, confirm: bool = False):
    # Destructive: the client must say the user confirmed it.
    require_application(application_id)

    if not confirm:
        raise BadRequestError(
            "Deleting a document removes all of its versions. Confirm to delete it.",
            code="confirmation_required",
        )

    try:
        materials_db.delete_document(application_id, document_id)
    except materials_db.DocumentNotFound:
        raise NotFoundError("This document does not exist for this application.", code="document_not_found")

    return {"message": "Document deleted", "application_id": application_id, "document_id": document_id}


@app.post("/applications/{application_id}/documents/generate-cover-letter")
def generate_cover_letter_document(application_id: int, body: GenerateCoverLetter = Body(default=GenerateCoverLetter()),
                                   confirm: bool = False, consent: Optional[str] = None):
    """
    Uses AI credits: one request, only when the user presses the button.
    The result is stored as a NEW version (cover letter and resume
    suggestions); earlier versions and the user's drafts are kept. If the
    AI fails, nothing is stored or changed.
    """
    application = require_application(application_id)
    require_preparation_open(application, "generate a cover letter")
    require_paid_confirmation(confirm, "Generating a cover letter")
    saved_profile = require_candidate_profile()
    request = ai_request_for("cover_letter", saved_profile, application)
    require_ai_consent(consent, request)

    existing = {document["doc_type"]: document for document in materials_db.list_documents(application_id)}
    letter = existing.get("cover_letter")

    if body.expected_revision is not None and letter is not None and letter["revision"] != body.expected_revision:
        raise document_conflict(materials_db.DocumentConflict(letter["revision"], letter["updated_at"]))

    with _generating_lock:
        if application_id in _generating:
            raise ConflictError(
                "A cover letter is already being generated for this application. Wait for it to finish.",
                code="generation_in_progress",
            )
        _generating.add(application_id)

    try:
        materials = require_usable_ai_result(
            generate_application_materials(
                resume_text=request["inputs"]["candidate"],
                job_title=application["title"],
                company=application["company"],
                job_description=application["description"],
            )
        )
        # Phase 3G.1: not stored if the application, the profile or the
        # privacy choices changed while the AI was answering.
        ai_result_still_current(request, lambda: ai_request_for("cover_letter", require_candidate_profile(),
                                                                require_application(application_id)))
        # Personal claims the profile does not support are removed before
        # anything is stored.
        materials, claim_warnings = guarded_materials(materials, saved_profile, application, request["inputs"]["candidate"])
        # Contact details and the signature are filled in here, locally -
        # the AI only ever saw placeholders.
        materials = restore_personal_details(materials, saved_profile)

        letter_text = materials.get("cover_letter")
        if claim_warnings and isinstance(letter_text, str) and not letter_text.strip():
            raise ai_claims_unsupported()
        if not isinstance(letter_text, str) or not letter_text.strip():
            raise ai_response_unusable()

        items = [("cover_letter", "", document_title("cover_letter", ""), clean_content("cover_letter", letter_text))]
        suggestions = [
            str(item).strip() for item in (materials.get("resume_suggestions") or []) if str(item).strip()
        ] if isinstance(materials.get("resume_suggestions"), list) else []

        if suggestions:
            items.append((
                "resume_suggestions", "", document_title("resume_suggestions", ""),
                clean_content("resume_suggestions", "\n".join(suggestions)),
            ))

        fingerprints = {"profile": profile_fingerprint(saved_profile), "job": job_fingerprint(application),
                        "privacy": privacy_fingerprint(saved_profile)}
        saved = materials_db.save_generated(
            application_id, items, fingerprints,
            expected_revisions={"cover_letter": letter["revision"] if letter and body.expected_revision is not None else None},
        )
    except materials_db.DocumentConflict as error:
        raise document_conflict(error)
    except MaterialsValidationError:
        raise ai_response_unusable()
    finally:
        with _generating_lock:
            _generating.discard(application_id)

    return {
        "message": "Cover letter generated - review it before using it.",
        "application_id": application_id,
        "warnings": claim_warnings,
        "documents": [load_document(application_id, document_id, fingerprints) for document_id in saved.values()],
        "skills_to_emphasize": [
            str(item).strip() for item in (materials.get("skills_to_emphasize") or []) if str(item).strip()
        ] if isinstance(materials.get("skills_to_emphasize"), list) else [],
    }


@app.get("/applications/{application_id}/preparation")
def get_preparation(application_id: int):
    application = require_application(application_id)
    stored = materials_db.get_checklist(application_id)

    try:
        values = validate_checklist(stored["checklist"])
    except MaterialsValidationError:
        values = {}

    return {
        "application_id": application_id,
        "editable": application["status"] in PREPARATION_STATUSES,
        "items": list(CHECKLIST_ITEMS),
        "checklist": values,
        "revision": stored["revision"],
        "updated_at": stored["updated_at"],
        "progress": checklist_progress(values),
    }


@app.put("/applications/{application_id}/preparation")
def update_preparation(application_id: int, body: ChecklistUpdate):
    application = require_application(application_id)
    require_preparation_open(application, "update the checklist")

    try:
        values = validate_checklist(body.checklist)
    except MaterialsValidationError as error:
        raise materials_error(error)

    try:
        materials_db.save_checklist(application_id, values, body.expected_revision)
    except materials_db.ChecklistConflict:
        raise ConflictError(
            "The checklist was changed in another tab or window. Reload it and try again.",
            code="checklist_conflict",
        )

    return get_preparation(application_id)

@app.post("/discovered-jobs")
def save_discovered_job(job: DiscoveredJob):
    if discovered_job_exists(
        job.title,
        job.company,
        job.location,
    ):
        raise ConflictError(
            "This job (same title, company and location) has "
            "already been discovered.",
            code="duplicate_discovered_job",
        )

    discovered_job_id = save_discovered_job_to_db(
        job.title,
        job.company,
        job.description,
        job.location,
        job.job_url,
        job.source,
        job.match_score,
        job.status,
    )

    return {
        "message": "Discovered job saved successfully",
        "id": discovered_job_id,
        "job": job,
    }


@app.get("/discovered-jobs")
def get_discovered_jobs(view: str = None):
    """
    Saved jobs with their saved AI analysis (if any) and, from Phase 3E,
    a local match for each (label, counts, order). Never calls the AI.
    The evidence and requirement-by-requirement explanation are only in
    GET /discovered-jobs/{id}.

    Phase 4D: postings from sources the person hid are left out (display
    only; see services/source_visibility.py). "view=compact" gives one
    compact row per opportunity (services/compact_list.py); without it the
    full list is unchanged.
    """
    if view not in (None, "", "full", "compact"):
        raise BadRequestError("Unknown list view. Use view=compact or leave it out.", code="unknown_list_view")
    compact = view == "compact"
    saved_all = get_discovered_jobs_from_db()
    context = current_analysis_context()
    # Ranks over every saved posting, as before: hiding a source never
    # changes a visible posting's rank.
    matches = local_matches(saved_all)

    # Phase 4B: every saved posting is still listed (each keeps its own
    # analysis and match); "duplicates" says which opportunity it belongs
    # to, so the page shows one card per opportunity. Grouping never
    # changes a match or the order of matches.
    opportunities = duplicates.current_opportunities(saved_all)
    visibility = Visibility(opportunities, sources_db.hidden_sources())
    saved = visibility.visible_jobs(saved_all)
    if compact:
        saved = [job for job in saved if visibility.representative(job["id"]) == job["id"]]
    jobs = [
        with_local_match(describe_job(job, **context), matches)
        for job in saved
    ]
    for job in jobs:
        job["duplicates"] = visibility.info(job["id"])

    # Phase 4C: each posting's freshness (its own source's dates and
    # availability) and its opportunity's (from every visible source,
    # naming the one behind the statement). Worked out now; nothing is fetched.
    fresh_of = visibility.visible_jobs(saved_all) if compact else saved
    fresh, opportunity_fresh = freshness_rules.freshness_for(fresh_of, visibility.members)
    for job in jobs:
        job["freshness"] = fresh.get(job["id"])
        job["opportunity_freshness"] = opportunity_fresh.get(job["id"])

    hidden_postings = visibility.hidden_postings()
    response = {
        "message": "Discovered jobs retrieved successfully",
        "total_jobs": len(jobs),
        "jobs": [compact_list.compact_row(job) for job in jobs] if compact else jobs,
        "duplicate_summary": visibility.summary(),
        "freshness_rules": freshness_rules.RULES_VERSION,
        "matching": matching_info(),
        "list_contract": compact_list.LIST_CONTRACTS["compact" if compact else "full"],
        "visibility": {"hidden_sources": len(visibility.hidden),
                       "hidden_postings": hidden_postings,
                       "all_hidden": bool(saved_all) and hidden_postings == len(saved_all)},
    }
    return response


def application_link(job_id, guidance=None):
    """
    Phase 3F: the application saved from this job, if any, for navigation
    to interview preparation. Practice-question topics already saved are
    marked "covered" (question text only, never answers or notes).
    Nothing is created or changed.
    """
    application = next((a for a in get_applications_from_db() if a.get("discovered_job_id") == job_id), None)
    if application is None:
        return None
    rounds = interviews_db.rounds_for(application["id"])
    questions = interviews_db.list_questions(application["id"])
    if guidance:
        asked = " ".join((q.get("question") or "") for q in questions).lower()
        for topic in (guidance.get("interview") or {}).get("topics") or []:
            name = (topic.get("topic") or "").lower()
            topic["covered"] = bool(name) and name in asked
    return {"id": application["id"], "status": application.get("status"), "interview_rounds": len(rounds),
            "practice_questions": len(questions)}


@app.get("/discovered-jobs/{job_id}")
def get_discovered_job(job_id: int):
    """One job with its saved analysis. Never calls the AI."""
    require_discovered_job(job_id)
    described = describe_saved_job(job_id)
    described["local_match"] = saved_job_match_detail(job_id)
    described["application"] = application_link(job_id, described["local_match"].get("guidance"))
    # Phase 4B: the other sources of this opportunity and possible
    # duplicates, with plain reasons. The match above is this posting's own.
    opportunities = duplicates.current_opportunities()
    # Phase 4D: a hidden source's postings are left out of the details of
    # another posting (only how many there are is said); a posting of a
    # hidden source itself can still be opened (for example from Applications).
    visibility = Visibility(opportunities, sources_db.hidden_sources())
    described["duplicates"] = visibility.detail(duplicates.duplicate_detail(opportunities, job_id), job_id)

    # Phase 4C: freshness as in the list, and the salary every source of
    # the opportunity states (kept apart; a difference is named).
    shown_members = [m for m in opportunities.members(job_id) if m == job_id or visibility.visible(m)]
    members = [row for row in (get_discovered_job_by_id(member) for member in shown_members) if row]
    if not any(row["id"] == job_id for row in members):
        members.append(get_discovered_job_by_id(job_id))
    fresh, opportunity_fresh = freshness_rules.freshness_for(members, lambda _: [row["id"] for row in members])
    described["freshness"] = fresh.get(job_id)
    described["opportunity_freshness"] = opportunity_fresh.get(job_id)
    # Every source's own dates and availability (for the sources list).
    described["source_freshness"] = {str(member_id): value for member_id, value in fresh.items()}
    described["salary"] = salary_rules.salary_view(next(row for row in members if row["id"] == job_id), members)

    return {
        "job": described,
        "matching": matching_info(),
    }


# ---------------------------------------------------------------------------
# Phase 4B: duplicate review and the person's decisions. Local only; a
# decision changes how postings are grouped and counted, never a saved
# posting, an analysis or an application. Every decision can be undone.
# ---------------------------------------------------------------------------

def _require_jobs(job_ids):
    for job_id in job_ids:
        require_discovered_job(job_id)


@app.get("/duplicates/review")
def duplicates_review():
    """Opportunities that may be the same job, for the person to decide."""
    opportunities = duplicates.current_opportunities()
    # Phase 4D: possible duplicates of hidden sources are not shown.
    visibility = Visibility(opportunities, sources_db.hidden_sources())
    return {"review": visibility.review_queue(), "summary": visibility.summary()}


@app.get("/duplicates/actions")
def duplicates_actions():
    """The person's duplicate decisions, newest first (undone ones included)."""
    return {"actions": list(reversed(duplicate_actions(include_undone=True)))}


def _decision_result(action_id, job_id, message):
    opportunities = duplicates.current_opportunities()
    return {"message": message, "action_id": action_id,
            "duplicates": duplicates.duplicate_detail(opportunities, job_id),
            "summary": opportunities.summary()}


@app.post("/duplicates/group")
def duplicates_group(body: DuplicateJobsRequest):
    """Show the selected postings as one opportunity (with their groups)."""
    _require_jobs(body.job_ids)
    opportunities = duplicates.current_opportunities()
    problem = duplicates.group_conflict(opportunities, body.job_ids)
    if problem:
        raise ConflictError(problem, code="duplicate_group_refused")
    action_id = record_duplicate_action("group", body.job_ids, duplicates.plan_group(body.job_ids))
    return _decision_result(action_id, min(body.job_ids), "Grouped as one job. You can undo this.")


@app.post("/duplicates/different")
def duplicates_different(body: DuplicateJobsRequest):
    """These postings are different jobs: never grouped or suggested together."""
    _require_jobs(body.job_ids)
    action_id = record_duplicate_action("different", body.job_ids, duplicates.plan_different(body.job_ids))
    return _decision_result(action_id, min(body.job_ids), "Marked as different jobs. You can undo this.")


@app.post("/duplicates/separate")
def duplicates_separate(body: DuplicateJobRequest):
    """Take one posting out of its group (it becomes its own opportunity)."""
    _require_jobs([body.job_id])
    pairs = duplicates.plan_separate(duplicates.current_opportunities(), body.job_id)
    if not pairs:
        raise ConflictError("This posting is not grouped with any other.", code="duplicate_not_grouped")
    action_id = record_duplicate_action("separate", [body.job_id] + [b for _, b, _ in pairs], pairs)
    return _decision_result(action_id, body.job_id, "Posting separated. You can undo this.")


@app.post("/duplicates/representative")
def duplicates_representative(body: DuplicateJobRequest):
    """Show this posting for its opportunity (display only: every source,
    its analysis and its match are kept)."""
    _require_jobs([body.job_id])
    if len(duplicates.current_opportunities().members(body.job_id)) < 2:
        raise ConflictError("This posting is not grouped with any other.", code="duplicate_not_grouped")
    action_id = record_duplicate_action("representative", [body.job_id], [])
    return _decision_result(action_id, body.job_id, "This posting is now shown for the job. You can undo this.")


@app.post("/duplicates/actions/{action_id}/undo")
def duplicates_undo(action_id: int):
    action = next((a for a in duplicate_actions(include_undone=True) if a["id"] == action_id), None)
    if action is None:
        raise NotFoundError("Decision not found.", code="duplicate_action_not_found")
    if not undo_duplicate_action(action_id):
        raise ConflictError("This decision was already undone.", code="duplicate_action_undone")
    remaining = [j for j in action["job_ids"] if get_discovered_job_by_id(j) is not None]
    opportunities = duplicates.current_opportunities()
    return {"message": "Undone.", "action_id": action_id,
            "duplicates": duplicates.duplicate_detail(opportunities, remaining[0]) if remaining else None,
            "summary": opportunities.summary()}



# ---------------------------------------------------------------------------
# Phase 4D: source reliability facts and source visibility. Local only:
# reading, hiding and restoring never contact a provider, visit a link or
# call the AI. Hiding is display only (services/source_visibility.py).
# ---------------------------------------------------------------------------

def _sources_now():
    saved = get_discovered_jobs_from_db()
    return saved, duplicates.current_opportunities(saved), sources_db.hidden_sources()


def _require_listed_source(source_key, saved, hidden):
    if source_key not in source_reliability.listed_keys(saved, hidden):
        raise NotFoundError("No saved posting or search comes from this source.", code="source_not_found")


@app.get("/sources")
def get_sources():
    """Every source with its facts (counts, never a score) and whether it is hidden."""
    saved, opportunities, hidden = _sources_now()
    return source_reliability.sources_view(saved, opportunities, hidden)


@app.get("/sources/{source_key}/evidence")
def get_source_evidence(source_key: str, fact: str, limit: int = 25):
    """The saved postings behind one count (links are described, never offered)."""
    if fact not in source_reliability.POSTING_FACTS and fact != "availability.closed_explicitly":
        raise BadRequestError("Unknown fact.", code="unknown_source_fact")
    saved, opportunities, hidden = _sources_now()
    _require_listed_source(source_key, saved, hidden)
    return source_reliability.evidence_view(saved, opportunities, hidden, source_key, fact,
                                            limit=max(1, min(int(limit), 100)))


def _visibility_answer(source_key, changed, message):
    saved, opportunities, hidden = _sources_now()
    view = source_reliability.sources_view(saved, opportunities, hidden)
    source = next((entry for entry in view["sources"] if entry["key"] == source_key), None)
    return {"message": message, "changed": changed, "source": source, "all_hidden": view["all_hidden"],
            "hidden_postings": view["hidden_postings"]}


@app.post("/sources/{source_key}/hide")
def hide_source(source_key: str):
    """Hide a source's postings from Discover, the Dashboard and trends.
    Nothing is deleted; Applications are not affected; searches go on."""
    saved, _, hidden = _sources_now()
    _require_listed_source(source_key, saved, hidden)
    changed = sources_db.set_hidden(source_key, True)
    return _visibility_answer(source_key, changed, "Source hidden. Nothing was deleted. You can restore it.")


@app.post("/sources/{source_key}/restore")
def restore_source(source_key: str):
    saved, _, hidden = _sources_now()
    _require_listed_source(source_key, saved, hidden)
    changed = sources_db.set_hidden(source_key, False)
    return _visibility_answer(source_key, changed, "Source restored.")


@app.post("/sources/restore-all")
def restore_all_sources():
    restored = sources_db.restore_all()
    saved, opportunities, hidden = _sources_now()
    view = source_reliability.sources_view(saved, opportunities, hidden)
    return {"message": "Every source is shown again.", "restored": restored, "all_hidden": view["all_hidden"],
            "hidden_postings": view["hidden_postings"]}


@app.post("/job-trends")
def job_trends_for(body: TrendsRequest):
    """
    Phase 3F local trends: what a chosen set of saved postings asks for.
    Read-only and free (POST only because the id list can be long).
    """
    every_saved = get_discovered_jobs_from_db()
    # Phase 4D: hidden sources are left out, except for the Applications scope.
    visibility = Visibility(duplicates.current_opportunities(every_saved), sources_db.hidden_sources())
    saved = visibility.visible_jobs(every_saved)
    if body.scope == "applications":
        linked = {a.get("discovered_job_id") for a in get_applications_from_db() if a.get("discovered_job_id")}
        jobs, label = [j for j in every_saved if j["id"] in linked], "your saved applications"
    elif body.scope in ("current", "selected"):
        wanted = set(body.ids or [])
        jobs = [j for j in saved if j["id"] in wanted]
        label = "the current results" if body.scope == "current" else "the selected jobs"
    elif body.scope == "career_area":
        area = (body.career_area or "").strip()
        if not area:
            raise BadRequestError("Choose a career area.", code="career_area_required")
        keys = career_areas.saved_area_keys(area)
        jobs = [j for j in saved
                if set((job_matching.job_for(j)[0].get("areas") or {}).get("areas") or []) & set(keys)]
        label = f"saved postings in {area}"
    else:
        jobs, label = saved, "your saved Discover postings"
    local = local_candidate()
    candidate = local[0]
    # Phase 3G: where each counted posting is shown, so the count can be
    # compared with the visible lists (filtered-out and moved jobs count too).
    matches = local_matches(every_saved, local) if jobs else {}

    def place_of(job):
        match = matches.get(job["id"])
        if job.get("status") in MOVED_DISCOVERED_STATUSES:
            return "applications"
        if match and (match["excluded"] or match.get("filtered")):
            return "filtered"
        return "recommended" if match and local_recommended(match) else "other"

    # Phase 4B: the sources of one confirmed opportunity count once
    # (Phase 4D: through a visible posting when one exists).
    def opportunity_of(job):
        shown = visibility.representative(job["id"])
        if shown is None:   # every source hidden (Applications scope): the Phase 4B representative
            shown = visibility.opportunities.representative(job["id"])
        return shown, shown == job["id"]

    return {"trends": job_trends.trends(jobs, None if candidate.get("empty") else candidate, label, place_of,
                                        opportunity_of if jobs else None),
            "matching": matching_info()}


# ---------------------------------------------------------------------------
# Phase 3F: optional AI career insights (services/career_insights.py)
# ---------------------------------------------------------------------------

_insights_running = set()
_insights_running_lock = threading.Lock()

# Phase 3G: removals while a request is running. Every removal (one job,
# all insights, the resume) bumps a counter; an answer that arrives after a
# removal is never saved, so a late reply cannot bring removed insights back.
_insight_removals = {"all": 0}
_insight_removals_lock = threading.Lock()


def insight_removal_mark(job_id):
    with _insight_removals_lock:
        return (_insight_removals["all"], _insight_removals.get(job_id, 0))


def note_insight_removal(job_id=None):
    with _insight_removals_lock:
        if job_id is None:
            _insight_removals["all"] += 1
        else:
            _insight_removals[job_id] = _insight_removals.get(job_id, 0) + 1


@contextmanager
def one_job_insight(job_id):
    """One insight request per job at a time: a second click gets 409, never a second paid request."""
    with _insights_running_lock:
        if job_id in _insights_running:
            raise ConflictError("AI career insights for this job are already being prepared. Wait for them to finish.",
                                code="insight_in_progress")
        _insights_running.add(job_id)
    try:
        yield
    finally:
        with _insights_running_lock:
            _insights_running.discard(job_id)


def ai_configured():
    """Whether an AI key is set (the key itself never leaves the server)."""
    return bool((os.getenv("OPENAI_API_KEY") or "").strip())


def insight_request_for(job):
    candidate, key = local_candidate()
    detail = local_match_detail(job, (candidate, key))
    built, _ = job_matching.job_for(job)
    return candidate, career_insights.build_request(candidate, detail, built, job)


def insight_outdated_reasons(saved, request):
    reasons = []
    if saved["candidate_fingerprint"] != request["candidate_fingerprint"]:
        reasons.append("profile_changed")
    if saved["job_fingerprint"] != request["job_fingerprint"]:
        reasons.append("job_description_changed")
    if saved["matching_version"] != job_matching.MATCHING_RULES_VERSION:
        reasons.append("matching_rules_changed")
    if saved["rules_version"] != career_insights.INSIGHTS_RULES_VERSION:
        reasons.append("insight_rules_changed")
    return reasons


def consent_changed(sent_request, now_request):
    """Whether what would be sent now differs from what was sent (or confirmed)."""
    return career_insights.consent_key(sent_request) != career_insights.consent_key(now_request) or \
        sent_request["candidate_fingerprint"] != now_request["candidate_fingerprint"] or \
        sent_request["job_fingerprint"] != now_request["job_fingerprint"]


def insight_view(job_id, request, candidate):
    saved = insights_db.get_for_job(job_id)
    with _insights_running_lock:
        running = job_id in _insights_running
    insight = None
    if saved and saved["content"]:
        reasons = insight_outdated_reasons(saved, request)
        insight = {"content": saved["content"], "created_at": saved["created_at"], "model": saved["model"],
                   "outdated_reasons": reasons, "current": not reasons}
    if running:
        state = "pending"
    elif insight:
        state = "available" if insight["current"] else "outdated"
    elif not ai_configured():
        state = "unavailable"
    else:
        state = "none"
    description_words = len((request["job_text"] or "").split())
    return {
        "state": state,
        "insight": insight,
        "ai_configured": ai_configured(),
        "can_request": not candidate.get("empty") and description_words >= job_matching.MIN_DESCRIPTION_WORDS,
        "profile_empty": bool(candidate.get("empty")),
        "request": career_insights.describe_request(request),
        "rules_version": career_insights.INSIGHTS_RULES_VERSION,
    }


@app.get("/discovered-jobs/{job_id}/career-insights")
def get_career_insights(job_id: int):
    """The saved insight and its state. Free: never calls the AI."""
    job = require_discovered_job(job_id)
    candidate, request = insight_request_for(job)
    return insight_view(job_id, request, candidate)


@app.post("/discovered-jobs/{job_id}/career-insights")
def create_career_insights(job_id: int, confirm: bool = False, force: bool = False, consent: str = ""):
    """
    At most ONE AI request, only after the person confirmed (confirm=true)
    what would be sent: consent is the consent_key from the dialog
    (GET .../career-insights). If what would be sent changed since then
    (profile, exclusions, ignored evidence or the job), nothing is sent and
    409 consent_outdated asks again. A current saved insight is returned at
    no cost unless force=true (which the page asks to confirm again). Never
    retried. An answer that cannot be used is not saved, and any earlier
    insight is kept. An answer that arrives after a removal or a change of
    the profile or job is not saved either.
    """
    job = require_discovered_job(job_id)
    if not confirm:
        raise BadRequestError("Getting AI career insights needs your confirmation first.", code="confirmation_required")
    with one_job_insight(job_id):
        candidate, request = insight_request_for(job)
        view = insight_view(job_id, request, candidate)
        if view["insight"] and view["insight"]["current"] and not force:
            return {**view, "state": "available", "reused": True, "requests_made": 0}
        if candidate.get("empty"):
            raise BadRequestError("Add your resume or profile first: the insights are about your information.",
                                  code="profile_needed")
        if not view["can_request"]:
            raise BadRequestError("This posting has too little description to write insights about.",
                                  code="job_description_too_short")
        if not consent:
            raise BadRequestError("Review what would be sent and confirm it first. Nothing was sent.",
                                  code="consent_required", details=[{"request": view["request"]}])
        if consent != view["request"]["consent_key"]:
            raise ConflictError("What would be sent has changed since you confirmed (your profile, your choices about "
                                "your evidence, or this job changed). Review it and confirm again. Nothing was sent.",
                                code="consent_outdated", details=[{"request": view["request"]}])
        removals = insight_removal_mark(job_id)
        try:
            answer, model = generate_career_insights(request["payload"])
        except openai.APITimeoutError:
            raise ai_service_timeout()
        # The answer belongs to what was sent. If the job, the profile or the
        # saved insights changed while the AI was answering, it is not saved.
        current_job = get_discovered_job_by_id(job_id)
        if current_job is None:
            raise ConflictError("This job was removed while the AI was answering, so the answer was not saved. The "
                                "request may still count as used.", code="insight_not_saved_changed")
        now_candidate, now_request = insight_request_for(current_job)
        if consent_changed(request, now_request) or insight_removal_mark(job_id) != removals:
            raise ConflictError("Your profile, this job or the saved insights changed while the AI was answering, so "
                                "the answer was not saved. The request may still count as used. Your current "
                                "information is unchanged.", code="insight_not_saved_changed")
        profile = load_candidate_profile() or {}
        private = [value for value, _ in private_values_for_ai(profile)]
        content, problem = career_insights.validate(answer, request, private)
        if content is None:
            logger.warning("AI career insights for job %s not used: %s", job_id, problem)
            if problem == "malformed":
                raise ExternalServiceError("The AI answer could not be used, so nothing was saved. It was not retried "
                                           "automatically.", code="ai_response_unusable")
            raise ExternalServiceError("Nothing in the AI answer could be checked against your information, so "
                                       "nothing was saved. It was not retried automatically.", code="ai_claims_unverified")
        with _insight_removals_lock:
            # Checked again under the lock that removals take, so a removal
            # cannot slip in between the check and the save.
            if (_insight_removals["all"], _insight_removals.get(job_id, 0)) != removals:
                raise ConflictError("The saved insights were removed while the AI was answering, so the answer was "
                                    "not saved. The request may still count as used.", code="insight_not_saved_changed")
            insights_db.save_for_job(job_id, content, request["candidate_fingerprint"], request["job_fingerprint"],
                                     career_insights.INSIGHTS_RULES_VERSION, job_matching.MATCHING_RULES_VERSION, model,
                                     now_utc())
        view = insight_view(job_id, request, candidate)
    return {**view, "state": "available", "reused": False, "requests_made": 1}


@app.delete("/discovered-jobs/{job_id}/career-insights")
def delete_career_insights(job_id: int):
    """Free. Removes this job's saved insight; an answer still on its way is then not saved."""
    require_discovered_job(job_id)
    with _insight_removals_lock:
        _insight_removals[job_id] = _insight_removals.get(job_id, 0) + 1
        deleted = insights_db.delete_for_job(job_id)
    return {"deleted": deleted}


@app.delete("/career-insights")
def delete_all_career_insights(confirm: bool = False):
    if not confirm:
        raise BadRequestError("Removing every saved AI career insight needs confirmation.", code="confirmation_required")
    with _insight_removals_lock:
        _insight_removals["all"] += 1
        deleted = insights_db.delete_all()
    return {"deleted": deleted}


@app.post("/discovered-jobs/{job_id}/reanalyze", deprecated=True, status_code=410)
def reanalyze_discovered_job(job_id: int, response: Response):
    """Retired in Phase 3G.1 (410 Gone, nothing sent). Local matching and AI career insights replace it."""
    retired_endpoint("reanalyze", response)


# The largest resume upload accepted (checked on the server).
MAX_RESUME_BYTES = 5 * 1024 * 1024


@app.post("/upload-resume")
def upload_resume(
    file: UploadFile = File(...)
):
    filename = (file.filename or "").lower()

    if (
        file.content_type != "application/pdf"
        and not filename.endswith(".pdf")
    ):
        raise BadRequestError(
            "Please upload your resume as a PDF file.",
            code="invalid_file_type",
        )

    # Checked on the server too: size and the file's real contents.
    content = file.file.read(MAX_RESUME_BYTES + 1)

    if len(content) > MAX_RESUME_BYTES:
        raise BadRequestError(
            f"This file is larger than {MAX_RESUME_BYTES // (1024 * 1024)} MB. Export a smaller PDF and try again.",
            code="file_too_large",
        )

    if not content.lstrip()[:5] == b"%PDF-":
        raise BadRequestError(
            "This file is not a PDF, even though its name or type says so. Export your resume as a PDF and try again.",
            code="invalid_file_type",
        )

    file_info = {"filename": file.filename, "size": len(content)}

    try:
        resume_text = extract_text_from_pdf(
            io.BytesIO(content)
        )
    except PyPdfError:
        raise BadRequestError(
            "This PDF could not be read. It may be damaged or "
            "password-protected. Try exporting it again as a PDF.",
            code="unreadable_pdf",
        )

    # Saving would replace the current profile, so refuse a PDF with
    # no text (e.g. a scanned image) instead of wiping the profile.
    if not resume_text.strip():
        raise BadRequestError(
            "No text could be found in this PDF. If it is a scanned "
            "image, export your resume from a word processor instead. "
            "Scanned pages cannot be read here (no text recognition is used), "
            "but you can enter your details by hand in Profile & Resume.",
            code="empty_resume",
        )

    extracted = extract_profile_from_resume(resume_text)

    # First resume: save it directly.
    if get_resume_profile_from_db() is None:
        save_first_resume(resume_text, extracted, file_info)

        return {
            "filename": file.filename,
            "message": "Resume uploaded and profile created successfully.",
            "review_required": False,
            "profile": public_profile(load_candidate_profile()),
            "kept_from_previous_profile": [],
        }

    # A profile exists: never change it silently. Differences are kept
    # as a pending import for the user to review.
    changes = import_changes(extracted)

    if not has_changes(changes):
        apply_import(resume_text, extracted, [], [], file_info=file_info)

        return {
            "filename": file.filename,
            "message": (
                "Resume uploaded. Your profile already matches it - "
                "nothing to review."
            ),
            "review_required": False,
            "profile": public_profile(load_candidate_profile()),
            "kept_from_previous_profile": changes["kept"],
        }

    import_id = save_resume_import(
        resume_text, extracted, file.filename, now_utc(), len(content),
    )

    return {
        "filename": file.filename,
        "message": (
            "Resume uploaded. Review the differences and choose which "
            "ones to apply - your profile has not been changed yet."
        ),
        "review_required": True,
        "import_id": import_id,
        "changes": {"fields": changes["fields"], "skills": changes["skills"]},
        "profile": public_profile(load_candidate_profile()),
        "kept_from_previous_profile": changes["kept"],
    }


@app.post("/ai-match", deprecated=True, status_code=410)
def ai_match(response: Response):
    """Retired in Phase 3G.1 (410 Gone, nothing read or sent). Local matching and AI career insights replace it."""
    retired_endpoint("ai-match", response)


@app.get("/applications/summary")
def application_summary():
    summary = get_application_summary()

    return {
        "message": (
            "Application summary retrieved successfully"
        ),
        "summary": summary,
    }


@app.get("/applications/upcoming")
def upcoming_applications():
    events = get_upcoming_events()

    return {
        "message": (
            "Upcoming application events "
            "retrieved successfully"
        ),
        "total_events": len(events),
        "events": events,
    }


@app.get("/reports/daily")
def daily_report():
    summary = get_application_summary()
    events = get_upcoming_events()

    report = build_application_report(
        summary,
        events,
    )

    return {
        "message": (
            "Daily application report "
            "generated successfully"
        ),
        "report": report,
    }


@app.post("/reports/send")
def send_daily_report():
    to_email = require_notification_email()

    summary = get_application_summary()
    events = get_upcoming_events()

    report = build_application_report(
        summary,
        events,
    )

    result = send_email(
        to_email=to_email,
        subject=(
            "AI Job Agent - "
            "Internship Application Report"
        ),
        body=report,
    )

    return {
        "message": (
            "Daily application report "
            "sent successfully"
        ),
        "email_result": result,
    }


@app.get("/emails/recent")
def recent_emails():
    emails = get_recent_emails(
        max_results=10
    )

    return {
        "message": (
            "Recent emails retrieved successfully"
        ),
        "total_emails": len(emails),
        "emails": emails,
    }


@app.get("/emails/job-related")
def job_related_emails():
    emails = get_recent_emails(
        max_results=50
    )

    job_emails = []

    for email in emails:
        if is_job_related_email(email):
            job_emails.append({
                **email,
                "detected_status":
                    classify_job_email(email),
            })

    return {
        "message": (
            "Job-related emails retrieved successfully"
        ),
        "total_job_emails": len(job_emails),
        "emails": job_emails,
    }


@app.get("/emails/match-preview")
def email_match_preview():
    emails = get_recent_emails(
        max_results=50
    )

    applications = get_applications_from_db()

    results = []

    for email in emails:
        if not is_job_related_email(email):
            continue

        detected_status = classify_job_email(
            email
        )

        match = match_email_to_application(
            email,
            applications,
        )

        results.append({
            "email_subject":
                email.get("subject"),
            "email_from":
                email.get("from"),
            "detected_status":
                detected_status,
            "matched_application": (
                match["application"]
                if match
                else None
            ),
            "match_score": (
                match["match_score"]
                if match
                else 0
            ),
        })

    return {
        "message": (
            "Email/application matching "
            "preview completed"
        ),
        "total_matches": len(results),
        "results": results,
    }


@app.post("/emails/process")
def process_job_emails():
    emails = get_recent_emails(
        max_results=50
    )

    applications = get_applications_from_db()

    processed = []
    skipped = []

    for email in emails:
        gmail_message_id = email.get("id")

        # Ignore emails already processed
        if is_email_processed(
            gmail_message_id
        ):
            skipped.append({
                "email_id": gmail_message_id,
                "reason": "Already processed",
            })

            continue

        # Ignore non-job emails
        if not is_job_related_email(email):
            continue

        detected_status = classify_job_email(
            email
        )

        match = match_email_to_application(
            email,
            applications,
        )

        # No application match
        if not match:
            skipped.append({
                "email_id": gmail_message_id,
                "subject": email.get("subject"),
                "reason": (
                    "No matching application"
                ),
            })

            continue

        match_score = match["match_score"]
        application = match["application"]

        # Require strong match
        if match_score < 5:
            skipped.append({
                "email_id": gmail_message_id,
                "subject": email.get("subject"),
                "reason": (
                    "Match confidence too low"
                ),
                "match_score": match_score,
            })

            continue

        # Only forward moves on applications the user has marked as
        # applied. Saved/Preparing jobs are never treated as submitted,
        # and a status never moves backwards (e.g. Interview ->
        # Applied). Skipped emails are not marked as processed, so
        # they are checked again later.
        allowed, reason = email_status_change(
            application,
            detected_status,
        )

        if not allowed:
            skipped.append({
                "email_id": gmail_message_id,
                "subject": email.get("subject"),
                "application_id": application["id"],
                "current_status": application["status"],
                "detected_status": detected_status,
                "reason": reason,
            })

            continue

        updated_rows = update_application_status(
            application["id"],
            detected_status,
        )

        interview_date = None

        # Extract interview date if applicable
        if detected_status == "Interview":
            raw_interview_date = extract_interview_date(
                email
            )

            interview_date = normalize_interview_date(
                raw_interview_date
                )

            if interview_date:
                update_application_interview_date(
                    application["id"],
                    interview_date,
                )

        if updated_rows > 0:
            mark_email_as_processed(
                gmail_message_id
            )

            processed.append({
                "email_id":
                    gmail_message_id,
                "subject":
                    email.get("subject"),
                "application_id":
                    application["id"],
                "company":
                    application["company"],
                "title":
                    application["title"],
                "old_status":
                    application["status"],
                "new_status":
                    detected_status,
                "interview_date":
                    interview_date,
                "match_score":
                    match_score,
            })

    return {
        "message": (
            "Job emails processed successfully"
        ),
        "updated_applications":
            len(processed),
        "processed":
            processed,
        "skipped":
            skipped,
    }


@app.get("/interviews/upcoming")
def upcoming_interviews():
    interviews = get_upcoming_interviews()

    return {
        "message": "Upcoming interviews retrieved successfully",
        "total_interviews": len(interviews),
        "interviews": interviews,
    }



@app.post("/interviews/send-reminders")
def send_interview_reminders():
    to_email = require_notification_email()

    interviews = get_upcoming_interviews()

    sent_reminders = []
    skipped = []

    for interview in interviews:
        interview_date = interview["interview_date"]

        if not is_within_24_hours(interview_date):
            skipped.append({
                "company": interview["company"],
                "title": interview["title"],
                "interview_date": interview_date,
                "reason": "Interview is not within 24 hours",
            })
            continue

        already_sent = is_interview_reminder_sent(
            interview["id"],
            interview_date,
            "24_hour",
        )

        if already_sent:
            skipped.append({
                "company": interview["company"],
                "title": interview["title"],
                "interview_date": interview_date,
                "reason": "24-hour reminder already sent",
            })
            continue

        hours_remaining = get_hours_until_interview(
            interview_date
        )

        reminder = build_interview_reminder(
            interview
        )

        result = send_email(
            to_email=to_email,
            subject=(
                f"Interview Reminder - "
                f"{interview['company']} "
                f"{interview['title']}"
            ),
            body=reminder,
        )

        mark_interview_reminder_sent(
            interview["id"],
            interview_date,
            "24_hour",
        )

        sent_reminders.append({
            "company": interview["company"],
            "title": interview["title"],
            "interview_date": interview_date,
            "hours_remaining": hours_remaining,
            "email_result": result,
        })

    return {
        "message": "Interview reminder check completed",
        "total_sent": len(sent_reminders),
        "sent_reminders": sent_reminders,
        "skipped": skipped,
    }


@app.get("/scheduler/status")
def scheduler_status():
    jobs = scheduler.get_jobs()

    return {
        "enabled": is_email_scheduler_enabled(),
        "notification_email_configured": (
            get_notification_email() is not None
        ),
        "running": scheduler.running,
        "total_jobs": len(jobs),
        "jobs": [
            {
                "id": job.id,
                "next_run_time": (
                    str(job.next_run_time)
                    if job.next_run_time
                    else None
                ),
            }
            for job in jobs
        ],
    }

# Phase 4A: one live job search at a time. A second click or a second tab
# while a search runs gets 409 and sends nothing, so it cannot use the
# job board's quota twice.
_live_search_lock = threading.Lock()


@contextmanager
def one_live_search():
    if not _live_search_lock.acquire(blocking=False):
        raise ConflictError(
            "A job search is already running. Wait for it to finish - nothing extra was sent.",
            code="search_in_progress",
        )
    try:
        yield
    finally:
        _live_search_lock.release()


@app.get("/jobs/discover-preview")
def discover_jobs_preview():
    jobs = get_sample_internships()

    return {
        "message": "Internship discovery preview completed",
        # Phase 4A: sample jobs are never live postings.
        "data_kind": "sample",
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


def save_insufficient_job(job, quality):
    """
    Keep a posting that says too little for a reliable match: saved for
    a manual look ("Needs review"), with no score and no AI call - not
    discarded, and not classified as a poor match.
    """
    return save_discovered_job_to_db(
        title=job["title"],
        company=job["company"],
        description=job.get("description") or "",
        location=job.get("location"),
        job_url=job.get("job_url"),
        source=job.get("source"),
        status=match_policy.NEEDS_REVIEW,
        search_details=job.get("search_details"),
        analysis_issue=issue(ISSUE_INSUFFICIENT, quality["reason"]),
    )


def save_found_job(job):
    """
    Save one newly found posting without any AI call (Phase 3E): status
    "Discovered", no score, matched locally when it is shown. A posting
    with too little text is kept as "Needs review" (as since Phase 3B).
    AI analysis is only ever run when the user asks for it on one job.
    """
    quality = description_quality(job["title"], job.get("description"))

    if not quality["sufficient"]:
        return save_insufficient_job(job, quality)

    return save_discovered_job_to_db(
        title=job["title"],
        company=job["company"],
        description=job.get("description") or "",
        location=job.get("location"),
        job_url=job.get("job_url"),
        source=job.get("source"),
        status=match_policy.DISCOVERED,
        search_details=job.get("search_details"),
    )


def saved_with_local_matches(job_ids, context):
    """The saved jobs as Discover shows them, with their local matches."""
    if not job_ids:
        return []
    matches = local_matches(get_discovered_jobs_from_db())
    return [with_local_match(describe_saved_job(job_id, context), matches) for job_id in job_ids]


@app.post("/jobs/discover-and-save")
def discover_and_save_jobs():
    """
    Save the sample postings that are not saved yet. No AI request
    (Phase 3E): every new posting is kept and matched locally; nothing is
    dropped because of a score.
    """
    saved_profile = require_candidate_profile()
    context = analysis_context(saved_profile)

    jobs = get_sample_internships()

    saved_ids = []
    skipped_jobs = []

    for job in jobs:
        if discovered_job_exists(
            job["title"],
            job["company"],
            job["location"],
        ):
            skipped_jobs.append({
                **job,
                "reason": "Job already discovered",
            })

            continue

        saved_ids.append(save_found_job(job))

    saved_jobs = saved_with_local_matches(saved_ids, context)

    return {
        "message": "Job discovery and saving completed",
        "data_kind": "sample",
        "candidate": saved_profile["name"],
        "saved_count": len(saved_jobs),
        "skipped_count": len(skipped_jobs),
        "saved_jobs": saved_jobs,
        "skipped_jobs": skipped_jobs,
        "ai_requests": 0,
        "matching": matching_info(),
    }

@app.get("/jobs/live-preview")
def live_jobs_preview():
    # Errors are handled by errors.py (503 not configured /
    # 502 job search failed). Never return str(error) here: for
    # HTTP errors it contains the Adzuna URL with app_id and app_key.
    #
    # One Adzuna request (never the AI): the first search of the
    # candidate's plan - preferred title and location when set.
    profile = load_candidate_profile() or {}
    plan = search_plan_for(profile)
    search = plan["searches"][0]
    report = {}

    with one_live_search():
        jobs = search_internships(
            keyword=search["keyword"],
            results_per_page=10,
            where=search["where"],
            extra_params=plan["params"],
            report=report,
        )

    preferences = {key: profile.get(key) for key in PREFERENCE_FIELDS}

    for job in jobs:
        job["preference_fit"] = preference_fit(job, preferences)
        job["posting_facts"] = shown_posting_facts(job)

    # Phase 3E: matched locally too (no AI), so unsaved results can be
    # compared the same way as saved ones.
    candidate = local_candidate(profile)
    previews = [{**job, "id": f"preview-{index}"} for index, job in enumerate(jobs)]
    matches = local_matches(previews, candidate)
    for index, job in enumerate(jobs):
        job["local_match"] = matches[f"preview-{index}"]

    return {
        "message": "Live internships retrieved successfully",
        # Phase 4A: live results, what each provider did, and whether any
        # results were left out as unusable.
        "data_kind": "live",
        "providers": report.get("providers", []),
        "partial": report.get("partial", False),
        "unusable_postings": report.get("unusable_postings", 0),
        "search": search,
        "notes": plan["notes"],
        "total_jobs": len(jobs),
        "jobs": jobs,
        "matching": matching_info(),
    }



@app.post("/jobs/live-discover-and-save")
def live_discover_and_save_jobs():
    """
    Find real postings (Adzuna, the candidate's search plan) and save the
    new ones. Phase 3E: no AI request here. Every new posting is saved
    and matched locally - one that conflicts with a preference is kept and
    labelled, never dropped; nothing is dropped because of a score. A
    posting found again keeps its saved analysis; a changed description
    replaces the text (the saved AI analysis is then marked outdated).
    """
    saved_profile = require_candidate_profile()
    context = analysis_context(saved_profile)

    # Real jobs from Adzuna, searched with the candidate's preferences
    # (titles, locations, Full-time) - at most 4 searches, duplicates
    # across searches removed. See services/job_preferences.py.
    plan = search_plan_for(saved_profile)
    report = {}

    with one_live_search():
        try:
            jobs = search_multiple_internship_categories(
                results_per_category=1,
                plan=plan,
                report=report,
            )
        except Exception:
            # Phase 4D: a run that ended in an error is still part of each
            # source's search history (its provider outcomes only; Phase 4C
            # records no search and no observation for it).
            if report.get("provider_runs"):
                sources_db.record_provider_runs(report["provider_runs"], ended_in_error=True)
            raise

    saved_ids = []
    skipped_jobs = []
    observations = []   # Phase 4C: (saved job id, posting) returned by this run

    # Phase 4B: one read connection for every lookup of this run.
    with lookup_connection() as lookup:
        for job in jobs:
            # Phase 4B: the same posting of the same source is found again
            # (indexed lookups on one read connection); a copy from another
            # source is saved as one more source of the opportunity and
            # grouped, not dropped.
            existing_job = existing_source_posting(job, lookup)

            if existing_job is not None:
                reason = "Job already discovered"

                # The posting's text changed since it was saved: keep the
                # newer text; a saved AI analysis is then shown as possibly
                # outdated (no automatic, paid re-analysis). The local match
                # follows the new text at once.
                new_description = job.get("description") or ""

                if (
                    new_description.strip()
                    and fingerprint(new_description)
                    != fingerprint(existing_job["description"])
                ):
                    update_discovered_job_description(
                        existing_job["id"],
                        new_description,
                    )
                    reason = (
                        "Job already discovered - its description changed, "
                        "so the saved analysis may be outdated"
                    )

                observations.append((existing_job["id"], job))
                skipped_jobs.append({
                    **{key: value for key, value in job.items() if key != OBSERVED_IN},
                    "id": existing_job["id"],
                    "reason": reason,
                })
                continue

            saved_ids.append(save_found_job(job))
            observations.append((saved_ids[-1], job))

    # Phase 4C: what this run observed - its searches (complete or not,
    # exhaustive or not) and every posting it returned - for availability
    # evidence. Only here: a run that ended in an error never reaches this
    # line, and a preview never records anything.
    freshness_db.record_run(report.get("search_records") or [], observations, app_clock.utc_iso())
    # Phase 4D: each provider's outcome, for the source's search history.
    sources_db.record_provider_runs(report.get("provider_runs") or [])

    saved_jobs = saved_with_local_matches(saved_ids, context)
    summary = discovery_run_summary(report, len(jobs), saved_ids, skipped_jobs)
    # Phase 4D: new postings of a hidden source are saved but stay hidden; say how many.
    hidden = sources_db.hidden_sources()
    summary["hidden"] = {"saved_postings": sum(1 for job in saved_jobs if source_key_of(job) in hidden)}

    # Shown in the "Already saved" list: same read-only facts as live
    # results (no AI involved).
    preferences = {key: saved_profile.get(key) for key in PREFERENCE_FIELDS}

    for skipped in skipped_jobs:
        skipped["preference_fit"] = preference_fit(skipped, preferences)
        skipped["posting_facts"] = shown_posting_facts(skipped)

    return {
        "message": "Live internship discovery completed",
        # Phase 4A: "partial" = some searches failed after others returned
        # jobs; the jobs found were still saved (see "providers").
        "data_kind": "live",
        "providers": report.get("providers", []),
        "partial": report.get("partial", False),
        "unusable_postings": report.get("unusable_postings", 0),
        "candidate": saved_profile["name"],
        "search_plan": plan,
        "jobs_checked": len(jobs),
        "saved_count": len(saved_jobs),
        "skipped_count": len(skipped_jobs),
        "saved_jobs": saved_jobs,
        "skipped_jobs": skipped_jobs,
        # Phase 4B: what happened, in one place (searches, postings,
        # sources of jobs already saved), and a plain sentence when some
        # searches did not finish.
        "run_summary": summary,
        "ai_requests": 0,
        "matching": matching_info(),
    }


def discovery_run_summary(report, checked, saved_ids, skipped_jobs):
    """
    Phase 4B: the counts of one Find & Save run. Searches: planned,
    finished, failed, not tried (a provider stopped, was not set up, or
    asked to wait). Postings: received, unusable, repeats within this
    search, without a usable link, found again (already saved), saved as
    another source of a job already saved or found twice in this run, and
    new jobs saved.
    """
    providers = report.get("providers", [])
    planned = sum(p.get("searches_planned") or 0 for p in providers)
    finished = sum(p.get("searches_run") or 0 for p in providers)
    failed = sum(p.get("searches_failed") or 0 for p in providers)
    opportunities = duplicates.current_opportunities() if saved_ids else None
    new = set(saved_ids)
    other_sources, new_groups = 0, set()
    for job_id in saved_ids:
        members = set(opportunities.members(job_id))
        if members - new:
            other_sources += 1
        else:
            new_groups.add(opportunities.group_id(job_id))
    new_jobs = len(new_groups)
    summary = {
        "searches": {"planned": planned, "finished": finished, "failed": failed,
                     "not_tried": max(0, planned - finished - failed)},
        "postings": {
            "received": sum(p.get("received") or 0 for p in providers),
            "unusable": report.get("unusable_postings", 0),
            "repeated_in_search": report.get("duplicates_removed", 0),
            "without_link": report.get("unlinked_removed", 0),
            "checked": checked,
            "already_saved": len(skipped_jobs),
            "saved_postings": len(saved_ids),
            "sources_of_saved_jobs": other_sources,
            "sources_found_together": len(saved_ids) - other_sources - new_jobs,
            "new_jobs": new_jobs,
        },
        "partial": bool(report.get("partial")),
        "partial_message": None,
    }
    if any(p.get("failure") for p in providers):
        kept = len(saved_ids) + len(skipped_jobs)
        if kept:
            summary["partial_message"] = (
                f"Some searches did not finish. The {kept} {'posting' if kept == 1 else 'postings'} found before "
                "that were kept" + (" and the new ones saved." if saved_ids else ".")
                + " Nothing was retried automatically.")
    return summary

# Statuses a discovered job gets once it is in Applications
# ("Applied" = moved by an older version).
MOVED_DISCOVERED_STATUSES = (SAVED, APPLIED)

# Local labels that make a job a recommendation (Dashboard, Discover).
LOCAL_RECOMMENDED_LABELS = ("strong", "good", "review")


def local_recommended(match):
    """In the main list: Strong, Good or Worth reviewing, not filtered out (Phase 3F)."""
    return match["label"] in LOCAL_RECOMMENDED_LABELS and not match["excluded"] and not match.get("filtered")


def find_application_for_job(job):
    """An application that already tracks this discovered job, or None."""
    def same(a, b):
        return (a or "").strip().lower() == (b or "").strip().lower()

    for application in get_applications_from_db():
        if application.get("discovered_job_id") == job["id"]:
            return application

        if job.get("job_url") and same(application.get("job_url"), job["job_url"]):
            return application

        if (
            same(application.get("title"), job["title"])
            and same(application.get("company"), job["company"])
            and same(application.get("location"), job.get("location"))
        ):
            return application

    return None


@app.post("/discovered-jobs/{job_id}/apply")
def apply_to_discovered_job(job_id: int):
    """
    Move a discovered job to Applications as "Saved".

    This does NOT apply: the applied date stays empty until the user
    uses "Mark as Applied". Nothing is sent to the employer. The job's
    URL, description and saved AI analysis are kept (linked by
    discovered_job_id).
    """
    job = require_discovered_job(job_id)

    if job["status"] in MOVED_DISCOVERED_STATUSES:
        raise ConflictError(
            "This job has already been moved to Applications.",
            code="job_already_moved",
        )

    existing = find_application_for_job(job)

    if existing is not None:
        raise ConflictError(
            "This job is already in Applications "
            f"(application #{existing['id']}).",
            code="job_already_moved",
        )

    # Phase 4B: another source of the same opportunity is already in
    # Applications - show that application instead of making a second one.
    in_group = duplicates.current_opportunities().application_in_group(job_id, others_only=True)
    if in_group is not None:
        raise ConflictError(
            "This job is already in Applications through another source "
            f"(application #{in_group[1]['id']}).",
            code="opportunity_already_in_applications",
        )

    try:
        application_id = save_application_to_db(
            title=job["title"],
            company=job["company"],
            description=job["description"],
            status=SAVED,
            job_url=job["job_url"],
            match_score=job["match_score"],
            location=job["location"],
            date_applied=None,
            interview_date=None,
            deadline=None,
            notes=(
                "Saved from Discover Jobs. "
                f"Source: {job['source']}"
            ),
            # Keeps the job's saved AI analysis reachable from the
            # application (GET /applications/{id}/analysis).
            discovered_job_id=job_id,
        )
    except sqlite3.IntegrityError:
        # A second request (double click / other tab) got there first.
        raise ConflictError(
            "This job has already been moved to Applications.",
            code="job_already_moved",
        )

    update_discovered_job_status(
        job_id,
        SAVED,
    )

    return {
        "message": (
            "Job saved to Applications. Use 'Mark as Applied' after "
            "you have applied on the employer's site."
        ),
        "discovered_job_id": job_id,
        "application_id": application_id,
        "company": job["company"],
        "title": job["title"],
        "match_score": job["match_score"],
        "status": SAVED,
        "date_applied": None,
    }


@app.post("/discovered-jobs/{job_id}/prepare-application")
def prepare_application_for_discovered_job(job_id: int):
    """
    Preview what an auto-filled application would contain for this
    job, using whichever ATS adapter matches its job_url. This does
    NOT submit anything anywhere - it only shows what would be
    sent, and flags anything missing, so submission stays an
    explicit, separate, human-reviewed step.
    """
    job = require_discovered_job(job_id)

    job_url = job["job_url"]
    platform = detect_ats_platform(job_url)
    adapter = get_adapter_for_url(job_url)

    if adapter is None:
        return {
            "job_id": job_id,
            "job_url": job_url,
            "ats_platform": platform,
            "supported": False,
            "message": (
                f"No auto-apply adapter for '{platform}' yet - "
                "this one needs a manual application."
            ),
        }

    # Complete profile from the database. Nothing is sent to the job
    # site - this only previews what would be filled in.
    profile = require_candidate_profile()

    prepared = adapter.prepare_application(job_url, profile)

    return {
        "job_id": job_id,
        "job_url": job_url,
        "supported": True,
        **prepared.to_dict(),
    }


@app.put("/applications/{application_id}/interview")
def set_application_interview(
    application_id: int,
    update: InterviewUpdate,
):
    # InterviewUpdate already checked and normalized the date
    # (422 if it is not a valid date/time).
    application = require_application(application_id)

    if application["status"] in NOT_SUBMITTED_STATUSES:
        raise ConflictError(
            "This job is not marked as applied yet. Use 'Mark as "
            "Applied' first, then schedule the interview.",
            code="mark_as_applied_first",
        )

    update_application_status(
        application_id,
        "Interview",
    )

    # With interview rounds (Phase 2E), this reschedules the current
    # round, so the rounds and the application never disagree.
    rounds = [item for item in interviews_db.rounds_for(application_id) if item["state"] != "cancelled"]

    if rounds:
        target = interview_rules.current_round(rounds) or max(rounds, key=lambda item: item["round_number"])
        try:
            interviews_db.update_round(target["id"], target["revision"], {"scheduled_at": update.interview_date, "time_zone": None})
        except interviews_db.Conflict:
            raise interview_conflict()

        return {
            "message": "Interview scheduled successfully",
            "application_id": application_id,
            "company": application["company"],
            "title": application["title"],
            "status": "Interview",
            "interview_date": update.interview_date,
            "round_id": target["id"],
        }

    updated_rows = update_application_interview_date(
        application_id,
        update.interview_date,
    )

    if updated_rows == 0:
        # The row existed a moment ago, so it was deleted in between.
        raise application_not_found(application_id)

    return {
        "message": "Interview scheduled successfully",
        "application_id": application_id,
        "company": application["company"],
        "title": application["title"],
        "status": "Interview",
        "interview_date": update.interview_date,
    }


# =========================================================
# INTERVIEWS (Phase 2E)
# Rounds, the interview readiness checklist and practice questions.
# applications.interview_date stays in step with the rounds (see
# database/interviews.py), so the dashboard, reminders and Applications
# keep working as before. Nothing here sends email, contacts anyone or
# changes an application's status without the user's confirmation.
# =========================================================

# Applications with an interview AI request running now (one at a time).
_interview_generating = set()
_interview_generating_lock = threading.Lock()

INTERVIEW_TYPE_LABELS = {
    "phone_screen": "Phone screen",
    "video": "Video call",
    "onsite": "On-site",
    "technical": "Technical",
    "behavioral": "Behavioral",
    "panel": "Panel",
    "case": "Case study",
    "other": "Other",
}


def interview_error(error):
    return ValidationFailedError(error.message, code=error.code, details=error.details)


def interview_conflict(what="interview"):
    return ConflictError(
        f"This {what} was changed in another tab or window since you opened it. "
        "Nothing was saved: reload it, then apply your change again.",
        code=f"{what.replace(' ', '_')}_conflict",
    )


def require_interview_allowed(application, action="schedule an interview"):
    """Interviews belong to applications that were really submitted."""
    if is_submitted(application):
        return

    if application["status"] in NOT_SUBMITTED_STATUSES:
        raise ConflictError(
            f"This job is not marked as applied yet (status {application['status']}). "
            f"Use 'Mark as Applied' first, then {action}.",
            code="mark_as_applied_first",
        )

    raise ConflictError(
        f"You can only {action} for an application that was submitted. "
        f"This one is marked {application['status']}.",
        code="interview_not_allowed",
    )


def require_round(round_id):
    try:
        item = interviews_db.get_round(round_id)
    except interviews_db.NotFound:
        raise NotFoundError("This interview does not exist. It may have been deleted.", code="interview_not_found")

    return item, require_application(item["application_id"])


def describe_round(item):
    return {key: item[key] for key in interviews_db.ROUND_COLUMNS}


def interview_application(application):
    keys = ("id", "title", "company", "status", "location", "job_url", "interview_date", "date_applied", "deadline", "match_score")
    return {key: application.get(key) for key in keys}


def round_changes(body, current=None):
    """Validated column -> value changes from a create or update body."""
    fields = body.model_fields_set
    changes = {}

    try:
        if "scheduled_date" in fields or "scheduled_time" in fields:
            changes["scheduled_at"] = interview_rules.schedule_value(body.scheduled_date, body.scheduled_time)
        if "time_zone" in fields:
            changes["time_zone"] = interview_rules.valid_time_zone(body.time_zone)
        if "interview_type" in fields and body.interview_type is not None:
            if body.interview_type not in interview_rules.INTERVIEW_TYPES:
                raise interview_rules.InterviewValidationError("Unknown interview type.", code="invalid_interview_type")
            changes["interview_type"] = body.interview_type
        if "duration_minutes" in fields:
            changes["duration_minutes"] = body.duration_minutes
        if "meeting_link" in fields:
            changes["meeting_link"] = interview_rules.clean_meeting_link(body.meeting_link)
        for field in ("round_label", "location", "interviewer_details", "notes", "questions_asked", "topics_to_improve", "next_steps", "thank_you_draft"):
            if field in fields and hasattr(body, field):
                changes[field] = interview_rules.clean_text(getattr(body, field), field)
        if "follow_up_date" in fields:
            value = body.follow_up_date
            changes["follow_up_date"] = interview_rules.parse_day(value, "follow-up date").strftime("%Y-%m-%d") if value and value.strip() else None
        if "outcome" in fields:
            value = (body.outcome or "").strip() or None
            if value is not None and value not in interview_rules.OUTCOMES:
                raise interview_rules.InterviewValidationError("Unknown outcome.", code="invalid_outcome")
            changes["outcome"] = value
    except interview_rules.InterviewValidationError as error:
        raise interview_error(error)

    return changes


@app.get("/interviews")
def list_interviews():
    """
    Everything the Interviews page shows, read-only: applications with
    an interview (status Interview, a saved date, or rounds), their
    rounds, preparation progress, practice counts and reminders already
    sent. Plus the applications an interview can be scheduled for.
    """
    applications = get_applications_from_db()
    with_rounds = interviews_db.application_ids_with_rounds()
    relevant = [
        application for application in applications
        if application["status"] == "Interview" or application.get("interview_date") or application["id"] in with_rounds
    ]
    ids = [application["id"] for application in relevant]
    checklists = interviews_db.checklist_values(ids)

    return {
        "applications": [interview_application(application) for application in relevant],
        "rounds": [describe_round(item) for item in interviews_db.list_rounds(ids)],
        "preparation": {
            str(application_id): interview_rules.checklist_progress(checklists.get(application_id, {}))
            for application_id in ids
        },
        "practice": {str(key): value for key, value in interviews_db.question_counts(ids).items()},
        "reminders": {str(key): value for key, value in interviews_db.sent_reminders(ids).items()},
        "schedulable": [
            {key: application.get(key) for key in ("id", "title", "company", "status", "interview_date")}
            for application in applications
            if is_submitted(application)
        ],
        "not_applied_count": sum(1 for application in applications if application["status"] in NOT_SUBMITTED_STATUSES),
        "email_reminders": {"enabled": is_email_scheduler_enabled()},
    }


@app.post("/applications/{application_id}/interviews", status_code=201)
def create_interview_round(application_id: int, body: RoundCreate):
    application = require_application(application_id)
    require_interview_allowed(application)
    changes = round_changes(body)
    changes.setdefault("interview_type", "other")
    existing = interviews_db.rounds_for(application_id)
    legacy = application.get("interview_date")
    keep = None
    forget = None
    new_value = interview_rules.local_wall_time(changes.get("scheduled_at"), changes.get("time_zone")) if changes.get("scheduled_at") else None

    # The application already has a date without details (an older
    # record or an email update), and this round is a different date.
    if not existing and legacy and not interview_rules.same_moment(legacy, new_value):
        if body.existing_date is None:
            raise ConflictError(
                "This application already has an interview date saved without details. "
                "Keep it as its own earlier round, or replace it with this one.",
                code="existing_interview_date",
            )
        if body.existing_date == "keep":
            keep = interview_rules.legacy_schedule(legacy)
            if keep is None:
                raise ConflictError(
                    "The interview date saved on this application cannot be read, so it cannot be kept as a round. Replace it instead.",
                    code="existing_date_unreadable",
                )
        else:
            forget = legacy

    status_change = application["status"] != "Interview"

    if status_change and not body.confirm_status_change:
        raise ConflictError(
            f"Scheduling an interview changes this application's status from {application['status']} to Interview. Confirm to continue.",
            code="status_change_confirmation_required",
        )

    try:
        round_id, before, after = interviews_db.create_round(
            application_id, changes, set_status="Interview" if status_change else None, keep_existing=keep, forget_date=forget,
        )
    except interviews_db.NotFound:
        raise application_not_found(application_id)

    return {
        "message": "Interview saved. Nothing was sent to anyone.",
        "round": describe_round(interviews_db.get_round(round_id)),
        "application": {
            "id": application_id,
            "previous_status": application["status"],
            "status": "Interview" if status_change else application["status"],
            "previous_interview_date": before,
            "interview_date": after,
        },
    }


@app.put("/interviews/{round_id}")
def update_interview_round(round_id: int, body: RoundUpdate):
    current, application = require_round(round_id)
    require_interview_allowed(application, "change an interview")
    changes = round_changes(body, current)
    fields = body.model_fields_set
    state = body.state if "state" in fields and body.state else None
    scheduled_at = changes.get("scheduled_at", current["scheduled_at"])
    time_zone = changes.get("time_zone", current["time_zone"])

    if current["state"] == "cancelled" and state != "scheduled" and ("scheduled_at" in changes or "time_zone" in changes):
        raise ConflictError("This interview was cancelled. Restore it before changing its date.", code="interview_cancelled")

    if state == "completed":
        if current["state"] == "cancelled":
            raise ConflictError("A cancelled interview cannot be marked as completed. Restore it first.", code="interview_cancelled")
        if not scheduled_at or not interview_rules.has_happened(scheduled_at, time_zone):
            raise ConflictError(
                "This interview has not happened yet, so it cannot be marked as completed.",
                code="interview_not_happened_yet",
            )
        changes["state"] = "completed"
    elif state == "scheduled":
        changes["state"] = "scheduled"
        # An outcome belongs to a completed interview only.
        changes["outcome"] = None

    if changes.get("outcome") and changes.get("state", current["state"]) != "completed":
        raise ConflictError("Record the outcome after marking the interview as completed.", code="outcome_needs_completed")

    try:
        item, before, after = interviews_db.update_round(round_id, body.expected_revision, changes)
    except interviews_db.Conflict:
        raise interview_conflict()
    except interviews_db.NotFound:
        raise NotFoundError("This interview does not exist. It may have been deleted.", code="interview_not_found")

    return {
        "round": describe_round(item),
        "application": {"id": application["id"], "status": application["status"], "previous_interview_date": before, "interview_date": after},
    }


@app.post("/interviews/{round_id}/cancel")
def cancel_interview_round(round_id: int, body: RoundCancel):
    current, application = require_round(round_id)
    require_interview_allowed(application, "cancel an interview")

    if not body.confirm:
        raise BadRequestError("Cancelling an interview needs your confirmation.", code="confirmation_required")

    if current["state"] == "cancelled":
        raise ConflictError("This interview is already cancelled.", code="interview_cancelled")

    try:
        item, before, after = interviews_db.update_round(round_id, body.expected_revision, {"state": "cancelled", "outcome": None})
    except interviews_db.Conflict:
        raise interview_conflict()

    return {
        "message": "Interview cancelled. The application status was not changed and nobody was contacted.",
        "round": describe_round(item),
        "application": {"id": application["id"], "status": application["status"], "previous_interview_date": before, "interview_date": after},
    }


@app.delete("/interviews/{round_id}")
def delete_interview_round(round_id: int, expected_revision: int = Query(ge=1), confirm: bool = False):
    current, application = require_round(round_id)

    if not confirm:
        raise BadRequestError(
            "Deleting an interview removes it and its notes. Confirm to delete it.",
            code="confirmation_required",
        )

    try:
        _, before, after = interviews_db.delete_round(round_id, expected_revision)
    except interviews_db.Conflict:
        raise interview_conflict()
    except interviews_db.NotFound:
        raise NotFoundError("This interview does not exist. It may have been deleted.", code="interview_not_found")

    return {
        "message": "Interview deleted.",
        "round_id": round_id,
        "application": {"id": application["id"], "status": application["status"], "previous_interview_date": before, "interview_date": after},
    }


@app.post("/applications/{application_id}/interviews/sync-date")
def sync_interview_date(application_id: int, body: SyncDate):
    """The user chose the rounds' date over a different one on the application."""
    application = require_application(application_id)
    require_interview_allowed(application, "change an interview")

    if not body.confirm:
        raise BadRequestError("Changing the saved interview date needs your confirmation.", code="confirmation_required")

    before, after = interviews_db.sync_application_date(application_id)
    return {"application": {"id": application_id, "previous_interview_date": before, "interview_date": after}}


# ---------------------------------------------------------------- preparation

def interview_checklist(application_id):
    stored = interviews_db.get_checklist(application_id)

    try:
        values = interview_rules.validate_checklist(stored["checklist"])
    except interview_rules.InterviewValidationError:
        values = {}

    return {
        "items": list(interview_rules.CHECKLIST_ITEMS),
        "checklist": values,
        "revision": stored["revision"],
        "updated_at": stored["updated_at"],
        "progress": interview_rules.checklist_progress(values),
    }


def questions_with_privacy_notes(questions):
    """
    Phase 3G.1: an AI question or suggested answer that names a skill the
    candidate has since left out is marked for review (shown to them only;
    nothing is changed or deleted, and it is never sent to the AI again).
    """
    profile = load_candidate_profile()
    for question in questions:
        text = " ".join(str(question.get(key) or "") for key in ("question", "hint", "ai_suggestion"))
        question["mentions_left_out_skills"] = (mentions_left_out_skills(text, profile)
                                                if profile and question.get("source") == "ai" else [])
    return questions


@app.get("/applications/{application_id}/interview-prep")
def get_interview_prep(application_id: int):
    """Read-only: opening the workspace never changes anything or calls the AI."""
    application = require_application(application_id)
    job = find_job_for_application(application, get_discovered_jobs_from_db())

    return {
        "application": {
            **interview_application(application),
            "description": application.get("description") or "",
            "analysis_job_id": job["id"] if job else None,
        },
        "editable": is_submitted(application),
        "rounds": [describe_round(item) for item in interviews_db.rounds_for(application_id)],
        "checklist": interview_checklist(application_id),
        "questions": questions_with_privacy_notes(interviews_db.list_questions(application_id)),
        "categories": list(interview_rules.QUESTION_CATEGORIES),
        "reminders": interviews_db.sent_reminders([application_id]).get(application_id, []),
        "email_reminders": {"enabled": is_email_scheduler_enabled()},
    }


@app.put("/applications/{application_id}/interview-prep/checklist")
def update_interview_checklist(application_id: int, body: InterviewChecklistUpdate):
    application = require_application(application_id)
    require_interview_allowed(application, "update the interview checklist")

    try:
        values = interview_rules.validate_checklist(body.checklist)
    except interview_rules.InterviewValidationError as error:
        raise interview_error(error)

    try:
        interviews_db.save_checklist(application_id, values, body.expected_revision)
    except interviews_db.Conflict:
        raise ConflictError("The checklist was changed in another tab or window. Reload it and try again.", code="checklist_conflict")

    return interview_checklist(application_id)


def require_question(question_id):
    try:
        question = interviews_db.get_question(question_id)
    except interviews_db.NotFound:
        raise NotFoundError("This question does not exist. It may have been deleted.", code="question_not_found")

    return question, require_application(question["application_id"])


@app.post("/applications/{application_id}/interview-questions", status_code=201)
def add_interview_question(application_id: int, body: QuestionCreate):
    application = require_application(application_id)
    require_interview_allowed(application, "add practice questions")

    try:
        category = interview_rules.validate_category(body.category)
        question = interview_rules.clean_text(body.question, "question", required=True)
        hint = interview_rules.clean_text(body.hint, "hint")
    except interview_rules.InterviewValidationError as error:
        raise interview_error(error)

    try:
        added, skipped = interviews_db.add_questions(application_id, [{"category": category, "question": question, "hint": hint, "source": "user"}])
    except interviews_db.TooMany:
        raise ConflictError("This interview already has the maximum number of questions.", code="too_many_questions")

    if not added:
        raise ConflictError("This question is already in the list.", code="question_exists")

    return interviews_db.get_question(added[0])


@app.post("/applications/{application_id}/interview-questions/starter")
def add_starter_questions(application_id: int, body: StarterQuestions = Body(default=StarterQuestions())):
    """Free common practice questions (no AI). Existing ones are skipped."""
    application = require_application(application_id)
    require_interview_allowed(application, "add practice questions")
    wanted = set(body.categories or interview_rules.QUESTION_CATEGORIES)

    if not wanted <= set(interview_rules.QUESTION_CATEGORIES):
        raise ValidationFailedError("Unknown question category.", code="invalid_category")

    items = [
        {"category": category, "question": question, "hint": hint, "source": "starter"}
        for category, question, hint in interview_rules.STARTER_QUESTIONS
        if category in wanted
    ]

    try:
        added, skipped = interviews_db.add_questions(application_id, items)
    except interviews_db.TooMany:
        raise ConflictError("This interview already has the maximum number of questions.", code="too_many_questions")

    return {"added": len(added), "skipped": skipped, "questions": interviews_db.list_questions(application_id)}


@app.put("/interview-questions/{question_id}")
def update_interview_question(question_id: int, body: QuestionUpdate):
    current, application = require_question(question_id)
    require_interview_allowed(application, "change practice answers")
    fields = body.model_fields_set
    changes = {}

    try:
        if "question" in fields and body.question is not None:
            if current["source"] != "user":
                raise interview_rules.InterviewValidationError("Only questions you added yourself can be reworded.", code="question_not_editable")
            changes["question"] = interview_rules.clean_text(body.question, "question", required=True)
        if "answer" in fields and body.answer is not None:
            changes["answer"] = interview_rules.clean_text(body.answer, "answer")
            if changes["answer"]:
                interview_rules.check_professional_answer(changes["answer"])
        if "star" in fields:
            changes["star"] = interview_rules.clean_star(body.star)
            if changes["star"]:
                interview_rules.check_professional_answer(interview_rules.star_text(changes["star"]))
        if "practiced" in fields and body.practiced is not None:
            changes["practiced"] = body.practiced
        ask_fields = [name for name in ("saved_for_interview", "priority", "asked", "interviewer_response") if name in fields and getattr(body, name) is not None]
        if ask_fields and current["category"] != "ask":
            raise interview_rules.InterviewValidationError("Only questions you ask the interviewer can be saved for the interview, prioritised or marked as asked.", code="not_an_ask_question")
        for name in ("saved_for_interview", "priority", "asked"):
            if name in ask_fields:
                changes[name] = getattr(body, name)
        if "interviewer_response" in ask_fields:
            # Like interview notes: what the interviewer said, kept as written.
            changes["interviewer_response"] = interview_rules.clean_text(body.interviewer_response, "interviewer_response")
    except interview_rules.InterviewValidationError as error:
        raise interview_error(error)

    try:
        return interviews_db.update_question(question_id, body.expected_revision, changes)
    except interviews_db.Conflict:
        raise ConflictError(
            "This answer was changed in another tab or window. Your text was not saved: copy it, reload, then apply it again.",
            code="question_conflict",
        )


@app.delete("/interview-questions/{question_id}")
def delete_interview_question(question_id: int, expected_revision: int = Query(ge=1), confirm: bool = False):
    current, application = require_question(question_id)
    require_interview_allowed(application, "remove practice questions")

    if not confirm:
        raise BadRequestError("Deleting a question also deletes your answer to it. Confirm to delete it.", code="confirmation_required")

    try:
        interviews_db.delete_question(question_id, expected_revision)
    except interviews_db.Conflict:
        raise ConflictError("This question was changed in another tab or window. Reload and try again.", code="question_conflict")

    return {"message": "Question deleted.", "question_id": question_id}


@contextmanager
def one_interview_request(key):
    with _interview_generating_lock:
        if key in _interview_generating:
            raise ConflictError("An AI request for this interview is already running. Wait for it to finish.", code="generation_in_progress")
        _interview_generating.add(key)

    try:
        yield
    finally:
        with _interview_generating_lock:
            _interview_generating.discard(key)


def question_request_inputs(application_id, requested_categories, round_id):
    """The categories and the interview type (a fixed label, never the round name) a question request uses."""
    categories = list(dict.fromkeys(requested_categories or interview_rules.QUESTION_CATEGORIES))

    if not set(categories) <= set(interview_rules.QUESTION_CATEGORIES):
        raise ValidationFailedError("Unknown question category.", code="invalid_category")

    interview_type = ""

    if round_id is not None:
        item, owner = require_round(round_id)
        if owner["id"] != application_id:
            raise NotFoundError("This interview does not belong to this application.", code="interview_not_found")
        # Only the type (a fixed label) - never the free-text round name,
        # notes, links or interviewer details.
        interview_type = INTERVIEW_TYPE_LABELS.get(item["interview_type"], "")
    return categories, interview_type


@app.post("/applications/{application_id}/interview-questions/generate")
def generate_interview_questions_endpoint(application_id: int, body: GenerateQuestions = Body(default=GenerateQuestions()),
                                         confirm: bool = False, consent: Optional[str] = None):
    """
    Uses AI credits: one request, only when the user confirms. New
    questions are ADDED; existing questions and every saved answer stay
    as they are. If the AI fails, nothing is stored.
    """
    application = require_application(application_id)
    require_interview_allowed(application, "prepare for an interview")
    require_paid_confirmation(confirm, "Suggesting practice questions")
    categories, interview_type = question_request_inputs(application_id, body.categories, body.round_id)

    saved_profile = require_candidate_profile()
    request = ai_request_for("practice_questions", saved_profile, application, interview_type=interview_type,
                             categories=categories)
    require_ai_consent(consent, request)
    candidate_text = request["inputs"]["candidate"]

    with one_interview_request(("questions", application_id)):
        result = generate_interview_questions(
            resume_text=candidate_text,
            job_title=application["title"],
            company=application["company"],
            job_description=application["description"],
            categories=categories,
            interview_type=interview_type,
        )

        if result.get("error"):
            raise ai_response_unusable()
        ai_result_still_current(request, lambda: ai_request_for(
            "practice_questions", require_candidate_profile(), require_application(application_id),
            interview_type=interview_type, categories=categories))

        questions, dropped = interview_rules.sanitize_generated_questions(
            result, candidate_text, categories, context_text=job_context_text(application),
        )

        if not questions:
            raise ai_response_unusable()

        try:
            added, skipped = interviews_db.add_questions(application_id, [{**question, "source": "ai"} for question in questions])
        except interviews_db.TooMany:
            raise ConflictError("This interview already has the maximum number of questions. Delete some first.", code="too_many_questions")

    return {
        "message": "Practice questions added - review every suggestion before you use it.",
        "added": len(added),
        "skipped": skipped,
        "dropped": dropped,
        "questions": interviews_db.list_questions(application_id),
    }


@app.post("/interviews/{round_id}/thank-you/generate")
def generate_thank_you_endpoint(round_id: int, confirm: bool = False, consent: Optional[str] = None):
    """
    Uses AI credits. Returns a draft only - it is not stored and never
    sent. Only the job title, company and interview type are used.
    """
    item, application = require_round(round_id)
    require_interview_allowed(application, "draft a thank-you note")
    require_paid_confirmation(confirm, "Drafting a thank-you note")
    interview_type = INTERVIEW_TYPE_LABELS.get(item["interview_type"], "")
    request = ai_request_for("thank_you", None, application, interview_type=interview_type)
    require_ai_consent(consent, request)

    with one_interview_request(("thank-you", round_id)):
        result = generate_thank_you_note(
            job_title=application["title"],
            company=application["company"],
            interview_type=interview_type,
        )
    ai_result_still_current(request, lambda: ai_request_for("thank_you", None, require_round(round_id)[1],
                                                            interview_type=interview_type))

    if result.get("error"):
        raise ai_response_unusable()

    try:
        subject = interview_rules.clean_text(str(result.get("subject") or ""), "round_label")
        body = interview_rules.clean_text(result["body"], "thank_you_draft", required=True)
    except interview_rules.InterviewValidationError:
        raise ai_response_unusable()

    if interview_rules.sensitive_topics(body):
        raise ai_response_unusable()

    # The AI saw only the job, so any claim about the candidate's past
    # that the profile does not support is removed.
    profile = load_candidate_profile()
    body, removed = guard_personal_claims(body, candidate_text_for_ai(profile) if profile else "", job_context_text(application))
    if not body.strip():
        raise ai_claims_unsupported()
    warning = replacement_warning(removed)

    # [Candidate Name] is filled in here, locally; the AI never saw it.
    filled = restore_personal_details({"subject": subject, "body": body}, profile)

    return {
        "round_id": round_id, "subject": filled["subject"], "body": filled["body"], "stored": False,
        "warnings": [warning] if warning else [],
    }


@app.get("/dashboard")
def get_dashboard():
    summary = get_application_summary()
    upcoming_interviews = get_upcoming_interviews()
    all_discovered = get_discovered_jobs_from_db()
    applications = get_applications_from_db()

    # Phase 3E: top jobs by the same local match and order Discover
    # shows (no AI, no stored score). Only jobs labelled Strong, Good or
    # Worth reviewing, not filtered out (Phase 3F: an excluded keyword or a
    # strict preference) and not already in Applications. A saved AI score
    # is still shown, labelled as such.
    context = current_analysis_context()
    matches = local_matches(all_discovered)
    # Phase 4B: one opportunity counts once (its representative posting),
    # and an opportunity already in Applications through any of its
    # sources is not an open job. Ranks are unchanged.
    opportunities = duplicates.current_opportunities(all_discovered)
    moved_groups = {opportunities.group_id(job["id"]) for job in all_discovered
                    if job["status"] in MOVED_DISCOVERED_STATUSES}
    # Phase 4D: postings of hidden sources are not counted or shown here
    # (applications always are).
    visibility = Visibility(opportunities, sources_db.hidden_sources())
    discovered_jobs = visibility.visible_jobs(all_discovered)
    open_jobs = visibility.one_per_opportunity([
        job for job in discovered_jobs
        if job["status"] not in MOVED_DISCOVERED_STATUSES and opportunities.group_id(job["id"]) not in moved_groups])
    recommended = sorted(
        (job for job in open_jobs
         if local_recommended(matches[job["id"]])),
        key=lambda job: matches[job["id"]]["rank"],
    )
    top_discovered_jobs = [
        with_local_match(describe_job(job, **context), matches)
        for job in recommended[:5]
    ]
    label_counts = {label: 0 for label in job_matching.LABELS}
    excluded_count = filtered_count = 0
    for job in open_jobs:
        match = matches[job["id"]]
        if match["excluded"]:
            excluded_count += 1
        elif match.get("filtered"):
            filtered_count += 1
        else:
            label_counts[match["label"]] += 1

    recent_applications = applications[:5]

    review_jobs = [
        job
        for job in discovered_jobs
        if job["status"] == "Review"
    ]

    offers = [
        application
        for application in applications
        if application["status"] == "Offer"
    ]

    return {
        "message": "Dashboard retrieved successfully",
        "application_summary": summary,
        # Saved / Preparing never count as submitted here.
        "application_stats": application_statistics(applications),
        "upcoming_interviews": upcoming_interviews,
        "top_discovered_jobs": top_discovered_jobs,
        "recommended_jobs_count": len(recommended),
        "local_match_counts": {**label_counts, "excluded": excluded_count, "filtered": filtered_count},
        "matching": matching_info(),
        "recent_applications": recent_applications,
        "review_jobs_count": len(review_jobs),
        "offers_count": len(offers),
        "duplicate_summary": visibility.summary(),
    }