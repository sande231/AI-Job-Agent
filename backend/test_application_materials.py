"""
Phase 2D: persistent application materials.

Synthetic data and a fake AI only; every test runs in its own temporary
database (see conftest.py) - the real database is never opened.
"""

import json
import sqlite3
import threading
from types import SimpleNamespace

import pytest

from database import database
from database import materials as materials_db
from services import ai_service
from services.application_materials import (
    CHECKLIST_ITEMS,
    MaterialsValidationError,
    checklist_progress,
    job_fingerprint,
    profile_fingerprint,
    validate_checklist,
    validate_document,
)
from services.ai_service import DRAFTABLE_FORM_FIELDS, SENSITIVE_FORM_FIELDS


PROFILE = {
    "name": "Jordan Sample",
    "email": "jordan.sample@example.org",
    "phone": "(410) 555-0142",
    "linkedin_url": "https://linkedin.com/in/jordan-sample-test",
    "github_url": None,
    "portfolio_url": None,
    "location": "Baltimore, MD",
    "education": "BS Computer Science",
    "skills": ["Python", "FastAPI"],
    "resume_text": "Jordan Sample\njordan.sample@example.org\nBuilt a FastAPI job tracker in Python.",
}

LETTER = (
    "Dear Hiring Manager,\n\nI am applying for the Backend Intern role. "
    "I built a FastAPI job tracker in Python.\n\nSincerely,\n[Candidate Name]"
)
GOOD_MATERIALS = {
    "cover_letter": LETTER,
    "resume_suggestions": ["Lead with the FastAPI project", "Add test coverage numbers"],
    "skills_to_emphasize": ["Python", "FastAPI"],
}


class FakeAI:
    def __init__(self, reply):
        self.reply = reply
        self.prompts = []
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.prompts.append(kwargs["input"])
        if isinstance(self.reply, Exception):
            raise self.reply
        if callable(self.reply):
            return SimpleNamespace(output_text=self.reply(), model="test-model")
        return SimpleNamespace(output_text=self.reply, model="test-model")


@pytest.fixture
def fake_ai(monkeypatch):
    def install(reply=GOOD_MATERIALS):
        ai = FakeAI(reply if isinstance(reply, (str, Exception)) or callable(reply) else json.dumps(reply))
        monkeypatch.setattr(ai_service, "_get_client", lambda: ai)
        return ai

    return install


@pytest.fixture
def profile(main_module, monkeypatch):
    current = dict(PROFILE)
    monkeypatch.setattr(main_module, "load_candidate_profile", lambda: dict(current))
    return current


def add_application(status="Saved", **changes):
    values = {
        "title": "Backend Intern",
        "company": "Example Tech",
        "description": "Python, FastAPI and SQL.",
        "status": status,
        "job_url": "https://example.org/jobs/1",
    }
    values.update(changes)
    return database.save_application_to_db(**values)


def create(client, app_id, **body):
    payload = {"doc_type": "cover_letter", "content": "Dear Hiring Manager, hello."}
    payload.update(body)
    return client.post(f"/applications/{app_id}/documents", json=payload)


def code(response):
    return response.json()["error"]["code"]


def details(response):
    return response.json()["error"].get("details")


def set_status(app_id, status):
    """Directly in the test database (the API requires Mark as Applied first)."""
    connection = sqlite3.connect(database.DATABASE_NAME)
    with connection:
        connection.execute("UPDATE applications SET status = ? WHERE id = ?", (status, app_id))
    connection.close()


def table_rows(table):
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        return connection.execute(f"SELECT * FROM {table}").fetchall()
    finally:
        connection.close()


# ---------------------------------------------------------------- validation

def test_only_allowlisted_document_types_are_accepted():
    for doc_type in ("cover_letter", "resume_suggestions"):
        assert validate_document(doc_type, "", "Text")[0] == doc_type
    for slot in DRAFTABLE_FORM_FIELDS:
        assert validate_document("answer", slot, "A professional answer.")[1] == slot
    for bad in ("resume", "private_answers", "notes", "", "COVER_LETTER"):
        with pytest.raises(MaterialsValidationError) as error:
            validate_document(bad, "", "Text")
        assert error.value.code == "unsupported_document_type"


