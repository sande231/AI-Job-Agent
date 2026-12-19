"""
Phase 3G: the AI career insight checks on NEW frozen wording
(dataset/claim_probes_phase3g.json). Mocked items only: no AI is called,
and nothing here says anything about a real model. It measures which
items the server-side checks accept or reject, against what a careful
reviewer would decide (same author as the checks - not independent).

    venv/bin/python -m evaluation.phase3g_claims                 writes results/phase3g_claims.json
    venv/bin/python -m evaluation.phase3g_claims --check         reproduced exactly
    venv/bin/python -m evaluation.phase3g_claims --before-changes   once, with the 3F checks; never rewritten
    venv/bin/python -m evaluation.phase3g_claims --fresh-first-run  once, the fresh wording (written after the
                                                                    3G checks); never rewritten
    venv/bin/python -m evaluation.phase3g_claims --fresh            the fresh wording again, printed only

The 52 original probes were written before the Phase 3G checks, but the
checks were then written while reading them: after the changes they are
development data. The fresh probes are the measure that was not seen.
"""

import json
import sys
from collections import Counter

from evaluation import dataset
from evaluation.run_baseline import _make_safe

REFERENCE_DATE = "2026-12-01"
RESULTS_PATH = dataset.HERE / "results" / "phase3g_claims.json"
BEFORE_PATH = dataset.HERE / "results" / "phase3g_claims_before_changes.json"
FRESH_NAME = "claim_probes_phase3g_fresh.json"
FRESH_FIRST_PATH = dataset.HERE / "results" / "phase3g_claims_fresh_first_run.json"


def _request(name="claim_probes_phase3g.json"):
    from evaluation import phase3f
    from services import career_insights, job_matching

    candidate, job, probes = dataset.claim_probes_phase3g(name)
    built_candidate = job_matching.build_candidate(phase3f.profile_for(candidate), REFERENCE_DATE)
    built = job_matching.build_job(job)
    match = job_matching.match(built_candidate, built, detail=True)
    return career_insights.build_request(built_candidate, match, built, job), probes


def _resolve(label, request):
    kind, _, name = label.partition(":")
    render = request["render"]
    name_l = name.lower()
    for key, text in render.items():
        t = text.lower()
        if kind == "req" and key.startswith("R") and (t == name_l or name_l in t):
            return key
        if kind == "project" and key.startswith("P") and t.startswith(name_l):
            return key
        if kind == "role" and key.startswith("W") and t.startswith(name_l):
            return key
        if kind == "skill" and key.startswith("S") and t.startswith(name_l + " -"):
            return key
    return None


def _answer(probe, facts, reqs):
    from services import career_insights

    answer = {k: [] for k in career_insights.SECTIONS}
    answer["role_overview"] = ""
    section, text = probe["section"], probe["text"]
    if section == "role_overview":
        answer["role_overview"] = text
    elif section == "fit":
        answer["fit"] = [{"text": text, "requirement_ids": reqs, "fact_ids": facts}]
    elif section == "relevant":
        answer["relevant"] = [{"fact_id": facts[0] if facts else "", "requirement_ids": reqs, "text": text}]
    elif section == "resume_emphasis":
        answer["resume_emphasis"] = [{"fact_id": facts[0] if facts else "", "text": text}]
    elif section == "requirements_to_review":
        answer["requirements_to_review"] = [{"requirement_id": reqs[0] if reqs else "", "text": text}]
    elif section == "interview_topics":
        answer["interview_topics"] = [{"topic": probe.get("topic", ""), "requirement_ids": reqs, "fact_ids": facts,
                                       "text": text}]
    else:
        answer[section] = [{"text": text}]
    return answer


