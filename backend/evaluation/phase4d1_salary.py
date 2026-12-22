"""
Phase 4D.1: the salary evaluation (labels version 4d1.1,
ground_truth/phase4d1_salary_policy.md) of the salary reader
(services/salary.py with the posting reader in services/job_understanding.py).

    cd <an empty temporary folder>
    PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d1_salary [--check]

- (no option): dev and regression -> results/phase4d1_salary.json. Refused
  once the held-out set has been run (the reader is frozen by then).
- --before: dev and regression with the reader as it was before Phase 4D.1
  -> results/phase4d1_salary_before.json (run once, on the 4c.1 reader).
- --heldout-once: the fresh held-out set, run ONE time after the reader is
  frozen; refuses to run again.
- --after-freeze: dev and regression with the reader as changed after the
  held-out run (rules 4d1.2) -> results/phase4d1_salary_after_freeze.json.
  The held-out set is never run again.
- --check: every recorded set is reproduced exactly (a file made with another
  reader version says so: reproduce it with that version's code).

Nothing is fetched; no AI; no database.
"""

import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
SETS = {"dev": HERE / "dataset" / "salary_phase4d1_dev.json",
        "heldout": HERE / "dataset" / "salary_phase4d1_heldout.json",
        "regression": HERE / "dataset" / "salary_phase4d1_regression.json"}
RESULTS = HERE / "results" / "phase4d1_salary.json"
BEFORE = HERE / "results" / "phase4d1_salary_before.json"
AFTER_FREEZE = HERE / "results" / "phase4d1_salary_after_freeze.json"
FIELDS = ("kind", "min", "max", "currency", "period")
PAY_KINDS = ("salary", "stipend", "one_time")
TARGETS = {"cases_fully_correct": 0.90, "statement_precision": 0.98, "statement_recall": 0.85,
           "invented_currencies": 0, "invented_periods": 0, "false_claims": 0}


def posting(case, number, source="Board A"):
    record = {"provider": "board_a", "kind": "evaluation"}
    record.update(case.get("provider") or {})
    return {"id": number, "title": case.get("title"), "company": "Example Works",
            "location": case.get("location"), "description": case.get("description") or "",
            "source": source, "search_details": {"keyword": "job", "source_record": record}}


def reader_version():
    from services import job_understanding
    return job_understanding.RULES_VERSION


def readings(job):
    """The reader's statements, each with where its quote sits in the posting text."""
    from services import salary
    from services.job_understanding import posting_text
    text = posting_text(job.get("description") or "")["text"]
    out, used = [], set()
    for statement in salary.statements(job):
        item = {key: statement.get(key) for key in ("origin", *FIELDS)}
        where = None
        if statement.get("origin") == "description":
            span = statement.get("span")
            if isinstance(span, (list, tuple)) and len(span) == 2:
                where = (span[0], span[1])
            elif statement.get("text"):
                # Readers without offsets (4c.1): the first unused place of the quote.
                start = text.find(statement["text"])
                while start in used and start != -1:
                    start = text.find(statement["text"], start + 1)
                if start != -1:
                    used.add(start)
                    where = (start, start + len(statement["text"]))
        item["where"] = list(where) if where else None
        out.append(item)
    commission_only = getattr(salary, "commission_only", None)
    return out, bool(commission_only(job)) if callable(commission_only) else False


def pair(case, labels, got):
    """[(label or None, reading or None)]: provider by order, description by overlapping text."""
    from services.job_understanding import posting_text
    text = posting_text(case.get("description") or "")["text"]
    pairs = []
    want = [s for s in labels if s["origin"] == "provider"]
    have = [s for s in got if s["origin"] == "provider"]
    for index in range(max(len(want), len(have))):
        pairs.append((want[index] if index < len(want) else None, have[index] if index < len(have) else None))
    want = [s for s in labels if s["origin"] == "description"]
    spans = []
    for s in want:
        start = text.find(s["span"])
        spans.append((start, start + len(s["span"])))
    taken = [False] * len(want)
    for reading in (s for s in got if s["origin"] == "description"):
        where = reading.get("where")
        match = None
        if where:
            for index, (start, end) in enumerate(spans):
                if not taken[index] and where[0] < end and start < where[1]:
                    match = index
                    break
        if match is None:
            pairs.append((None, reading))
        else:
            taken[match] = True
            pairs.append((want[match], reading))
    for index, label in enumerate(want):
        if not taken[index]:
            pairs.append((label, None))
    return pairs


def empty_measures():
    return {
        "cases": 0, "posting_cases": 0, "cases_fully_correct": 0,
        "statements": {"labelled": 0, "read": 0, "paired": 0, "missed": 0, "unsupported": 0},
        "statement_precision": None, "statement_recall": None,
        "amount": {"correct": 0, "of": 0}, "currency": {"correct": 0, "of": 0}, "period": {"correct": 0, "of": 0},
        "kind": {"correct": 0, "of": 0},
        "invented_currencies": 0, "invented_periods": 0, "missed_currencies": 0, "missed_periods": 0,
        "unsupported_salary_attribution": [],
        "commission_only": {"correct": 0, "of": 0},
        "multi_source": {"correct": 0, "of": 0},
    }


