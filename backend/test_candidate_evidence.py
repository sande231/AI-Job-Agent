"""
Phase 3D: the Resume understanding view (GET /profile/evidence), review
choices, adding a resume record to the profile, deletion, privacy and the
upload/import integration. Temporary databases and synthetic resumes only.
"""

import json
import os
import re
from datetime import date
from pathlib import Path

from evaluation import dataset
from services import ai_service
from test_candidate_profile import make_pdf, upload, version_of

RESUME = [
    "Synthetic Candidate E01",
    "Data analyst",
    "EXPERIENCE",
    "Data Analyst, Example Grocers, 06/2022 - Present",
    "- Build weekly Tableau dashboards for store managers",
    "- Automate Excel reports with Python",
    "Sales Associate, Example Grocers, 2019 - 2022",
    "PROJECTS",
    "Study Planner - Built a React frontend and a FastAPI backend with PostgreSQL",
    "EDUCATION",
    "B.A. Economics, Example State College, 2019",
    "CERTIFICATIONS",
    "Google Data Analytics Certificate, Coursera, 2022",
    "Preparing for the AWS exam",
    "SKILLS",
    "SQL, Excel, Tableau, Python, Customer service",
    "KEYWORDS",
    "Kubernetes Docker",
    "INTERESTS",
    "Interested in learning Rust",
]


def with_role(lines, role):
    """The resume with one more role at the top of its EXPERIENCE section."""
    at = lines.index("EXPERIENCE") + 1
    return lines[:at] + [role] + lines[at:]


def evidence(client):
    response = client.get("/profile/evidence")
    assert response.status_code == 200, response.text
    return response.json()


def review(client, item, decision):
    return client.post(f"/profile/evidence/review?expected_version={version_of(client)}",
                       json={"item": item, "decision": decision})


def add(client, item):
    return client.post(f"/profile/evidence/add?expected_version={version_of(client)}", json={"item": item})


def test_no_profile_gives_404(client):
    assert client.get("/profile/evidence").status_code == 404


def test_skills_show_their_evidence_with_exact_quotes(client):
    assert upload(client, RESUME).status_code == 200
    body = evidence(client)
    text = client.get("/profile/resume").json()["text"]
    skills = {s["name"]: s for s in body["skills"]}

    python = skills["Python"]
    assert set(python["kinds"]) == {"employment", "listed"}
    assert python["summary"] == ["Supported by work experience in 1 role", "Listed in your resume"]
    for item in python["evidence"]:
        assert text[item["start"]:item["end"]] == item["quote"]
    assert skills["PostgreSQL"]["kinds"] == ["project"]
    assert skills["Kubernetes"]["support"] == "keyword_only"
    assert skills["Rust"]["kinds"] == [] and skills["Rust"]["not_credited"][0]["reason"] == "interest"
    # An exam being prepared is not an earned certification.
    assert skills["AWS"]["kinds"] == []
    # Phase 3G.1: "Customer service" became a catalogue skill (it was this
    # test's example of a listed skill the catalogue does not know; that
    # case is kept below with a name the catalogue still does not know).
    assert skills["Customer Service"]["kinds"] == ["listed"]
    assert body["unrecognized_listed"] == []


def test_a_listed_skill_the_catalogue_does_not_know_is_reported(client):
    assert upload(client, [line.replace("Customer service", "Origami folding") for line in RESUME]).status_code == 200
    assert evidence(client)["unrecognized_listed"] == ["Origami folding"]


def test_wording_is_neutral_without_scores_or_levels(client):
    upload(client, RESUME)
    body = evidence(client)
    words = json.dumps({k: v for k, v in body.items() if k not in ("skills",)} | {
        "skills": [{k: v for k, v in s.items() if k not in ("evidence", "not_credited")} for s in body["skills"]]})
    assert "%" not in words
    for word in ("score", "rating", "confidence", "expert", "advanced", "senior", "proficien", "dishonest", "fake"):
        assert word not in words.lower(), word


