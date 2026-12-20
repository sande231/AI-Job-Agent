"""
Phase 4A: the discovery refactor against the behaviour recorded before it
(test_data/discovery/legacy_behaviour.json, recorded on commit e961229
from the frozen synthetic fixtures).

Every scenario must behave exactly as recorded - same requests (with the
same parameters), same jobs, same saved rows, same errors - except the
scenarios listed in CHANGED_ON_PURPOSE, where Phase 4A fixes a recorded
weakness. Those are tested in test_phase4a_discovery.py, and the reason
for each is given here and in docs/PHASE4A_DISCOVERY_ARCHITECTURE.md.
"""

import hashlib
import json
from pathlib import Path

import pytest

from services import job_discovery_service as jds
from test_data.discovery import record_legacy
from test_data.discovery.replay import FAKE_APP_ID, FAKE_APP_KEY, FIXTURES, Replay, load_scenarios

HERE = Path(__file__).resolve().parent
RECORDED = HERE / "test_data" / "discovery" / "legacy_behaviour.json"

# The frozen inputs and the recorded behaviour must not change.
FIXTURES_SHA256 = "0ae3af0153391828d7dd475c1118dcacfc39915fb921217663ef10250b101471"
RECORDED_SHA256 = "ac9865acb353f1c26efd0ab9abf5005436c323226555c6350e525d6fc5b3e975"

FUNCTIONS = ("search_internships", "multiple_default_plan", "multiple_preferences_plan")
ENDPOINT_PARTS = ("live_preview", "live_discover_and_save", "saved_after_discover")

RAISES_APP_ERROR = ("The function now raises the app's JobSearchError (502 job_search_error) instead of "
                    "the raw requests exception; the API answer is unchanged (still 502 job_search_error).")
MALFORMED = "A malformed answer is now 502 job_search_error (invalid_response) instead of a 500 crash."
UNUSABLE = ("Postings without a usable title, and links that are not safe http(s) links, are no longer "
            "shown with a link or saved (before: a null title crashed the save with a 500; "
            "javascript:, ftp:, user:password@ and relative links were saved).")
PROVIDER_ID = "Two results with the same provider job id in one run are one posting."
PARTIAL = ("A later search failing no longer throws away the jobs earlier searches found: they are saved "
           "and the answer says partial=true.")

# scenario -> {part: reason}: where Phase 4A changes the recorded behaviour
# on purpose (docs/PHASE4A_DISCOVERY_ARCHITECTURE.md, section 7).
CHANGED_ON_PURPOSE = {
    **{name: {part: RAISES_APP_ERROR for part in FUNCTIONS}
       for name in ("connection_error", "http_401", "http_403", "http_429", "http_500", "http_503",
                    "invalid_json", "timeout")},
    "json_not_object": {**{part: MALFORMED for part in FUNCTIONS}, "live_preview": MALFORMED,
                        "live_discover_and_save": MALFORMED},
    "results_not_list": {**{part: MALFORMED for part in FUNCTIONS}, "live_preview": MALFORMED,
                         "live_discover_and_save": MALFORMED},
    "non_dict_items": {part: MALFORMED for part in FUNCTIONS + ENDPOINT_PARTS},
    "missing_fields": {part: UNUSABLE for part in FUNCTIONS + ENDPOINT_PARTS},
    "null_fields": {part: UNUSABLE for part in FUNCTIONS + ("live_preview", "live_discover_and_save")},
    "invalid_values": {part: UNUSABLE for part in FUNCTIONS + ENDPOINT_PARTS},
    "duplicate_ids": {"multiple_default_plan": PROVIDER_ID, "multiple_preferences_plan": PROVIDER_ID,
                      "live_discover_and_save": PROVIDER_ID, "saved_after_discover": PROVIDER_ID},
    "second_search_fails": {"multiple_default_plan": PARTIAL, "multiple_preferences_plan": PARTIAL,
                            "live_discover_and_save": PARTIAL, "saved_after_discover": PARTIAL},
    "third_search_times_out": {"multiple_default_plan": PARTIAL, "live_discover_and_save": PARTIAL,
                               "saved_after_discover": PARTIAL},
}

