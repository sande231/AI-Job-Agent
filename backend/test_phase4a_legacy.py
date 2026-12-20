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

# scenario -> {part: reason}. Filled in when a weakness is fixed.
CHANGED_ON_PURPOSE = {}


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


def _normalize(value):
    return json.loads(json.dumps(value, sort_keys=True, default=str))


def _compare(now, before, scenario, kind):
    changed = CHANGED_ON_PURPOSE.get(scenario, {})
    for part, expected in before.items():
        if part in changed:
            continue
        assert _normalize(now[part]) == expected, f"{scenario} / {kind} / {part} differs from the recording"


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
