"""
Phase 3G.2: a server-side output-token limit on every AI feature.

Tested with the INSTALLED OpenAI SDK on a mock HTTP transport (nothing
leaves the machine; the base URL is an .invalid host):
- each feature's request body carries max_output_tokens, the value set
  for that feature on the server;
- the limit can be changed only by server configuration, within a range;
  a bad value keeps the default;
- an answer cut off at the limit (status "incomplete", reason
  max_output_tokens) is not used, saves nothing, is never retried and
  says it may still count as a used request;
- an answer stopped early for another reason, and a structured answer
  whose JSON is cut off, are not used either;
- confirmation, privacy, duplicate-request and timeout protections still
  hold (the Phase 3G spending tests run unchanged next to these).
"""

import json

import httpx2
import pytest

from services import ai_service
from test_ai_privacy_matrix import candidate  # noqa: F401 (pytest fixture)
from test_candidate_profile import upload
from test_career_insights import GOOD, save_job
from test_phase3e_api import RESUME
from test_phase3g_ai_spending import FEATURES, Transport, confirmed_insights, response_body

FEATURE_KEYS = {
    "profile summary": "profile_summary",
    "cover letter (document)": "application_materials",
    "cover letter and tips (drawer)": "application_materials",
    "form answers": "form_answers",
    "practice questions": "interview_questions",
    "thank-you note": "thank_you_note",
    "AI career insights": "career_insights",
}


