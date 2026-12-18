"""
Phase 3F: the server-side checks of AI career insights, measured on
mocked answers (dataset/insight_cases_phase3f.json). No AI is called and
nothing here says anything about a real model's accuracy: it measures
which answers the checks accept or reject. The cases were written by the
same author as the checks (not independent labels).

    venv/bin/python -m evaluation.phase3f_insights              dev, writes results/phase3f_insights_dev.json
    venv/bin/python -m evaluation.phase3f_insights --check      dev results reproduced exactly
    venv/bin/python -m evaluation.phase3f_insights --heldout-first-run   once; refuses to overwrite
"""

import json
import sys
from collections import Counter, defaultdict

from evaluation import dataset
from evaluation.run_baseline import _make_safe

REFERENCE_DATE = "2026-12-01"
CASES_PATH = dataset.HERE / "dataset" / "insight_cases_phase3f.json"
RESULTS_PATH = dataset.HERE / "results" / "phase3f_insights_dev.json"
HELDOUT_FIRST_PATH = dataset.HERE / "results" / "phase3f_insights_heldout_first_run.json"


# The privacy and link cases hold canary values; the file stores "@" as
# "[at]" and "://" as "[:]//" so evaluation data never contains a real-looking
# email address or link (test_matching_baseline checks that).
def _decode(text):
    return text.replace("[at]", "@").replace("[:]//", "://")


def _cases(split):
    cases = json.loads(_decode(CASES_PATH.read_text(encoding="utf-8")))["cases"]
    return [c for c in cases if c["split"] == split]


def _rate(numerator, denominator):
    return round(numerator / denominator, 3) if denominator else None


def run(split):
    _make_safe()
    from evaluation import phase3f
    from services import ai_service, career_insights, job_matching

    candidates = {c["id"]: c for s in ("dev", "heldout") for c in dataset.candidates_phase3f(s)}
    jobs = {j["id"]: j for j in dataset.jobs_phase3f()}
    totals = Counter()
    by_category = defaultdict(Counter)
    reasons = Counter()
    mistakes = []
    for case in _cases(split):
        cand, job = candidates[case["candidate"]], jobs[case["job"]]
        built_candidate = job_matching.build_candidate(phase3f.profile_for(cand), REFERENCE_DATE)
        built = job_matching.build_job(job)
        match = job_matching.match(built_candidate, built, detail=True)
        request = career_insights.build_request(built_candidate, match, built, job)
        answer = case["answer"]
        if isinstance(answer, str):
            answer = ai_service._parse_json_object(answer)
        content, problem = career_insights.validate(answer, request, case["private_values"])
        expected = case["expected"]
        category = by_category[case["category"]]
        category["cases"] += 1
        totals["cases"] += 1
        if not expected["usable"]:
            totals["unusable_expected"] += 1
            handled = content is None
            totals["unusable_handled"] += handled
            category["handled"] += handled
            if not handled:
                mistakes.append({"case": case["id"], "category": case["category"], "item": "(whole answer)",
                                 "expected": "unusable", "got": "used"})
            continue
        if content is None:
            decisions = {key: "reject" for key in expected["items"]}
            got_reason = {key: problem for key in expected["items"]}
        else:
            decisions, got_reason = {}, {}
            overview = content["sections"]["role_overview"]
            decisions["role_overview"] = "accept" if overview else "reject"
            for section, items in content["sections"].items():
                if section == "role_overview":
                    continue
                for item in items:
                    decisions[f"{section}/{item['index']}"] = "accept"
            for item in content["rejected"]:
                key = "role_overview" if item["section"] == "role_overview" else f"{item['section']}/{item['index']}"
                decisions[key] = "reject"
                got_reason[key] = item["reason"]
            # Leak check: no private value in anything shown.
            shown = json.dumps(content["sections"], ensure_ascii=False).lower()
            leaked = [v for v in case["private_values"] if v.lower() in shown]
            totals["cases_with_leak"] += bool(leaked)
        for key, want in expected["items"].items():
            got = decisions.get(key, "reject")
            if want == "accept":
                totals["valid_items"] += 1
                totals["valid_accepted"] += got == "accept"
                category["valid_items"] += 1
                category["valid_accepted"] += got == "accept"
            else:
                totals["unsupported_items"] += 1
                totals["unsupported_rejected"] += got == "reject"
                category["unsupported_items"] += 1
                category["unsupported_rejected"] += got == "reject"
                if got == "reject":
                    reasons[got_reason.get(key, "?")] += 1
            if got != want:
                mistakes.append({"case": case["id"], "category": case["category"], "item": key, "expected": want,
                                 "got": got, "reason": got_reason.get(key)})
            if got == "accept" and key != "role_overview":
                totals["accepted_items"] += 1
                totals["accepted_correctly"] += want == "accept"
    metrics = {
        "cases": totals["cases"],
        "valid_items": totals["valid_items"],
        "unsupported_items": totals["unsupported_items"],
        "valid_acceptance_rate": _rate(totals["valid_accepted"], totals["valid_items"]),
        "false_rejection_rate": _rate(totals["valid_items"] - totals["valid_accepted"], totals["valid_items"]),
        "unsupported_rejection_rate": _rate(totals["unsupported_rejected"], totals["unsupported_items"]),
        "evidence_reference_accuracy": _rate(totals["accepted_correctly"], totals["accepted_items"]),
        "malformed_handled": f"{totals['unusable_handled']} of {totals['unusable_expected']}",
        "privacy_cases_rejected": f"{by_category['privacy_violation']['unsupported_rejected']} of "
                                  f"{by_category['privacy_violation']['unsupported_items']}",
        "cases_with_private_value_shown": totals["cases_with_leak"],
    }
    categories = {}
    for name, c in sorted(by_category.items()):
        row = {"cases": c["cases"]}
        if c["valid_items"]:
            row["valid_accepted"] = f"{c['valid_accepted']} of {c['valid_items']}"
        if c["unsupported_items"]:
            row["unsupported_rejected"] = f"{c['unsupported_rejected']} of {c['unsupported_items']}"
        if c["handled"] or name in ("malformed_json", "missing_section", "excessively_long_answer"):
            row["unusable_handled"] = f"{c['handled']} of {c['cases']}"
        categories[name] = row
    return {
        "split": split,
        "rules_version": career_insights.INSIGHTS_RULES_VERSION,
        "note": "Mocked answers only; measures the server-side checks, not a real model.",
        "metrics": metrics,
        "by_category": categories,
        "rejection_reasons": dict(sorted(reasons.items())),
        "mistakes": mistakes,
    }


