"""
Phase 3G.1: one privacy preparation for every AI feature.

A skill the candidate leaves out of matching, and an evidence item they
mark "Ignore", must not reach any AI feature - not through the resume
text, the profile facts, the skill list, the headline, a summary draft or
a reused earlier answer - while the job posting may still name the skill
(that is the posting, not a claim about the candidate). Nothing may tell
the AI what was taken out. If the preparation cannot be guaranteed,
nothing is sent.

Markers (synthetic, unique): "Terraform" (a catalogue skill, left out of
matching), "Quoxel" (a skill the catalogue does not know, left out),
"Kotlin" in one project sentence (that evidence item ignored; Kotlin's
other evidence, the skills list, stays). Each appears in the resume's
skills, projects, experience, education and certifications, in the
headline, the career summary and the summary draft.

Read from the serialized HTTP body the installed OpenAI SDK hands to a
mock transport (nothing goes over the network), plus logs, error bodies,
stored output and the preview the page shows. Synthetic data only.
"""

import json
import logging
import threading

import httpx2
import pytest

from database import database
from database import interviews as interviews_db
from services import ai_candidate, ai_service, job_matching
from test_candidate_profile import upload, version_of
from test_phase3g_ai_spending import Transport, response_body
from test_profile_editing import put

RESUME = [
    "Sable Winterbourne",
    "sable.winterbourne@example.com | (555) 010-7788 | Hollowmere, Vexshire",
    "Education",
    "B.S. Computer Science, Brightwater Example University, Expected May 2028",
    "Coursework: Databases, Terraform infrastructure labs, Quoxel modeling",
    "Experience",
    "Lab Assistant, Quarrystone Example Labs, Jan 2026 - Present",
    "- Automated lab servers with Terraform and Python",
    "- Maintained the Quoxel pipeline for survey data",
    "Projects",
    "Orchard Ledger - Built an Android app in Kotlin that stores data in PostgreSQL",
    "Survey Board - Built a Flask dashboard in Python",
    "Certifications",
    "HashiCorp Terraform Associate (in progress)",
    "Skills",
    "Python, Flask, PostgreSQL, Terraform, Kotlin, Quoxel, Git",
]
POSTING = ("Requirements:\n- Python\n- PostgreSQL\nPreferred:\n- Terraform\n- Kotlin\n"
           "You will build internal tools for the research group.")
LEFT_OUT = ("Terraform", "Quoxel")
# Words that would tell the AI a choice was made (the fixed prompt rules
# say "Do not claim experience ..." - that is not about this candidate).
REVEALING = ("left out", "exclud", "ignored", "do not claim these skills", "removed them", "privacy choice")


def candidate_part(body, posting=POSTING):
    """The request with the job posting text taken out (the posting may name any skill)."""
    text = json.dumps(json.loads(body), ensure_ascii=False)
    return text.replace(json.dumps(posting, ensure_ascii=False)[1:-1], "")


@pytest.fixture
def wire(monkeypatch):
    """The real SDK client on a mock transport that keeps every serialized body."""
    def install(reply, mode="ok"):
        t = Transport(reply, mode)
        client = ai_service.build_client("sk-test-not-real-3g1", base_url="http://ai.invalid/v1",
                                         http_client=httpx2.Client(transport=httpx2.MockTransport(t.handler)))
        monkeypatch.setattr(ai_service, "_get_client", lambda: client)
        return t
    return install


