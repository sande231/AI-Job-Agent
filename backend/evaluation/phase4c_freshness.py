"""
Phase 4C evaluation: freshness, availability, expiration and salary.

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<backend> <backend>/venv/bin/python -m evaluation.phase4c_freshness
        [--check]      compare with results/phase4c_freshness.json instead of writing it
        [--variants]   run the metamorphic variants once (results/phase4c_freshness_variants.json)

Written with the policy (ground_truth/phase4c_freshness_policy.md) and the
matrix (dataset/freshness_phase4c.json) BEFORE any Phase 4C rule existed.
It drives the real app through its API (FastAPI TestClient, in process)
on a new temporary database per scenario, with scripted fake providers
and a deterministic clock. No network: sockets are refused. No AI. No
real database, resume, credentials or .env.

The contract it checks (frozen with it):
- every Phase 4C time comes from services.clock.utc_now(), called through
  the module, so it can be set here;
- GET /discovered-jobs and GET /discovered-jobs/{id} give each posting
  "freshness": {availability, age, state, posted, closes, first_seen_at,
  last_seen_at, evidence}, where posted/closes are {date, precision, text,
  source} or null and evidence is {kind, origin, at, ...} or null; and
  "opportunity_freshness": {availability, age, state, supported_by}
  (supported_by: a saved job id or null);
- GET /discovered-jobs/{id} gives "salary": {statements: [{origin, min,
  max, currency, period, symbol, text, kind, ...}], opportunity:
  {statements, sources, conflict}};
- the fake provider reads "closes", "status" and "salary_text" too.
The list and the details must agree on every posting's freshness.
"""

import argparse
import json
import os
import socket
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
DATASET = HERE / "dataset" / "freshness_phase4c.json"
VARIANTS = HERE / "dataset" / "freshness_phase4c_variants.json"
RESULTS = HERE / "results" / "phase4c_freshness.json"
VARIANT_RESULTS = HERE / "results" / "phase4c_freshness_variants.json"
SCHEMA_4B = BACKEND / "test_data" / "legacy_schemas" / "13_c6ae6de.sql"

FRESHNESS_KEYS = {"availability", "age", "state", "first_seen_at", "last_seen_at"}
SALARY_KEYS = ("origin", "min", "max", "currency", "period", "symbol", "text", "kind")
EXPLICIT_CLOSED = {"closing_date", "provider_status"}


def refuse_network():
    def refuse(*args, **kwargs):
        raise RuntimeError("a network connection was attempted")
    socket.socket.connect = refuse
    socket.create_connection = refuse
    socket.getaddrinfo = refuse


def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


