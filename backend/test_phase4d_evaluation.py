"""
Phase 4D: the frozen source reliability policy and matrix.

The policy (ground_truth/phase4d_reliability_policy.md), the scenario
matrix (dataset/reliability_phase4d.json) with its generator, the
API-level runner (evaluation/phase4d_reliability.py) and the schema of the
end of Phase 4C.1 were written and committed before any Phase 4D rule
existed. The policy, the matrix and the schema may not change; the
generator must reproduce the matrix.
"""

import hashlib
import json
from pathlib import Path

from evaluation import make_reliability_phase4d

BACKEND = Path(__file__).parent

PHASE4D_FROZEN_SHA256 = {
    "evaluation/ground_truth/phase4d_reliability_policy.md":
        "d6e253aacc820cbc2588fe425c2f7285ec12adf098265f8b7b9b675e76cd02a0",
    "evaluation/dataset/reliability_phase4d.json":
        "d8316ed887ce657c91bf91a97c9644bac2c8b048e9ca459dcc60a015ef041628",
    # The schema the end of Phase 4C.1 (c3bc26c) created.
    "test_data/legacy_schemas/14_c3bc26c.sql":
        "8829748292073e59322bd5bd345ec7fa96b42414dd07dfc8c35ad7f858c3990e",
}

# The spec's required areas (Phase 4D request, section 13).
REQUIRED_AREAS = {
    "one_source", "multiple_sources", "empty_source", "missing_descriptions", "incomplete_descriptions",
    "invalid_links", "missing_links", "unchecked_links", "repeated_searches", "genuine_reposts",
    "possible_reposts", "duplicate_source_records", "cross_provider_groups", "separate_requisitions",
    "hidden_sources", "restored_sources", "all_hidden", "applications_hidden_source", "grouped_hidden_source",
    "failed_searches", "partial_searches", "rate_limited", "missing_history", "sample_vs_live",
    "posting_warnings", "conflicting_availability", "migration_restart",
}


def test_phase4d_frozen_files_are_unchanged():
    for name, digest in PHASE4D_FROZEN_SHA256.items():
        assert hashlib.sha256((BACKEND / name).read_bytes()).hexdigest() == digest, name


def test_the_matrix_is_reproduced_by_its_generator():
    assert json.loads(make_reliability_phase4d.OUT.read_text(encoding="utf-8")) == make_reliability_phase4d.build()


def test_the_matrix_covers_every_required_area_with_example_hosts_only():
    matrix = json.loads(make_reliability_phase4d.OUT.read_text(encoding="utf-8"))
    assert {item["area"] for item in matrix["scenarios"]} >= REQUIRED_AREAS
    text = json.dumps(matrix)
    import re
    hosts = set(re.findall(r"https?://(?:[^/@\s\"]+@)?([a-z0-9.-]+)", text))
    assert hosts and all(host.endswith(("example.com", "example.org")) for host in hosts), hosts
