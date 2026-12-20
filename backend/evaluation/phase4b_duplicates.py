"""
Phase 4B duplicate-detection evaluation, under the decision policy written
and committed with the data before any duplicate rule
(evaluation/ground_truth/phase4b_decision_policy.md).

Data: dataset/duplicates_phase4b_{dev,heldout}.json (source postings) and
ground_truth/duplicates_phase4b_labels.json (truth by construction, pairs,
ambiguity). Split by company.

    venv/bin/python -m evaluation.phase4b_duplicates                    dev; writes results/phase4b_dev.json
    venv/bin/python -m evaluation.phase4b_duplicates --check            dev (and the held-out first run, if made) reproduced exactly
    venv/bin/python -m evaluation.phase4b_duplicates --decide           writes results/phase4b_decision.json once
    venv/bin/python -m evaluation.phase4b_duplicates --heldout-first-run   once, after the decision; writes results/phase4b_heldout_first_run.json

Everything is local: no network, no AI, no candidate data (duplicate
detection never needs any).
"""

import json
import math
import re
import sys
import unicodedata
from collections import defaultdict

from evaluation import dataset

HERE = dataset.HERE
DATA = HERE / "dataset"
TRUTH = HERE / "ground_truth" / "duplicates_phase4b_labels.json"
RESULTS = HERE / "results"
DEV_PATH = RESULTS / "phase4b_dev.json"
DECISION_PATH = RESULTS / "phase4b_decision.json"
HELDOUT_FIRST_PATH = RESULTS / "phase4b_heldout_first_run.json"

# Acceptance criteria (policy section 9), fixed before any rule.
MIN_PRECISION = 0.99
MIN_RECALL = 0.85

# Posting-identifier patterns the SIMULATED providers declare for their own
# links (policy section 2: providers may declare such patterns; no live
# provider declares any in Phase 4B). Employer feed G's job id appears in two
# link shapes: its job page and the employer-site link with ?gh_jid=.
SIMULATED_URL_PATTERNS = (
    {"name": "feed_g", "host": r"^jobs\.ats-g\.example$", "path": r"^/[^/]+/jobs/(\d{5,})$"},
    {"name": "feed_g", "query": "gh_jid", "value": r"^(\d{5,})$"},
)


def load_split(split):
    postings = json.loads((DATA / f"duplicates_phase4b_{split}.json").read_text())["postings"]
    labels = json.loads(TRUTH.read_text())
    return postings, labels["postings"], [p for p in labels["pairs"] if p["split"] == split]


def wilson(successes, total, z=1.96):
    if total == 0:
        return [None, None]
    p = successes / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [round(centre - margin, 4), round(centre + margin, 4)]


def _r(value):
    return None if value is None else round(value, 4)


def confusion(rows):
    """rows: (label, outcome). Positive = duplicate; 'confirmed' = predicted positive."""
    tp = sum(1 for label, out in rows if label == "duplicate" and out == "confirmed")
    fp = sum(1 for label, out in rows if label == "distinct" and out == "confirmed")
    fn = sum(1 for label, out in rows if label == "duplicate" and out != "confirmed")
    duplicates = sum(1 for label, _ in rows if label == "duplicate")
    distinct = sum(1 for label, _ in rows if label == "distinct")
    covered = sum(1 for label, out in rows if label == "duplicate" and out in ("confirmed", "possible"))
    burden = sum(1 for label, out in rows if label == "distinct" and out == "possible")
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / duplicates if duplicates else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else None
    return {
        "pairs": len(rows), "duplicate_pairs": duplicates, "distinct_pairs": distinct,
        "true_positives": tp, "false_positives": fp, "false_negatives": fn,
        "precision": _r(precision), "precision_ci95": wilson(tp, tp + fp),
        "recall": _r(recall), "recall_ci95": wilson(tp, duplicates),
        "f1": _r(f1),
        "review_coverage": _r(covered / duplicates) if duplicates else None,
        "possible_among_distinct": burden,
        "possible_rate_among_distinct": _r(burden / distinct) if distinct else None,
    }


def _employer(name):
    text = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    words = re.sub(r"[^a-z0-9 ]", " ", text).split()
    while words and words[-1] in {"inc", "llc", "corporation", "corp", "group", "co", "ltd"}:
        words.pop()
    return " ".join(words)