@pytest.fixture
def person(client):
    job_matching.clear_caches()
    assert upload(client, RESUME).status_code == 200
    assert put(client, "summary", {"career_goal": "Infrastructure internship using Terraform and Quoxel."}).status_code == 200
    profile = client.get("/profile").json()
    assert put(client, "identity", {**{k: profile.get(k) for k in (
        "name", "preferred_name", "email", "phone", "city", "region", "country", "linkedin_url", "github_url",
        "portfolio_url", "website_url")}, "headline": "Student building Terraform and Quoxel tools"}).status_code == 200
    for skill in LEFT_OUT:
        response = client.post(f"/profile/matching/exclusions?expected_version={version_of(client)}",
                               json={"skill": skill, "action": "exclude"})
        assert response.status_code == 200, response.text
    kotlin = next(s for s in client.get("/profile/evidence").json()["skills"] if s["name"] == "Kotlin")
    project = next(item for item in kotlin["evidence"] if item["kind"] == "project")
    response = client.post(f"/profile/evidence/review?expected_version={version_of(client)}",
                           json={"item": project["id"], "decision": "ignored"})
    assert response.status_code == 200, response.text

    client.post("/applications", json={"title": "Research Tools Intern", "company": "Example Labs Co",
                                       "description": POSTING, "status": "Saved", "job_url": "https://jobs.example.org/r"})
    preparing = max(a["id"] for a in client.get("/applications").json()["applications"])
    client.post("/applications", json={"title": "Platform Intern", "company": "Contoso Example",
                                       "description": POSTING, "status": "Saved", "job_url": "https://jobs.example.org/p"})
    interviewing = max(a["id"] for a in client.get("/applications").json()["applications"])
    assert client.post(f"/applications/{interviewing}/mark-applied", json={"date_applied": "2026-12-01"}).status_code == 200
    response = client.post(f"/applications/{interviewing}/interviews", json={
        "scheduled_date": "2030-01-15", "scheduled_time": "10:00", "interview_type": "technical",
        "confirm_status_change": True})
    assert response.status_code == 201, response.text
    yield {"client": client, "preparing": preparing, "interviewing": interviewing,
           "round_id": response.json()["round"]["id"]}
    job_matching.clear_caches()


LETTER = {"cover_letter": "Dear team,\n\nI build tools in Python.\n\nSincerely,\n[Candidate Name]",
          "resume_suggestions": ["Lead with the survey dashboard."], "skills_to_emphasize": ["Python"]}
FORM = {"why_this_role": "I build tools in Python.", "why_this_company": "[Add something specific.]",
        "relevant_experience": "Lab Assistant.", "projects_to_highlight": ["Survey Board"],
        "skills_to_highlight": ["Python"], "short_professional_summary": "CS student.", "strengths": ["Careful"],
        "additional_information": ""}
QUESTIONS = {"questions": [{"category": "technical", "question": "How would you index a PostgreSQL table?",
                            "hint": "Think about reads.", "suggested_answer": "Add an index on the filtered column."}]}
THANKS = {"subject": "Thank you", "body": "Dear [Interviewer name],\n\nThank you.\n\nBest regards,\n[Candidate Name]"}
SUMMARY = {"summary": "Computer science student who builds tools in Python."}

FEATURES = {
    "cover_letter": (LETTER, lambda p: f"/applications/{p['preparing']}/documents/generate-cover-letter?confirm=true",
                     {"application_id": "preparing"}, {}),
    "materials": (LETTER, lambda p: f"/applications/{p['preparing']}/generate-materials?confirm=true",
                  {"application_id": "preparing"}, None),
    "form_answers": (FORM, lambda p: f"/applications/{p['preparing']}/form-assistance?confirm=true",
                     {"application_id": "preparing"}, None),
    "practice_questions": (QUESTIONS, lambda p: f"/applications/{p['interviewing']}/interview-questions/generate?confirm=true",
                           {"application_id": "interviewing", "round_id": "round_id"}, "round"),
    "thank_you": (THANKS, lambda p: f"/interviews/{p['round_id']}/thank-you/generate?confirm=true",
                  {"round_id": "round_id"}, None),
    "summary": (SUMMARY, lambda p: "/profile/summary/suggest", {}, "summary"),
}
DRAFT = "Draft: I automate servers with Terraform and Quoxel. I built an Android app in Kotlin that stores data in PostgreSQL."


def preview_body(feature, p):
    _, _, ids, extra = FEATURES[feature]
    body = {"feature": feature, **{key: p[value] for key, value in ids.items()}}
    if feature == "summary":
        body["text"] = DRAFT
    return body


def send(feature, p, consent="auto"):
    """The request the page sends after its dialog; consent='auto' asks the preview first."""
    client = p["client"]
    client.auto_consent = False
    _, path, _, extra = FEATURES[feature]
    if consent == "auto":
        consent = client.post("/ai/requests/preview", json=preview_body(feature, p)).json()["request"]["consent_key"]
    if feature == "summary":
        body = {"confirm": True, "text": DRAFT}
        if consent:
            body["consent"] = consent
        return client.post(path(p), json=body)
    url = path(p) + (f"&consent={consent}" if consent else "")
    json_body = {"round_id": p["round_id"]} if extra == "round" else ({} if extra == {} else None)
    return client.post(url, json=json_body)


# ---------------------------------------------------------------------------
# The preparation itself
# ---------------------------------------------------------------------------

