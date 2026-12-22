"""
Phase 4D.1 (section 9 of the brief): hiding a source is a display setting.

With a saved job, an application, a document, an interview, a grouping
decision, search observations and matching evidence all tied to one
source, hiding that source changes no stored row but the setting; its
postings leave the visible lists, summaries and trends; an opportunity
it shares with a visible source stays reachable through that source;
"Show all" brings back exactly what was there; and Find & Save still
searches the hidden source.

Temporary databases only (conftest.py); synthetic postings; fake
providers; sockets blocked; a fixed clock; no AI.
"""

import json

import pytest

from services.discovery.providers.fake import FakeProvider
from test_phase4d_sources import (  # noqa: F401  (fixtures)
    analyst, board, find_and_save, no_sockets, now, source, student, tables, use)


def everything(client, monkeypatch, main_module):
    board_a = board("board_a", [analyst(1, url="https://jobs.example.com/board_a/1", requisition="REQ-1"),
                                analyst(2, url="https://jobs.example.com/board_a/2"),
                                analyst(3, url="https://jobs.example.com/board_a/3")])
    board_b = board("board_b", [analyst(1, id="fake-b9", url="https://jobs.example.com/board_b/9",
                                        requisition="REQ-1"),
                                analyst(4, id="fake-b4", url="https://jobs.example.com/board_b/4")])
    use(monkeypatch, main_module, [board_a, board_b])
    assert find_and_save(client).status_code == 200
    jobs = client.get("/discovered-jobs").json()["jobs"]
    by_title = {row["title"]: row for row in jobs}

    # An application with a document and an interview, from a Board A posting.
    applied = by_title["Data Analyst Intern 2"]
    assert applied["source"] == "Board A"
    application = client.post(f"/discovered-jobs/{applied['id']}/apply").json()
    application_id = application.get("application_id") or application.get("id") or application["application"]["id"]
    document = client.post(f"/applications/{application_id}/documents",
                           json={"doc_type": "cover_letter", "content": "Dear Hiring Manager, hello."})
    assert document.status_code == 201
    # Only the tracker: nothing is ever submitted from this app.
    assert client.post(f"/applications/{application_id}/mark-applied",
                       json={"date_applied": "2026-12-01"}).status_code == 200
    interview = client.post(f"/applications/{application_id}/interviews", json={
        "scheduled_date": "2027-01-15", "scheduled_time": "14:00", "interview_type": "video",
        "confirm_status_change": True})
    assert interview.status_code == 201, interview.text

    # A grouping decision between a Board A and a Board B posting.
    other_a, other_b = by_title["Data Analyst Intern 3"], by_title["Data Analyst Intern 4"]
    grouped = client.post("/duplicates/group", json={"job_ids": [other_a["id"], other_b["id"]]})
    assert grouped.status_code == 200, grouped.text
    return {"application_id": application_id, "applied_id": applied["id"], "board_a": board_a, "board_b": board_b}


def visible_titles(client, view=""):
    return sorted(row["title"] for row in client.get(f"/discovered-jobs{view}").json()["jobs"])


def test_hiding_keeps_every_stored_record_and_show_all_restores_every_view(student, now, monkeypatch, main_module):
    made = everything(student, monkeypatch, main_module)
    stored = tables()
    for name in ("applications", "posting_observations"):
        assert stored.get(name), f"the setup made no {name}"
    views = {
        "full": student.get("/discovered-jobs").json(),
        "compact": student.get("/discovered-jobs?view=compact").json(),
        "applications": student.get("/applications").json(),
        "documents": student.get(f"/applications/{made['application_id']}/documents").json(),
        "interviews": student.get("/interviews/upcoming").json(),
        "details": student.get(f"/discovered-jobs/{made['applied_id']}").json(),
        "decisions": student.get("/duplicates/actions").json(),
        "facts_a": source(student, "board_a"),
    }

    assert student.post("/sources/board_a/hide").status_code == 200
    assert {k: v for k, v in tables().items() if k != "source_settings"} == \
           {k: v for k, v in stored.items() if k != "source_settings"}, "hiding changed a stored record"
    # What is kept stays reachable while hidden.
    assert student.get("/applications").json() == views["applications"]
    assert student.get(f"/applications/{made['application_id']}/documents").json() == views["documents"]
    assert student.get("/interviews/upcoming").json() == views["interviews"]
    assert student.get(f"/discovered-jobs/{made['applied_id']}").status_code == 200
    assert student.get("/duplicates/actions").json() == views["decisions"]
    hidden_facts = source(student, "board_a")
    assert hidden_facts["hidden"] is True
    assert {k: v for k, v in hidden_facts.items() if k not in ("hidden", "hide_effect")} == \
           {k: v for k, v in views["facts_a"].items() if k not in ("hidden", "hide_effect")}

    assert student.post("/sources/restore-all").json()["restored"] == 1
    assert {k: v for k, v in tables().items() if k != "source_settings"} == \
           {k: v for k, v in stored.items() if k != "source_settings"}
    assert student.get("/discovered-jobs").json()["jobs"] == views["full"]["jobs"]
    assert student.get("/discovered-jobs?view=compact").json()["jobs"] == views["compact"]["jobs"]
    assert student.get(f"/discovered-jobs/{made['applied_id']}").json() == views["details"]
    assert source(student, "board_a") == views["facts_a"]