@pytest.mark.parametrize("slot", SENSITIVE_FORM_FIELDS)
def test_private_questions_can_never_be_stored(client, slot):
    app_id = add_application()
    response = create(client, app_id, doc_type="answer", slot=slot, content="Some answer")
    assert response.status_code == 422
    assert code(response) == "private_field_rejected"
    assert table_rows("application_documents") == []
    assert table_rows("application_document_versions") == []


@pytest.mark.parametrize("field", ["work_authorization", "visa_sponsorship", "salary_expectations", "demographic_questions", "private_answers"])
def test_private_answer_fields_in_the_body_are_refused(client, field):
    app_id = add_application()
    response = create(client, app_id, **{field: "Yes"})
    assert response.status_code == 422
    # The value is never echoed back.
    assert "Yes" not in response.text
    assert table_rows("application_documents") == []


@pytest.mark.parametrize("text", [
    "I am authorized to work in the US and will not need visa sponsorship.",
    "My salary expectation is $40/hour.",
    "I am willing to relocate anywhere.",
])
def test_answers_mentioning_private_topics_are_refused(client, text):
    app_id = add_application()
    response = create(client, app_id, doc_type="answer", slot="additional_information", content=text)
    assert response.status_code == 422
    assert code(response) == "sensitive_content"
    assert text not in response.text
    assert table_rows("application_document_versions") == []


def test_an_answer_still_saying_user_input_required_is_refused(client):
    app_id = add_application()
    response = create(client, app_id, doc_type="answer", slot="why_this_role", content="USER INPUT REQUIRED")
    assert response.status_code == 422
    assert code(response) == "answer_incomplete"


def test_empty_and_oversized_documents_are_refused(client):
    app_id = add_application()
    assert code(create(client, app_id, content="   \n ")) == "empty_document"
    too_long = create(client, app_id, content="x" * 20001)
    assert too_long.status_code == 422
    assert code(too_long) == "document_too_long"


def test_control_characters_are_removed():
    assert validate_document("cover_letter", "", "Hi\x00 there\r\nBye\x07")[2] == "Hi there\nBye"


# ---------------------------------------------------------------- versions

def test_create_read_and_list(client, profile):
    app_id = add_application()
    created = create(client, app_id, content="Dear Hiring Manager, first.")
    assert created.status_code == 201
    document = created.json()
    assert document["title"] == "Cover letter"
    assert document["current_version"] == 1
    assert document["review_state"] == "draft"
    assert document["current"]["source"] == "user"
    assert document["current"]["outdated_reasons"] == []

    listing = client.get(f"/applications/{app_id}/documents").json()
    assert listing["editable"] is True
    assert [item["id"] for item in listing["documents"]] == [document["id"]]

    detail = client.get(f"/applications/{app_id}/documents/{document['id']}").json()
    assert [version["version"] for version in detail["versions"]] == [1]


def test_ai_original_is_kept_separate_from_the_users_edit(client, profile):
    app_id = add_application()
    document = create(
        client, app_id, doc_type="answer", slot="why_this_role",
        ai_original="I like backend work.", content="I enjoy building backend APIs with FastAPI.",
        review_state="reviewed",
    ).json()
    detail = client.get(f"/applications/{app_id}/documents/{document['id']}").json()
    assert [(v["version"], v["source"]) for v in detail["versions"]] == [(2, "user"), (1, "ai")]
    assert detail["versions"][1]["content"] == "I like backend work."
    assert detail["review_state"] == "reviewed"
    assert detail["title"] == "Why do you want this position?"


def test_a_sensitive_ai_original_is_not_kept(client, profile):
    app_id = add_application()
    document = create(
        client, app_id, doc_type="answer", slot="additional_information",
        ai_original="I do not need visa sponsorship.", content="I document and test my projects.",
    ).json()
    detail = client.get(f"/applications/{app_id}/documents/{document['id']}").json()
    assert [v["source"] for v in detail["versions"]] == ["user"]
    assert "visa" not in json.dumps(table_rows("application_document_versions"))


def test_draft_saves_update_the_users_version_and_new_version_adds_one(client, profile):
    app_id = add_application()
    document = create(client, app_id).json()
    url = f"/applications/{app_id}/documents/{document['id']}"

    saved = client.put(url, json={"expected_revision": 1, "content": "Dear Hiring Manager, edited."}).json()
    assert saved["current_version"] == 1, "Save draft updates the user's own draft"
    assert saved["revision"] == 2

    newer = client.put(url, json={"expected_revision": 2, "content": "Dear Hiring Manager, v2.", "new_version": True}).json()
    assert newer["current_version"] == 2
    assert [v["content"] for v in newer["versions"]] == ["Dear Hiring Manager, v2.", "Dear Hiring Manager, edited."]


