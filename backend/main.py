from fastapi import Body, FastAPI, UploadFile, File, Query
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from fastapi.middleware.cors import CORSMiddleware
import sqlite3
import threading
from datetime import date, datetime
from typing import Optional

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
    NotFoundError,
    ServiceNotConfiguredError,
    ValidationFailedError,
    ai_response_unusable,
    application_not_found,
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
    clear_conflict,
    posting_facts,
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
    analyze_resume_and_job,
    generate_application_materials,
    generate_interview_preparation,
    generate_application_form_answers,
)
from services.ats_detector import detect_ats_platform
from services.apply_adapters import get_adapter_for_url

from services.candidate_profile import (
    CONTACT_FIELDS,
    apply_import,
    extract_profile_from_resume,
    has_changes,
    import_changes,
    load_candidate_profile,
    public_profile,
    save_first_resume,
    save_profile_section,
)
from models.profile_edit import SECTION_MODELS, ResumeImportDecision
from services.skill_catalog import catalog as skill_catalog
from services.privacy import restore_personal_details
from services.ai_candidate import ai_profile_fingerprint, candidate_text_for_ai

from services.email_classifier import (
    is_job_related_email,
    classify_job_email,
)
from models.discovered_job import DiscoveredJob
from models.job import Job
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
    discovered_job_exists,
    find_discovered_job,
    find_discovered_job_by_url,
    get_discovered_job_by_id,
    update_discovered_job_status,
    update_discovered_job_analysis,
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
    analysis_columns,
    describe_job,
    find_job_for_application,
    fingerprint,
    is_current_analysis,
    now_utc,
)


app = FastAPI()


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

@app.on_event("startup")
def startup_event():
    start_scheduler()


@app.on_event("shutdown")
def shutdown_event():
    stop_scheduler()


create_database()
create_resume_profile_table()
create_resume_imports_table()
create_processed_emails_table()
create_interview_reminders_table()
create_discovered_jobs_table()
materials_db.create_application_materials_tables()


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


def resume_text_for_ai(profile):
    """
    What every AI feature is told about the candidate: the resume text
    without name, contact details, location and links, plus the
    profile facts the candidate confirmed (services/ai_candidate.py).
    """
    return candidate_text_for_ai(profile)


def require_resume_text_for_ai():
    return resume_text_for_ai(require_candidate_profile())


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

    return describe_job(job, **context)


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


