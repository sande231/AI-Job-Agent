"""
Test support (Phase 3G.1): a TestClient that confirms AI writing requests
the way the app does.

Every paid writing request needs the consent key from
POST /ai/requests/preview (what would be sent, shown in the confirmation
dialog). The app's dialog fetches the preview first and sends its key
with the request; this client does the same for any request that already
says confirm=true and has no consent of its own, so tests written before
Phase 3G.1 keep testing what they tested. The preview never calls the AI.

Tests of the consent check itself turn this off (client.auto_consent =
False) or pass their own consent value.
"""

import re
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

_ROUTES = (
    (re.compile(r"^/applications/(\d+)/generate-materials$"), "materials"),
    (re.compile(r"^/applications/(\d+)/form-assistance$"), "form_answers"),
    (re.compile(r"^/applications/(\d+)/documents/generate-cover-letter$"), "cover_letter"),
    (re.compile(r"^/applications/(\d+)/interview-questions/generate$"), "practice_questions"),
    (re.compile(r"^/interviews/(\d+)/thank-you/generate$"), "thank_you"),
    (re.compile(r"^/profile/summary/suggest$"), "summary"),
)


def _confirmed(params, query):
    value = (params or {}).get("confirm") if isinstance(params, dict) else None
    if value is None:
        value = (query.get("confirm") or [None])[0]
    return str(value).lower() == "true"


class ConsentingClient(TestClient):
    auto_consent = True

    def post(self, url, *args, **kwargs):
        if self.auto_consent:
            url = self._add_consent(str(url), kwargs)
        return super().post(url, *args, **kwargs)

    def _add_consent(self, url, kwargs):
        """The url to send (with consent=... added to its query when the preview gave a key)."""
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        for pattern, feature in _ROUTES:
            found = pattern.match(parts.path)
            if not found:
                continue
            body = kwargs.get("json") if isinstance(kwargs.get("json"), dict) else {}
            if feature == "summary":
                if not body.get("confirm") or body.get("consent"):
                    return url
                preview = {"feature": "summary", "text": body.get("text")}
            else:
                params = kwargs.get("params")
                if not _confirmed(params, query) or "consent" in query or (isinstance(params, dict) and "consent" in params):
                    return url
                preview = {"feature": feature}
                if feature == "thank_you":
                    preview["round_id"] = int(found.group(1))
                else:
                    preview["application_id"] = int(found.group(1))
                if feature == "practice_questions":
                    preview["categories"] = body.get("categories")
                    preview["round_id"] = body.get("round_id")
            response = super().post("/ai/requests/preview", json={k: v for k, v in preview.items() if v is not None})
            if response.status_code != 200:
                return url  # the request itself reports the problem
            key = response.json()["request"]["consent_key"]
            if feature == "summary":
                kwargs["json"] = {**body, "consent": key}
                return url
            # Added to the url itself: a params= argument would replace a
            # query string already written in the url.
            return url + ("&" if parts.query else "?") + "consent=" + key
        return url