def test_editing_an_ai_version_never_overwrites_it(client, profile, fake_ai):
    fake_ai()
    app_id = add_application()
    generated = client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={}).json()
    letter = next(d for d in generated["documents"] if d["doc_type"] == "cover_letter")
    assert letter["current"]["source"] == "ai"

    url = f"/applications/{app_id}/documents/{letter['id']}"
    edited = client.put(url, json={"expected_revision": letter["revision"], "content": "Dear Hiring Manager, my own words."}).json()
    assert [(v["version"], v["source"]) for v in edited["versions"]] == [(2, "user"), (1, "ai")]
    assert edited["versions"][1]["content"].startswith("Dear Hiring Manager,\n\nI am applying")


def test_restore_adds_a_version_and_keeps_history(client, profile):
    app_id = add_application()
    document = create(client, app_id, content="Dear Hiring Manager, original.").json()
    url = f"/applications/{app_id}/documents/{document['id']}"
    changed = client.put(url, json={"expected_revision": 1, "content": "Dear Hiring Manager, changed.", "new_version": True}).json()

    restored = client.post(f"{url}/restore", json={"version": 1, "expected_revision": changed["revision"]}).json()
    assert restored["current_version"] == 3
    assert restored["current"]["content"] == "Dear Hiring Manager, original."
    assert restored["current"]["source"] == "restored"
    assert restored["current"]["restored_from"] == 1
    assert restored["version_count"] == 3
    assert restored["review_state"] == "draft"

    missing = client.post(f"{url}/restore", json={"version": 99, "expected_revision": restored["revision"]})
    assert missing.status_code == 404


def test_review_state_can_be_set_and_editing_returns_to_draft(client, profile):
    app_id = add_application()
    document = create(client, app_id).json()
    url = f"/applications/{app_id}/documents/{document['id']}"
    reviewed = client.put(url, json={"expected_revision": 1, "review_state": "reviewed"}).json()
    assert reviewed["review_state"] == "reviewed"
    edited = client.put(url, json={"expected_revision": reviewed["revision"], "content": "Dear Hiring Manager, new."}).json()
    assert edited["review_state"] == "draft"
    bad = client.put(url, json={"expected_revision": edited["revision"], "review_state": "approved"})
    assert bad.status_code == 422


def test_two_tabs_cannot_silently_overwrite_each_other(client, profile):
    app_id = add_application()
    document = create(client, app_id).json()
    url = f"/applications/{app_id}/documents/{document['id']}"
    first = client.put(url, json={"expected_revision": 1, "content": "Dear Hiring Manager, tab one."})
    assert first.status_code == 200

    second = client.put(url, json={"expected_revision": 1, "content": "Dear Hiring Manager, tab two."})
    assert second.status_code == 409
    assert code(second) == "document_conflict"
    assert "tab two" not in second.text
    assert client.get(url).json()["current"]["content"] == "Dear Hiring Manager, tab one."


def test_a_second_document_of_the_same_kind_is_refused(client, profile):
    app_id = add_application()
    first = create(client, app_id).json()
    again = create(client, app_id)
    assert again.status_code == 409
    assert code(again) == "document_exists"
    assert details(again)["document_id"] == first["id"]


def test_documents_are_isolated_between_applications(client, profile):
    one, two = add_application(), add_application(title="Data Intern")
    document = create(client, one).json()

    assert client.get(f"/applications/{two}/documents").json()["documents"] == []
    assert client.get(f"/applications/{two}/documents/{document['id']}").status_code == 404
    assert client.put(f"/applications/{two}/documents/{document['id']}", json={"expected_revision": 1, "content": "Hijack"}).status_code == 404
    assert client.post(f"/applications/{two}/documents/{document['id']}/restore", json={"version": 1, "expected_revision": 1}).status_code == 404
    assert client.delete(f"/applications/{two}/documents/{document['id']}?confirm=true").status_code == 404
    assert client.get(f"/applications/{one}/documents/{document['id']}").json()["current"]["content"] == "Dear Hiring Manager, hello."

    # The same kind of document for another application is its own.
    assert create(client, two).status_code == 201