def require_usable_ai_result(result):
    """502 if the AI's answer could not be parsed."""
    if result.get("analysis_failed") or "error" in result:
        raise ai_response_unusable()

    return result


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
    model = SECTION_MODELS.get(section)

    if model is None:
        raise NotFoundError(
            "Unknown profile section.",
            code="profile_section_not_found",
        )

    try:
        values = model.model_validate(body).model_dump()
    except ValidationError as error:
        raise RequestValidationError(error.errors())

    try:
        changed = save_profile_section(section, values, expected_version)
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
    """Known skills for searchable suggestions (no AI, no database)."""
    return {"skills": skill_catalog()}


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
    return {
        "import_id": pending["id"],
        "filename": pending["filename"],
        "created_at": pending["created_at"],
        **import_changes(pending["extracted"]),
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

    try:
        applied = apply_import(
            pending["resume_text"],
            pending["extracted"],
            decision.accept_fields,
            [item.model_dump() for item in decision.accept_skills],
            expected_version=expected_version,
        )
    except ProfileVersionConflict:
        raise profile_changed_elsewhere()

    resolve_resume_import(import_id, "applied", now_utc())

    return {
        "message": "New resume saved. Only the changes you chose were applied.",
        "applied_fields": applied,
        "profile": public_profile(load_candidate_profile()),
    }


@app.post("/profile/resume-import/{import_id}/discard")
def discard_resume_import(import_id: int):
    """Keep the current resume and profile exactly as they are."""
    require_pending_import(import_id)
    resolve_resume_import(import_id, "discarded", now_utc())

    return {
        "message": "The new resume was discarded. Nothing was changed.",
    }


@app.post("/profile")
def create_profile(profile: Profile):
    return {
        "message": "Profile received successfully",
        "profile": profile,
    }


@app.post("/match-job")
def match_job(request: MatchRequest):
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

    return {
        "application_id": application_id,
        "discovered_job_id": job["id"],
        "job": describe_job(job, **current_analysis_context()),
    }


@app.post("/applications/{application_id}/generate-materials")
def generate_application_materials_endpoint(application_id: int):
    application = require_application(application_id)
    saved_profile = require_candidate_profile()

    materials = require_usable_ai_result(
        generate_application_materials(
            resume_text=resume_text_for_ai(saved_profile),
            job_title=application["title"],
            company=application["company"],
            job_description=application["description"],
        )
    )

    # e.g. sign the cover letter with the saved name - done here,
    # after the AI call, so the AI never saw it.
    materials = restore_personal_details(materials, saved_profile)

    return {
        "message": "Application materials generated successfully",
        "application_id": application_id,
        "title": application["title"],
        "company": application["company"],
        "materials": materials,
    }



@app.post("/applications/{application_id}/interview-prep")
def generate_interview_prep(application_id: int):
    application = require_application(application_id)
    saved_resume_text = require_resume_text_for_ai()

    preparation = require_usable_ai_result(
        generate_interview_preparation(
            resume_text=saved_resume_text,
            job_title=application["title"],
            company=application["company"],
            job_description=application["description"],
        )
    )

    return {
        "message": "Interview preparation generated successfully",
        "application_id": application_id,
        "title": application["title"],
        "company": application["company"],
        "preparation": preparation,
    }



FORM_ASSISTANCE_STATUSES = NOT_SUBMITTED_STATUSES  # Saved, Preparing


@app.post("/applications/{application_id}/form-assistance")
def generate_form_assistance(application_id: int):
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

    saved_profile = require_candidate_profile()

    answers = require_usable_ai_result(
        generate_application_form_answers(
            resume_text=resume_text_for_ai(saved_profile),
            job_title=application["title"],
            company=application["company"],
            job_description=application["description"],
        )
    )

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
    deleted_rows = delete_application_from_db(
        application_id
    )

    if deleted_rows == 0:
        raise application_not_found(application_id)

    return {
        "message": "Application deleted",
        "application_id": application_id,
        "deleted_documents": documents,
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
    return {
        "profile": profile_fingerprint(load_candidate_profile()),
        "job": job_fingerprint(application),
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
            "outdated_reasons": outdated_reasons(version, fingerprints["profile"], fingerprints["job"]),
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
def generate_cover_letter_document(application_id: int, body: GenerateCoverLetter = Body(default=GenerateCoverLetter())):
    """
    Uses AI credits: one request, only when the user presses the button.
    The result is stored as a NEW version (cover letter and resume
    suggestions); earlier versions and the user's drafts are kept. If the
    AI fails, nothing is stored or changed.
    """
    application = require_application(application_id)
    require_preparation_open(application, "generate a cover letter")
    saved_profile = require_candidate_profile()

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
                resume_text=resume_text_for_ai(saved_profile),
                job_title=application["title"],
                company=application["company"],
                job_description=application["description"],
            )
        )
        # Contact details and the signature are filled in here, locally -
        # the AI only ever saw placeholders.
        materials = restore_personal_details(materials, saved_profile)

        letter_text = materials.get("cover_letter")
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

        fingerprints = {"profile": profile_fingerprint(saved_profile), "job": job_fingerprint(application)}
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
def get_discovered_jobs():
    context = current_analysis_context()
    jobs = [
        describe_job(job, **context)
        for job in get_discovered_jobs_from_db()
    ]

    return {
        "message": "Discovered jobs retrieved successfully",
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


@app.get("/discovered-jobs/{job_id}")
def get_discovered_job(job_id: int):
    """One job with its saved analysis. Never calls the AI."""
    require_discovered_job(job_id)

    return {
        "job": describe_saved_job(job_id),
    }



@app.post("/discovered-jobs/{job_id}/reanalyze")
def reanalyze_discovered_job(job_id: int, force: bool = False):
    job = require_discovered_job(job_id)
    profile = require_candidate_profile()

    context = analysis_context(profile)

    # The saved analysis already matches this resume, profile and job
    # description: return it instead of paying for the same AI call.
    if not force and is_current_analysis(
        job, **{k: v for k, v in context.items() if k != "preferences"}
    ):
        return {
            "message": (
                "This analysis is already up to date for your current "
                "resume, profile and this job description."
            ),
            "reused_saved_analysis": True,
            "job": describe_saved_job(job_id, context),
        }

    # A failed or empty AI answer raises 502 and does NOT touch the
    # job's saved analysis.
    analysis = require_usable_ai_result(
        analyze_resume_and_job(
            resume_text_for_ai(profile),
            job["description"],
        )
    )

    update_discovered_job_analysis(
        job_id=job_id,
        **analysis_columns(
            analysis,
            profile["resume_text"],
            job["description"],
            profile_hash=context["profile_hash"],
        ),
    )

    return {
        "message": "Job reanalyzed successfully",
        "reused_saved_analysis": False,
        "job": describe_saved_job(job_id, context),
    }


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

    try:
        resume_text = extract_text_from_pdf(
            file.file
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
            "image, export your resume from a word processor instead.",
            code="empty_resume",
        )

    extracted = extract_profile_from_resume(resume_text)

    # First resume: save it directly.
    if get_resume_profile_from_db() is None:
        save_first_resume(resume_text, extracted)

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
        apply_import(resume_text, extracted, [], [])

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
        resume_text, extracted, file.filename, now_utc(),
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


@app.post("/ai-match")
def ai_match(job: Job):
    saved_profile = require_candidate_profile()

    ai_analysis = require_usable_ai_result(
        analyze_resume_and_job(
            resume_text_for_ai(saved_profile),
            job.description,
        )
    )

    return {
        "message": (
            "AI job analysis completed successfully"
        ),
        "candidate": saved_profile["name"],
        "job_title": job.title,
        "company": job.company,
        "profile": public_profile(saved_profile),
        "ai_analysis": ai_analysis,
    }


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

@app.get("/jobs/discover-preview")
def discover_jobs_preview():
    jobs = get_sample_internships()

    return {
        "message": "Internship discovery preview completed",
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


@app.post("/jobs/discover-and-save")
def discover_and_save_jobs():
    saved_profile = require_candidate_profile()
    saved_resume_text = resume_text_for_ai(saved_profile)
    context = analysis_context(saved_profile)

    jobs = get_sample_internships()

    saved_jobs = []
    skipped_jobs = []

    for job in jobs:
        # Check duplicates BEFORE calling OpenAI (the saved job already
        # has its analysis).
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

        analysis = analyze_resume_and_job(
            saved_resume_text,
            job["description"],
        )

        if analysis.get("analysis_failed"):
            skipped_jobs.append({
                **job,
                "reason": "AI analysis failed - try again later",
            })

            continue

        match_score = analysis.get(
            "match_score",
            0,
        )

        if match_score >= 70:
            discovered_job_id = save_discovered_job_to_db(
                title=job["title"],
                company=job["company"],
                description=job["description"],
                location=job["location"],
                job_url=job["job_url"],
                source=job["source"],
                status="Discovered",
                **analysis_columns(
                    analysis,
                    saved_profile["resume_text"],
                    job["description"],
                    profile_hash=context["profile_hash"],
                ),
            )

            saved_jobs.append(
                describe_saved_job(discovered_job_id, context)
            )

        else:
            skipped_jobs.append({
                **job,
                "match_score": match_score,
                "reason": "Match score below 70",
            })

    return {
        "message": "Job discovery and saving completed",
        "candidate": saved_profile["name"],
        "saved_count": len(saved_jobs),
        "skipped_count": len(skipped_jobs),
        "saved_jobs": saved_jobs,
        "skipped_jobs": skipped_jobs,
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

    jobs = search_internships(
        keyword=search["keyword"],
        results_per_page=10,
        where=search["where"],
        extra_params=plan["params"],
    )

    preferences = {key: profile.get(key) for key in PREFERENCE_FIELDS}

    for job in jobs:
        job["preference_fit"] = preference_fit(job, preferences)
        job["posting_facts"] = posting_facts(job)

    return {
        "message": "Live internships retrieved successfully",
        "search": search,
        "notes": plan["notes"],
        "total_jobs": len(jobs),
        "jobs": jobs,
    }



@app.post("/jobs/live-discover-and-save")
def live_discover_and_save_jobs():
    saved_profile = require_candidate_profile()
    saved_resume_text = resume_text_for_ai(saved_profile)
    context = analysis_context(saved_profile)

    # Real jobs from Adzuna, searched with the candidate's preferences
    # (titles, locations, Full-time) - at most 4 searches, duplicates
    # across searches removed. See services/job_preferences.py.
    plan = search_plan_for(saved_profile)
    jobs = search_multiple_internship_categories(
        results_per_category=1,
        plan=plan,
    )

    saved_jobs = []
    skipped_jobs = []

    for job in jobs:

        # Check duplicate BEFORE calling OpenAI: the saved job keeps
        # its saved analysis, so no repeated AI call is needed.
        existing_job = find_discovered_job(
            job["title"],
            job["company"],
            job.get("location"),
        ) or find_discovered_job_by_url(job.get("job_url"))

        if existing_job is not None:
            reason = "Job already discovered"

            # The posting's text changed since it was saved: keep the
            # newer text; the saved analysis is then shown as possibly
            # outdated (no automatic, paid re-analysis).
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

            skipped_jobs.append({
                **job,
                "id": existing_job["id"],
                "reason": reason,
            })
            continue

        # No paid AI analysis for a posting that clearly conflicts with
        # the candidate's work-arrangement choice, or has no text.
        conflict = clear_conflict(job, saved_profile)

        if conflict:
            skipped_jobs.append({
                **job,
                "reason": f"Does not fit your preferences: {conflict}",
            })
            continue

        if not (job.get("description") or "").strip():
            skipped_jobs.append({
                **job,
                "reason": "The posting has no description to analyze",
            })
            continue

        # AI resume/job analysis
        analysis = analyze_resume_and_job(
            saved_resume_text,
            job["description"],
        )

        if analysis.get("analysis_failed"):
            skipped_jobs.append({
                **job,
                "reason": "AI analysis failed - try again later",
            })
            continue

        match_score = analysis.get(
            "match_score",
            0,
        )

        # 70-100 = Strong match
        if match_score >= 70:
            status = "Discovered"

        # 55-69 = Worth reviewing
        elif match_score >= 55:
            status = "Review"

        # Below 55 = Skip
        else:
            skipped_jobs.append({
                **job,
                "match_score": match_score,
                "reason": "Match score below review threshold",
            })
            continue

        # Save strong/review jobs WITH their complete analysis
        discovered_job_id = save_discovered_job_to_db(
            title=job["title"],
            company=job["company"],
            description=job["description"],
            location=job["location"],
            job_url=job["job_url"],
            source=job["source"],
            status=status,
            search_details=job.get("search_details"),
            **analysis_columns(
                analysis,
                saved_profile["resume_text"],
                job["description"],
                profile_hash=context["profile_hash"],
            ),
        )

        saved_jobs.append(
            describe_saved_job(discovered_job_id, context)
        )

    # Shown in the Skipped list: same read-only facts as live results
    # (no AI involved).
    preferences = {key: saved_profile.get(key) for key in PREFERENCE_FIELDS}

    for skipped in skipped_jobs:
        skipped["preference_fit"] = preference_fit(skipped, preferences)
        skipped["posting_facts"] = posting_facts(skipped)

    return {
        "message": "Live internship discovery completed",
        "candidate": saved_profile["name"],
        "search_plan": plan,
        "jobs_checked": len(jobs),
        "saved_count": len(saved_jobs),
        "skipped_count": len(skipped_jobs),
        "saved_jobs": saved_jobs,
        "skipped_jobs": skipped_jobs,
    }

# Statuses a discovered job gets once it is in Applications
# ("Applied" = moved by an older version).
MOVED_DISCOVERED_STATUSES = (SAVED, APPLIED)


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


@app.get("/dashboard")
def get_dashboard():
    summary = get_application_summary()
    upcoming_interviews = get_upcoming_interviews()
    discovered_jobs = get_discovered_jobs_from_db()
    applications = get_applications_from_db()

    available_jobs = [
        job
        for job in discovered_jobs
        if job["status"] in {
            "Discovered",
            "Review",
        }
    ]

    top_discovered_jobs = sorted(
        available_jobs,
        key=lambda job: (
            job["match_score"]
            if job["match_score"] is not None
            else 0
        ),
        reverse=True,
    )[:5]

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
        "recent_applications": recent_applications,
        "review_jobs_count": len(review_jobs),
        "offers_count": len(offers),
    }