class LimitTransport(Transport):
    """Adds answers that stopped early."""

    def handler(self, request):
        if self.mode not in ("truncated", "filtered", "cut_json", "failed"):
            return super().handler(request)
        self.sent.append(json.loads(request.content or b"{}"))
        text = self.reply if isinstance(self.reply, str) else json.dumps(self.reply)
        body = response_body(text[: len(text) // 2])
        if self.mode == "truncated":
            body.update(status="incomplete", incomplete_details={"reason": "max_output_tokens"})
        elif self.mode == "filtered":
            body.update(status="incomplete", incomplete_details={"reason": "content_filter"})
        elif self.mode == "failed":
            body.update(status="failed", error={"code": "server_error", "message": "failed"})
        # "cut_json": the provider says completed, but the JSON stops halfway.
        return httpx2.Response(200, json=body)


@pytest.fixture
def transport(monkeypatch):
    def install(reply, mode="ok"):
        t = LimitTransport(reply, mode)
        client = ai_service.build_client("sk-test-not-real", base_url="http://ai.invalid/v1",
                                         http_client=httpx2.Client(transport=httpx2.MockTransport(t.handler)))
        monkeypatch.setattr(ai_service, "_get_client", lambda: client)
        return t

    return install


# ---------------------------------------------------------------- configuration

def test_every_feature_has_a_limit_within_the_range():
    assert set(ai_service.AI_MAX_OUTPUT_TOKENS) == set(ai_service.AI_TIMEOUT_SECONDS)
    low, high = ai_service.AI_MAX_OUTPUT_TOKENS_RANGE
    for feature, limit in ai_service.AI_MAX_OUTPUT_TOKENS.items():
        assert low <= limit <= high, feature
        assert ai_service.max_output_tokens(feature) == limit


@pytest.mark.parametrize("raw,expected", [("4000", 4000), (" 2048 ", 2048), ("abc", 6000), ("100", 6000),
                                          ("999999", 6000), ("", 6000), ("4000.5", 6000)])
def test_a_limit_changes_only_through_server_configuration_within_the_range(raw, expected, monkeypatch):
    monkeypatch.setenv("AI_MAX_OUTPUT_TOKENS_CAREER_INSIGHTS", raw)
    assert ai_service.max_output_tokens("career_insights") == expected


# ---------------------------------------------------------------- the limit is sent

@pytest.mark.parametrize("feature", list(FEATURES))
def test_each_features_request_carries_its_output_limit(feature, candidate, transport):
    reply, confirmed, _ = FEATURES[feature]
    t = transport(reply)
    response = confirmed(candidate)
    assert response.status_code in (200, 201), response.text
    assert len(t.sent) == 1
    key = FEATURE_KEYS[feature]
    assert t.sent[0]["max_output_tokens"] == ai_service.AI_MAX_OUTPUT_TOKENS[key]


def test_a_configured_limit_is_what_goes_into_the_request(candidate, transport, monkeypatch):
    monkeypatch.setenv("AI_MAX_OUTPUT_TOKENS_THANK_YOU_NOTE", "1200")
    reply, confirmed, _ = FEATURES["thank-you note"]
    t = transport(reply)
    assert confirmed(candidate).status_code in (200, 201)
    assert t.sent[0]["max_output_tokens"] == 1200


def test_the_retired_one_step_analysis_also_carries_a_limit(transport):
    from test_ai_privacy_matrix import ANALYSIS_REPLY
    t = transport(ANALYSIS_REPLY)
    ai_service.analyze_resume_and_job("Python developer", "Requirements: Python", "Intern", "Example Co")
    assert t.sent[0]["max_output_tokens"] == ai_service.AI_MAX_OUTPUT_TOKENS["match_analysis"]


# ---------------------------------------------------------------- answers that stopped early

STOPPED = {
    "truncated": "ai_output_limit",
    "filtered": "ai_response_incomplete",
    "failed": "ai_response_incomplete",
}


@pytest.mark.parametrize("mode", list(STOPPED))
@pytest.mark.parametrize("feature", list(FEATURES))
def test_an_answer_that_stopped_early_is_not_used_or_retried(feature, mode, candidate, transport):
    reply, confirmed, _ = FEATURES[feature]
    t = transport(reply, mode)
    response = confirmed(candidate)
    assert response.status_code == 502, response.text
    error = response.json()["error"]
    assert error["code"] == STOPPED[mode]
    assert len(t.sent) == 1, f"{feature} sent {len(t.sent)} requests"
    assert "not retried" in error["message"] and "nothing was saved" in error["message"]
    assert "may still count" in error["message"]
    if mode == "truncated":
        assert "output limit" in error["message"]
    assert "sk-test-not-real" not in response.text


@pytest.mark.parametrize("feature", list(FEATURES))
def test_structured_output_cut_off_halfway_is_unusable(feature, candidate, transport):
    reply, confirmed, _ = FEATURES[feature]
    t = transport(reply, "cut_json")
    response = confirmed(candidate)
    assert response.status_code == 502, response.text
    assert response.json()["error"]["code"] in ("ai_response_invalid", "ai_response_unusable")
    assert len(t.sent) == 1


def test_a_truncated_regeneration_keeps_the_earlier_insight(client, transport):
    assert upload(client, RESUME).status_code == 200
    job_id = save_job()
    transport(GOOD)
    assert confirmed_insights(client, job_id).status_code == 200
    before = client.get(f"/discovered-jobs/{job_id}/career-insights").json()["insight"]
    t = transport(GOOD, "truncated")
    response = confirmed_insights(client, job_id, force=True)
    assert response.status_code == 502 and response.json()["error"]["code"] == "ai_output_limit"
    assert len(t.sent) == 1
    assert client.get(f"/discovered-jobs/{job_id}/career-insights").json()["insight"] == before


def test_a_truncated_cover_letter_saves_no_document(candidate, transport):
    reply, confirmed, _ = FEATURES["cover letter (document)"]
    transport(reply, "truncated")
    assert confirmed(candidate).status_code == 502
    documents = candidate.client.get(f"/applications/{candidate.preparing}/documents").json()
    listed = documents.get("documents", documents) if isinstance(documents, dict) else documents
    assert not any(d.get("doc_type") == "cover_letter" for d in listed)


def test_a_truncated_answer_object_without_attributes_is_still_safe():
    class Bare:
        status = "incomplete"
        incomplete_details = {"reason": "max_output_tokens"}
        output_text = '{"cover_letter": "Dear'
    with pytest.raises(ai_service.AIOutputLimitError):
        ai_service.finished_text(Bare())
    assert ai_service.finished_text(type("Done", (), {"status": "completed", "output_text": "{}"})()) == "{}"
    # A test double without a status (older fakes) is read as before.
    assert ai_service.finished_text(type("Fake", (), {"output_text": "x"})()) == "x"