def test_unknown_application_is_404(client):
    assert client.get("/applications/999/documents").status_code == 404
    assert create(client, 999).status_code == 404
    assert client.get("/applications/999/preparation").status_code == 404


# ---------------------------------------------------------------- lifecycle

@pytest.mark.parametrize("status", ["Applied", "Interview", "Rejected", "Withdrawn", "Offer"])
def test_submitted_applications_keep_documents_viewable_but_not_editable(client, profile, status):
    app_id = add_application()
    document = create(client, app_id).json()
    set_status(app_id, status)

    listing = client.get(f"/applications/{app_id}/documents").json()
    assert listing["editable"] is False
    assert listing["documents"][0]["current"]["content"] == "Dear Hiring Manager, hello."

    url = f"/applications/{app_id}/documents/{document['id']}"
    for response in (
        client.put(url, json={"expected_revision": 1, "content": "Dear Hiring Manager, later."}),
        create(client, app_id, doc_type="resume_suggestions", content="Tip"),
        client.post(f"{url}/restore", json={"version": 1, "expected_revision": 1}),
        client.put(f"/applications/{app_id}/preparation", json={"expected_revision": 0, "checklist": {}}),
        client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={}),
    ):
        assert response.status_code == 409
        assert code(response) == "preparation_closed"


def test_materials_never_change_the_application(client, profile, fake_ai):
    fake_ai()
    app_id = add_application()
    before = dict(database.get_application_by_id(app_id))
    document = create(client, app_id).json()
    client.put(f"/applications/{app_id}/documents/{document['id']}", json={"expected_revision": 1, "review_state": "reviewed"})
    client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={})
    client.put(f"/applications/{app_id}/preparation", json={"expected_revision": 0, "checklist": {"final_review": "done"}})
    assert dict(database.get_application_by_id(app_id)) == before


# ---------------------------------------------------------------- delete

def test_deleting_a_document_needs_confirmation(client, profile):
    app_id = add_application()
    document = create(client, app_id).json()
    url = f"/applications/{app_id}/documents/{document['id']}"
    refused = client.delete(url)
    assert refused.status_code == 400
    assert code(refused) == "confirmation_required"
    assert client.get(url).status_code == 200

    assert client.delete(f"{url}?confirm=true").status_code == 200
    assert client.get(url).status_code == 404
    assert table_rows("application_document_versions") == []


def test_deleting_an_application_removes_only_its_materials(client, profile):
    keep, remove = add_application(), add_application(title="Remove me")
    create(client, keep)
    create(client, remove)
    client.put(f"/applications/{remove}/preparation", json={"expected_revision": 0, "checklist": {"resume_reviewed": "done"}})
    client.put(f"/applications/{keep}/preparation", json={"expected_revision": 0, "checklist": {"resume_reviewed": "done"}})

    response = client.delete(f"/applications/{remove}")
    assert response.status_code == 200
    assert response.json()["deleted_documents"] == 1
    assert [row[1] for row in table_rows("application_documents")] == [keep]
    assert len(table_rows("application_document_versions")) == 1
    assert [row[0] for row in table_rows("application_preparation")] == [keep]


def test_application_delete_is_atomic(client, profile, monkeypatch):
    app_id = add_application()
    create(client, app_id)

    def broken(connection, application_id):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(materials_db, "delete_materials_in", broken)
    with pytest.raises(sqlite3.OperationalError):
        database.delete_application_from_db(app_id)
    assert database.get_application_by_id(app_id) is not None
    assert len(table_rows("application_documents")) == 1


# ---------------------------------------------------------------- generation

def test_generation_stores_new_versions_with_local_contact_details(client, profile, fake_ai):
    ai = fake_ai()
    app_id = add_application()
    response = client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={})
    assert response.status_code == 200
    body = response.json()
    by_type = {d["doc_type"]: d for d in body["documents"]}
    assert set(by_type) == {"cover_letter", "resume_suggestions"}
    assert by_type["cover_letter"]["current"]["content"].endswith("Sincerely,\nJordan Sample")
    assert by_type["resume_suggestions"]["current"]["content"] == "Lead with the FastAPI project\nAdd test coverage numbers"
    assert body["skills_to_emphasize"] == ["Python", "FastAPI"]
    assert len(ai.prompts) == 1
    prompt = json.dumps(ai.prompts)
    for private in (PROFILE["email"], PROFILE["phone"], "linkedin.com/in/jordan-sample-test"):
        assert private not in prompt

    # A second generation adds a version; the first stays.
    again = client.post(
        f"/applications/{app_id}/documents/generate-cover-letter?confirm=true",
        json={"expected_revision": by_type["cover_letter"]["revision"]},
    ).json()
    letter = next(d for d in again["documents"] if d["doc_type"] == "cover_letter")
    assert letter["current_version"] == 2
    assert len(client.get(f"/applications/{app_id}/documents/{letter['id']}").json()["versions"]) == 2