def test_timeline_durations_and_uncertain_dates(client):
    upload(client, RESUME)
    body = evidence(client)
    rows = {row["title"]: row for row in body["timeline"]}
    assert rows["Data Analyst"]["duration"] == {"months": 55}  # Jun 2022 - Dec 2026, reference today
    assert rows["Sales Associate"]["duration"] == {"range": [26, 48]}
    assert body["totals"]["professional"]["uncertain_records"] == 1
    assert "not added" in body["totals"]["explanation"]
    assert any(item["kind"] == "dates" and item["text"] == "Sales Associate, Example Grocers" for item in body["needs_review"])


def test_ignore_is_remembered_and_can_be_undone(client):
    upload(client, RESUME)
    item = "skill:" + "kubernetes"
    assert any(n["id"] == item for n in evidence(client)["needs_review"])
    before = client.get("/profile").json()
    assert review(client, item, "ignored").status_code == 200
    body = evidence(client)
    assert not any(n["id"] == item for n in body["needs_review"])
    assert any(n["id"] == item for n in body["ignored"])
    # The choice never changes profile facts or the AI's view of the profile.
    after = client.get("/profile").json()
    assert after["skills"] == before["skills"]
    assert after.get("ai_profile_updated_at") == before.get("ai_profile_updated_at")
    assert review(client, item, "undo").status_code == 200
    assert any(n["id"] == item for n in evidence(client)["needs_review"])


def test_review_needs_the_current_version_and_a_valid_item(client):
    upload(client, RESUME)
    stale = client.post("/profile/evidence/review?expected_version=0", json={"item": "skill:sql", "decision": "ignored"})
    assert stale.status_code == 409
    bad = review(client, "<script>", "ignored")
    assert bad.status_code == 422
    assert review(client, "skill:sql", "maybe").status_code == 422


def test_a_resume_role_can_be_added_once_and_existing_records_stay(client):
    upload(client, RESUME)
    before = client.get("/profile").json()["experience_entries"]
    role = next(row for row in evidence(client)["timeline"] if row["title"] == "Data Analyst")
    response = add(client, role["id"])
    assert response.status_code == 200, response.text
    entries = client.get("/profile").json()["experience_entries"]
    added = next(entry for entry in entries if entry["title"] == "Data Analyst")
    assert (added["title"], added["organization"], added["start"], added["current"]) == ("Data Analyst", "Example Grocers", "2022-06", True)
    assert added["employment_type"] is None  # never assumed full-time
    assert added["skills"] == ["Excel", "Python", "Tableau"]
    assert [e["id"] for e in entries] == [e["id"] for e in before]
    # The first upload saved the role as a plain line: "Add" filled in its
    # details in the same place. Now it is a full record: never replaced.
    assert len(entries) == len(before)
    assert add(client, role["id"]).status_code == 409
    assert add(client, "experience:000000000000").status_code == 404


def test_year_only_roles_are_added_without_invented_months(client):
    upload(client, RESUME)
    role = next(row for row in evidence(client)["timeline"] if row["title"] == "Sales Associate")
    assert add(client, role["id"]).status_code == 200
    added = next(e for e in client.get("/profile").json()["experience_entries"] if e["title"] == "Sales Associate")
    assert added["start"] is None and added["end"] is None
    assert added["summary"].startswith("Dates on the resume: 2019 - 2022.")


def test_only_earned_certifications_are_saved_or_can_be_added(client):
    upload(client, RESUME)
    certs = {c["name"]: c for c in evidence(client)["certifications"]}
    assert certs["Google Data Analytics Certificate"]["status"] == "earned"
    assert certs["AWS"]["status"] == "exam_prep"
    # The first upload saves the earned certification as a record; the
    # exam being prepared is never saved or offered as earned.
    saved = client.get("/profile").json()["certification_entries"]
    assert [entry["name"] for entry in saved] == ["Google Data Analytics Certificate"]
    assert certs["Google Data Analytics Certificate"]["in_profile"] == "exact"
    assert certs["Google Data Analytics Certificate"]["can_add"] is False
    assert add(client, certs["Google Data Analytics Certificate"]["id"]).status_code == 409
    assert add(client, certs["AWS"]["id"]).status_code == 404


