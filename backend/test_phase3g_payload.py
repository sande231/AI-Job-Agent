"""
Phase 3G: what actually leaves the machine, read from the serialized HTTP
request body that the INSTALLED OpenAI SDK hands to its transport (a mock
httpx2 transport; nothing goes over the network, the base URL is .invalid).

- Every AI feature: none of the privacy matrix's synthetic sensitive
  values (planted in structured fields and in free text) is in the bytes
  sent, and the API key is only in the Authorization header.
- AI career insights: a skill left out of matching and an ignored
  evidence item are not credited to the candidate; names of projects,
  employers and schools and contact details are not sent; the same skill
  named by the PUBLIC posting is still in the posting text (a posting
  mention, not a claim about the candidate).
- The other writing features (Phase 3G.1): matching exclusions and
  ignored evidence are applied to them too (until 3G.1 they were not -
  the documented limit then).
- Logs, error responses, stored output and deletion carry no sensitive
  value and no rejected AI text; a deleted insight is overwritten in the
  database file (SQLite secure_delete).
"""

import json
import logging
from pathlib import Path

import httpx2
import pytest

from database import career_insights as insights_db
from database import database
from services import ai_service, career_insights, job_matching
from test_ai_privacy_matrix import FEATURES as MATRIX  # noqa: F401
from test_ai_privacy_matrix import NEVER_SENT, candidate, leaks  # noqa: F401 (pytest fixture)
from test_candidate_profile import upload, version_of
from test_phase3g_ai_spending import response_body


class Wire:
    """Keeps the exact bytes of every request body and the headers."""

    def __init__(self, reply, mode="ok"):
        self.reply, self.mode = reply, mode
        self.bodies, self.headers = [], []

    def handler(self, request):
        self.bodies.append(bytes(request.content))
        self.headers.append(dict(request.headers))
        if self.mode == "malformed":
            return httpx2.Response(200, json=response_body("not json { Marlow Fenwick"))
        if self.mode == "500":
            return httpx2.Response(500, json={"error": {"message": "upstream said Marlow Fenwick", "type": "server_error"}})
        text = self.reply if isinstance(self.reply, str) else json.dumps(self.reply)
        return httpx2.Response(200, json=response_body(text))


@pytest.fixture
def wire(monkeypatch):
    def install(reply, mode="ok"):
        w = Wire(reply, mode)
        # Phase 4A: configured the way the server is, with a fake key (test
        # processes no longer read backend/.env).
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real-3g")
        client = ai_service.build_client("sk-test-not-real-3g", base_url="http://ai.invalid/v1",
                                         http_client=httpx2.Client(transport=httpx2.MockTransport(w.handler)))
        monkeypatch.setattr(ai_service, "_get_client", lambda: client)
        return w

    return install


# ---------------------------------------------------------------------------
# Every feature: the serialized body
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("feature", list(MATRIX))
def test_the_serialized_request_body_carries_no_sensitive_value(feature, candidate, wire):
    reply, trigger = MATRIX[feature]
    w = wire(reply)
    response = trigger(candidate)
    assert response.status_code in (200, 201), response.text
    assert len(w.bodies) == 1
    raw = w.bodies[0].decode("utf-8")
    # The body as sent, and with JSON escapes undone (a value could hide behind \\u escapes).
    unescaped = json.dumps(json.loads(raw), ensure_ascii=False)
    assert leaks(raw) == [] and leaks(unescaped) == [], f"{feature} sent: {leaks(unescaped)}"
    assert "sk-test-not-real-3g" not in raw
    assert w.headers[0]["authorization"] == "Bearer sk-test-not-real-3g"


# ---------------------------------------------------------------------------
# AI career insights: exclusions, ignored evidence, names, posting mentions
# ---------------------------------------------------------------------------

RESUME_3G = [
    "Marlow Fenwick",
    "marlow.fenwick@example.com | (555) 010-3344 | Thistledown, Vexshire",
    "Education",
    "B.S. Computer Science, Brightwater Example University, Expected May 2028",
    "Projects",
    "Orchard Ledger - Built a Flask web app in Python that stores data in PostgreSQL",
    "Kestrel Tracker - Built a Rust command-line tool",
    "Experience",
    "Lab Assistant, Quarrystone Example Labs, Jan 2026 - Present",
    "- Wrote Scala scripts to clean survey data",
    "Skills",
    "Python, Flask, PostgreSQL, Scala, Rust, Git",
    "Work authorization: requires Bellwether visa sponsorship.",
]
POSTING_3G = ("Requirements:\n- Python\n- PostgreSQL\nPreferred:\n- Scala\n- Rust\n"
              "You will build internal tools for the research group.")