def test_raw_ai_payload_is_not_stored(client, profile, fake_ai):
    fake_ai({**GOOD_MATERIALS, "debug": "SECRET-RAW-FIELD"})
    app_id = add_application()
    client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={})
    stored = json.dumps([table_rows(t) for t in ("application_documents", "application_document_versions", "application_preparation")])
    assert "SECRET-RAW-FIELD" not in stored
    assert "skills_to_emphasize" not in stored
    assert PROFILE["resume_text"] not in stored


@pytest.mark.parametrize("reply", ["not json", json.dumps({"cover_letter": ""}), json.dumps({}), RuntimeError("boom")])
def test_failed_generation_keeps_everything_as_it_was(client, profile, fake_ai, reply):
    app_id = add_application()
    document = create(client, app_id, content="Dear Hiring Manager, my draft.").json()
    fake_ai(reply)
    response = client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={"expected_revision": document["revision"]})
    assert response.status_code in (502, 500)
    assert "boom" not in response.text
    detail = client.get(f"/applications/{app_id}/documents/{document['id']}").json()
    assert detail["current"]["content"] == "Dear Hiring Manager, my draft."
    assert detail["version_count"] == 1
    assert detail["revision"] == document["revision"]


def test_generation_from_a_stale_tab_is_refused_before_the_ai_is_called(client, profile, fake_ai):
    ai = fake_ai()
    app_id = add_application()
    document = create(client, app_id).json()
    client.put(f"/applications/{app_id}/documents/{document['id']}", json={"expected_revision": 1, "content": "Dear Hiring Manager, newer."})
    response = client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={"expected_revision": 1})
    assert response.status_code == 409
    assert ai.prompts == []


def test_duplicate_generation_is_refused_while_one_is_running(client, profile, fake_ai):
    started, release = threading.Event(), threading.Event()

    def slow():
        started.set()
        release.wait(5)
        return json.dumps(GOOD_MATERIALS)

    ai = fake_ai(slow)
    app_id = add_application()
    results = {}
    worker = threading.Thread(target=lambda: results.setdefault("first", client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={})))
    worker.start()
    assert started.wait(5)
    second = client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={})
    release.set()
    worker.join(5)

    assert second.status_code == 409
    assert code(second) == "generation_in_progress"
    assert results["first"].status_code == 200
    assert len(ai.prompts) == 1
    # The lock is released afterwards.
    assert client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={}).status_code == 200


def test_generation_needs_a_resume_and_makes_no_ai_call_without_one(client, main_module, monkeypatch, fake_ai):
    ai = fake_ai()
    monkeypatch.setattr(main_module, "load_candidate_profile", lambda: None)
    app_id = add_application()
    response = client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={})
    assert response.status_code == 400
    assert ai.prompts == []


def test_reading_and_saving_never_call_the_ai(client, profile, fake_ai):
    ai = fake_ai()
    app_id = add_application()
    document = create(client, app_id).json()
    client.get(f"/applications/{app_id}/documents")
    client.get(f"/applications/{app_id}/documents/{document['id']}")
    client.put(f"/applications/{app_id}/documents/{document['id']}", json={"expected_revision": 1, "content": "Dear Hiring Manager, x."})
    client.get(f"/applications/{app_id}/preparation")
    assert ai.prompts == []


# ---------------------------------------------------------------- outdated

