"""
Phase 3G: no unintended AI spending, tested at the HTTP transport boundary.

Every AI feature runs through the INSTALLED OpenAI SDK with a mock HTTP
transport (httpx2.MockTransport) that counts what would have gone over
the network. Nothing leaves the machine: the transport answers locally,
and the base URL is an .invalid host.

Checked here:
- an unconfirmed call to any paid endpoint (including the deprecated
  ones) sends nothing;
- one confirmed action sends at most ONE request, even on a timeout, a
  429, a 5xx or a malformed reply (the SDK default would send three);
- a timeout is 504 and says that billing may be unknown;
- a double click or a concurrent duplicate sends one request;
- a current saved insight is reused with zero sends; regenerating needs
  confirmation again; a failure keeps the earlier insight;
- a change of profile, exclusions, ignored evidence or job between the
  preview and the confirmation sends nothing and asks again;
- an answer that arrives after a removal or a change is not saved.
"""

import json
import threading

import httpx2
import pytest

from database import career_insights as insights_db
from database import database
from services import ai_service
from test_ai_privacy_matrix import (  # noqa: F401 (pytest fixture)
    ANALYSIS_REPLY, FORM_REPLY, INSIGHTS_REPLY, JOB, MATERIALS_REPLY, PREP_REPLY, QUESTIONS_REPLY, SUMMARY_REPLY,
    THANK_YOU_REPLY, candidate, saved_discover_job,
)
from test_candidate_profile import upload, version_of
from test_career_insights import GOOD, JOB_TEXT, save_job
from test_phase3e_api import RESUME


def response_body(text, model="mock-transport-model"):
    """The JSON the Responses API returns, with one output_text item."""
    return {"id": "resp_test", "object": "response", "created_at": 1, "model": model, "status": "completed",
            "output": [{"id": "msg_test", "type": "message", "role": "assistant", "status": "completed",
                        "content": [{"type": "output_text", "text": text, "annotations": []}]}],
            "parallel_tool_calls": True, "tool_choice": "auto", "tools": []}


class Transport:
    """Counts every HTTP request the SDK would send; answers per `mode`."""

    def __init__(self, reply, mode="ok"):
        self.reply = reply
        self.mode = mode
        self.sent = []
        self.arrived = threading.Event()
        self.release = threading.Event()
        self.release.set()

    def handler(self, request):
        self.sent.append(json.loads(request.content or b"{}"))
        self.arrived.set()
        assert self.release.wait(10), "test never released the request"
        if self.mode == "timeout":
            raise httpx2.ReadTimeout("mock timeout", request=request)
        if self.mode == "429":
            return httpx2.Response(429, json={"error": {"message": "slow down", "type": "requests",
                                                        "code": "rate_limit_exceeded"}})
        if self.mode == "quota":
            return httpx2.Response(429, json={"error": {"message": "no credits", "type": "insufficient_quota",
                                                        "code": "insufficient_quota"}})
        if self.mode == "500":
            return httpx2.Response(500, json={"error": {"message": "server", "type": "server_error"}})
        if self.mode == "malformed":
            return httpx2.Response(200, json=response_body("this is not json {"))
        text = self.reply if isinstance(self.reply, str) else json.dumps(self.reply)
        return httpx2.Response(200, json=response_body(text))


@pytest.fixture
def transport(monkeypatch):
    """The real SDK client from ai_service.build_client, on a mock transport."""
    holder = {"t": Transport({})}

    def install(reply, mode="ok"):
        t = Transport(reply, mode)
        client = ai_service.build_client("sk-test-not-real", base_url="http://ai.invalid/v1",
                                         http_client=httpx2.Client(transport=httpx2.MockTransport(t.handler)))
        monkeypatch.setattr(ai_service, "_get_client", lambda: client)
        holder["t"] = t
        return t

    return install


def confirmed_insights(client, job_id, force=False):
    key = client.get(f"/discovered-jobs/{job_id}/career-insights").json()["request"]["consent_key"]
    return client.post(f"/discovered-jobs/{job_id}/career-insights?confirm=true&consent={key}"
                       f"{'&force=true' if force else ''}")


