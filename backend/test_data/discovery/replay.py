"""
Phase 4A: replays a frozen fixture scenario (adzuna_fixtures.json) as the
answers of requests.get, one scripted answer per request, and records the
parameters of every request with the credentials replaced by markers.
Nothing leaves the machine: the fake never opens a connection.
"""

import json
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "adzuna_fixtures.json"

FAKE_APP_ID = "fake-app-id-4a-7319"
FAKE_APP_KEY = "fake-app-key-4a-8842"


def load_scenarios():
    return json.loads(FIXTURES.read_text())["scenarios"]


def _response(answer, url, params):
    response = requests.Response()
    response.status_code = answer.get("status", 200)
    response.reason = {200: "OK", 401: "Unauthorized", 403: "Forbidden", 429: "Too Many Requests",
                       500: "Internal Server Error", 503: "Service Unavailable"}.get(response.status_code, "")
    # The URL a real response carries, credentials included: code that
    # prints a response or an HTTPError would leak them, which the tests
    # check for.
    response.url = requests.Request("GET", url, params=params).prepare().url
    if "json" in answer:
        response._content = json.dumps(answer["json"]).encode("utf-8")
        response.headers["Content-Type"] = "application/json"
    else:
        response._content = (answer.get("body") or "").encode("utf-8")
    # Phase 4B: answers may carry headers (Retry-After).
    for name, value in (answer.get("headers") or {}).items():
        response.headers[name] = value
    return response


class Replay:
    """A fake requests.get: answers in order; records each request."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, url, params=None, timeout=None, **kwargs):
        params = dict(params or {})
        shown = {k: ("<app_id>" if k == "app_id" else "<app_key>" if k == "app_key" else v)
                 for k, v in params.items()}
        self.calls.append({"url": url, "params": shown, "timeout": timeout, "kwargs": sorted(kwargs)})
        index = len(self.calls) - 1
        answer = self.answers[index] if index < len(self.answers) else {"status": 200, "json": {"results": []}}
        if answer.get("raise") == "timeout":
            raise requests.Timeout(f"timed out: {requests.Request('GET', url, params=params).prepare().url}")
        if answer.get("raise") == "connection":
            raise requests.ConnectionError(f"cannot connect: {requests.Request('GET', url, params=params).prepare().url}")
        return _response(answer, url, params)