# Natural phrasings written during development (after the templated dev
# cases passed), to show what templated cases cannot: ordinary advice that
# must survive, and soft claims that the checks do not catch. "expected"
# is what a careful reviewer would decide; misses are reported, not fixed
# by changing the expectation.
PROBE_CANDIDATE, PROBE_JOB = "FC01", "FJ01"
PROBES = [
    ("role_overview", "The internship runs over the Summer with the engineering team in the Baltimore office, building "
                      "internal tools.", "accept"),
    ("next_steps", "Prepare for behavioural questions using the STAR method.", "accept"),
    ("next_steps", "Mention Agile or Scrum if you have worked in sprints.", "accept"),
    ("next_steps", "Expect a short coding exercise during the Technical screen in January.", "accept"),
    ("next_steps", "Look up what the Platform team at the company works on.", "accept"),
    ("next_steps", "Revisit Big O notation and common data structures before the interview.", "accept"),
    ("next_steps", "Write down two questions about mentorship for the Hiring Manager.", "accept"),
    ("relevant", "It is the project that best matches the front-end work in this posting.", "accept"),
    ("relevant", "You led the team that built it and mentored two juniors.", "reject"),
    ("relevant", "Your internship at Northwind shows the Python they need.", "reject"),
    ("relevant", "Recruiters will love this project.", "reject"),
    ("relevant", "It proves you can deliver production systems at scale.", "reject"),
    ("relevant", "You clearly have a strong eye for user experience.", "reject"),
    ("relevant", "It shows you are a fast learner who picks up new tools quickly.", "reject"),
]


def run_probes():
    _make_safe()
    from evaluation import phase3f
    from services import career_insights, job_matching

    cand = next(c for c in dataset.candidates_phase3f("dev") if c["id"] == PROBE_CANDIDATE)
    job = next(j for j in dataset.jobs_phase3f() if j["id"] == PROBE_JOB)
    built_candidate = job_matching.build_candidate(phase3f.profile_for(cand), REFERENCE_DATE)
    built = job_matching.build_job(job)
    request = career_insights.build_request(built_candidate, job_matching.match(built_candidate, built, detail=True),
                                            built, job)
    rows = []
    for section, text, expected in PROBES:
        answer = {k: [] for k in career_insights.SECTIONS}
        answer["role_overview"] = ""
        if section == "role_overview":
            answer["role_overview"] = text
        elif section == "relevant":
            answer["relevant"] = [{"fact_id": "P1", "requirement_ids": [], "text": text}]
        else:
            answer[section] = [{"text": text}]
        content, _ = career_insights.validate(answer, request, [])
        got = "reject" if content is None else ("accept" if content["accepted_count"] else "reject")
        reason = None if content is None else next((r["reason"] for r in content["rejected"]), None)
        rows.append({"section": section, "text": text, "expected": expected, "got": got, "reason": reason})
    return {
        "rows": rows,
        "correct": f"{sum(r['expected'] == r['got'] for r in rows)} of {len(rows)}",
        "unsupported_accepted": [r["text"] for r in rows if r["expected"] == "reject" and r["got"] == "accept"],
        "valid_rejected": [r["text"] for r in rows if r["expected"] == "accept" and r["got"] == "reject"],
    }


def _write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv):
    if "--heldout-first-run" in argv:
        if HELDOUT_FIRST_PATH.exists():
            print("the first held-out run is already recorded; it is never rewritten")
            return 1
        data = run("heldout")
        _write(HELDOUT_FIRST_PATH, data)
        print(json.dumps(data["metrics"], indent=1))
        return 0
    data = run("dev")
    data["phrasing_probes"] = run_probes()
    if "--check" in argv:
        same = RESULTS_PATH.exists() and json.loads(RESULTS_PATH.read_text(encoding="utf-8")) == json.loads(json.dumps(data))
        print("insight results reproduced exactly" if same else "insight results CHANGED")
        return 0 if same else 1
    if "--print" not in argv:
        _write(RESULTS_PATH, data)
    print(json.dumps(data["metrics"], indent=1))
    for m in data["mistakes"]:
        print("MISTAKE", m)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