def discover_job_id():
    return database.save_discovered_job_to_db(
        title=JOB["title"], company=JOB["company"], description="Requirements:\n- Python\n- SQL\nBuild weekly reports "
        "for the product team and present them every Monday to the analytics group.", location="Remote",
        job_url="https://jobs.example.com/spending-reanalyze", source="Synthetic")


# feature -> (reply, confirmed trigger, unconfirmed trigger)
FEATURES = {
    "profile summary": (SUMMARY_REPLY,
                        lambda c: c.client.post("/profile/summary/suggest", json={"confirm": True, "text": "Draft."}),
                        lambda c: c.client.post("/profile/summary/suggest", json={"text": "Draft."})),
    "cover letter (document)": (MATERIALS_REPLY,
                                lambda c: c.client.post(f"/applications/{c.preparing}/documents/generate-cover-letter"
                                                        "?confirm=true", json={}),
                                lambda c: c.client.post(f"/applications/{c.preparing}/documents/generate-cover-letter",
                                                        json={})),
    "cover letter and tips (drawer)": (MATERIALS_REPLY,
                                       lambda c: c.client.post(f"/applications/{c.preparing}/generate-materials?confirm=true"),
                                       lambda c: c.client.post(f"/applications/{c.preparing}/generate-materials")),
    "form answers": (FORM_REPLY,
                     lambda c: c.client.post(f"/applications/{c.preparing}/form-assistance?confirm=true"),
                     lambda c: c.client.post(f"/applications/{c.preparing}/form-assistance")),
    "practice questions": (QUESTIONS_REPLY,
                           lambda c: c.client.post(f"/applications/{c.interviewing}/interview-questions/generate"
                                                   "?confirm=true", json={"round_id": c.round_id}),
                           lambda c: c.client.post(f"/applications/{c.interviewing}/interview-questions/generate",
                                                   json={"round_id": c.round_id})),
    "thank-you note": (THANK_YOU_REPLY,
                       lambda c: c.client.post(f"/interviews/{c.round_id}/thank-you/generate?confirm=true"),
                       lambda c: c.client.post(f"/interviews/{c.round_id}/thank-you/generate")),
    "deprecated interview prep": (PREP_REPLY,
                                  lambda c: c.client.post(f"/applications/{c.interviewing}/interview-prep?confirm=true"),
                                  lambda c: c.client.post(f"/applications/{c.interviewing}/interview-prep")),
    "deprecated /ai-match": (ANALYSIS_REPLY,
                             lambda c: c.client.post("/ai-match?confirm=true", json=JOB),
                             lambda c: c.client.post("/ai-match", json=JOB)),
    "deprecated reanalyze": (ANALYSIS_REPLY,
                             lambda c: c.client.post(f"/discovered-jobs/{discover_job_id()}/reanalyze?confirm=true"),
                             lambda c: c.client.post(f"/discovered-jobs/{discover_job_id()}/reanalyze")),
    "AI career insights": (INSIGHTS_REPLY,
                           lambda c: confirmed_insights(c.client, saved_discover_job()),
                           lambda c: c.client.post(f"/discovered-jobs/{saved_discover_job()}/career-insights")),
}


# ---------------------------------------------------------------- configuration

def test_every_client_is_built_without_retries_and_with_a_bounded_timeout():
    client = ai_service.build_client("sk-test-not-real", base_url="http://ai.invalid/v1")
    assert client.max_retries == 0
    assert client.timeout.read <= 120 and client.timeout.connect == ai_service.AI_CONNECT_TIMEOUT_SECONDS
    assert set(ai_service.AI_TIMEOUT_SECONDS) == {
        "match_analysis", "application_materials", "interview_preparation", "form_answers", "interview_questions",
        "thank_you_note", "profile_summary", "career_insights"}
    assert max(ai_service.AI_TIMEOUT_SECONDS.values()) <= 120