def test_documents_are_flagged_when_the_profile_or_job_changes(client, profile):
    app_id = add_application()
    document = create(client, app_id).json()
    url = f"/applications/{app_id}/documents/{document['id']}"
    assert client.get(url).json()["current"]["outdated_reasons"] == []

    profile["phone"] = "(410) 555-0000"
    assert client.get(url).json()["current"]["outdated_reasons"] == ["profile"]

    connection = sqlite3.connect(database.DATABASE_NAME)
    with connection:
        connection.execute("UPDATE applications SET description = ? WHERE id = ?", ("Go and Kubernetes.", app_id))
    connection.close()
    assert client.get(url).json()["current"]["outdated_reasons"] == ["profile", "job"]
    # Flagged, never changed.
    assert client.get(url).json()["current"]["content"] == "Dear Hiring Manager, hello."


def test_fingerprints_are_short_hashes_not_copies():
    fp = profile_fingerprint(PROFILE)
    assert len(fp) == 16 and PROFILE["name"] not in fp
    assert profile_fingerprint(None) is None
    assert job_fingerprint({"title": "A", "company": "B", "description": "C  D"}) == job_fingerprint({"title": "A", "company": "B", "description": "C D"})


# ---------------------------------------------------------------- checklist

def test_checklist_values_are_validated():
    assert validate_checklist({"resume_reviewed": "done", "cover_letter": "not_applicable", "final_review": "todo"}) == {
        "resume_reviewed": "done", "cover_letter": "not_applicable",
    }
    for bad in ({"unknown": "done"}, {"resume_reviewed": "yes"}, {"final_review": "not_applicable"}, ["done"]):
        with pytest.raises(MaterialsValidationError):
            validate_checklist(bad)


def test_progress_comes_from_real_items_and_ignores_not_applicable():
    assert checklist_progress({}) == {"done": 0, "total": len(CHECKLIST_ITEMS), "percent": 0}
    optional = [item["id"] for item in CHECKLIST_ITEMS if item["optional"]]
    required = [item["id"] for item in CHECKLIST_ITEMS if not item["optional"]]
    values = {**{item: "not_applicable" for item in optional}, **{item: "done" for item in required}}
    assert checklist_progress(values) == {"done": len(required), "total": len(required), "percent": 100}


def test_checklist_is_stored_with_conflict_detection(client, profile):
    app_id = add_application()
    url = f"/applications/{app_id}/preparation"
    empty = client.get(url).json()
    assert empty["revision"] == 0 and empty["checklist"] == {}
    assert [item["id"] for item in empty["items"]] == [item["id"] for item in CHECKLIST_ITEMS]

    saved = client.put(url, json={"expected_revision": 0, "checklist": {"resume_reviewed": "done", "cover_letter": "not_applicable"}}).json()
    assert saved["revision"] == 1
    assert saved["progress"]["total"] == len(CHECKLIST_ITEMS) - 1

    stale = client.put(url, json={"expected_revision": 0, "checklist": {}})
    assert stale.status_code == 409
    assert code(stale) == "checklist_conflict"

    assert client.put(url, json={"expected_revision": 1, "checklist": {"bogus": "done"}}).status_code == 422
    assert client.put(url, json={"expected_revision": 1, "checklist": {}, "work_authorization": "yes"}).status_code == 422
    # Only item states are stored, never answer text.
    assert json.loads(table_rows("application_preparation")[0][1]) == {"cover_letter": "not_applicable", "resume_reviewed": "done"}


# ---------------------------------------------------------------- restart / migration

def test_materials_survive_a_backend_restart(client, profile, main_module):
    import importlib

    app_id = add_application()
    document = create(client, app_id).json()
    client.put(f"/applications/{app_id}/preparation", json={"expected_revision": 0, "checklist": {"resume_reviewed": "done"}})

    importlib.reload(materials_db)  # fresh module state, same database file
    main_module.materials_db = materials_db
    materials_db.create_application_materials_tables()  # what startup does: idempotent

    assert client.get(f"/applications/{app_id}/documents/{document['id']}").json()["current"]["content"] == "Dear Hiring Manager, hello."
    assert client.get(f"/applications/{app_id}/preparation").json()["checklist"] == {"resume_reviewed": "done"}


def test_old_databases_are_upgraded_without_changing_existing_rows(tmp_path, monkeypatch):
    """A pre-Phase-2D database: new tables are added, nothing else changes."""
    monkeypatch.chdir(tmp_path)
    database.create_database()
    database.create_resume_profile_table()
    database.create_discovered_jobs_table()
    app_id = add_application()

    def dump():
        connection = sqlite3.connect(database.DATABASE_NAME)
        try:
            return [line for line in connection.iterdump() if "application_doc" not in line and "application_preparation" not in line]
        finally:
            connection.close()

    before = dump()
    materials_db.create_application_materials_tables()
    materials_db.create_application_materials_tables()  # twice: idempotent
    assert dump() == before

    connection = sqlite3.connect(database.DATABASE_NAME)
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    connection.close()
    assert {"application_documents", "application_document_versions", "application_preparation"} <= tables
    assert database.get_application_by_id(app_id) is not None