def base_profile(**changes):
    profile = {"resume_text": "\n".join(RESUME[2:]), "skills": ["Python", "Terraform", "Kotlin", "Quoxel"],
               "skill_sources": {}, "evidence_review": {}, "matching_exclusions": []}
    profile.update(changes)
    return profile


def test_a_left_out_skill_is_removed_everywhere_with_its_aliases_and_nothing_else():
    profile = base_profile(matching_exclusions=["Java", "Postgres"],
                           resume_text="Skills: Java, JavaScript, postgres, PostgreSQL, Python\n"
                                       "- Built Java services and a JavaScript site on PostgreSQL",
                           skills=["Java", "JavaScript", "PostgreSQL", "Python"], headline="Java and JavaScript developer")
    prepared = ai_candidate.prepare_candidate(profile, draft="I like Java. I like JavaScript.")
    sent = prepared["text"] + prepared["draft"] + prepared["headline"]
    assert "JavaScript" in sent and "Python" in sent
    assert "Java " not in sent.replace("JavaScript", "") and "Java," not in sent and "Java." not in sent
    assert "postgres" not in sent.lower().replace("javascript", "")
    assert "Skills: JavaScript, Python" in prepared["text"]
    assert prepared["removed"]["skills_left_out"] == 2 and prepared["removed"]["excluded_mentions"] >= 6


def test_an_unknown_skill_is_removed_as_a_whole_phrase_only():
    profile = base_profile(matching_exclusions=["Quoxel"], resume_text="Skills: Quoxel, Quoxelator, Python")
    text = ai_candidate.prepare_candidate(profile)["text"]
    assert "Quoxelator" in text and "Quoxel," not in text and ", Quoxel" not in text


def test_lists_are_tidied_and_an_emptied_label_line_is_dropped():
    profile = base_profile(matching_exclusions=["Terraform", "Kotlin"],
                           resume_text="Tools: Terraform, Kotlin\nSkills: Python, Terraform and Git\n- Used Terraform.")
    text = ai_candidate.prepare_candidate(profile)["text"]
    assert "Tools:" not in text
    assert "Skills: Python and Git" in text
    assert ", ," not in text and "and and" not in text and "( )" not in text


def test_ignoring_one_item_removes_the_skill_from_that_sentence_only(client):
    assert upload(client, RESUME).status_code == 200
    kotlin = next(s for s in client.get("/profile/evidence").json()["skills"] if s["name"] == "Kotlin")
    project = next(item for item in kotlin["evidence"] if item["kind"] == "project")
    client.post(f"/profile/evidence/review?expected_version={version_of(client)}",
                json={"item": project["id"], "decision": "ignored"})
    from services.candidate_profile import load_candidate_profile

    prepared = ai_candidate.prepare_candidate(load_candidate_profile())
    assert "Built an Android app in Kotlin" not in prepared["text"]
    assert "Built an Android app in that stores data in PostgreSQL" in prepared["text"]  # the rest of the sentence stays
    assert "Terraform, Kotlin, Quoxel" in prepared["text"]  # Kotlin's other evidence (the skills list) stays
    assert prepared["removed"]["ignored_mentions"] >= 1 and prepared["removed"]["excluded_mentions"] == 0


def test_a_skill_inside_a_different_longer_skill_is_kept_and_documented():
    """Documented limit: "SQL Server" is its own catalogue skill, so leaving out SQL keeps it."""
    profile = base_profile(matching_exclusions=["SQL"], resume_text="Skills: SQL, Microsoft SQL Server, Python")
    text = ai_candidate.prepare_candidate(profile)["text"]
    assert "Microsoft SQL Server" in text and "SQL, " not in text


def test_when_the_result_cannot_be_verified_nothing_is_returned(monkeypatch):
    monkeypatch.setattr(ai_candidate, "_mark", lambda text, wanted, include_ambiguous=False, literal_names=(): (text, 0))
    with pytest.raises(ai_candidate.CandidatePreparationError):
        ai_candidate.prepare_candidate(base_profile(matching_exclusions=["Terraform"]))


def test_without_choices_the_text_is_unchanged_and_the_fingerprint_follows_the_choices():
    plain = ai_candidate.prepare_candidate(base_profile())
    assert plain["removed"] == {"excluded_mentions": 0, "ignored_mentions": 0, "skills_left_out": 0, "items_ignored": 0}
    assert "Terraform" in plain["text"]
    assert ai_candidate.privacy_fingerprint(base_profile()) != ai_candidate.privacy_fingerprint(
        base_profile(matching_exclusions=["Terraform"]))
    assert ai_candidate.privacy_fingerprint(base_profile(matching_exclusions=["terraform"])) == \
        ai_candidate.privacy_fingerprint(base_profile(matching_exclusions=["Terraform"]))


