"""
Phase 4D evaluation: source reliability facts and source visibility.

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<backend> <backend>/venv/bin/python -m evaluation.phase4d_reliability
        [--check]          compare with results/phase4d_reliability.json instead of writing it
        [--only R01,R15]   run some scenarios and print their problems (nothing written)

Written with the policy (ground_truth/phase4d_reliability_policy.md) and the
matrix (dataset/reliability_phase4d.json) BEFORE any Phase 4D rule existed.
It drives the real app through its API (FastAPI TestClient, in process) on
a new temporary database per scenario, with the scripted fake providers of
the Phase 4C runner and a fixed clock. No network: sockets are refused.
No AI. No real database, resume, credentials or .env.

The contract it checks (frozen with it):
- GET /sources -> {"rules_version": "4d.1", "sources": [source...],
  "all_hidden": bool, "hidden_postings": int}; a source is {"key", "name",
  "type", "sample", "hidden", "postings": {...}, "searches": {...} or null
  (sample)}, with the keys of the policy (sections 3-7), dotted below;
- GET /sources/{key}/evidence?fact=<postings fact, e.g. links.unsafe> ->
  {"fact", "total", "items": [{"job_id", "title", "company", "detail"}]};
- POST /sources/{key}/hide, POST /sources/{key}/restore (404 for a source
  that is not listed), POST /sources/restore-all;
- GET /discovered-jobs (the full list, every visible posting) and
  GET /discovered-jobs?view=compact (one row per visible opportunity);
  both carry "visibility": {"all_hidden", "hidden_postings", ...} and each
  row "duplicates" {"representative", "sources"} and "local_match" {"rank"};
- the Find & Save response's run_summary carries
  "hidden": {"saved_postings": int}.
"""

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
DATASET = HERE / "dataset" / "reliability_phase4d.json"
RESULTS = HERE / "results" / "phase4d_reliability.json"
SCHEMAS = BACKEND / "test_data" / "legacy_schemas"

# Tables a hide or restore is allowed to change (the settings themselves).
VISIBILITY_TABLES = {"source_settings"}


def dotted(value, path):
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise KeyError(path)
        value = value[part]
    return value


class Counter:
    """Every provider run and every outgoing request the app makes."""

    def __init__(self):
        self.provider_runs = 0
        self.http = 0
        self.mark = (0, 0)

    def install(self):
        import requests
        from services.discovery import orchestrator

        original = orchestrator._run_provider

        def counted(*args, **kwargs):
            self.provider_runs += 1
            return original(*args, **kwargs)

        orchestrator._run_provider = counted

        def refused(*args, **kwargs):
            self.http += 1
            raise RuntimeError("an HTTP request was attempted")

        requests.get = refused
        requests.post = refused
        requests.Session.request = refused

    def since_mark(self):
        return self.provider_runs - self.mark[0], self.http - self.mark[1]


def load_app(workdir):
    from evaluation.phase4c_freshness import App
    app = App(workdir)
    try:
        from database import source_settings  # noqa: F401  (Phase 4D)
    except ImportError:
        sys.exit("database/source_settings.py is missing: Phase 4D is not implemented yet.")
    return app


def snapshot(path):
    from evaluation.phase4c_freshness import table_snapshot
    tables = table_snapshot(path)
    return {name: rows for name, rows in tables.items() if name not in VISIBILITY_TABLES}


def listing(app, view):
    url = "/discovered-jobs?view=compact" if view == "compact" else "/discovered-jobs"
    response = app.client.get(url)
    return response.status_code, response.json(), response.text


def cards_of(body):
    return [row["id"] for row in body.get("jobs", []) if (row.get("duplicates") or {}).get("representative", True)]


def ranks_of(app):
    _, body, _ = listing(app, "full")
    return {row["id"]: (row.get("local_match") or {}).get("rank") for row in body.get("jobs", [])}