NEVER_IN_INSIGHTS = {
    "Marlow": "name", "Fenwick": "name", "example.com": "email", "010-3344": "phone", "Thistledown": "city",
    "Vexshire": "region", "Brightwater": "school", "Orchard Ledger": "project name",
    "Kestrel": "ignored project", "Quarrystone": "employer", "Bellwether": "work authorization",
    "survey data": "resume text",
}
ADVICE_MARKER = "Vermilion checklist"
REPLY_3G = {
    "role_overview": "The role builds internal tools for the research group.",
    "fit": [{"text": "Explain how you used it.", "requirement_ids": ["R1"], "fact_ids": ["P1"]}],
    "relevant": [], "requirements_to_review": [], "resume_emphasis": [], "interview_topics": [],
    "next_steps": [{"text": f"Make a {ADVICE_MARKER} of the posting's requirements."},
                   {"text": "Write to Marlow Fenwick about the research group."}],
}


@pytest.fixture
def prepared(client, monkeypatch):
    import main

    monkeypatch.setattr(main, "local_candidate",
                        lambda profile=None: job_matching.candidate_for(
                            profile if profile is not None else (main.load_candidate_profile() or {}), "2026-12-01"))
    job_matching.clear_caches()
    assert upload(client, RESUME_3G).status_code == 200
    job_id = database.save_discovered_job_to_db(
        title="Research Tools Intern", company="Example Labs Co", description=POSTING_3G, location="Remote",
        job_url="https://jobs.example.com/g3-payload", source="Synthetic")
    assert client.post(f"/profile/matching/exclusions?expected_version={version_of(client)}",
                       json={"skill": "Scala", "action": "exclude"}).status_code == 200
    rust = next(skill for skill in client.get("/profile/evidence").json()["skills"] if skill["name"] == "Rust")
    project = next(item for item in rust["evidence"] if item["kind"] == "project")
    assert client.post(f"/profile/evidence/review?expected_version={version_of(client)}",
                       json={"item": project["id"], "decision": "ignored"}).status_code == 200
    yield client, job_id
    job_matching.clear_caches()


def confirm(client, job_id):
    key = client.get(f"/discovered-jobs/{job_id}/career-insights").json()["request"]["consent_key"]
    return client.post(f"/discovered-jobs/{job_id}/career-insights?confirm=true&consent={key}")


def test_insights_send_facts_not_names_and_respect_exclusions_and_ignored_evidence(prepared, wire):
    client, job_id = prepared
    w = wire(REPLY_3G)
    assert confirm(client, job_id).status_code == 200
    [raw] = w.bodies
    body = json.loads(raw)
    sent = json.dumps(body, ensure_ascii=False)
    for value, label in NEVER_IN_INSIGHTS.items():
        assert value.lower() not in sent.lower(), label
    payload = sent_payload(body)
    credited = {name for fact in payload["candidate"]["facts"] for name in fact.get("skills") or []}
    # Scala (left out of matching) is never credited; Rust only as "listed only" (its project was ignored)...
    assert "Scala" not in credited
    for fact in payload["candidate"]["facts"]:
        if "Rust" in (fact.get("skills") or []):
            assert fact["type"] == "skill" and fact["support"].startswith("listed only")
    # ...but the public posting still names both (a posting mention, not a claim about the candidate),
    assert "- Scala" in payload["job"]["description"] and "- Rust" in payload["job"]["description"]
    # and the excluded skill's result never reveals the exclusion.
    results = {r["text"]: r["this_app_result"] for r in payload["job"]["requirements"]}
    assert results["Scala"] == "no evidence found"
    assert "left out" not in sent.lower() and "exclu" not in json.dumps(payload).lower()


def sent_payload(body):
    """The data object of the user message, exactly as serialized for the wire."""
    def texts(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, list):
            for item in value:
                yield from texts(item)
        elif isinstance(value, dict):
            for item in value.values():
                yield from texts(item)
    message = next(text for text in texts(body["input"]) if "untrusted data" in text)
    return json.loads(message[message.index("{"):])