# ---------------------------------------------------------------------------
# Every feature, on the wire
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("feature", list(FEATURES))
def test_no_feature_sends_a_left_out_skill_or_ignored_evidence(feature, person, wire, caplog):
    caplog.set_level(logging.DEBUG)
    reply = FEATURES[feature][0]
    t = wire(reply)
    response = send(feature, person)
    assert response.status_code in (200, 201), response.text
    assert len(t.sent) == 1
    raw = json.dumps(t.sent[0], ensure_ascii=False)
    part = candidate_part(json.dumps(t.sent[0]))
    for marker in LEFT_OUT:
        assert marker not in part, f"{feature} sent {marker}"
    assert "Android app in Kotlin" not in raw, f"{feature} sent the ignored evidence"
    for word in REVEALING:
        assert word not in part.lower(), f"{feature} revealed a choice: {word!r}"
    for value in ("Sable", "Winterbourne", "example.com", "010-7788", "Hollowmere"):
        assert value not in raw, value
    if feature != "thank_you":
        assert "Python" in raw and "Survey Board" in raw  # the rest is still sent
        assert "Kotlin" in part  # Kotlin's other evidence (the skills list) is still sent
    logged = "\n".join(record.getMessage() for record in caplog.records)
    for marker in LEFT_OUT + ("Android app in Kotlin",):
        assert marker not in logged


@pytest.mark.parametrize("feature", ["cover_letter", "materials", "form_answers", "practice_questions"])
def test_the_job_posting_may_still_name_a_left_out_skill(feature, person, wire):
    t = wire(FEATURES[feature][0])
    assert send(feature, person).status_code in (200, 201)
    raw = json.dumps(t.sent[0], ensure_ascii=False)
    assert "- Terraform" in raw and "- Kotlin" in raw  # the posting, as written


@pytest.mark.parametrize("feature", list(FEATURES))
def test_the_preview_shows_counts_never_names_and_costs_nothing(feature, person, wire):
    t = wire(FEATURES[feature][0])
    response = person["client"].post("/ai/requests/preview", json=preview_body(feature, person))
    assert response.status_code == 200, response.text
    request = response.json()["request"]
    assert t.sent == []
    shown = json.dumps(request)
    for marker in LEFT_OUT + ("Kotlin",):
        assert marker not in shown
    assert request["requests"] == 1 and request["retried_automatically"] is False
    assert "not retried" in request["cost"] and "Cancel sends nothing" in request["cost"]
    if feature == "thank_you":
        assert request["privacy"] is None  # nothing from the resume or profile is sent
    else:
        assert request["privacy"]["skills_left_out"] == 2 and request["privacy"]["items_ignored"] == 1
        assert "not told what was taken out" in request["privacy"]["text"]
        assert any("Skills you left out" in line for line in request["never_sent"])
    assert request["storage"] and request["consent_key"]


def test_an_answer_naming_a_left_out_skill_is_not_stored_as_a_claim(person, wire):
    """A model that brings the skill back is treated like any unsupported claim: removed before storing."""
    # (The claim check knows hands-on verbs such as "built", "used" and
    # "deployed"; a sentence it does not recognise as a claim is not
    # caught - see docs/PHASE3G1_PRIVACY.md, limits.)
    t = wire({**LETTER, "cover_letter": "Dear team,\n\nI built lab automation with Terraform and Python.\n\n"
                                        "I build tools in Python.\n\nSincerely,\n[Candidate Name]"})
    response = send("cover_letter", person)
    assert response.status_code == 200, response.text
    assert len(t.sent) == 1
    letter = next(d for d in person["client"].get(f"/applications/{person['preparing']}/documents").json()["documents"]
                  if d["doc_type"] == "cover_letter")
    assert "Terraform" not in letter["current"]["content"]
    assert response.json()["warnings"]