def test_the_sdk_default_would_have_sent_three_requests(transport):
    """Why this matters: the same 429 with the SDK's default settings is sent three times."""
    from openai import OpenAI

    t = transport({}, "429")
    default = OpenAI(api_key="sk-test-not-real", base_url="http://ai.invalid/v1",
                     http_client=httpx2.Client(transport=httpx2.MockTransport(t.handler)))
    with pytest.raises(Exception):
        default.with_options(timeout=5).responses.create(model="gpt-5", input="x")
    assert len(t.sent) == 3
    t.sent.clear()
    with pytest.raises(Exception):
        ai_service.client_for("thank_you_note").responses.create(model="gpt-5", input="x")
    assert len(t.sent) == 1


# ---------------------------------------------------------------- consent

@pytest.mark.parametrize("feature", list(FEATURES))
def test_an_unconfirmed_call_sends_nothing(feature, candidate, transport):
    reply, _, unconfirmed = FEATURES[feature]
    t = transport(reply)
    response = unconfirmed(candidate)
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "confirmation_required"
    assert t.sent == []


def test_insights_confirmed_without_the_dialog_key_send_nothing(candidate, transport):
    t = transport(INSIGHTS_REPLY)
    job_id = saved_discover_job()
    response = candidate.client.post(f"/discovered-jobs/{job_id}/career-insights?confirm=true")
    assert response.status_code == 400 and response.json()["error"]["code"] == "consent_required"
    assert t.sent == []


# ---------------------------------------------------------------- one request per confirmed action

@pytest.mark.parametrize("feature", list(FEATURES))
def test_one_confirmed_action_sends_exactly_one_request(feature, candidate, transport):
    reply, confirmed, _ = FEATURES[feature]
    t = transport(reply)
    response = confirmed(candidate)
    assert response.status_code in (200, 201), response.text
    assert len(t.sent) == 1


FAILURES = {
    "timeout": (504, "ai_service_timeout"),
    "429": (503, "ai_service_busy"),
    "quota": (503, "ai_credits_exhausted"),
    "500": (502, "ai_service_error"),
    "malformed": (502, None),  # ai_response_invalid, or ai_response_unusable for insights
}


@pytest.mark.parametrize("mode", list(FAILURES))
@pytest.mark.parametrize("feature", list(FEATURES))
def test_a_failure_is_never_retried(feature, mode, candidate, transport):
    reply, confirmed, _ = FEATURES[feature]
    t = transport(reply, mode)
    response = confirmed(candidate)
    status, code = FAILURES[mode]
    assert response.status_code == status, response.text
    error = response.json()["error"]
    if code:
        assert error["code"] == code
    else:
        assert error["code"] in ("ai_response_invalid", "ai_response_unusable")
    assert len(t.sent) == 1, f"{feature} sent {len(t.sent)} requests on {mode}"
    assert "sk-test-not-real" not in response.text
    if mode == "timeout":
        assert "not retried" in error["message"] and "billed is unknown" in error["message"]