def test_first_upload_keeps_every_degree_as_its_own_record(client):
    upload(client, RICH_RESUME)
    entries = client.get("/profile").json()["education_entries"]
    assert [(e["degree"], e["field_of_study"], e["status"]) for e in entries] == [
        ("M.S.", "Data Science", "in_progress"), ("B.S.", "Computer Science", "completed"),
    ]
    assert entries[0]["end"] == "2027-05"


def test_a_record_added_from_the_resume_is_not_offered_again_on_reupload(client):
    upload(client, RICH_RESUME)
    role = next(row for row in evidence(client)["timeline"] if row["title"] == "Software Engineer")
    assert add(client, role["id"]).status_code == 200
    upload(client, with_role(RICH_RESUME, "Volunteer Tutor, Example Public Library, Jan 2025 - Present"))
    items = client.get("/profile/resume-import").json()["items"]
    engineer = next(i for i in items["experience"] if i["text"].startswith("Software Engineer"))
    assert engineer["match"] == "exact" and engineer["recommended"] is False
    tutor = next(i for i in items["experience"] if i["text"].startswith("Volunteer Tutor"))
    assert tutor["match"] is None and tutor["details"]["kind_label"] == "Volunteer work"
    assert all(i["match"] == "exact" for i in items["education"] + items["certifications"])


def test_a_corrected_profile_record_wins_in_the_timeline(client):
    upload(client, RESUME)
    role = next(row for row in evidence(client)["timeline"] if row["title"] == "Sales Associate")
    add(client, role["id"])
    entries = client.get("/profile").json()["experience_entries"]
    index = next(i for i, e in enumerate(entries) if e["title"] == "Sales Associate")
    entries[index] = {**entries[index], "start": "2019-08", "end": "2022-05", "current": False}
    response = client.put(f"/profile/sections/experience?expected_version={version_of(client)}",
                          json={"experience_entries": entries})
    assert response.status_code == 200, response.text
    row = next(row for row in evidence(client)["timeline"] if row["title"] == "Sales Associate")
    assert row["corrected"] and row["duration"] == {"months": 34}


def test_removing_the_resume_text_clears_the_reading_and_the_choices(client):
    upload(client, RESUME)
    review(client, "skill:kubernetes", "ignored")
    response = client.post(f"/profile/resume/remove?confirm=true&expected_version={version_of(client)}")
    assert response.status_code == 200
    body = evidence(client)
    assert body["has_resume"] is False and body["status"] == "no_resume"
    assert body["ignored"] == [] and all(not s["evidence"] for s in body["skills"])


def test_opening_the_view_makes_no_ai_or_outside_call(client, monkeypatch):
    upload(client, RESUME)

    def no_ai(*args, **kwargs):
        raise AssertionError("the evidence view must not call the AI")

    monkeypatch.setattr(ai_service, "_get_client", no_ai)
    evidence(client)
    review(client, "skill:sql", "confirmed")


def test_the_ai_never_sees_evidence_quotes_or_review_choices(client):
    from services.ai_candidate import candidate_text_for_ai
    from services.candidate_profile import load_candidate_profile

    upload(client, RESUME)
    before = candidate_text_for_ai(load_candidate_profile())
    review(client, "skill:kubernetes", "ignored")
    after = candidate_text_for_ai(load_candidate_profile())
    # Phase 3G.1: ignored evidence is not sent (until 3G.1 the text was
    # unchanged); everything else is, and the choice itself is never named.
    assert "Kubernetes" in before and "Kubernetes" not in after
    assert after == before.replace("Kubernetes Docker", "Docker").replace(", Kubernetes", "").replace("Kubernetes, ", "")
    assert "evidence_review" not in after and "Only in a keyword list" not in after
    assert "ignored" not in after.lower() and "Ignore" not in after


