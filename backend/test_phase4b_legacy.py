"""
Phase 4B: the duplicate behaviour recorded before Phase 4B
(test_data/duplicates/legacy_duplicates.json, recorded on 4ed9540) is
replayed on today's code. Everything must match except the changes
listed below, each one intended and explained. Synthetic data only; the
recorder runs in a separate process in a temporary folder.
"""

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
FROZEN = BACKEND / "test_data" / "duplicates" / "legacy_duplicates.json"

KEPT_BOTH_SAME_PROVIDER = {"duplicates_removed": 0, "kept": [["Board A", "1"], ["Board A", "2"]]}
SAVED_AS_SECOND_POSTING = {
    "rows": 2, "second_saved": 1, "second_skipped": 0, "second_reasons": [],
    "descriptions": ["Build Python services, write tests and review code with the "] * 2,
}

# path -> the Phase 4B value, and why.
INTENDED_CHANGES = {
    # Phase 4A false positives fixed: these links name different jobs (or
    # none), and the provider gave different job ids.
    ("orchestrator", "generic_careers_page"): (KEPT_BOTH_SAME_PROVIDER, "a careers page names no posting"),
    ("orchestrator", "link_fragment_identifies_job"): (KEPT_BOTH_SAME_PROVIDER, "the fragment carries the job id"),
    ("orchestrator", "link_path_case_differs"): (KEPT_BOTH_SAME_PROVIDER, "path case can be part of an id"),
    ("orchestrator", "link_query_identifies_job"): (KEPT_BOTH_SAME_PROVIDER, "the query carries the job id"),
    # Same title, company and location but different provider job ids:
    # possibly two openings. Phase 4A discarded one (grouping on title,
    # company and location alone); both are kept and shown as possible
    # duplicates for the person to decide.
    ("orchestrator", "same_provider_same_title_company_location_other_id"): (
        KEPT_BOTH_SAME_PROVIDER, "not enough evidence to discard"),
    ("orchestrator", "case_and_space_variants"): (KEPT_BOTH_SAME_PROVIDER, "not enough evidence to discard"),
    ("find_and_save", "found_again_other_id_same_identity"): (
        {"first_saved": 1, **SAVED_AS_SECOND_POSTING}, "not enough evidence to discard"),
    ("find_and_save", "case_variant_identity"): (
        {"first_saved": 1, **SAVED_AS_SECOND_POSTING}, "not enough evidence to discard"),
    # Another provider's copy is kept as one more source (grouped later),
    # instead of being dropped with its source.
    ("orchestrator", "two_providers_same_link"): (
        {"duplicates_removed": 0, "kept": [["Board A", "1"], ["Board B", "x7"]]}, "sources are kept"),
    ("orchestrator", "two_providers_same_posting_other_links"): (
        {"duplicates_removed": 0, "kept": [["Board A", "1"], ["Board B", "b-9"]]}, "sources are kept"),
}


def _record_now(tmp_path):
    script = (
        "import json, sys\n"
        f"sys.path.insert(0, {str(BACKEND)!r})\n"
        "from test_data.duplicates import record_legacy_duplicates as r\n"
        "print('RESULT ' + json.dumps(r.record(), sort_keys=True))\n"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OPENAI", "ADZUNA"))}
    env.update({"JOB_AGENT_TESTING": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    result = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True,
                            timeout=120)
    assert result.returncode == 0, result.stderr[-2000:]
    line = next(line for line in result.stdout.splitlines() if line.startswith("RESULT "))
    return json.loads(line[len("RESULT "):])


def test_legacy_duplicate_behaviour_is_kept_except_the_intended_changes(tmp_path):
    frozen = json.loads(FROZEN.read_text())
    expected = copy.deepcopy(frozen)
    for (section, case), (value, _why) in INTENDED_CHANGES.items():
        assert case in expected[section], case
        expected[section][case] = {**expected[section][case], **value}
    now = _record_now(tmp_path)
    assert now == expected
    # The cases that did not change are most of the recording.
    unchanged = sum(len(frozen[s]) for s in ("orchestrator", "find_and_save")) - len(INTENDED_CHANGES)
    assert unchanged >= 12