def test_a_failed_regeneration_keeps_the_earlier_insight(client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = save_job()
    t = transport(GOOD)
    assert confirmed_insights(client, job_id).status_code == 200
    before = client.get(f"/discovered-jobs/{job_id}/career-insights").json()["insight"]
    for mode in ("timeout", "500", "malformed"):
        t = transport(GOOD, mode)
        assert confirmed_insights(client, job_id, force=True).status_code >= 500
        assert len(t.sent) == 1
        assert client.get(f"/discovered-jobs/{job_id}/career-insights").json()["insight"] == before


def test_a_current_insight_is_reused_with_zero_sends_and_regeneration_asks_again(client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = save_job()
    t = transport(GOOD)
    assert confirmed_insights(client, job_id).status_code == 200
    again = confirmed_insights(client, job_id)
    assert again.json()["requests_made"] == 0 and len(t.sent) == 1
    # A regeneration without a fresh confirmation sends nothing.
    assert client.post(f"/discovered-jobs/{job_id}/career-insights?force=true").status_code == 400
    assert len(t.sent) == 1
    assert confirmed_insights(client, job_id, force=True).json()["requests_made"] == 1
    assert len(t.sent) == 2


# ---------------------------------------------------------------- double clicks and duplicates

def run_twice_while_the_first_waits(t, call):
    """Start `call` in a thread, hold its request at the transport, call it again, then release."""
    t.release.clear()
    results = {}
    worker = threading.Thread(target=lambda: results.setdefault("first", call()))
    worker.start()
    assert t.arrived.wait(10), "the first request never reached the transport"
    second = call()
    t.release.set()
    worker.join(10)
    return results["first"], second


LOCKED = ["cover letter (document)", "cover letter and tips (drawer)", "form answers", "practice questions",
          "thank-you note", "deprecated interview prep", "deprecated /ai-match", "profile summary"]


@pytest.mark.parametrize("feature", LOCKED)
def test_a_double_click_sends_one_request(feature, candidate, transport):
    reply, confirmed, _ = FEATURES[feature]
    t = transport(reply)
    first, second = run_twice_while_the_first_waits(t, lambda: confirmed(candidate))
    assert first.status_code in (200, 201), first.text
    assert second.status_code == 409, second.text
    assert len(t.sent) == 1


def test_a_double_click_on_insights_sends_one_request(client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = save_job()
    t = transport(GOOD)
    key = client.get(f"/discovered-jobs/{job_id}/career-insights").json()["request"]["consent_key"]
    call = lambda: client.post(f"/discovered-jobs/{job_id}/career-insights?confirm=true&consent={key}")  # noqa: E731
    first, second = run_twice_while_the_first_waits(t, call)
    assert first.status_code == 200 and second.status_code == 409
    assert second.json()["error"]["code"] == "insight_in_progress"
    assert len(t.sent) == 1


def test_a_double_click_on_the_old_analysis_sends_one_request(client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = discover_job_id()
    t = transport(ANALYSIS_REPLY)
    call = lambda: client.post(f"/discovered-jobs/{job_id}/reanalyze?confirm=true&force=true")  # noqa: E731
    first, second = run_twice_while_the_first_waits(t, call)
    assert first.status_code == 200 and second.status_code == 409
    assert len(t.sent) == 1


# ---------------------------------------------------------------- changes between preview, confirmation and answer

def exclude_python(client):
    response = client.post(f"/profile/matching/exclusions?expected_version={version_of(client)}",
                           json={"skill": "Python", "action": "exclude"})
    assert response.status_code == 200, response.text


def ignore_project_evidence(client):
    evidence = client.get("/profile/evidence").json()
    python = next(s for s in evidence["skills"] if s["name"] == "Python")
    item = next(i for i in python["evidence"] if i["kind"] == "project")
    response = client.post(f"/profile/evidence/review?expected_version={version_of(client)}",
                           json={"item": item["id"], "decision": "ignored"})
    assert response.status_code == 200, response.text


def edit_job(job_id):
    with database.get_connection() as connection:
        connection.execute("UPDATE discovered_jobs SET description = description || ? WHERE id = ?",
                           ("\nAlso: Kubernetes.", job_id))


def edit_skills(client):
    profile = client.get("/profile").json()
    skills = list(profile.get("skills") or []) + ["Kubernetes"]
    response = client.put(f"/profile/sections/skills?expected_version={version_of(client)}", json={"skills": skills})
    assert response.status_code == 200, response.text


CHANGES = {
    "excluded skill": lambda client, job_id: exclude_python(client),
    "ignored evidence": lambda client, job_id: ignore_project_evidence(client),
    "edited skills": lambda client, job_id: edit_skills(client),
    "edited job": lambda client, job_id: edit_job(job_id),
}


@pytest.mark.parametrize("change", list(CHANGES))
def test_a_change_after_the_preview_sends_nothing_and_asks_again(change, client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = save_job()
    t = transport(GOOD)
    shown = client.get(f"/discovered-jobs/{job_id}/career-insights").json()["request"]
    CHANGES[change](client, job_id)
    response = client.post(f"/discovered-jobs/{job_id}/career-insights?confirm=true&consent={shown['consent_key']}")
    assert response.status_code == 409, response.text
    error = response.json()["error"]
    assert error["code"] == "consent_outdated"
    # The fresh description comes back, for the dialog to show again.
    assert error["details"][0]["request"]["consent_key"] != shown["consent_key"]
    assert t.sent == []
    # Confirming the new description works and sends one request.
    assert confirmed_insights(client, job_id).status_code == 200 and len(t.sent) == 1


def mid_flight(client, transport_, job_id, action):
    """Confirm, hold the request at the transport, run `action`, then let the answer arrive."""
    key = client.get(f"/discovered-jobs/{job_id}/career-insights").json()["request"]["consent_key"]
    transport_.release.clear()
    results = {}
    worker = threading.Thread(target=lambda: results.setdefault(
        "r", client.post(f"/discovered-jobs/{job_id}/career-insights?confirm=true&consent={key}&force=true")))
    worker.start()
    assert transport_.arrived.wait(10)
    action()
    transport_.release.set()
    worker.join(10)
    return results["r"]


def test_a_late_answer_cannot_bring_back_a_removed_insight(client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = save_job()
    transport(GOOD)
    assert confirmed_insights(client, job_id).status_code == 200
    t = transport(GOOD)
    response = mid_flight(client, t, job_id,
                          lambda: client.delete(f"/discovered-jobs/{job_id}/career-insights").raise_for_status())
    assert response.status_code == 409 and response.json()["error"]["code"] == "insight_not_saved_changed"
    assert "may still count" in response.json()["error"]["message"]
    assert insights_db.get_for_job(job_id) is None
    assert len(t.sent) == 1


def test_a_late_answer_after_removing_all_insights_or_the_resume_is_not_saved(client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = save_job()
    t = transport(GOOD)
    response = mid_flight(client, t, job_id,
                          lambda: client.delete("/career-insights?confirm=true").raise_for_status())
    assert response.status_code == 409 and insights_db.get_for_job(job_id) is None
    t = transport(GOOD)
    response = mid_flight(client, t, job_id, lambda: client.post(
        f"/profile/resume/remove?confirm=true&expected_version={version_of(client)}").raise_for_status())
    assert response.status_code in (400, 409) and insights_db.get_for_job(job_id) is None


@pytest.mark.parametrize("change", list(CHANGES))
def test_a_late_answer_after_a_change_never_overwrites_newer_information(change, client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = save_job()
    t = transport(GOOD)
    response = mid_flight(client, t, job_id, lambda: CHANGES[change](client, job_id))
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "insight_not_saved_changed"
    assert insights_db.get_for_job(job_id) is None
    assert len(t.sent) == 1


def test_a_late_cover_letter_never_overwrites_an_edit_made_meanwhile(candidate, transport):
    c = candidate
    t = transport(MATERIALS_REPLY)
    assert c.client.post(f"/applications/{c.preparing}/documents/generate-cover-letter?confirm=true",
                         json={}).status_code == 200
    letter = next(d for d in c.client.get(f"/applications/{c.preparing}/documents").json()["documents"]
                  if d["doc_type"] == "cover_letter")
    t = transport(MATERIALS_REPLY)
    t.release.clear()
    results = {}
    worker = threading.Thread(target=lambda: results.setdefault("r", c.client.post(
        f"/applications/{c.preparing}/documents/generate-cover-letter?confirm=true",
        json={"expected_revision": letter["revision"]})))
    worker.start()
    assert t.arrived.wait(10)
    edited = c.client.put(f"/applications/{c.preparing}/documents/{letter['id']}",
                          json={"expected_revision": letter["revision"], "content": "My own words."})
    assert edited.status_code == 200, edited.text
    t.release.set()
    worker.join(10)
    assert results["r"].status_code == 409, results["r"].text
    now = c.client.get(f"/applications/{c.preparing}/documents/{letter['id']}").json()
    assert now["current"]["content"] == "My own words."
    assert len(t.sent) == 1