def test_upload_proposes_records_with_details_and_skips_interests(client):
    upload(client, RESUME)
    profile = client.get("/profile").json()
    assert "Rust" not in profile["skills"]  # only an interest
    assert "Kubernetes" in profile["skills"]  # the candidate's own keyword list is kept
    assert profile["experience"][0].startswith("Data Analyst, Example Grocers")
    second = upload(client, with_role(RESUME, "Volunteer Tutor, Example Library, Jan 2024 - Present"))
    assert second.status_code == 200
    review_body = client.get("/profile/resume-import").json()
    experience = review_body["items"]["experience"]
    assert any(item.get("details", {}).get("kind_label") for item in experience)
    assert "certifications" in review_body["items"]


def test_scanned_pdf_message_offers_manual_entry(client):
    pdf = dataset.resume_pdf_path_phase3d("dev_image_only.pdf").read_bytes()
    response = client.post("/upload-resume", files={"file": ("scan.pdf", pdf, "application/pdf")})
    assert response.status_code == 400
    body = response.json()["error"]
    assert body["code"] == "empty_resume"
    assert "enter your details by hand" in body["message"]


def test_two_column_pdf_upload_reads_columns_in_order(client):
    pdf = dataset.resume_pdf_path_phase3d("R08_two_column.pdf").read_bytes()
    response = client.post("/upload-resume", files={"file": ("cv.pdf", pdf, "application/pdf")})
    assert response.status_code == 200, response.text
    titles = [row["title"] for row in evidence(client)["timeline"]]
    assert titles == ["Data Scientist", "Data Analyst"]
    assert evidence(client)["reading_order"] == "ok"


def test_matching_view_has_no_weights_or_scores(client):
    from services.candidate_evidence import matching_view

    upload(client, RESUME)
    view = matching_view(evidence(client))
    assert "Python" in view["skills_professional"] and "Kubernetes" in view["skills_keyword_only"]
    assert view["months"]["professional"]["exact"] == 55
    assert not re.search(r"weight|score|percent", json.dumps(view), re.IGNORECASE)


def test_make_pdf_helper_still_builds_one_column_text():
    # The shared helper is a plain one-column PDF: no columns are detected.
    from io import BytesIO

    from services.resume_parser import extract_pdf

    assert extract_pdf(BytesIO(make_pdf(RESUME)))["layout"] == "one_column"


# ---------------------------------------------------------------------------
# The frontend's fixture is this backend's real response (no drift).

RICH_RESUME = [
    line.replace(" – ", " - ").replace(" — ", " - ")
    for line in """Jordan Example
Baltimore, MD
SUMMARY
Software engineer who builds data tools. Interested in learning Rust.
EXPERIENCE
Software Engineer, Example Logistics, Baltimore, MD, Jul 2024 – Present
- Build FastAPI services in Python backed by PostgreSQL
- Deploy services with Docker on AWS
Data Engineering Intern, Example Health, Summer 2023
- Wrote SQL checks and Airflow jobs for nightly data loads
Teaching Assistant, Example State University, Jan 2023 – May 2024
- Led weekly Java lab sessions for 30 students
Barista (part-time), Example Coffee, Sep 2022 – Aug 2024
- Trained new staff on opening and closing
Research Assistant, Example State University Data Lab, 2022 – 2023
- Analyzed survey data with R and pandas
PROJECTS
Study Planner (personal project) — I built a React and TypeScript frontend and a FastAPI backend; I designed the PostgreSQL schema
Course Scheduler (class project, team of 4) — Our team built a scheduling tool in Java; I wrote the conflict checker with JUnit tests
Food Bank Finder (hackathon, 2024) — Our team built a map of food banks; I assisted with the Flask API
EDUCATION
M.S. Data Science, Example State University, Expected May 2027
B.S. Computer Science, Example State University, May 2024
Relevant coursework: Data Structures, Machine Learning, Database Systems
CERTIFICATIONS
AWS Certified Cloud Practitioner, Amazon Web Services, 2024
Google Data Analytics Certificate, Coursera, 2021 (expired)
Terraform Associate (in progress)
Preparing for the Kubernetes CKAD exam
SKILLS
Python, SQL, Java, JavaScript, React, TypeScript, Docker, AWS, Kubernetes, Tableau, Origami folding
LANGUAGES
English (native), Spanish (conversational)
INTERESTS
Chess, hiking, Rust""".splitlines()
]

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "evidence_3d.json"