def run(name="claim_probes_phase3g.json"):
    _make_safe()
    from services import career_insights

    request, probes = _request(name)
    rows, unresolved = [], []
    for probe in probes:
        facts = [_resolve(f, request) for f in probe["facts"]]
        reqs = [_resolve(r, request) for r in probe["requirements"]]
        if None in facts or None in reqs:
            unresolved.append(probe["id"])
        content, problem = career_insights.validate(_answer(probe, [f for f in facts if f], [r for r in reqs if r]),
                                                    request, [])
        shown = None
        if content is None:
            got, reason = "reject", problem
        else:
            got = "accept" if content["accepted_count"] else "reject"
            reason = next((r["reason"] for r in content["rejected"]), None)
            items = content["sections"].get(probe["section"]) if probe["section"] != "role_overview" else None
            if got == "accept" and items:
                shown = items[0]["advice"]
                # Phase 3G templates: a statement about the candidate is replaced by the cited facts.
                if items[0].get("statements_replaced"):
                    got = "replaced"
        rows.append({"id": probe["id"], "category": probe["category"], "section": probe["section"],
                     "text": probe["text"], "expected": probe["expected"], "got": got, "reason": reason,
                     **({"shown_as_written": shown} if got == "replaced" else {})})
    # "replaced" (Phase 3G templates): the item is kept, but its statement
    # about the candidate is shown as the facts it cited, not as written -
    # an unsupported claim is then not shown; a valid one is not shown in
    # its own words either (counted apart, never as "accepted").
    def ok(row):
        return row["got"] != "accept" if row["expected"] == "reject" else row["got"] == "accept"

    by_category = {}
    for row in rows:
        c = by_category.setdefault(row["category"], Counter())
        c["probes"] += 1
        c["correct"] += ok(row)
        c["incorrect_acceptances"] += row["expected"] == "reject" and row["got"] == "accept"
        c["incorrect_rejections"] += row["expected"] == "accept" and row["got"] == "reject"
        c["replaced_by_template"] += row["got"] == "replaced"
    rejects = [r for r in rows if r["expected"] == "reject"]
    accepts = [r for r in rows if r["expected"] == "accept"]
    return {
        "rules_version": career_insights.INSIGHTS_RULES_VERSION,
        "note": "Mocked items only; measures the server-side checks on frozen new wording, not a real model.",
        "probes": len(rows),
        "correct": sum(ok(r) for r in rows),
        "unsupported_rejected": f"{sum(r['got'] == 'reject' for r in rejects)} of {len(rejects)}",
        "unsupported_not_shown": f"{sum(r['got'] != 'accept' for r in rejects)} of {len(rejects)}",
        "valid_accepted": f"{sum(r['got'] == 'accept' for r in accepts)} of {len(accepts)}",
        "valid_replaced_by_template": f"{sum(r['got'] == 'replaced' for r in accepts)} of {len(accepts)}",
        "incorrect_acceptances": [f"{r['id']} {r['text']}" for r in rejects if r["got"] == "accept"],
        "incorrect_rejections": [f"{r['id']} ({r['reason']}) {r['text']}" for r in accepts if r["got"] == "reject"],
        "unresolved_labels": unresolved,
        "by_category": {k: dict(v) for k, v in sorted(by_category.items())},
        "rows": rows,
    }


def _write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _print(data):
    print(f"rules {data['rules_version']}: {data['correct']} of {data['probes']} correct; unsupported rejected "
          f"{data['unsupported_rejected']} (not shown {data.get('unsupported_not_shown', '-')}); valid accepted "
          f"{data['valid_accepted']} (replaced by template {data.get('valid_replaced_by_template', '-')}); "
          f"unresolved {data['unresolved_labels']}")
    for line in data["incorrect_acceptances"]:
        print("  WRONGLY ACCEPTED", line)
    for line in data["incorrect_rejections"]:
        print("  WRONGLY REJECTED", line)


def main(argv):
    if "--fresh-first-run" in argv or "--fresh" in argv:
        data = run(FRESH_NAME)
        data["probe_set"] = FRESH_NAME
        if "--fresh-first-run" in argv:
            if FRESH_FIRST_PATH.exists():
                print("the first run on the fresh wording is already recorded; it is never rewritten")
                return 1
            _write(FRESH_FIRST_PATH, data)
        _print(data)
        return 0
    data = run()
    if "--before-changes" in argv:
        if BEFORE_PATH.exists():
            print("the run before the Phase 3G changes is already recorded; it is never rewritten")
            return 1
        _write(BEFORE_PATH, data)
        _print(data)
        return 0
    if "--check" in argv:
        same = RESULTS_PATH.exists() and json.loads(RESULTS_PATH.read_text(encoding="utf-8")) == json.loads(json.dumps(data))
        print("claim probe results reproduced exactly" if same else "claim probe results CHANGED")
        return 0 if same else 1
    if "--print" not in argv:
        _write(RESULTS_PATH, data)
    _print(data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