def run_scenario(app, counter, item, scratch):
    from evaluation.phase4c_freshness import parse_time, source_refs

    workdir = Path(tempfile.mkdtemp(prefix=f"{item['id']}-", dir=scratch))
    os.chdir(workdir)
    path = workdir / "applications.db"
    app.retry_times.clear()
    steps = item["steps"]
    known = {}
    outcome = {"id": item["id"], "area": item["area"], "checks": 0, "checks_passed": 0, "problems": []}
    facts = {"broken_claims": 0, "lost_rows": 0, "requests_on_read": 0, "application_changes": 0,
             "rank_changes": 0, "hidden_leaks": 0}
    saved = {"snapshot": {}, "ranks": {}, "list": {}}
    last_find = {}

    first_time = next((s["at"] for s in steps if "at" in s), "2026-12-01T15:00:00Z")
    app.now = parse_time(first_time)
    start = 0
    if steps and steps[0]["kind"] == "legacy_rows":
        start = 1
        connection = sqlite3.connect(path)
        connection.executescript((SCHEMAS / f"{steps[0]['schema']}.sql").read_text())
        for entry in steps[0]["rows"]:
            row = dict(entry["row"])
            if "search_details" in row:
                row["search_details"] = None if row["search_details"] is None else json.dumps(row["search_details"])
            cursor = connection.execute(f"INSERT INTO {entry['table']} ({', '.join(row)}) VALUES "
                                        f"({', '.join('?' for _ in row)})", list(row.values()))
            if entry.get("ref"):
                known[entry["ref"]] = cursor.lastrowid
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

    def name_of(job_id):
        for ref, value in source_refs(path, known).items():
            if value == job_id and not ref.startswith("sample:"):
                return ref
        return f"job:{job_id}"

    def application_of(job_id):
        for application in app.client.get("/applications").json().get("applications", []):
            if application.get("discovered_job_id") == job_id:
                return application
        return None

    def check(ok, problem):
        outcome["checks"] += 1
        if ok:
            outcome["checks_passed"] += 1
        else:
            outcome["problems"].append(problem)
        return ok

    for number, step in enumerate(steps[start:], start=start + 1):
        kind = step["kind"]
        if "at" in step:
            app.now = parse_time(step["at"])
        label = f"step {number} ({kind})"
        try:
            if kind == "find_and_save":
                app.main.search_multiple_internship_categories = app.fake_find(step)
                response = app.client.post("/jobs/live-discover-and-save")
                last_find = response.json() if response.status_code == 200 else {}
                check(response.status_code == step.get("expect_status", 200),
                      f"{label}: answered {response.status_code}, expected {step.get('expect_status', 200)}")
            elif kind == "sample":
                response = app.client.post("/jobs/discover-and-save")
                check(response.status_code == 200, f"{label}: answered {response.status_code}")
            elif kind == "manual":
                body = {**step["body"], "match_score": None, "status": "Discovered"}
                if step.get("job_url_with_credentials"):
                    scheme, user, rest = step["job_url_with_credentials"]
                    body["job_url"] = f"{scheme}{user}@{rest}"
                response = app.client.post("/discovered-jobs", json=body)
                if check(response.status_code == 200, f"{label}: answered {response.status_code}"):
                    known[step["ref"]] = response.json()["id"]
            elif kind == "apply":
                response = app.client.post(f"/discovered-jobs/{ref_id(step['ref'])}/apply")
                check(response.status_code == 200, f"{label}: answered {response.status_code}")
            elif kind in ("status", "notes"):
                application = application_of(ref_id(step["ref"]))
                body = {"status": step["status"]} if kind == "status" else {"notes": step["notes"]}
                response = app.client.put(f"/applications/{application['id']}/{kind}", json=body)
                check(response.status_code == 200, f"{label}: answered {response.status_code}")
            elif kind == "representative":
                response = app.client.post("/duplicates/representative", json={"job_id": ref_id(step["ref"])})
                check(response.status_code == 200, f"{label}: answered {response.status_code}")
            elif kind in ("hide", "restore"):
                response = app.client.post(f"/sources/{step['key']}/{kind}")
                check(response.status_code == step["expect_status"],
                      f"{label} {step['key']}: answered {response.status_code}, expected {step['expect_status']}")
            elif kind == "restore_all":
                response = app.client.post("/sources/restore-all")
                check(response.status_code == step["expect_status"], f"{label}: answered {response.status_code}")
            elif kind == "restart":
                # The app starting again on the same database: the start-up
                # upgrade runs again and every setting must still be read.
                app.create_all_tables()
                from fastapi.testclient import TestClient
                app.client = TestClient(app.main.app)
            elif kind == "snapshot":
                saved["snapshot"][step["name"]] = snapshot(path)
            elif kind == "check_same_snapshot":
                same = snapshot(path) == saved["snapshot"][step["name"]]
                if not same:
                    facts["lost_rows"] += 1
                check(same, f"{label}: the stored rows changed since snapshot {step['name']}")
            elif kind == "rank_snapshot":
                saved["ranks"][step["name"]] = ranks_of(app)
            elif kind == "check_rank_order":
                before, now = saved["ranks"][step["name"]], ranks_of(app)
                changed = [job_id for job_id, rank in now.items() if before.get(job_id) != rank]
                if changed:
                    facts["rank_changes"] += len(changed)
                check(not changed, f"{label}: ranks changed for {[name_of(i) for i in changed]}")
            elif kind == "list_snapshot":
                saved["list"][step["name"]] = {view: listing(app, view)[1] for view in ("compact", "full")}
            elif kind == "check_same_list":
                for view in ("compact", "full"):
                    check(listing(app, view)[1] == saved["list"][step["name"]][view],
                          f"{label}: the {view} list differs from {step['name']}")
            elif kind == "mark_requests":
                counter.mark = (counter.provider_runs, counter.http)
            elif kind == "check_no_requests":
                runs, http = counter.since_mark()
                facts["requests_on_read"] += runs + http
                check(runs == 0 and http == 0, f"{label}: {runs} provider runs and {http} requests since the mark")
            elif kind == "check_sources":
                check_sources(app, step, label, check, facts)
            elif kind == "check_evidence":
                response = app.client.get(f"/sources/{step['key']}/evidence", params={"fact": step["fact"]})
                if check(response.status_code == 200, f"{label}: answered {response.status_code}"):
                    body = response.json()
                    check(body.get("total") == step["total"],
                          f"{label} {step['fact']}: total {body.get('total')}, expected {step['total']}")
                    got = sorted(name_of(item["job_id"]) for item in body.get("items", []))
                    check(got == sorted(step["refs"]), f"{label} {step['fact']}: items {got}, expected {step['refs']}")
                    text = json.dumps(body)
                    for wanted in step.get("contains", []):
                        check(wanted in text, f"{label}: the evidence does not quote {wanted!r}")
                    for unwanted in step.get("absent_text", []):
                        check(unwanted not in text, f"{label}: the evidence shows {unwanted!r}")
            elif kind == "check_no_broken_claims":
                body = app.client.get("/sources").json()
                broken = sum(source["postings"]["links"]["confirmed_broken"] for source in body["sources"])
                facts["broken_claims"] += broken
                check(broken == 0, f"{label}: {broken} links called broken")
            elif kind == "check_list":
                status, body, text = listing(app, step["view"])
                if check(status == 200, f"{label}: answered {status}"):
                    got = sorted(name_of(job_id) for job_id in cards_of(body))
                    check(got == step["cards"], f"{label} ({step['view']}): cards {got}, expected {step['cards']}")
                    rows = {row["id"]: row for row in body.get("jobs", [])}
                    for ref, sources in step["card_sources"].items():
                        row = rows.get(ref_id(ref)) or {}
                        check((row.get("duplicates") or {}).get("sources") == sources,
                              f"{label}: {ref} shows {(row.get('duplicates') or {}).get('sources')} sources, "
                              f"expected {sources}")
                    for unwanted in step["absent_text"]:
                        leaked = unwanted in text
                        if leaked:
                            facts["hidden_leaks"] += 1
                        check(not leaked, f"{label} ({step['view']}): the list shows {unwanted!r}")
                    check((body.get("visibility") or {}).get("all_hidden") == step["all_hidden"],
                          f"{label}: all_hidden {(body.get('visibility') or {}).get('all_hidden')}, "
                          f"expected {step['all_hidden']}")
            elif kind == "check_card":
                _, body, _ = listing(app, "compact")
                row = next((r for r in body.get("jobs", []) if r["id"] == ref_id(step["ref"])), {})
                opportunity = row.get("opportunity_freshness") or {}
                check(opportunity.get("age") == step["opportunity_age"],
                      f"{label}: opportunity age {opportunity.get('age')!r}, expected {step['opportunity_age']!r}")
                check(opportunity.get("earliest_posted") == step["earliest_posted_date"],
                      f"{label}: earliest posted {opportunity.get('earliest_posted')!r}, "
                      f"expected {step['earliest_posted_date']!r}")
            elif kind == "check_applications":
                for ref, expected in step["applications"].items():
                    job_id = ref_id(ref)
                    application = application_of(job_id)
                    if not check(application is not None, f"{label}: no application for {ref}"):
                        facts["application_changes"] += 1
                        continue
                    for key, want in expected.items():
                        if not check(application.get(key) == want,
                                     f"{label}: {ref} application {key} = {application.get(key)!r}, expected {want!r}"):
                            facts["application_changes"] += 1
                    response = app.client.get(f"/discovered-jobs/{job_id}")
                    check(response.status_code == 200, f"{label}: the job of {ref} cannot be opened")
            elif kind == "check_dashboard":
                body = app.client.get("/dashboard").json()
                check(body.get("recommended_jobs_count") == step["recommended_jobs_count"],
                      f"{label}: dashboard recommends {body.get('recommended_jobs_count')}, "
                      f"expected {step['recommended_jobs_count']}")
            elif kind == "check_run_summary":
                got = ((last_find.get("run_summary") or {}).get("hidden") or {}).get("saved_postings")
                check(got == step["hidden_saved_postings"],
                      f"{label}: run summary hidden saved postings {got!r}, expected {step['hidden_saved_postings']}")
            elif kind == "check_sample_counts":
                body = app.client.get("/sources").json()
                source = next((s for s in body["sources"] if s["key"] == step["key"]), None)
                if check(source is not None, f"{label}: {step['key']} not listed"):
                    postings = source["postings"]
                    check(postings["saved"] > 0, f"{label}: no sample postings")
                    check(postings["availability"]["unknown"] == postings["saved"],
                          f"{label}: sample availability not unknown for every posting")
                    check(source["searches"] is None, f"{label}: sample has a search history")
            else:
                raise ValueError(f"unknown step {kind}")
        except Exception as error:  # a broken contract is a failed scenario, reported
            check(False, f"{label}: {type(error).__name__}: {error}")
    return outcome, facts