def build_frontend_fixture(client):
    from services.candidate_evidence import candidate_evidence as evidence_for
    from services.candidate_profile import load_candidate_profile

    reference = date(2026, 12, 1)
    assert upload(client, RICH_RESUME).status_code == 200
    role = next(row for row in evidence(client)["timeline"] if row["title"] == "Software Engineer")
    assert add(client, role["id"]).status_code == 200
    # Phase 3G.1: "Customer service" became a catalogue skill; the listed
    # skill the catalogue does not know is now "Origami folding".
    assert review(client, "unrecognized:origami folding", "ignored").status_code == 200
    return {
        "note": "Generated by backend/test_candidate_evidence.py (synthetic resume, reference month 2026-12). "
                "Regenerate with UPDATE_FIXTURES=1.",
        "rich": evidence_for(load_candidate_profile(), reference_date=reference),
        "little_text": evidence_for({"resume_text": "Jordan Example\nPython developer\n"}, reference_date=reference),
        "no_resume": evidence_for({"skills": ["Python", "SQL"]}, reference_date=reference),
    }


def test_frontend_fixture_is_this_backends_real_response(client):
    built = json.loads(json.dumps(build_frontend_fixture(client)))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        FIXTURE_PATH.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert built == saved, "Evidence output changed: regenerate the frontend fixture with UPDATE_FIXTURES=1"
    # The rich example shows every part of the view.
    rich = built["rich"]
    assert {row["kind"] for row in rich["timeline"]} >= {"employment", "internship", "teaching", "research"}
    assert {p["category"] for p in rich["projects"]} == {"personal", "academic", "hackathon"}
    assert {c["status"] for c in rich["certifications"]} == {"earned", "expired", "in_progress", "exam_prep"}
    assert any(row["flags"] for row in rich["timeline"]) and rich["ignored"]


def test_upload_and_the_view_each_read_the_resume_once(client, monkeypatch):
    # No repeated parsing: one reading per upload and one per view request.
    # (Adding a record reads twice: once to find it, once for the new view.)
    from services import candidate_evidence as evidence_module
    from services import resume_understanding

    calls = []
    real = resume_understanding.understand_resume

    def counting(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(resume_understanding, "understand_resume", counting)
    monkeypatch.setattr(evidence_module, "understand_resume", counting)
    assert upload(client, RESUME).status_code == 200
    assert len(calls) == 1
    calls.clear()
    evidence(client)
    assert len(calls) == 1


def test_logs_carry_no_resume_text(client, caplog):
    import logging

    caplog.set_level(logging.DEBUG)
    upload(client, RESUME)
    body = evidence(client)
    review(client, "skill:kubernetes", "ignored")
    role = next(row for row in body["timeline"] if row["title"] == "Data Analyst")
    add(client, role["id"])
    logged = "\n".join(record.getMessage() for record in caplog.records)
    for private in ("Example Grocers", "Tableau dashboards", "Synthetic Candidate E01", "Study Planner", "Interested in learning"):
        assert private not in logged, private
