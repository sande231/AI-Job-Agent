"""
Application materials (Phase 2D): what may be stored for an application,
and the checks every stored document goes through.

Rules:
- Only the document types in DOCUMENT_TYPES can be stored (allowlist).
- Professional answers only for the draftable form questions; the
  sensitive questions (work authorization, visa, demographics, salary,
  relocation, legal attestations) can never be stored - their answers
  stay in the browser's memory and are never sent to the backend.
- An answer that mentions a sensitive topic is refused, so private
  information is never kept as an ordinary professional draft.
- Only short fingerprints (hashes) of the profile and the job are kept
  with a version, to tell when a document may need review - never a
  copy of the profile, the resume or the AI request.
- The preparation checklist stores item states only ("done" /
  "not_applicable"), never the content of an answer.
"""

import hashlib
import json
import re
import unicodedata

from services.ai_candidate import ai_profile_fingerprint
from services.ai_service import (
    DRAFTABLE_FORM_FIELDS,
    SENSITIVE_FORM_FIELDS,
    USER_INPUT_REQUIRED,
    find_sensitive_mentions,
)


# doc_type -> (title, maximum length, needs a slot)
DOCUMENT_TYPES = {
    "cover_letter": {"title": "Cover letter", "max_length": 20000, "slots": None},
    "resume_suggestions": {"title": "Resume improvement suggestions", "max_length": 10000, "slots": None},
    "answer": {"title": None, "max_length": 5000, "slots": tuple(DRAFTABLE_FORM_FIELDS)},
}

ANSWER_TITLES = {
    "short_professional_summary": "Tell me about yourself",
    "why_this_role": "Why do you want this position?",
    "why_this_company": "Why this company?",
    "relevant_experience": "Relevant experience",
    "skills_to_highlight": "Technical skills",
    "projects_to_highlight": "Relevant projects",
    "strengths": "Strengths",
    "additional_information": "Additional information",
}

REVIEW_STATES = ("draft", "reviewed")
VERSION_SOURCES = ("ai", "user", "restored")

# The readiness checklist. Optional items may be marked not applicable
# and never count against the progress.
CHECKLIST_ITEMS = (
    {"id": "profile_reviewed", "label": "Profile information reviewed", "optional": False},
    {"id": "resume_reviewed", "label": "Resume reviewed", "optional": False},
    {"id": "requirements_reviewed", "label": "Job requirements reviewed", "optional": False},
    {"id": "cover_letter", "label": "Cover letter prepared", "optional": True},
    {"id": "answers_reviewed", "label": "AI-generated answers reviewed", "optional": True},
    {"id": "private_reviewed", "label": "Required private questions reviewed by you", "optional": True},
    {"id": "documents_reviewed", "label": "Supporting documents reviewed", "optional": True},
    {"id": "final_review", "label": "Final application review completed", "optional": False},
)
CHECKLIST_STATES = ("todo", "done", "not_applicable")