class App:
    """The app, imported once inside a temporary folder."""

    def __init__(self, workdir):
        if os.environ.get("JOB_AGENT_TESTING") != "1":
            sys.exit("Run with JOB_AGENT_TESTING=1 (temporary databases only).")
        if Path.cwd().resolve() == BACKEND.resolve():
            sys.exit("Run from an empty temporary folder, not from backend/.")
        sys.path.insert(0, str(BACKEND))
        os.chdir(workdir)
        try:
            from services import clock
        except ImportError:
            sys.exit("services/clock.py is missing: Phase 4C is not implemented yet.")
        import main
        from fastapi.testclient import TestClient
        from conftest import create_all_tables
        from services.discovery import errors
        from services.discovery.base import SearchQuery
        from services.discovery.orchestrator import RETRY_TIMES, run_discovery
        from services.discovery.providers.fake import FakeProvider
        from services.job_discovery_service import raise_for_failure
        from test_candidate_profile import FULL_RESUME, make_pdf

        self.now = None
        clock.utc_now = lambda: self.now
        self.main = main
        self.client = TestClient(main.app)
        self.create_all_tables = create_all_tables
        self.retry_times = RETRY_TIMES
        self.resume = make_pdf(FULL_RESUME)

        class ScriptedProvider(FakeProvider):
            """Answers each search (keyword, or keyword@place) as the scenario says."""

            def __init__(self, spec):
                super().__init__(spec["id"], spec["name"], jobs=[], source_type=spec["source_type"])
                self.script = spec["results"]

            def fetch(self, query, page, page_size, timeout):
                self.requests.append({"keyword": query.keyword, "where": query.where, "page": page})
                key = f"{query.keyword}@{query.where}" if query.where else query.keyword
                if key not in self.script:
                    raise KeyError(f"the scenario has no answer for search {key!r}")
                answer = self.script[key]
                if isinstance(answer, dict) and "fail" in answer:
                    raise errors.ProviderFailure(answer["fail"], self.display_name,
                                                 retry_after=answer.get("retry_after"))
                jobs = answer["jobs"] if isinstance(answer, dict) else answer
                has_more = isinstance(answer, dict) and bool(answer.get("has_more"))
                start = (page - 1) * page_size
                chosen = [dict(job) for job in jobs[start:start + page_size]]
                end = start + len(chosen)
                return {"results": chosen, "total": end + 1 if has_more else len(jobs), "end": end}

        def providers_of(step):
            return [ScriptedProvider(spec) for spec in step["providers"]]

        def queries_of(step):
            return [SearchQuery(s["keyword"], s.get("where"), dict(s.get("filters") or {})) for s in step["searches"]]

        def fake_find(step):
            # As services/job_discovery_service.search_multiple_internship_categories.
            def search(results_per_category=1, plan=None, report=None, keywords=None):
                result = run_discovery(providers_of(step), queries_of(step), page_size=step["page_size"])
                if report is not None:
                    report.update(result.summary())
                raise_for_failure(result)
                return result.jobs
            return search

        def fake_preview(step):
            # As services/job_discovery_service.search_internships.
            def search(keyword=None, results_per_page=10, where=None, extra_params=None, report=None):
                result = run_discovery(providers_of(step), queries_of(step), page_size=step["page_size"],
                                       dedupe=False, mark_search=False)
                if report is not None:
                    report.update(result.summary())
                raise_for_failure(result)
                return result.jobs
            return search

        self.fake_find = fake_find
        self.fake_preview = fake_preview