# Where the requests sent differ too: before, the malformed answer crashed
# the run after its first request; now the next searches still run.
REQUESTS_CHANGED = {("non_dict_items", "multiple_default_plan"), ("non_dict_items", "multiple_preferences_plan")}

UNCHANGED_SCENARIOS = ("normal_four_searches", "normal_one_search", "empty", "no_results_key", "_sample")


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_frozen_files_are_unchanged():
    assert _sha(FIXTURES) == FIXTURES_SHA256
    assert _sha(RECORDED) == RECORDED_SHA256


@pytest.fixture(scope="module")
def recorded():
    return json.loads(RECORDED.read_text())


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setattr(jds, "ADZUNA_APP_ID", FAKE_APP_ID)
    monkeypatch.setattr(jds, "ADZUNA_APP_KEY", FAKE_APP_KEY)


def _without_source_record(value):
    """Phase 4A adds search_details.source_record (tested separately); everything else must match."""
    if isinstance(value, dict):
        return {k: _without_source_record(v) for k, v in value.items() if k != "source_record"}
    if isinstance(value, list):
        return [_without_source_record(v) for v in value]
    return value


def _normalize(value):
    return _without_source_record(json.loads(json.dumps(value, sort_keys=True, default=str)))


def _with_phase4b_salary(value):
    """
    Phase 4B display correction C (intended): a job board's salary amounts
    are shown without a currency or period the board did not state (Adzuna
    states neither). Phase 4A showed "USD". Only that changes in the
    recording: the amounts are the same.
    """
    if isinstance(value, dict):
        out = {k: _with_phase4b_salary(v) for k, v in value.items()}
        facts = out.get("posting_facts")
        if isinstance(facts, dict) and isinstance(facts.get("salary"), dict):
            assert facts["salary"].get("currency") == "USD"
            out["posting_facts"] = {**facts, "salary": {**facts["salary"], "currency": None, "period": None}}
        return out
    if isinstance(value, list):
        return [_with_phase4b_salary(v) for v in value]
    return value


def _compare(now, before, scenario, kind):
    changed = CHANGED_ON_PURPOSE.get(scenario, {})
    for part, expected in before.items():
        expected = _with_phase4b_salary(expected)
        got = _normalize(now[part])
        if part not in changed:
            assert got == expected, f"{scenario} / {kind} / {part} differs from the recording"
            continue
        assert got != expected, f"{scenario} / {part} is listed as changed but matches the recording"
        # Even where the outcome changed, the requests sent are the same.
        if isinstance(expected, dict) and "calls" in expected and (scenario, part) not in REQUESTS_CHANGED:
            assert got["calls"] == expected["calls"], f"{scenario} / {part}: different requests"


def test_unchanged_scenarios_are_not_listed_as_changed():
    assert not set(UNCHANGED_SCENARIOS) & set(CHANGED_ON_PURPOSE)
    assert all(CHANGED_ON_PURPOSE[name] for name in CHANGED_ON_PURPOSE)


def test_functions_behave_as_recorded(recorded, keys, monkeypatch):
    now = record_legacy.record_functions(jds, Replay, load_scenarios())
    assert set(now) == set(recorded["functions"])
    for scenario, before in recorded["functions"].items():
        _compare(now[scenario], before, scenario, "functions")


def test_endpoints_behave_as_recorded(recorded, keys, main_module, tmp_path_factory, monkeypatch):
    now = record_legacy.record_endpoints(jds, Replay, load_scenarios(),
                                         make_dir=lambda: tmp_path_factory.mktemp("p4a"))
    assert set(now) == set(recorded["endpoints"])
    for scenario, before in recorded["endpoints"].items():
        _compare(now[scenario], before, scenario, "endpoints")