def check_sources(app, step, label, check, facts):
    response = app.client.get("/sources")
    if not check(response.status_code == 200, f"{label}: answered {response.status_code}"):
        return
    body = response.json()
    check(body.get("rules_version") == "4d.1", f"{label}: rules version {body.get('rules_version')!r}")
    by_key = {source["key"]: source for source in body.get("sources", [])}
    if "listed" in step:
        check(sorted(by_key) == step["listed"], f"{label}: listed {sorted(by_key)}, expected {step['listed']}")
    check(body.get("all_hidden") == step["all_hidden"],
          f"{label}: all_hidden {body.get('all_hidden')}, expected {step['all_hidden']}")
    check(body.get("hidden_postings") == step["hidden_postings"],
          f"{label}: hidden_postings {body.get('hidden_postings')}, expected {step['hidden_postings']}")
    for source in body.get("sources", []):
        broken = ((source.get("postings") or {}).get("links") or {}).get("confirmed_broken")
        if broken:
            facts["broken_claims"] += broken
            check(False, f"{label}: {source['key']} has {broken} links called broken")
    for key, expected in step["sources"].items():
        source = by_key.get(key)
        if not check(source is not None, f"{label}: source {key} not listed"):
            continue
        for path, want in expected.items():
            try:
                got = dotted(source, path)
            except KeyError:
                check(False, f"{label}: {key} has no {path}")
                continue
            check(got == want, f"{label}: {key} {path} = {got!r}, expected {want!r}")