def table_snapshot(path):
    connection = sqlite3.connect(path)
    try:
        tables = [r[0] for r in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {t: connection.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t in tables}
    finally:
        connection.close()


def source_refs(path, known):
    """{"provider:job id": saved job id} from each row's own provider record."""
    refs = dict(known)
    connection = sqlite3.connect(path)
    try:
        # Sample jobs are saved without a provider record: "sample:sample-K" is the K-th one saved.
        samples = connection.execute("SELECT id FROM discovered_jobs WHERE source = 'Sample Jobs' ORDER BY id")
        for number, (job_id,) in enumerate(samples, start=1):
            refs.setdefault(f"sample:sample-{number}", job_id)
        for job_id, details in connection.execute("SELECT id, search_details FROM discovered_jobs"):
            try:
                record = (json.loads(details or "{}") or {}).get("source_record") or {}
            except ValueError:
                continue
            if record.get("provider") and record.get("provider_job_id"):
                refs.setdefault(f"{record['provider']}:{record['provider_job_id']}", job_id)
    finally:
        connection.close()
    return refs


def same_number(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return float(a) == float(b)
    return a == b


def actual_value(key, freshness):
    if key in FRESHNESS_KEYS:
        return freshness.get(key)
    if key in ("posted_date", "posted_precision", "closes_date", "closes_precision"):
        part, field = key.split("_")
        return (freshness.get(part) or {}).get(field)
    if key == "evidence_kind":
        return (freshness.get("evidence") or {}).get("kind")
    raise KeyError(key)


def salary_rows(statements):
    ordered = sorted(statements or [], key=lambda s: 0 if s.get("origin") == "provider" else 1)
    return ordered


def compare_salary(expected, actual):
    rows = salary_rows(actual)
    problems = []
    if len(rows) != len(expected):
        problems.append(f"salary: {len(rows)} statements, expected {len(expected)}")
    for index, (want, got) in enumerate(zip(expected, rows)):
        for key in SALARY_KEYS:
            if key in want or key in ("currency", "period", "symbol"):
                if not same_number(want.get(key), got.get(key)):
                    problems.append(f"salary[{index}].{key}: {got.get(key)!r}, expected {want.get(key)!r}")
    return problems


def run_scenario(app, item, scratch):
    workdir = Path(tempfile.mkdtemp(prefix=f"{item['id']}-", dir=scratch))
    os.chdir(workdir)
    path = workdir / "applications.db"
    app.retry_times.clear()
    steps = item["steps"]
    known = {}
    outcome = {"id": item["id"], "area": item["area"], "checks": [], "steps": [], "problems": []}
    facts = []

    # Leading legacy rows: a Phase 4B database, then today's start-up upgrade.
    leading = []
    while len(leading) < len(steps) and steps[len(leading)]["kind"] == "legacy_row":
        leading.append(steps[len(leading)])
    first_time = next((s["at"] for s in steps if "at" in s), "2026-01-01T00:00:00Z")
    app.now = parse_time(first_time)
    if leading:
        connection = sqlite3.connect(path)
        connection.executescript(SCHEMA_4B.read_text())
        for step in leading:
            row = dict(step["row"])
            row["search_details"] = json.dumps(row["search_details"])
            columns = ", ".join(row)
            cursor = connection.execute(f"INSERT INTO discovered_jobs ({columns}) VALUES "
                                        f"({', '.join('?' for _ in row)})", list(row.values()))
            known[step["ref"]] = cursor.lastrowid
        connection.commit()
        connection.close()
    app.create_all_tables()

    response = app.client.post("/upload-resume", files={"file": ("resume.pdf", app.resume, "application/pdf")})
    if response.status_code != 200:
        outcome["problems"].append(f"resume upload: {response.status_code}")
        return outcome, facts

    def ref_id(ref):
        refs = source_refs(path, known)
        if ref not in refs:
            raise LookupError(f"no saved posting for {ref}")
        return refs[ref]

    def application_of(job_id):
        for application in app.client.get("/applications").json().get("applications", []):
            if application.get("discovered_job_id") == job_id:
                return application
        return None

    for number, step in enumerate(steps[len(leading):], start=len(leading) + 1):
        kind = step["kind"]
        if "at" in step:
            app.now = parse_time(step["at"])
        record = {"step": number, "kind": kind}
        try:
            if kind == "find_and_save":
                app.main.search_multiple_internship_categories = app.fake_find(step)
                response = app.client.post("/jobs/live-discover-and-save")
                record["status"] = response.status_code
                if response.status_code not in (200, 502):
                    outcome["problems"].append(f"step {number}: Find & Save answered {response.status_code}")
            elif kind == "preview":
                before = table_snapshot(path)
                app.main.search_internships = app.fake_preview(step)
                response = app.client.get("/jobs/live-preview")
                record["status"] = response.status_code
                if table_snapshot(path) != before:
                    outcome["problems"].append(f"step {number}: the preview changed the database")
            elif kind == "sample":
                response = app.client.post("/jobs/discover-and-save")
                record["status"] = response.status_code
            elif kind == "group":
                response = app.client.post("/duplicates/group", json={"job_ids": [ref_id(r) for r in step["refs"]]})
                record["status"] = response.status_code
            elif kind == "separate":
                response = app.client.post("/duplicates/separate", json={"job_id": ref_id(step["ref"])})
                record["status"] = response.status_code
            elif kind == "apply":
                response = app.client.post(f"/discovered-jobs/{ref_id(step['ref'])}/apply")
                record["status"] = response.status_code
            elif kind in ("status", "notes"):
                application = application_of(ref_id(step["ref"]))
                body = {"status": step["status"]} if kind == "status" else {"notes": step["notes"]}
                response = app.client.put(f"/applications/{application['id']}/{kind}", json=body)
                record["status"] = response.status_code
            elif kind == "check":
                outcome["checks"].append(run_check(app, step, number, ref_id, application_of, facts))
            else:
                raise ValueError(f"unknown step {kind}")
        except Exception as error:  # a broken contract is a failed scenario, reported
            outcome["problems"].append(f"step {number} ({kind}): {type(error).__name__}: {error}")
        if kind != "check":
            outcome["steps"].append(record)
            if record.get("status", 200) >= 400 and kind not in ("find_and_save",):
                outcome["problems"].append(f"step {number} ({kind}): answered {record['status']}")
    return outcome, facts


def run_check(app, step, number, ref_id, application_of, facts):
    result = {"step": number, "at": step["at"], "problems": []}
    listing = app.client.get("/discovered-jobs").json()["jobs"]
    by_id = {job["id"]: job for job in listing}
    details_cache = {}

    def details(job_id):
        if job_id not in details_cache:
            details_cache[job_id] = app.client.get(f"/discovered-jobs/{job_id}").json()["job"]
        return details_cache[job_id]

    # Every listed posting: explicit evidence behind every "closed".
    for job in listing:
        freshness = job.get("freshness") or {}
        if freshness.get("availability") == "closed" and \
                (freshness.get("evidence") or {}).get("kind") not in EXPLICIT_CLOSED:
            result["problems"].append(f"job {job['id']} is closed without explicit evidence")
            facts.append({"closed_without_evidence": True})

    for ref, expected in step["jobs"].items():
        job_id = ref_id(ref)
        listed = by_id.get(job_id)
        if listed is None:
            result["problems"].append(f"{ref}: not listed")
            continue
        freshness = listed.get("freshness") or {}
        if details(job_id).get("freshness") != freshness:
            result["problems"].append(f"{ref}: the list and the details disagree on freshness")
        for key, want in expected.items():
            if key == "salary":
                statements = (details(job_id).get("salary") or {}).get("statements")
                result["problems"].extend(f"{ref}: {p}" for p in compare_salary(want, statements))
                for want_row, got in zip(want, salary_rows(statements)):
                    for term in ("currency", "period"):
                        facts.append({"salary_term": term, "expected": want_row.get(term), "actual": got.get(term)})
                continue
            got = actual_value(key, freshness)
            facts.append({"key": key, "expected": want, "actual": got})
            if got != want:
                result["problems"].append(f"{ref}: {key} = {got!r}, expected {want!r}")

    for expected in step["opportunities"]:
        job_id = ref_id(expected["ref"])
        listed = by_id.get(job_id) or {}
        members = sorted(ref for ref in source_refs_of(listed, ref_id, expected))
        if members != sorted(expected["members"]):
            result["problems"].append(f"opportunity {expected['ref']}: members {members}, expected {expected['members']}")
        opportunity = listed.get("opportunity_freshness") or {}
        if details(job_id).get("opportunity_freshness") != opportunity:
            result["problems"].append(f"opportunity {expected['ref']}: the list and the details disagree")
        for key in ("availability", "age", "state"):
            if key in expected and opportunity.get(key) != expected[key]:
                result["problems"].append(f"opportunity {expected['ref']}: {key} = {opportunity.get(key)!r}, "
                                          f"expected {expected[key]!r}")
            if key == "availability" and key in expected:
                facts.append({"key": "opportunity_availability", "expected": expected[key],
                              "actual": opportunity.get(key)})
        if "supported_by" in expected:
            want = ref_id(expected["supported_by"])
            if opportunity.get("supported_by") != want:
                result["problems"].append(f"opportunity {expected['ref']}: supported by "
                                          f"{opportunity.get('supported_by')!r}, expected job {want}")
        salary = (details(job_id).get("salary") or {}).get("opportunity") or {}
        if "salary_sources" in expected and salary.get("sources") != expected["salary_sources"]:
            result["problems"].append(f"opportunity {expected['ref']}: salary from {salary.get('sources')!r} "
                                      f"sources, expected {expected['salary_sources']}")
        if "salary_conflict" in expected and salary.get("conflict") != expected["salary_conflict"]:
            result["problems"].append(f"opportunity {expected['ref']}: salary conflict {salary.get('conflict')!r}, "
                                      f"expected {expected['salary_conflict']!r}")

    for ref, expected in step["applications"].items():
        application = application_of(ref_id(ref))
        if application is None:
            result["problems"].append(f"{ref}: no application")
            continue
        for key, want in expected.items():
            if application.get(key) != want:
                result["problems"].append(f"{ref}: application {key} = {application.get(key)!r}, expected {want!r}")
    return result


def source_refs_of(listed, ref_id, expected):
    """The members of an opportunity, as references (expected refs first, so names are stable)."""
    ids = set((listed.get("duplicates") or {}).get("source_ids") or [])
    names = {}
    for ref in expected["members"]:
        try:
            names[ref_id(ref)] = ref
        except LookupError:
            pass
    return [names.get(job_id, f"job:{job_id}") for job_id in ids]


def metrics(facts):
    def count(predicate):
        return sum(1 for fact in facts if predicate(fact))
    availability = [f for f in facts if f.get("key") in ("availability", "opportunity_availability")]
    return {
        "availability_checks": len(availability),
        "false_closed": sum(1 for f in availability if f["actual"] == "closed" and f["expected"] != "closed"),
        "missed_closed": sum(1 for f in availability if f["expected"] == "closed" and f["actual"] != "closed"),
        "false_possibly_closed": sum(1 for f in availability
                                     if f["actual"] == "possibly_closed" and f["expected"] != "possibly_closed"),
        "missed_possibly_closed": sum(1 for f in availability
                                      if f["expected"] == "possibly_closed" and f["actual"] != "possibly_closed"),
        "closed_without_explicit_evidence": count(lambda f: f.get("closed_without_evidence")),
        "invented_posting_dates": count(lambda f: f.get("key") == "posted_date" and f["expected"] is None
                                        and f["actual"] is not None),
        "invented_salary_terms": count(lambda f: "salary_term" in f and f["expected"] is None
                                       and f["actual"] is not None),
    }


def evaluate(dataset_path):
    refuse_network()
    matrix = json.loads(dataset_path.read_text(encoding="utf-8"))
    scratch = tempdirs.make("phase4c-eval-")
    app = App(Path(tempfile.mkdtemp(prefix="import-", dir=scratch)))
    scenarios, facts = [], []
    for item in matrix["scenarios"]:
        outcome, found = run_scenario(app, item, scratch)
        problems = outcome["problems"] + [p for c in outcome["checks"] for p in c["problems"]]
        outcome["passed"] = not problems
        scenarios.append(outcome)
        facts.extend(found)
    checks = [c for s in scenarios for c in s["checks"]]
    by_area = {}
    for s in scenarios:
        area = by_area.setdefault(s["area"], {"scenarios": 0, "passed": 0})
        area["scenarios"] += 1
        area["passed"] += int(s["passed"])
    return {
        "matrix": matrix["version"],
        "dataset": dataset_path.name,
        "scenarios": len(scenarios),
        "scenarios_passed": sum(1 for s in scenarios if s["passed"]),
        "checks": len(checks),
        "checks_passed": sum(1 for c in checks if not c["problems"]),
        "by_area": by_area,
        "acceptance": metrics(facts),
        "results": scenarios,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--variants", action="store_true")
    args = parser.parse_args()
    dataset_path, results_path = (VARIANTS, VARIANT_RESULTS) if args.variants else (DATASET, RESULTS)
    report = evaluate(dataset_path)
    text = json.dumps(report, indent=1, ensure_ascii=False) + "\n"
    print(f"{report['dataset']}: {report['scenarios_passed']}/{report['scenarios']} scenarios, "
          f"{report['checks_passed']}/{report['checks']} checks passed")
    print("acceptance:", json.dumps(report["acceptance"]))
    for s in report["results"]:
        if not s["passed"]:
            print(f"  FAILED {s['id']}:", "; ".join(s["problems"] + [p for c in s["checks"] for p in c["problems"]])[:400])
    if args.check:
        if not results_path.exists() or results_path.read_text(encoding="utf-8") != text:
            print(f"DIFFERENT from {results_path.name}")
            return 1
        print(f"same as {results_path.name}")
        return 0
    results_path.write_text(text, encoding="utf-8")
    print(f"written: {results_path.name}")
    return 0 if report["scenarios_passed"] == report["scenarios"] else 1


if __name__ == "__main__":
    sys.exit(main())