def clean(statement):
    return None if statement is None else {key: statement.get(key) for key in ("origin", *FIELDS)}


def score_posting(case, measures, disagreements):
    labels = case["labels"]
    got, commission_only = readings(posting(case, 1))
    ok = True
    measures["statements"]["labelled"] += len(labels)
    measures["statements"]["read"] += len(got)

    def disagree(field, want, have, where):
        nonlocal ok
        ok = False
        disagreements.append({"case": case["id"], "where": where, "field": field, "label": want, "reading": have})

    for want, have in pair(case, labels, got):
        where = (want or have)["origin"]
        if want is None:
            measures["statements"]["unsupported"] += 1
            if have["kind"] in PAY_KINDS:
                measures["unsupported_salary_attribution"].append(
                    {"case": case["id"], "reading": clean(have), "label": None})
            disagree("statement", None, clean(have), where)
            continue
        if have is None:
            measures["statements"]["missed"] += 1
            disagree("statement", clean(want), None, where)
            continue
        measures["statements"]["paired"] += 1
        if have["kind"] in PAY_KINDS and want["kind"] not in PAY_KINDS:
            measures["unsupported_salary_attribution"].append(
                {"case": case["id"], "reading": clean(have), "label": clean(want)})
        for field, key in (("amount", ("min", "max")), ("kind", ("kind",)), ("currency", ("currency",)),
                           ("period", ("period",))):
            measures[field]["of"] += 1
            if all(want[k] == have[k] for k in key):
                measures[field]["correct"] += 1
                continue
            if field in ("currency", "period"):
                if want[field] is None:
                    measures[f"invented_{'currencies' if field == 'currency' else 'periods'}"] += 1
                elif have[field] is None:
                    measures[f"missed_{'currencies' if field == 'currency' else 'periods'}"] += 1
            disagree(field, [want[k] for k in key] if len(key) > 1 else want[key[0]],
                     [have[k] for k in key] if len(key) > 1 else have[key[0]], where)
    measures["commission_only"]["of"] += 1
    if commission_only == case["commission_only"]:
        measures["commission_only"]["correct"] += 1
    else:
        disagree("commission_only", case["commission_only"], commission_only, "case")
    return ok, {"statements": [clean(s) | {"where": s["where"]} for s in got], "commission_only": commission_only}


def score_multi(case, measures, disagreements):
    from services import salary
    jobs = [posting({**member, "title": case["title"], "location": case["location"]}, number,
                    f"Board {chr(64 + number)}") for number, member in enumerate(case["members"], start=1)]
    by_source = {job["id"]: salary.statements(job) for job in jobs}
    got = salary.conflict(by_source)
    measures["multi_source"]["of"] += 1
    shown = {str(key): [clean(s) for s in items] for key, items in by_source.items()}
    if got == case["expected_conflict"]:
        measures["multi_source"]["correct"] += 1
        return True, {"conflict": got, "statements": shown}
    disagreements.append({"case": case["id"], "where": "sources", "field": "conflict",
                          "label": case["expected_conflict"], "reading": got})
    return False, {"conflict": got, "statements": shown}


def ratio(part, whole):
    return round(part / whole, 4) if whole else None


def evaluate_set(name):
    data = json.loads(SETS[name].read_text(encoding="utf-8"))
    measures, disagreements, cases = empty_measures(), [], []
    for case in data["cases"]:
        measures["cases"] += 1
        if "members" in case:
            ok, got = score_multi(case, measures, disagreements)
        else:
            measures["posting_cases"] += 1
            ok, got = score_posting(case, measures, disagreements)
        measures["cases_fully_correct"] += int(ok)
        cases.append({"id": case["id"], "areas": case["areas"], "correct": ok, "reading": got})
    st = measures["statements"]
    measures["statement_precision"] = ratio(st["paired"], st["read"])
    measures["statement_recall"] = ratio(st["paired"], st["labelled"])
    measures["cases_fully_correct_share"] = ratio(measures["cases_fully_correct"], measures["cases"])
    if name == "regression":
        claims = data["false_claims"]
        measures["false_claims"] = [
            {"case": c["id"], "pay_readings": [s for s in c["reading"]["statements"] if s["kind"] in PAY_KINDS]}
            for c in cases if c["id"] in claims]
        measures["false_claims_remaining"] = sum(1 for c in measures["false_claims"] if c["pay_readings"])
    return {"labels_version": data["labels_version"], "measures": measures, "disagreements": disagreements,
            "cases": cases}


def targets(measures, false_claims):
    values = {"cases_fully_correct": measures["cases_fully_correct_share"],
              "statement_precision": measures["statement_precision"],
              "statement_recall": measures["statement_recall"],
              "invented_currencies": measures["invented_currencies"],
              "invented_periods": measures["invented_periods"], "false_claims": false_claims}
    out = {}
    for key, goal in TARGETS.items():
        value = values[key]
        met = value is not None and (value >= goal if isinstance(goal, float) else value <= goal)
        out[key] = {"value": value, "target": (f">= {goal:.0%}" if isinstance(goal, float) else f"= {goal}"),
                    "met": met}
    return out


