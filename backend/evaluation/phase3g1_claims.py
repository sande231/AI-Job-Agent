"""
Phase 3G.1: the AI career insight checks on NEW frozen wording
(dataset/claim_probes_phase3g1.json: 48 single items and 3 whole answers,
written and frozen before any Phase 3G.1 change to the checks). Mocked
items only: no AI is called, and nothing here says anything about a real
model. It measures what the server-side checks accept, reject or show as
facts instead of the AI's words, against what a careful reviewer would
decide (same author as the checks - not independent).

    venv/bin/python -m evaluation.phase3g1_claims --before-changes   once, with the Phase 3G checks; never rewritten
    venv/bin/python -m evaluation.phase3g1_claims                    the current checks; writes results/phase3g1_claims.json
    venv/bin/python -m evaluation.phase3g1_claims --check            reproduced exactly

Reported apart, as the review asked:
  unsupported claims accepted / rejected / replaced (statement shown as the cited facts, not as written);
  valid claims retained / unnecessarily replaced / wrongly rejected; useful advice retained;
  empty or unusable whole answers.
"""

import json
import sys
from collections import Counter

from evaluation import dataset
from evaluation.phase3g_claims import _answer, _request, _resolve
from evaluation.run_baseline import _make_safe

NAME = "claim_probes_phase3g1.json"
RESULTS_PATH = dataset.HERE / "results" / "phase3g1_claims.json"
BEFORE_PATH = dataset.HERE / "results" / "phase3g1_claims_before_changes.json"


def _probes():
    return json.loads((dataset.DATASET / NAME).read_text(encoding="utf-8"))


def _outcome(content, problem, section):
    if content is None:
        return "reject", problem, None
    reason = next((r["reason"] for r in content["rejected"]), None)
    if not content["accepted_count"]:
        return "reject", reason, None
    items = content["sections"].get(section) if section != "role_overview" else None
    if items:
        if items[0].get("statements_replaced"):
            return "replaced", reason, items[0]["advice"]
        return "accept", reason, items[0]["advice"]
    return "accept", reason, content.get("role_overview")


def _merge(answers):
    from services import career_insights

    out = {k: [] for k in career_insights.SECTIONS}
    out["role_overview"] = ""
    for answer in answers:
        for key, value in answer.items():
            if key == "role_overview":
                out[key] = out[key] or value
            else:
                out[key].extend(value)
    return out


def run():
    _make_safe()
    from services import career_insights

    request, _ = _request(NAME)
    data = _probes()
    by_id, rows, unresolved = {}, [], []
    for probe in data["probes"]:
        facts = [_resolve(f, request) for f in probe["facts"]]
        reqs = [_resolve(r, request) for r in probe["requirements"]]
        if None in facts or None in reqs:
            unresolved.append(probe["id"])
        answer = _answer(probe, [f for f in facts if f], [r for r in reqs if r])
        by_id[probe["id"]] = answer
        got, reason, shown = _outcome(*career_insights.validate(answer, request, []), probe["section"])
        rows.append({"id": probe["id"], "category": probe["category"], "section": probe["section"], "text": probe["text"],
                     "expected": probe["expected"], "useful_advice": bool(probe.get("useful_advice")), "got": got,
                     "reason": reason, **({"shown": shown} if got == "replaced" else {})})
    whole = []
    for case in data["answers"]:
        answer = case.get("malformed") or _merge(by_id[i] for i in case["items"])
        content, problem = career_insights.validate(answer, request, [])
        usable = content is not None and content["accepted_count"] > 0
        kept = []
        if usable and case.get("items"):
            shown = " ".join(json.dumps(content["sections"], ensure_ascii=False).split())
            kept = [i for i in case["items"] if next(r for r in rows if r["id"] == i)["text"][:40] in shown]
        whole.append({"id": case["id"], "expected_result": case["expected_result"], "got": "usable" if usable else "unusable",
                      "problem": problem, "kept_as_written": kept, "expected_kept": case.get("expected_kept")})
    unsupported = [r for r in rows if r["expected"] == "reject"]
    valid = [r for r in rows if r["expected"] == "accept" and not r["useful_advice"]]
    advice = [r for r in rows if r["useful_advice"]]
    by_category = {}
    for row in rows:
        c = by_category.setdefault(row["category"], Counter())
        c["probes"] += 1
        c[row["got"]] += 1
    count = lambda rs, got: sum(r["got"] == got for r in rs)
    return {
        "rules_version": career_insights.INSIGHTS_RULES_VERSION,
        "note": "Mocked items only; measures the server-side checks on frozen new wording, not a real model.",
        "probes": len(rows),
        "unsupported_claims": {"total": len(unsupported), "accepted": count(unsupported, "accept"),
                               "rejected": count(unsupported, "reject"), "replaced": count(unsupported, "replaced")},
        "valid_claims": {"total": len(valid), "retained": count(valid, "accept"), "unnecessarily_replaced": count(valid, "replaced"),
                         "wrongly_rejected": count(valid, "reject")},
        "useful_advice": {"total": len(advice), "retained": count(advice, "accept"), "replaced": count(advice, "replaced"),
                          "wrongly_rejected": count(advice, "reject")},
        "whole_answers": {"total": len(whole), "empty_or_unusable": sum(w["got"] == "unusable" for w in whole),
                          "as_expected": sum(w["got"] == w["expected_result"] for w in whole), "rows": whole},
        "unsupported_accepted": [f"{r['id']} {r['text']}" for r in unsupported if r["got"] == "accept"],
        "valid_not_kept": [f"{r['id']} ({r['got']}: {r['reason']}) {r['text']}" for r in valid + advice if r["got"] != "accept"],
        "unresolved_labels": unresolved,
        "by_category": {k: dict(v) for k, v in sorted(by_category.items())},
        "rows": rows,
    }


def _write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _print(data):
    u, v, a, w = data["unsupported_claims"], data["valid_claims"], data["useful_advice"], data["whole_answers"]
    print(f"rules {data['rules_version']}: unsupported {u['total']}: accepted {u['accepted']}, rejected {u['rejected']}, "
          f"replaced {u['replaced']} | valid {v['total']}: retained {v['retained']}, replaced {v['unnecessarily_replaced']}, "
          f"rejected {v['wrongly_rejected']} | advice {a['total']}: retained {a['retained']} | whole answers: "
          f"{w['empty_or_unusable']} unusable, {w['as_expected']}/{w['total']} as expected | unresolved {data['unresolved_labels']}")
    for line in data["unsupported_accepted"]:
        print("  WRONGLY ACCEPTED", line)
    for line in data["valid_not_kept"]:
        print("  NOT KEPT AS WRITTEN", line)


def main(argv):
    data = run()
    if "--before-changes" in argv:
        if BEFORE_PATH.exists():
            print("the run before the Phase 3G.1 changes is already recorded; it is never rewritten")
            return 1
        _write(BEFORE_PATH, data)
        _print(data)
        return 0
    if "--check" in argv:
        same = RESULTS_PATH.exists() and json.loads(RESULTS_PATH.read_text(encoding="utf-8")) == json.loads(json.dumps(data))
        print("phase3g1 claim results reproduced exactly" if same else "phase3g1 claim results CHANGED")
        return 0 if same else 1
    if "--print" not in argv:
        _write(RESULTS_PATH, data)
    _print(data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