def evaluate(split):
    from services.duplicates import grouping

    postings, truth, pairs = load_split(split)
    records = [{**p, "key": p["posting_id"]} for p in postings]
    result = grouping.group_postings(records, url_patterns=SIMULATED_URL_PATTERNS)
    by_key = {p["posting_id"]: p for p in postings}

    rows = []
    for pair in pairs:
        outcome = result.pair_outcome(pair["a"], pair["b"])
        rows.append((pair, outcome))

    def subset(predicate):
        return confusion([(pair["label"], out) for pair, out in rows if predicate(pair)])

    def provider_pair(pair):
        return "+".join(sorted((by_key[pair["a"]]["provider"], by_key[pair["b"]]["provider"])))

    def incomplete(pair):
        return any(by_key[k]["description_partial"] or not (by_key[k]["description"] or "").strip()
                   for k in (pair["a"], pair["b"]))

    def area(pair):
        first = truth[pair["a"]]["area"]
        return truth[pair["b"]]["area"] if first == "sample" else first

    per_provider = defaultdict(list)
    per_area = defaultdict(list)
    per_case = defaultdict(list)
    for pair, out in rows:
        per_provider[provider_pair(pair)].append((pair["label"], out))
        per_area[area(pair)].append((pair["label"], out))
        for case in pair["cases"] or ["none"]:
            per_case[case].append((pair["label"], out))

    # Group level, over every posting pair of the split.
    opp_of = {key: truth[key]["opportunity"] for key in by_key}
    cells = defaultdict(int)
    group_sizes, opp_sizes = defaultdict(int), defaultdict(int)
    for key in by_key:
        g = result.group_of(key)
        cells[(g, opp_of[key])] += 1
        group_sizes[g] += 1
        opp_sizes[opp_of[key]] += 1

    def pairs_of(n):
        return n * (n - 1) // 2

    tp = sum(pairs_of(n) for n in cells.values())
    predicted = sum(pairs_of(n) for n in group_sizes.values())
    actual = sum(pairs_of(n) for n in opp_sizes.values())
    opps_per_group = defaultdict(set)
    groups_per_opp = defaultdict(set)
    for (g, opp) in cells:
        opps_per_group[g].add(opp)
        groups_per_opp[opp].add(g)
    combined = [sorted(opps) for g, opps in opps_per_group.items() if len(opps) > 1]
    separated = [opp for opp, groups in groups_per_opp.items() if opp_sizes[opp] > 1 and len(groups) > 1]

    # Safety counts.
    members = defaultdict(list)
    for key in by_key:
        members[result.group_of(key)].append(by_key[key])
    requisition_conflicts = sample_live = 0
    for group in members.values():
        kinds = {p["kind"] for p in group}
        if len(kinds) > 1:
            sample_live += 1
        reqs = defaultdict(set)
        for p in group:
            if p["requisition_id"]:
                reqs[_employer(p["company"])].add(p["requisition_id"])
        if any(len(values) > 1 for values in reqs.values()):
            requisition_conflicts += 1

    # Candidate recall, over every true duplicate pair of the split.
    keys = sorted(by_key)
    by_opp = defaultdict(list)
    for key in keys:
        by_opp[opp_of[key]].append(key)
    true_pairs = [(a, b) for group in by_opp.values() for i, a in enumerate(group) for b in group[i + 1:]]
    retrieved = sum(1 for a, b in true_pairs if result.compared(a, b))

    errors = {"false_positives": [], "false_negatives": []}
    for pair, out in rows:
        if pair["label"] == "distinct" and out == "confirmed":
            errors["false_positives"].append({**_pair_view(pair, by_key), "outcome": out,
                                              "why": result.explain(pair["a"], pair["b"])})
        elif pair["label"] == "duplicate" and out != "confirmed":
            errors["false_negatives"].append({**_pair_view(pair, by_key), "outcome": out,
                                              "why": result.explain(pair["a"], pair["b"])})

    return {
        "split": split,
        "rules_version": grouping.RULES_VERSION,
        "postings": len(postings),
        "opportunities": len(opp_sizes),
        "overall": subset(lambda p: True),
        "without_ambiguous": subset(lambda p: not p["ambiguous"]),
        "ambiguous_only": subset(lambda p: p["ambiguous"]),
        "incomplete_description": subset(incomplete),
        "complete_descriptions": subset(lambda p: not incomplete(p)),
        "per_provider_pair": {k: confusion(v) for k, v in sorted(per_provider.items())},
        "per_career_area": {k: confusion(v) for k, v in sorted(per_area.items())},
        "per_case": {k: confusion(v) for k, v in sorted(per_case.items())},
        "groups": {
            "predicted_groups": len(group_sizes),
            "pair_precision": _r(tp / predicted) if predicted else None,
            "pair_recall": _r(tp / actual) if actual else None,
            "incorrectly_combined_groups": len(combined),
            "incorrectly_separated_opportunities": len(separated),
            "multi_posting_opportunities": sum(1 for n in opp_sizes.values() if n > 1),
            "groups_with_more_than_one_posting": sum(1 for n in group_sizes.values() if n > 1),
        },
        "safety": {"groups_across_conflicting_requisitions": requisition_conflicts,
                   "groups_joining_sample_and_live": sample_live},
        "candidates": {"true_duplicate_pairs": len(true_pairs), "retrieved": retrieved,
                       "recall": _r(retrieved / len(true_pairs)) if true_pairs else None,
                       "compared_pairs": result.comparisons, "skipped_blocks": result.skipped_blocks},
        "errors": errors,
    }