def evaluate(only=None):
    from evaluation.phase4c_freshness import refuse_network
    refuse_network()
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    scratch = Path(tempdirs.make("phase4d-"))
    app = load_app(scratch)
    counter = Counter()
    counter.install()
    results, totals = [], {"broken_claims": 0, "lost_rows": 0, "requests_on_read": 0, "application_changes": 0,
                           "rank_changes": 0, "hidden_leaks": 0}
    for item in data["scenarios"]:
        if only and item["id"] not in only:
            continue
        outcome, facts = run_scenario(app, counter, item, scratch)
        for key, value in facts.items():
            totals[key] += value
        results.append(outcome)
    by_area = {}
    for outcome in results:
        entry = by_area.setdefault(outcome["area"], {"scenarios": 0, "passed": 0})
        entry["scenarios"] += 1
        entry["passed"] += int(not outcome["problems"])
    return {
        "matrix": "dataset/reliability_phase4d.json",
        "scenarios": len(results),
        "scenarios_passed": sum(1 for o in results if not o["problems"]),
        "checks": sum(o["checks"] for o in results),
        "checks_passed": sum(o["checks_passed"] for o in results),
        "by_area": dict(sorted(by_area.items())),
        "acceptance": totals,
        "results": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--only", default="")
    args = parser.parse_args(argv)
    if os.environ.get("JOB_AGENT_TESTING") != "1":
        sys.exit("Run with JOB_AGENT_TESTING=1 (temporary databases only).")
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    sys.path.insert(0, str(BACKEND))
    only = {s for s in args.only.split(",") if s}
    report = evaluate(only or None)
    for outcome in report["results"]:
        for problem in outcome["problems"]:
            print(f"{outcome['id']}: {problem}")
    print(f"{report['scenarios_passed']}/{report['scenarios']} scenarios, "
          f"{report['checks_passed']}/{report['checks']} checks; acceptance {json.dumps(report['acceptance'])}")
    if only:
        return 0
    text = json.dumps(report, indent=1, ensure_ascii=False) + "\n"
    if args.check:
        same = RESULTS.exists() and RESULTS.read_text(encoding="utf-8") == text
        print("same as phase4d_reliability.json" if same else "DIFFERENT from phase4d_reliability.json")
        return 0 if same else 1
    RESULTS.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
