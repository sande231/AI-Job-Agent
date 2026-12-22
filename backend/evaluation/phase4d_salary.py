"""
Phase 4D: the salary evaluation (labels version 4d.1) of the salary reader
as it is (rules 4c.1: services/salary.py and the Phase 3C.1 posting reader).

    cd <an empty temporary folder>
    PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d_salary [--check]

Reads dataset/salary_phase4d_dev.json and salary_phase4d_heldout.json (frozen
labels, ground_truth/phase4d_salary_label_guide.md) and writes
results/phase4d_salary.json: each set's measures apart, and every
disagreement. Nothing is fetched; no AI; no database.
"""

import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
SETS = {"dev": HERE / "dataset" / "salary_phase4d_dev.json",
        "heldout": HERE / "dataset" / "salary_phase4d_heldout.json"}
RESULTS = HERE / "results" / "phase4d_salary.json"
FIELDS = ("kind", "min", "max", "currency", "period")


def posting(case, number, source="Board A"):
    record = {"provider": "board_a", "kind": "evaluation"}
    record.update(case.get("provider") or {})
    return {"id": number, "title": case.get("title", "Data Analyst Intern"), "company": "Example Analytics",
            "location": case.get("location", "Remote"), "description": case.get("description") or "",
            "source": source, "search_details": {"keyword": "analyst", "source_record": record}}


def reading(job):
    from services import salary
    return [{key: statement.get(key) for key in ("origin", *FIELDS)} for statement in salary.statements(job)]


def pairs(labels, readings):
    """Labelled and read statements, paired by position within each origin."""
    out = []
    for origin in ("provider", "description"):
        want = [s for s in labels if s["origin"] == origin]
        got = [s for s in readings if s["origin"] == origin]
        for index in range(max(len(want), len(got))):
            out.append((origin, index, want[index] if index < len(want) else None, got[index] if index < len(got) else None))
    return out


def empty_measures():
    facts = {"correct": 0, "of": 0, "unsupported_inferences": 0, "missed": 0, "wrong": 0}
    return {
        "cases": 0, "posting_cases": 0, "cases_fully_correct": 0,
        "statements": {"labelled": 0, "read": 0, "matched": 0, "missed": 0, "unsupported": 0},
        "amount": {"correct": 0, "of": 0},
        "currency": dict(facts), "period": dict(facts),
        "kind": {"correct": 0, "of": 0},
        "unsupported_inferences_total": 0,
        "conflict": {"correct": 0, "of": 0},
    }


def score_posting(case, measures, disagreements):
    labels = case["labels"]
    readings = reading(posting(case, 1))
    ok = True
    measures["statements"]["labelled"] += len(labels)
    measures["statements"]["read"] += len(readings)

    def disagree(field, want, got, where):
        nonlocal ok
        ok = False
        disagreements.append({"case": case["id"], "where": where, "field": field, "label": want, "reading": got})

    for origin, index, want, got in pairs(labels, readings):
        where = f"{origin}[{index}]"
        if want is None:
            measures["statements"]["unsupported"] += 1
            measures["unsupported_inferences_total"] += 1
            disagree("statement", None, got, where)
            continue
        if got is None:
            measures["statements"]["missed"] += 1
            disagree("statement", want, None, where)
            continue
        measures["statements"]["matched"] += 1
        measures["amount"]["of"] += 1
        if (want["min"], want["max"]) == (got["min"], got["max"]):
            measures["amount"]["correct"] += 1
        else:
            disagree("amount", [want["min"], want["max"]], [got["min"], got["max"]], where)
        measures["kind"]["of"] += 1
        if want["kind"] == got["kind"]:
            measures["kind"]["correct"] += 1
        else:
            disagree("kind", want["kind"], got["kind"], where)
        for field in ("currency", "period"):
            entry = measures[field]
            entry["of"] += 1
            if want[field] == got[field]:
                entry["correct"] += 1
                continue
            if want[field] is None:
                entry["unsupported_inferences"] += 1
                measures["unsupported_inferences_total"] += 1
            elif got[field] is None:
                entry["missed"] += 1
            else:
                entry["wrong"] += 1
            disagree(field, want[field], got[field], where)
    return ok, readings


def score_conflict(case, measures, disagreements):
    from services import salary
    jobs = [posting({**member, "title": case["title"], "location": case["location"]}, number, f"Board {chr(64 + number)}")
            for number, member in enumerate(case["members"], start=1)]
    by_source = {job["id"]: salary.statements(job) for job in jobs}
    got = salary.conflict(by_source)
    measures["conflict"]["of"] += 1
    readings = {str(job_id): [{key: s.get(key) for key in ("origin", *FIELDS)} for s in items]
                for job_id, items in by_source.items()}
    if got == case["expected_conflict"]:
        measures["conflict"]["correct"] += 1
        return True, {"conflict": got, "statements": readings}
    disagreements.append({"case": case["id"], "where": "sources", "field": "conflict",
                          "label": case["expected_conflict"], "reading": got})
    return False, {"conflict": got, "statements": readings}


def evaluate():
    from services.job_understanding import RULES_VERSION
    # Phase 4D.1: the reader's own version (4c.1 when the results file was made).
    report = {"labels_version": None,
              "reader": f"rules {RULES_VERSION} (services/salary.py with the Phase 3C.1 posting reader)",
              "guide": "ground_truth/phase4d_salary_label_guide.md", "sets": {}, "disagreements": {}, "cases": {}}
    for name, path in SETS.items():
        data = json.loads(path.read_text(encoding="utf-8"))
        report["labels_version"] = data["labels_version"]
        measures, disagreements, cases = empty_measures(), [], []
        for case in data["cases"]:
            measures["cases"] += 1
            if "members" in case:
                ok, got = score_conflict(case, measures, disagreements)
            else:
                measures["posting_cases"] += 1
                ok, got = score_posting(case, measures, disagreements)
            measures["cases_fully_correct"] += int(ok)
            cases.append({"id": case["id"], "areas": case["areas"], "correct": ok, "reading": got})
        report["sets"][name] = measures
        report["disagreements"][name] = disagreements
        report["cases"][name] = cases
    return report


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    sys.path.insert(0, str(BACKEND))
    report = evaluate()
    for name, measures in report["sets"].items():
        m = measures
        print(f"{name}: {m['cases_fully_correct']}/{m['cases']} cases fully correct; statements "
              f"{m['statements']['matched']} matched, {m['statements']['missed']} missed, "
              f"{m['statements']['unsupported']} unsupported; amount {m['amount']['correct']}/{m['amount']['of']}, "
              f"currency {m['currency']['correct']}/{m['currency']['of']}, period {m['period']['correct']}/{m['period']['of']}, "
              f"kind {m['kind']['correct']}/{m['kind']['of']}; unsupported inferences {m['unsupported_inferences_total']}; "
              f"conflicts {m['conflict']['correct']}/{m['conflict']['of']}")
    text = json.dumps(report, indent=1, ensure_ascii=False) + "\n"
    if args.check:
        same = RESULTS.exists() and RESULTS.read_text(encoding="utf-8") == text
        print("same as phase4d_salary.json" if same else "DIFFERENT from phase4d_salary.json")
        return 0 if same else 1
    RESULTS.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