@pytest.mark.parametrize("feature", list(FEATURES))
def test_if_privacy_cannot_be_guaranteed_nothing_is_sent(feature, person, wire, monkeypatch):
    import main

    def broken(*args, **kwargs):
        raise ai_candidate.CandidatePreparationError("test")
    monkeypatch.setattr(main, "prepare_candidate", broken)
    t = wire(FEATURES[feature][0])
    client = person["client"]
    client.auto_consent = False
    preview = client.post("/ai/requests/preview", json=preview_body(feature, person))
    response = send(feature, person, consent="stale-key")
    if feature == "thank_you":  # sends no candidate material at all
        assert preview.status_code == 200
    else:
        assert preview.status_code == 422 and preview.json()["error"]["code"] == "privacy_preparation_failed"
        assert response.status_code == 422 and response.json()["error"]["code"] == "privacy_preparation_failed"
        assert "nothing was sent" in response.json()["error"]["message"].lower()
        assert t.sent == []


# ---------------------------------------------------------------------------
# Consent freshness (Phase 3G.1, the writing features)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("feature", list(FEATURES))
def test_a_confirmed_request_without_the_dialog_key_sends_nothing(feature, person, wire):
    t = wire(FEATURES[feature][0])
    response = send(feature, person, consent=None)
    assert response.status_code == 400, response.text
    error = response.json()["error"]
    assert error["code"] == "consent_required" and error["details"][0]["request"]["consent_key"]
    assert t.sent == []


def exclude(client, skill):
    response = client.post(f"/profile/matching/exclusions?expected_version={version_of(client)}",
                           json={"skill": skill, "action": "exclude"})
    assert response.status_code == 200, response.text


@pytest.mark.parametrize("feature", [f for f in FEATURES if f != "thank_you"])
def test_a_privacy_change_after_the_preview_sends_nothing_and_asks_again(feature, person, wire):
    t = wire(FEATURES[feature][0])
    client = person["client"]
    client.auto_consent = False
    old = client.post("/ai/requests/preview", json=preview_body(feature, person)).json()["request"]["consent_key"]
    exclude(client, "Flask")
    response = send(feature, person, consent=old)
    assert response.status_code == 409, response.text
    error = response.json()["error"]
    assert error["code"] == "consent_outdated" and "Nothing was sent" in error["message"]
    assert error["details"][0]["request"]["consent_key"] != old
    assert error["details"][0]["request"]["privacy"]["skills_left_out"] == 3
    assert t.sent == []
    assert send(feature, person).status_code in (200, 201) and len(t.sent) == 1


def test_a_changed_round_type_after_the_preview_sends_nothing(person, wire):
    t = wire(THANKS)
    client = person["client"]
    client.auto_consent = False
    old = client.post("/ai/requests/preview", json=preview_body("thank_you", person)).json()["request"]["consent_key"]
    rounds = client.get(f"/applications/{person['interviewing']}/interview-prep").json()["rounds"]
    current = next(r for r in rounds if r["id"] == person["round_id"])
    assert client.put(f"/interviews/{person['round_id']}", json={"expected_revision": current["revision"],
                                                                  "interview_type": "behavioral"}).status_code == 200
    response = send("thank_you", person, consent=old)
    assert response.status_code == 409 and t.sent == []


def in_flight(t, call, action):
    t.release.clear()
    results = {}
    worker = threading.Thread(target=lambda: results.setdefault("r", call()))
    worker.start()
    assert t.arrived.wait(10)
    action()
    t.release.set()
    worker.join(10)
    return results["r"]


def stored(person):
    client = person["client"]
    documents = client.get(f"/applications/{person['preparing']}/documents").json()["documents"]
    questions = interviews_db.list_questions(person["interviewing"])
    return json.dumps(documents, sort_keys=True), len(questions)


@pytest.mark.parametrize("feature", ["cover_letter", "practice_questions", "materials", "form_answers", "summary"])
def test_a_late_answer_after_a_privacy_change_is_not_used_or_saved(feature, person, wire):
    t = wire(FEATURES[feature][0])
    client = person["client"]
    before = stored(person)
    key = client.post("/ai/requests/preview", json=preview_body(feature, person)).json()["request"]["consent_key"]
    response = in_flight(t, lambda: send(feature, person, consent=key), lambda: exclude(client, "Flask"))
    assert response.status_code == 409, response.text
    error = response.json()["error"]
    assert error["code"] == "ai_result_discarded"
    assert "may still count as used" in error["message"] and "free" not in error["message"].lower()
    assert len(t.sent) == 1
    assert stored(person) == before
    assert "suggestion" not in response.json() and "materials" not in response.json()