def test_deleting_an_application_works_on_a_database_without_material_tables(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    database.create_database()
    app_id = add_application()
    assert database.delete_application_from_db(app_id) == 1


# ---------------------------------------------------------
# Phase 2G: AI materials never keep invented personal claims
# ---------------------------------------------------------

INVENTED_LETTER = (
    "Dear Hiring Manager,\n\nI am applying for the Backend Intern role at Example Tech. "
    "I built a FastAPI job tracker in Python. It cut response times by 60% for 3,000 users. "
    "During my internship at Initech I led a team of five engineers.\n\nSincerely,\n[Candidate Name]"
)


def test_cover_letter_drops_invented_claims_and_keeps_real_ones(client, profile, fake_ai):
    fake_ai({**GOOD_MATERIALS, "cover_letter": INVENTED_LETTER, "resume_suggestions": ["Lead with the FastAPI project", "Say you increased revenue by 20%"]})
    app_id = add_application()
    response = client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={})
    assert response.status_code == 200
    body = response.json()
    letter = next(d for d in body["documents"] if d["doc_type"] == "cover_letter")["current"]["content"]

    assert "I am applying for the Backend Intern role at Example Tech." in letter  # the target may be named
    assert "I built a FastAPI job tracker in Python." in letter  # a real fact
    for invented in ("60%", "3,000", "Initech", "led a team", "cut response times"):
        assert invented not in letter, invented
    assert letter.endswith("Jordan Sample")  # signature filled in locally

    suggestions = next(d for d in body["documents"] if d["doc_type"] == "resume_suggestions")["current"]["content"]
    assert "FastAPI project" in suggestions and "20%" not in suggestions

    warning = body["warnings"][0]
    assert warning["kind"] == "claim_removed" and warning["removed"] == 3
    assert "It cut response times by 60% for 3,000 users." in warning["sentences"]


def test_cover_letter_of_only_invented_claims_is_not_stored(client, profile, fake_ai):
    fake_ai({**GOOD_MATERIALS, "cover_letter": "I worked at Initech for five years and saved $2M."})
    app_id = add_application()
    response = client.post(f"/applications/{app_id}/documents/generate-cover-letter?confirm=true", json={})
    assert response.status_code == 502
    assert code(response) == "ai_claims_unsupported"
    assert table_rows("application_documents") == []


def test_claimed_job_title_and_target_company_as_past_employer_are_removed():
    from services.claim_guard import guard_personal_claims

    text, removed = guard_personal_claims(
        "I worked at Example Tech as a Backend Intern last year. I am excited about the Backend Intern role at Example Tech.",
        "Built a FastAPI job tracker in Python.",
        "Backend Intern\nExample Tech\nPython, FastAPI and SQL.",
    )
    assert text == "I am excited about the Backend Intern role at Example Tech."
    assert removed[0]["kinds"][:2] == ["organization", "title"]


def test_a_document_with_placeholders_cannot_be_marked_reviewed(client, profile):
    app_id = add_application()
    response = create(client, app_id, content="Dear [Hiring Manager], I cut costs by [your real result].", review_state="reviewed")
    assert response.status_code == 422
    assert code(response) == "unresolved_placeholders"
    assert details(response)[0]["placeholders"] == ["[Hiring Manager]", "[your real result]"]

    draft = create(client, app_id, content="Dear [Hiring Manager], hello.").json()  # a draft may keep them
    url = f"/applications/{app_id}/documents/{draft['id']}"
    refused = client.put(url, json={"expected_revision": draft["revision"], "review_state": "reviewed"})
    assert code(refused) == "unresolved_placeholders"
    assert client.get(url).json()["review_state"] == "draft"

    fixed = client.put(url, json={"expected_revision": draft["revision"], "content": "Dear Ms. Lee, hello.", "review_state": "reviewed"})
    assert fixed.status_code == 200 and fixed.json()["review_state"] == "reviewed"