def evaluate(names):
    report = {"policy": "ground_truth/phase4d1_salary_policy.md", "reader_rules": reader_version(), "sets": {}}
    for name in names:
        report["sets"][name] = evaluate_set(name)
    if "dev" in report["sets"] and "regression" in report["sets"]:
        report["dev_targets"] = targets(report["sets"]["dev"]["measures"],
                                        report["sets"]["regression"]["measures"]["false_claims_remaining"])
    return report


def summary(name, result):
    m = result["measures"]
    st = m["statements"]
    return (f"{name}: {m['cases_fully_correct']}/{m['cases']} fully correct; statements {st['paired']}/{st['read']} "
            f"read paired (precision {m['statement_precision']}), {st['paired']}/{st['labelled']} labelled found "
            f"(recall {m['statement_recall']}); amount {m['amount']['correct']}/{m['amount']['of']}, currency "
            f"{m['currency']['correct']}/{m['currency']['of']}, period {m['period']['correct']}/{m['period']['of']}, "
            f"kind {m['kind']['correct']}/{m['kind']['of']}; invented currencies {m['invented_currencies']}, periods "
            f"{m['invented_periods']}; unsupported salary attribution {len(m['unsupported_salary_attribution'])}; "
            f"commission-only {m['commission_only']['correct']}/{m['commission_only']['of']}; multi-source "
            f"{m['multi_source']['correct']}/{m['multi_source']['of']}"
            + (f"; false claims remaining {m['false_claims_remaining']}" if "false_claims_remaining" in m else ""))


def dump(report):
    return json.dumps(report, indent=1, ensure_ascii=False) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--before", action="store_true")
    group.add_argument("--heldout-once", action="store_true")
    group.add_argument("--after-freeze", action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    sys.path.insert(0, str(BACKEND))
    recorded = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else None

    if args.check:
        ok = True
        for path in (RESULTS, BEFORE, AFTER_FREEZE):
            if not path.exists():
                continue
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["reader_rules"] != reader_version():
                print(f"{path.name}: made with reader {saved['reader_rules']}; reproduce it with that version")
                continue
            report = evaluate(list(saved["sets"]))
            for note in ("heldout_run", "after_freeze"):
                if note in saved:
                    report[note] = saved[note]
            same = dump(report) == path.read_text(encoding="utf-8")
            print(f"{path.name}: " + ("same" if same else "DIFFERENT"))
            ok = ok and same
        return 0 if ok else 1

    if args.before:
        report = evaluate(["dev", "regression"])
        for name, result in report["sets"].items():
            print(summary(name, result))
        BEFORE.write_text(dump(report), encoding="utf-8")
        return 0

    if args.after_freeze:
        if recorded is None or "heldout_run" not in recorded:
            sys.exit("Only for a reader changed after the held-out run.")
        if recorded["heldout_run"]["reader_rules"] == reader_version():
            sys.exit("The reader has not changed since the held-out run.")
        report = evaluate(["dev", "regression"])
        report["after_freeze"] = {
            "frozen_reader": recorded["heldout_run"]["reader_rules"],
            "note": "dev and regression only: the held-out set was run once, with the frozen reader, and is not run again"}
        for name, result in report["sets"].items():
            print(summary(name, result))
        AFTER_FREEZE.write_text(dump(report), encoding="utf-8")
        return 0

    if args.heldout_once:
        if recorded is None or "dev" not in recorded["sets"]:
            sys.exit("Record the frozen reader's dev results first.")
        if "heldout" in recorded["sets"] or "heldout_run" in recorded:
            sys.exit("The held-out set has already been run once; it is not run again.")
        if recorded["reader_rules"] != reader_version():
            sys.exit("The reader changed after the dev results were recorded.")
        report = evaluate(["dev", "regression", "heldout"])
        if {k: report["sets"][k] for k in ("dev", "regression")} != {k: recorded["sets"][k] for k in ("dev", "regression")}:
            sys.exit("The dev or regression results differ from the recorded ones: the reader is not frozen.")
        report["heldout_run"] = {"runs": 1, "reader_rules": reader_version(),
                                 "note": "run once after the reader was frozen; nothing was changed after it"}
        print(summary("heldout", report["sets"]["heldout"]))
        RESULTS.write_text(dump(report), encoding="utf-8")
        return 0

    if recorded is not None and ("heldout" in recorded["sets"] or "heldout_run" in recorded):
        sys.exit("The held-out set has been run: the reader is frozen and its results are not rewritten.")
    report = evaluate(["dev", "regression"])
    for name, result in report["sets"].items():
        print(summary(name, result))
    for key, value in report["dev_targets"].items():
        print(f"  target {key}: {value['value']} ({value['target']}) {'met' if value['met'] else 'MISSED'}")
    RESULTS.write_text(dump(report), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