def _pair_view(pair, by_key):
    def short(p):
        return {"id": p["posting_id"], "provider": p["provider"], "title": p["title"], "company": p["company"],
                "location": p["location"], "requisition": p["requisition_id"]}
    return {"a": short(by_key[pair["a"]]), "b": short(by_key[pair["b"]]), "ambiguous": pair["ambiguous"],
            "cases": pair["cases"]}


def gate(result):
    overall, safety = result["overall"], result["safety"]
    precision_ok = overall["precision"] is not None and overall["precision"] >= MIN_PRECISION
    recall_ok = overall["recall"] is not None and overall["recall"] >= MIN_RECALL
    safe = safety["groups_across_conflicting_requisitions"] == 0 and safety["groups_joining_sample_and_live"] == 0
    return {
        "precision_at_least_0_99": precision_ok,
        "recall_at_least_0_85": recall_ok,
        "zero_conflicting_requisition_groups": safety["groups_across_conflicting_requisitions"] == 0,
        "zero_sample_live_groups": safety["groups_joining_sample_and_live"] == 0,
        "automatic_grouping_enabled": precision_ok and safe,
    }


def _dump(data):
    return json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def summary(result):
    o, g = result["overall"], result["groups"]
    return (f"{result['split']}: precision {o['precision']} {o['precision_ci95']}, recall {o['recall']} "
            f"{o['recall_ci95']}, F1 {o['f1']}, review coverage {o['review_coverage']}, "
            f"possible among distinct {o['possible_among_distinct']}/{o['distinct_pairs']}; "
            f"TP {o['true_positives']} FP {o['false_positives']} FN {o['false_negatives']}; "
            f"groups P {g['pair_precision']} R {g['pair_recall']}, combined {g['incorrectly_combined_groups']}, "
            f"separated {g['incorrectly_separated_opportunities']}; candidates {result['candidates']['recall']}; "
            f"safety {result['safety']}")


def main(argv):
    if "--check" in argv:
        ok = True
        current = evaluate("dev")
        if _dump(current) != DEV_PATH.read_text():
            print("dev results differ from results/phase4b_dev.json")
            ok = False
        if HELDOUT_FIRST_PATH.exists():
            frozen = json.loads(HELDOUT_FIRST_PATH.read_text())
            again = evaluate("heldout")
            if frozen.get("result") is not None and _dump(again) != _dump(frozen["result"]):
                print("held-out results differ from the first run (expected only if the rules changed after it)")
                ok = False
        print("reproduced exactly" if ok else "NOT reproduced")
        return 0 if ok else 1
    if "--decide" in argv:
        if DECISION_PATH.exists():
            print("the decision was already written; it is never rewritten")
            return 1
        current = evaluate("dev")
        DECISION_PATH.write_text(_dump({"dev": {k: v for k, v in current.items() if k != "errors"},
                                        "dev_gate": gate(current), "rules_version": current["rules_version"]}))
        print(summary(current))
        return 0
    if "--heldout-first-run" in argv:
        if not DECISION_PATH.exists():
            print("freeze the decision first (--decide)")
            return 1
        if HELDOUT_FIRST_PATH.exists():
            print("the held-out set was already run once; its file is kept as it is")
            return 1
        result = evaluate("heldout")
        HELDOUT_FIRST_PATH.write_text(_dump({"result": result, "gate": gate(result)}))
        print(summary(result))
        print(json.dumps(gate(result)))
        return 0
    result = evaluate("dev")
    DEV_PATH.write_text(_dump(result))
    print(summary(result))
    print(json.dumps(gate(result)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