@pytest.mark.parametrize("feature", ["cover_letter", "practice_questions", "form_answers"])
def test_a_late_answer_after_the_application_was_deleted_is_not_saved(feature, person, wire):
    t = wire(FEATURES[feature][0])
    client = person["client"]
    key = client.post("/ai/requests/preview", json=preview_body(feature, person)).json()["request"]["consent_key"]
    target = person["interviewing"] if feature == "practice_questions" else person["preparing"]
    response = in_flight(t, lambda: send(feature, person, consent=key),
                         lambda: database.delete_application_from_db(target))
    assert response.status_code in (404, 409), response.text
    assert len(t.sent) == 1
    assert interviews_db.list_questions(person["interviewing"]) == [] or feature != "practice_questions"


def test_a_timeout_never_promises_the_request_was_free(person, wire):
    t = wire(LETTER, "timeout")
    response = send("cover_letter", person)
    assert response.status_code == 504
    message = response.json()["error"]["message"]
    assert "billed is unknown" in message and "free" not in message.lower()
    assert len(t.sent) == 1


# ---------------------------------------------------------------------------
# Saved AI content after the choices change
# ---------------------------------------------------------------------------

def test_a_saved_letter_is_flagged_after_a_privacy_change_and_nothing_is_deleted(person, wire):
    wire({**LETTER, "cover_letter": "Dear team,\n\nI build tools in Python.\n\nSincerely,\n[Candidate Name]"})
    assert send("cover_letter", person).status_code == 200
    client = person["client"]
    letter = next(d for d in client.get(f"/applications/{person['preparing']}/documents").json()["documents"]
                  if d["doc_type"] == "cover_letter")
    assert letter["current"]["outdated_reasons"] == []
    exclude(client, "Flask")
    letter = next(d for d in client.get(f"/applications/{person['preparing']}/documents").json()["documents"]
                  if d["doc_type"] == "cover_letter")
    assert "privacy" in letter["current"]["outdated_reasons"]
    assert letter["current"]["content"].startswith("Dear team")  # kept as it was


def test_saved_text_naming_a_skill_left_out_later_is_marked_for_review(person):
    client = person["client"]
    response = client.post(f"/applications/{person['preparing']}/documents", json={
        "doc_type": "answer", "slot": "why_this_role", "content": "I used Flask and Python.", "review_state": "draft"})
    assert response.status_code == 201, response.text
    exclude(client, "Flask")
    answer = next(d for d in client.get(f"/applications/{person['preparing']}/documents").json()["documents"]
                  if d["doc_type"] == "answer")
    assert answer["current"]["mentions_left_out_skills"] == ["Flask"]
    assert "privacy" not in answer["current"]["outdated_reasons"]  # the candidate's own text: not "AI outdated"
    assert answer["current"]["content"] == "I used Flask and Python."


def test_an_ai_practice_question_naming_a_left_out_skill_is_marked(person, wire):
    wire({"questions": [{"category": "technical", "question": "How did you structure your Flask routes?",
                         "hint": "Blueprints.", "suggested_answer": "I grouped routes by feature."}]})
    assert send("practice_questions", person).status_code == 200
    client = person["client"]
    exclude(client, "Flask")
    questions = client.get(f"/applications/{person['interviewing']}/interview-prep").json()["questions"]
    flagged = [q for q in questions if q["mentions_left_out_skills"]]
    assert flagged and flagged[0]["mentions_left_out_skills"] == ["Flask"]


def test_a_regenerated_summary_never_brings_back_a_left_out_skill_from_the_draft(person, wire):
    t = wire(SUMMARY)
    assert send("summary", person).status_code == 200
    sent = json.dumps(t.sent[0], ensure_ascii=False)
    assert "I automate servers with" in sent  # the draft is sent, without the skills
    for marker in LEFT_OUT:
        assert marker not in sent


def test_the_legacy_matcher_no_longer_points_to_a_retired_endpoint(client):
    response = client.post("/match-job", json={
        "profile": {"name": "Synthetic Candidate", "education": "", "career_goal": "", "skills": ["Python"]},
        "job": {"title": "Engineer", "company": "Example Co", "description": "Python"},
    })
    assert response.status_code == 200 and response.headers["Deprecation"] == "true"
    assert response.headers["Link"] == '</discovered-jobs>; rel="successor-version"'
    assert client.post("/ai-match?confirm=true", json={"title": "A", "company": "B", "description": "Python"}).status_code == 410