# Control characters other than tab / newline are removed from text.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class MaterialsValidationError(ValueError):
    """A document or checklist value that may not be stored."""

    def __init__(self, message, code="invalid_document", details=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details


def document_title(doc_type, slot):
    if doc_type == "answer":
        return ANSWER_TITLES.get(slot, slot)
    return DOCUMENT_TYPES[doc_type]["title"]


def validate_document_kind(doc_type, slot):
    """(doc_type, slot) normalized, or MaterialsValidationError."""
    if doc_type not in DOCUMENT_TYPES:
        raise MaterialsValidationError(
            "This kind of document cannot be stored.",
            code="unsupported_document_type",
        )

    slot = (slot or "").strip()
    allowed = DOCUMENT_TYPES[doc_type]["slots"]

    if allowed is None:
        if slot:
            raise MaterialsValidationError("This document type has no question.", code="unsupported_document_type")
        return doc_type, ""

    if slot in SENSITIVE_FORM_FIELDS:
        raise MaterialsValidationError(
            "Private questions (work authorization, visa, demographics, salary, "
            "relocation, legal attestations) are never stored. Keep your answer "
            "in the browser only.",
            code="private_field_rejected",
        )

    if slot not in allowed:
        raise MaterialsValidationError("Unknown application question.", code="unsupported_document_type")

    return doc_type, slot


def clean_content(doc_type, content):
    """Normalized text, or MaterialsValidationError (never echoes the text)."""
    if not isinstance(content, str):
        raise MaterialsValidationError("The document text is missing.")

    text = unicodedata.normalize("NFC", content).replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL.sub("", text).strip()

    if not text:
        raise MaterialsValidationError("The document is empty. Write something before saving.", code="empty_document")

    limit = DOCUMENT_TYPES[doc_type]["max_length"]

    if len(text) > limit:
        raise MaterialsValidationError(
            f"The document is too long ({len(text)} characters; at most {limit}).",
            code="document_too_long",
        )

    return text


def check_answer_is_professional(slot, text):
    """
    An answer may only be stored if it does not mention a sensitive topic
    and is not the USER INPUT REQUIRED marker.
    """
    if USER_INPUT_REQUIRED.lower() in text.lower():
        raise MaterialsValidationError(
            "This answer still says USER INPUT REQUIRED. Write the answer yourself before saving.",
            code="answer_incomplete",
        )

    warnings = find_sensitive_mentions({slot: text})

    if warnings:
        topics = sorted({warning["topic"] for warning in warnings})
        raise MaterialsValidationError(
            "This answer mentions " + ", ".join(topics) + ". Answers about private topics are not "
            "saved as professional drafts: remove that part, and answer it yourself on the "
            "employer's form.",
            code="sensitive_content",
            details={"topics": topics},
        )


def validate_document(doc_type, slot, content):
    doc_type, slot = validate_document_kind(doc_type, slot)
    text = clean_content(doc_type, content)

    if doc_type == "answer":
        check_answer_is_professional(slot, text)

    return doc_type, slot, text


def check_no_placeholders(content):
    """
    A document marked as reviewed must not still contain bracketed
    placeholders from an AI draft ("[your real result]", "[Company]").
    """
    from services.claim_guard import unresolved_placeholders

    found = unresolved_placeholders(content)
    if found:
        shown = ", ".join(found[:5]) + (" and more" if len(found) > 5 else "")
        raise MaterialsValidationError(
            f"Replace or remove the placeholders in square brackets first: {shown}. "
            "Then mark it as reviewed.",
            code="unresolved_placeholders",
            details=[{"field": "content", "placeholders": found}],
        )


def validate_review_state(value):
    if value not in REVIEW_STATES:
        raise MaterialsValidationError("Review state must be draft or reviewed.", code="invalid_review_state")
    return value


# ---------------------------------------------------------------- fingerprints

def _short_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def job_fingerprint(application):
    """Changes when the job's title, company or description changes."""
    parts = [
        re.sub(r"\s+", " ", str(application.get(key) or "")).strip()
        for key in ("title", "company", "description")
    ]
    return _short_hash("\n".join(parts))


def profile_fingerprint(profile):
    """
    Changes when anything a document is based on changes: the facts the
    AI sees, the resume text, or the contact details used in a letter.
    None when there is no profile.
    """
    if not profile:
        return None

    contact = {
        key: (profile.get(key) or "")
        for key in ("name", "email", "phone", "location", "linkedin_url", "github_url", "portfolio_url")
    }
    resume = re.sub(r"\s+", " ", profile.get("resume_text") or "").strip()

    return _short_hash(json.dumps({
        "facts": ai_profile_fingerprint(profile),
        "resume": hashlib.sha256(resume.encode("utf-8")).hexdigest(),
        "contact": contact,
    }, sort_keys=True))


def outdated_reasons(version, current_profile_fp, current_job_fp, current_privacy_fp=None):
    """
    Why a stored version may need review (unknown fingerprints are not
    flagged). Phase 3G.1: "privacy" - an AI version written before the
    candidate changed which skills are left out or which evidence is
    ignored.
    """
    reasons = []

    if version.get("profile_fingerprint") and current_profile_fp and version["profile_fingerprint"] != current_profile_fp:
        reasons.append("profile")

    if version.get("job_fingerprint") and current_job_fp and version["job_fingerprint"] != current_job_fp:
        reasons.append("job")

    if version.get("privacy_fingerprint") and current_privacy_fp and version["privacy_fingerprint"] != current_privacy_fp:
        reasons.append("privacy")

    return reasons


# ---------------------------------------------------------------- checklist

_CHECKLIST_BY_ID = {item["id"]: item for item in CHECKLIST_ITEMS}


def validate_checklist(values):
    """{item_id: state} with only known items and allowed states."""
    if not isinstance(values, dict):
        raise MaterialsValidationError("The checklist must be a set of items.", code="invalid_checklist")

    cleaned = {}

    for item_id, state in values.items():
        item = _CHECKLIST_BY_ID.get(item_id)

        if item is None:
            raise MaterialsValidationError("Unknown checklist item.", code="invalid_checklist")

        if state not in CHECKLIST_STATES:
            raise MaterialsValidationError("A checklist item can be to do, done or not applicable.", code="invalid_checklist")

        if state == "not_applicable" and not item["optional"]:
            raise MaterialsValidationError(
                f"'{item['label']}' is required and cannot be marked not applicable.",
                code="invalid_checklist",
            )

        if state != "todo":
            cleaned[item_id] = state

    return cleaned


def checklist_progress(values):
    """Preparation progress from the real item states (not submission!)."""
    values = values or {}
    counted = [item for item in CHECKLIST_ITEMS if values.get(item["id"]) != "not_applicable"]
    done = sum(1 for item in counted if values.get(item["id"]) == "done")
    total = len(counted)

    return {
        "done": done,
        "total": total,
        "percent": round(done * 100 / total) if total else 0,
    }