def test_writing_features_apply_matching_exclusions_and_ignored_evidence(prepared, wire):
    """
    Phase 3G (the documented limit then): the writing features sent the
    excluded skill and the ignored project line. Phase 3G.1: the same
    privacy preparation applies to every AI feature, so neither is in the
    candidate part of the request; the posting still names both.
    """
    client, _ = prepared
    application = client.post("/applications", json={"company": "Example Labs Co", "title": "Research Tools Intern",
                                                      "status": "Preparing", "description": POSTING_3G})
    assert application.status_code in (200, 201), application.text
    [application_id] = [a["id"] for a in database.get_applications_from_db() if a["company"] == "Example Labs Co"]
    w = wire({"cover_letter": "Dear team, [Name]", "resume_suggestions": [], "talking_points": []})
    client.post(f"/applications/{application_id}/documents/generate-cover-letter?confirm=true", json={})
    assert len(w.bodies) == 1
    sent = json.dumps(json.loads(w.bodies[0]), ensure_ascii=False)
    prompt = json.loads(w.bodies[0])["input"]
    prompt = prompt if isinstance(prompt, str) else json.dumps(prompt, ensure_ascii=False)
    assert POSTING_3G in prompt  # the posting is sent as it is: it may name the excluded skill
    candidate_part = prompt.replace(POSTING_3G, "")
    # The excluded skill is nowhere in the candidate part; the ignored
    # project sentence no longer names Rust, while Rust's other evidence
    # (the skills list) is still sent.
    assert "Scala" not in candidate_part
    assert "Built a Rust" not in candidate_part and "Kestrel Tracker" in candidate_part
    assert "Rust" in candidate_part
    # Nothing tells the AI what was taken out.
    for word in ("left out", "exclud", "ignored", "Do not claim these skills"):
        assert word not in candidate_part, word
    # ...and never contact details or work authorization.
    for value in ("Marlow", "example.com", "010-3344", "Bellwether"):
        assert value not in sent, value


def test_insight_request_built_locally_separates_posting_mentions_from_candidate_facts(prepared):
    client, job_id = prepared
    view = client.get(f"/discovered-jobs/{job_id}/career-insights").json()
    assert view["request"]["consent_key"]
    import main

    job = database.get_discovered_job_by_id(job_id)
    candidate, _ = main.local_candidate()
    match = main.local_match_detail(job, main.local_candidate())
    request = career_insights.build_request(candidate, match, job_matching.job_for(job)[0], job)
    facts = request["payload"]["candidate"]["facts"]
    credited = {name for fact in facts for name in fact.get("skills") or []}
    assert "Scala" not in credited
    rust = [fact for fact in facts if "Rust" in (fact.get("skills") or [])]
    assert all(fact["type"] == "skill" and fact["support"].startswith("listed only") for fact in rust)
    assert "Scala" in request["payload"]["job"]["description"]
    results = {r["text"]: r["this_app_result"] for r in request["payload"]["job"]["requirements"]}
    assert results["Scala"] == "no evidence found"


def test_logs_errors_and_stored_output_hold_no_sensitive_value_or_rejected_text(prepared, wire, caplog):
    client, job_id = prepared
    caplog.set_level(logging.DEBUG)
    for mode in ("malformed", "500"):
        w = wire(REPLY_3G, mode)
        response = confirm(client, job_id)
        assert response.status_code in (502, 503), response.text
        error = json.dumps(response.json())
        assert "Marlow" not in error and "not json" not in error
        assert len(w.bodies) == 1
    wire(REPLY_3G)
    content = confirm(client, job_id).json()["insight"]["content"]
    # The next step naming the candidate was rejected for privacy; its words are not kept.
    assert any(item["reason"] == "privacy" for item in content["rejected"])
    stored = json.dumps(insights_db.get_for_job(job_id), ensure_ascii=False)
    for value in ("Marlow", "Fenwick", "example.com", "010-3344", "Bellwether", "Kestrel"):
        assert value not in stored, value
    assert all(item["excerpt"] == "" for item in content["rejected"])
    logged = "\n".join(record.getMessage() for record in caplog.records)
    for value in list(NEVER_IN_INSIGHTS) + [ADVICE_MARKER, "Explain how you used it"]:
        assert value not in logged, value


def test_a_deleted_insight_is_gone_from_the_api_and_from_the_database_file(prepared, wire):
    client, job_id = prepared
    wire(REPLY_3G)
    assert confirm(client, job_id).status_code == 200
    path = Path(database.DATABASE_NAME)
    assert ADVICE_MARKER.encode() in path.read_bytes()  # the check below means something
    assert client.delete(f"/discovered-jobs/{job_id}/career-insights").status_code == 200
    assert insights_db.get_for_job(job_id) is None
    assert client.get(f"/discovered-jobs/{job_id}/career-insights").json()["state"] == "none"
    assert ADVICE_MARKER.encode() not in path.read_bytes()
