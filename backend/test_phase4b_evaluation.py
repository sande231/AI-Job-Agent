"""
Phase 4B: the frozen duplicate evaluation.

The data, labels, label guide and decision policy were committed before
any duplicate rule was written; their hashes are pinned here. The
evaluation must reproduce its committed development results, and the
held-out first run (made once, after the decision) is kept unchanged.
"""

import hashlib
import json
from collections import defaultdict
from pathlib import Path


EVALUATION = Path(__file__).resolve().parent / "evaluation"

FROZEN = {
    "dataset/duplicates_phase4b_dev.json": "58f4e1deef274195e08bb895bb379e9efa96bdc932d6e70415ea41bd8c601948",
    "dataset/duplicates_phase4b_heldout.json": "efdad7c8852540dd3b5961b168da7cda5ad9128b9f63dafbcd1c32dcff1d6372",
    "ground_truth/duplicates_phase4b_labels.json": "a91cba84687a86203bec8244cea128285cacf0a291c1464f04ee04b658166989",
    "ground_truth/phase4b_label_guide.md": "21853146e630a104ded3aa55b3d4f2b12ab922065985a5048960b2e9a037fbac",
}


def _sha(name):
    return hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest()


def test_frozen_files_are_unchanged():
    for name, digest in FROZEN.items():
        assert _sha(name) == digest, name


def _load():
    labels = json.loads((EVALUATION / "ground_truth/duplicates_phase4b_labels.json").read_text())
    splits = {split: json.loads((EVALUATION / f"dataset/duplicates_phase4b_{split}.json").read_text())["postings"]
              for split in ("dev", "heldout")}
    return labels, splits


def test_the_set_is_as_large_and_varied_as_required():
    labels, splits = _load()
    postings = [p for split in splits.values() for p in split]
    live = [p for p in postings if p["kind"] == "live"]
    opportunities = {labels["postings"][p["posting_id"]]["opportunity"] for p in live}
    assert len(opportunities) >= 300
    assert len(postings) >= 600
    assert len({p["provider"] for p in live}) == 5
    assert len(labels["pairs"]) >= 1000
    kinds = {pair["label"] for pair in labels["pairs"]}
    assert kinds == {"duplicate", "distinct"}
    assert sum(pair["ambiguous"] for pair in labels["pairs"]) > 0
    sizes = defaultdict(int)
    for p in live:
        sizes[labels["postings"][p["posting_id"]]["opportunity"]] += 1
    assert 1 in sizes.values() and max(sizes.values()) >= 3
    areas = {labels["postings"][p["posting_id"]]["area"] for p in live}
    assert len(areas) == 12


def test_splits_share_no_company_opportunity_or_posting():
    labels, splits = _load()
    def companies(split):
        # Initials (an abbreviation one provider uses, e.g. "BH") are not
        # company names and may repeat; staffing agencies differ per split.
        return {p["company"].strip().casefold() for p in splits[split] if p["kind"] == "live"
                and not (p["company"].strip().isupper() and " " not in p["company"].strip())}
    def opportunities(split):
        return {labels["postings"][p["posting_id"]]["opportunity"] for p in splits[split]}
    assert not ({p["posting_id"] for p in splits["dev"]} & {p["posting_id"] for p in splits["heldout"]})
    assert not (opportunities("dev") & opportunities("heldout"))
    # Raw company spellings differ by provider, so compare the first word
    # (each company's invented name starts with a unique word).
    first = {split: {name.split()[0].strip(",").replace("é", "e") for name in companies(split)}
             for split in ("dev", "heldout")}
    assert not (first["dev"] & first["heldout"])
    for pair in labels["pairs"]:
        assert labels["postings"][pair["a"]]["split"] == labels["postings"][pair["b"]]["split"] == pair["split"]


def test_postings_carry_no_truth_field():
    _, splits = _load()
    for split in splits.values():
        for posting in split:
            assert "opportunity" not in posting and "label" not in posting and "tags" not in posting


def test_every_link_is_on_a_reserved_example_domain():
    _, splits = _load()
    for split in splits.values():
        for posting in split:
            for key in ("posting_url", "application_url"):
                link = posting.get(key)
                if link:
                    host = link.split("/")[2]
                    assert host == "example.com" or host.endswith(".example"), link


POLICY_BEFORE_AMENDMENTS = "40376f77c1f0523d4126630aba53d4c6dca3e0d5b588c8aa3fdba242467678bc"


def test_decision_policy_is_unchanged_above_its_amendments():
    """Amendments are appended under section 11; the original text never changes."""
    text = (EVALUATION / "ground_truth/phase4b_decision_policy.md").read_text()
    head, _, _ = text.partition("## 11. Amendments")
    assert hashlib.sha256(head.encode()).hexdigest() == POLICY_BEFORE_AMENDMENTS


# Written once each (--decide, then --heldout-first-run) and never rewritten.
DECISION_SHA = "58cd722104f9ea74f3d222074011f2128242b0483bc245809c3338c3a59aaa37"
HELDOUT_FIRST_RUN_SHA = "1f553f41f6cffc0a0439930b204ec4fff391063fa5bb08a1e74cadd9c082c2ae"


def test_decision_and_held_out_first_run_are_kept_as_written():
    assert _sha("results/phase4b_decision.json") == DECISION_SHA
    assert _sha("results/phase4b_heldout_first_run.json") == HELDOUT_FIRST_RUN_SHA


def test_the_evaluation_reproduces_dev_and_the_held_out_first_run_exactly():
    from evaluation import phase4b_duplicates as evaluation

    assert evaluation._dump(evaluation.evaluate("dev")) == (EVALUATION / "results/phase4b_dev.json").read_text()
    frozen = json.loads((EVALUATION / "results/phase4b_heldout_first_run.json").read_text())
    assert evaluation._dump(evaluation.evaluate("heldout")) == evaluation._dump(frozen["result"])


def test_held_out_gate_as_recorded():
    """The frozen gate: precise and safe, so automatic grouping is on; the
    recall target was not met (reported, not hidden)."""
    frozen = json.loads((EVALUATION / "results/phase4b_heldout_first_run.json").read_text())
    gate, overall, safety = frozen["gate"], frozen["result"]["overall"], frozen["result"]["safety"]
    assert gate["automatic_grouping_enabled"] is True
    assert gate["recall_at_least_0_85"] is False
    assert overall["precision"] >= 0.99
    assert safety == {"groups_across_conflicting_requisitions": 0, "groups_joining_sample_and_live": 0}