def test_a_hidden_source_leaves_the_visible_lists_summaries_and_trends(student, now, monkeypatch, main_module):
    everything(student, monkeypatch, main_module)
    trends_before = student.post("/job-trends", json={"scope": "discovered"}).json()["trends"]
    student.post("/sources/board_a/hide")
    for view in ("", "?view=compact"):
        body = student.get(f"/discovered-jobs{view}")
        assert "Board A" not in body.text and "board_a" not in body.text
    # The dashboard's job summaries leave it out; its applications keep their
    # source (hiding never changes Applications, by design).
    dashboard = student.get("/dashboard").json()
    kept = {"recent_applications", "upcoming_interviews", "application_summary", "application_stats"}
    summaries = {key: value for key, value in dashboard.items() if key not in kept}
    assert "Board A" not in json.dumps(summaries) and "board_a" not in json.dumps(summaries)
    assert any("Board A" in json.dumps(item) for item in dashboard["recent_applications"])
    trends = student.post("/job-trends", json={"scope": "discovered"}).json()["trends"]
    assert trends["postings"] < trends_before["postings"]
    assert "Board A" not in json.dumps(trends) and "board_a" not in json.dumps(trends)


def test_an_opportunity_shared_with_a_visible_source_stays_reachable(student, now, monkeypatch, main_module):
    everything(student, monkeypatch, main_module)
    student.post("/sources/board_a/hide")
    titles = visible_titles(student)
    # REQ-1 (both boards) and the grouped pair (3 on A, 4 on B) stay, through Board B.
    assert "Data Analyst Intern 1" in titles
    assert "Data Analyst Intern 4" in titles
    for row in student.get("/discovered-jobs").json()["jobs"]:
        assert row["source"] == "Board B"
        details = student.get(f"/discovered-jobs/{row['id']}").json()["job"]
        assert "Board A" not in json.dumps(details.get("duplicates")) and "board_a" not in json.dumps(details)


def test_hiding_never_stops_the_source_being_searched(student, now, monkeypatch, main_module):
    made = everything(student, monkeypatch, main_module)
    student.post("/sources/board_a/hide")
    searched = len(made["board_a"].requests)
    later = FakeProvider("board_a", "Board A", jobs=[analyst(5, url="https://jobs.example.com/board_a/5")])
    use(monkeypatch, main_module, [later, made["board_b"]])
    response = find_and_save(student).json()
    assert later.requests, "a hidden source was not searched"
    assert response["run_summary"]["hidden"] == {"saved_postings": 1}
    assert searched > 0
    student.post("/sources/board_a/restore")
    assert "Data Analyst Intern 5" in visible_titles(student)


@pytest.mark.parametrize("view", ["", "?view=compact"])
def test_both_list_contracts_hide_the_same_postings(student, now, monkeypatch, main_module, view):
    everything(student, monkeypatch, main_module)
    student.post("/sources/board_a/hide")
    body = student.get(f"/discovered-jobs{view}").json()
    assert body["list_contract"] == ("compact-1" if view else "full-1")
    assert visible_titles(student, view) == visible_titles(student, "")
