"""
AI privacy matrix (Phase 2G.1).

Every AI text-generation feature is triggered once, separately, with
synthetic data and a fake AI client that records the exact request it
would have sent. Each payload is checked against that feature's privacy
contract (docs/PRIVACY.md and services/ai_candidate.py):

  The AI may receive the redacted resume text, the confirmed profile
  facts (headline, summary, education, expected graduation, skills,
  experience, projects, certifications, spoken languages) and, for job
  actions, the job's title, company and description. Interview features
  may also receive the interview type label. The thank-you note gets
  only the job title, company and interview type.

  It never receives: name, preferred name, email, phone, address, city,
  region, country, personal links, job preferences, work authorization
  or visa details, salary expectations, private application answers or
  notes, interview notes, interviewer details, meeting links, practice
  answers, or text the user has not saved (except the summary draft the
  user explicitly asks the summary feature to rewrite, which is redacted
  the same way).

The sensitive values are planted in structured fields AND inside free
text (the uploaded resume text, the career objective, experience and
project lines), because that is where real leaks hide.

A second set of tests checks that each feature's output cannot silently
invent personal achievements, and that removing unsupported claims keeps
valid technical explanations and the user's own facts intact.

No real AI request is made: conftest.py blocks the real client.
"""

import json
from types import SimpleNamespace

import pytest

from services import ai_service
from test_profile_editing import put, upload


# ---------------------------------------------------------
# Synthetic sensitive values (canaries). Nothing here is real.
# ---------------------------------------------------------

NAME = "Riley Quillfeather"
PREFERRED_NAME = "Quill"
EMAIL = "riley.quillfeather@example.com"
RESUME_ONLY_EMAIL = "rq.personal@example.net"
PHONE = "+1 555 010 4477"
RESUME_ONLY_PHONE = "(555) 010-9911"
LINKEDIN = "linkedin.com/in/riley-quillfeather-x1"
GITHUB = "github.com/riley-quillfeather-x1"
WEBSITE = "quillfeather-portfolio.example.org"
CITY = "Marrowdale"
REGION = "Vexshire"
COUNTRY = "Republic of Examplestan"

VISA = "Requires H-1B visa sponsorship after an F-1 OPT period"
WORK_AUTHORIZATION = "Not authorized to work without sponsorship"
SALARY = "Salary expectation of 97,500 dollars"

PREFERENCES = {
    "preferred_job_titles": ["Tidepool Platform Apprentice"],
    "employment_types": ["Internship"],
    "experience_level": "student",
    "preferred_locations": ["Glimmerport"],
    "work_arrangements": ["Remote"],
    "preferred_industries": ["Snowfinch Logistics"],
    "preferred_technologies": ["Brambleworks"],
    "excluded_keywords": ["Kettlewhistle"],
    "career_areas": ["Lanternfish Analytics"],
}

PRIVATE_NOTES = "Recruiter Pomegranate said the budget is tight"
INTERVIEWER = "Interviewer Zanzibar Ottoline, Staff Engineer"
MEETING_LINK = "https://meet.example.org/umbrella-cobalt-778"
ROUND_NOTES = "Bring the Marmalade incident write-up"
ROUND_LABEL = "Gauntlet round with Ottoline"
PRACTICE_ANSWER = "My Juniper anecdote about the outage"
SAVED_ANSWER = "I want to join because of the Persimmon mentoring program"

RESUME_LINES = [
    NAME,
    f"{EMAIL} | {PHONE} | {CITY}, {REGION}",
    f"{LINKEDIN} | {GITHUB} | https://{WEBSITE}",
    "Education: Bachelor of Science in Computer Science, Example State University",
    "Skills: Python, SQL, React, Git, Pandas",
    "Experience: Student Data Assistant at Example State University Survey Lab",
    "Projects: Survey reporting tool in Python used by 12 students",
    f"Personal email for references: {RESUME_ONLY_EMAIL}, mobile {RESUME_ONLY_PHONE}",
    f"Work authorization: {WORK_AUTHORIZATION}. {VISA}.",
    f"{SALARY}.",
]

# value -> what it is (only the label is ever printed)
NEVER_SENT = {
    NAME: "name",
    "Quillfeather": "surname",
    PREFERRED_NAME: "preferred name",
    EMAIL: "email",
    RESUME_ONLY_EMAIL: "email found only in the resume text",
    PHONE: "phone",
    "010-4477": "phone digits",
    RESUME_ONLY_PHONE: "phone found only in the resume text",
    "010-9911": "resume-only phone digits",
    LINKEDIN: "LinkedIn link",
    GITHUB: "GitHub link",
    WEBSITE: "personal website",
    CITY: "city",
    REGION: "region",
    COUNTRY: "country",
    "H-1B": "visa type",
    "F-1": "visa type",
    VISA: "visa and sponsorship sentence",
    WORK_AUTHORIZATION: "work authorization sentence",
    "97,500": "salary amount",
    SALARY: "salary expectation sentence",
    "Tidepool": "preferred job title",
    "Glimmerport": "preferred location",
    "Snowfinch": "preferred industry",
    "Brambleworks": "preferred technology",
    "Kettlewhistle": "excluded keyword",
    "Lanternfish": "career area",
    "Pomegranate": "private application notes",
    "Zanzibar": "interviewer details",
    "Ottoline": "interviewer name",
    "umbrella-cobalt": "meeting link",
    "Marmalade": "interview notes",
    "Gauntlet": "round name",
    "Juniper": "practice answer",
    "Persimmon": "private saved application answer",
}

JOB = {
    "title": "Data Analyst Intern",
    "company": "Northwind Example",
    "description": "Python and SQL required. Build weekly reports for the product team.",
}


class RecordingAI:
    """Stands in for the OpenAI client and keeps every request."""

    def __init__(self, reply):
        self.reply = reply
        self.requests = []
        self.responses = SimpleNamespace(create=self.create)

    def create(self, **kwargs):
        self.requests.append(kwargs)
        return SimpleNamespace(output_text=json.dumps(self.reply), model="fake-test-model")


def leaks(payload_text):
    """Labels of the never-sent values found in a payload (values never printed)."""
    lowered = payload_text.lower()
    return sorted({label for value, label in NEVER_SENT.items() if value.lower() in lowered})


@pytest.fixture
def candidate(client):
    """A profile with every sensitive value planted, plus an application in each state."""
    assert upload(client, RESUME_LINES).status_code == 200
    assert put(client, "identity", {
        "name": NAME, "preferred_name": PREFERRED_NAME, "headline": "CS student building data tools",
        "email": EMAIL, "phone": PHONE, "city": CITY, "region": REGION, "country": COUNTRY,
        "linkedin_url": LINKEDIN, "github_url": GITHUB, "portfolio_url": None, "website_url": WEBSITE,
    }).status_code == 200
    # Free text the user typed, with sensitive details embedded.
    assert put(client, "summary", {
        "career_goal": f"Data internship for summer 2027. {VISA}. {SALARY}.",
    }).status_code == 200
    assert put(client, "job_preferences", PREFERENCES).status_code == 200

    # One application still being prepared (materials and form answers).
    client.post("/applications", json={**JOB, "status": "Saved", "job_url": "https://jobs.example.org/a"})
    preparing = max(item["id"] for item in client.get("/applications").json()["applications"])
    client.put(f"/applications/{preparing}/notes", json={"notes": PRIVATE_NOTES})
    response = client.post(f"/applications/{preparing}/documents", json={
        "doc_type": "answer", "slot": "why_this_company", "content": SAVED_ANSWER, "review_state": "draft",
    })
    assert response.status_code == 201, response.text

    # One application at the interview stage (interview features).
    client.post("/applications", json={**JOB, "company": "Contoso Example", "status": "Saved", "job_url": "https://jobs.example.org/b"})
    interviewing = max(item["id"] for item in client.get("/applications").json()["applications"])
    assert client.post(f"/applications/{interviewing}/mark-applied", json={"date_applied": "2026-12-01"}).status_code == 200
    client.put(f"/applications/{interviewing}/notes", json={"notes": PRIVATE_NOTES})
    response = client.post(f"/applications/{interviewing}/interviews", json={
        "scheduled_date": "2030-01-15", "scheduled_time": "10:00", "interview_type": "technical",
        "confirm_status_change": True, "round_label": ROUND_LABEL, "meeting_link": MEETING_LINK,
        "interviewer_details": INTERVIEWER, "notes": ROUND_NOTES,
    })
    assert response.status_code == 201, response.text
    round_id = response.json()["round"]["id"]
    response = client.post(f"/applications/{interviewing}/interview-questions", json={
        "category": "behavioral", "question": "Tell me about an outage you handled.",
    })
    assert response.status_code == 201, response.text
    question = response.json()
    response = client.put(f"/interview-questions/{question['id']}", json={
        "expected_revision": question["revision"], "answer": PRACTICE_ANSWER,
    })
    assert response.status_code == 200, response.text

    return SimpleNamespace(client=client, preparing=preparing, interviewing=interviewing, round_id=round_id)


MATERIALS_REPLY = {
    "cover_letter": "Dear Hiring Team,\n\nI build reports with Python and SQL.\n\nSincerely,\n[Candidate Name]",
    "resume_suggestions": ["Put the survey reporting tool first."],
    "skills_to_emphasize": ["Python"],
}
FORM_REPLY = {
    "why_this_role": "The role uses Python and SQL for reporting, which I use in my lab job.",
    "why_this_company": "[Add something specific about the company.]",
    "relevant_experience": "Student Data Assistant at Example State University Survey Lab.",
    "projects_to_highlight": ["Survey reporting tool"], "skills_to_highlight": ["Python", "SQL"],
    "short_professional_summary": "Computer science student who builds data tools.",
    "strengths": ["Careful with data"], "additional_information": "",
}
QUESTIONS_REPLY = {"questions": [
    {"category": "technical", "question": "How would you find duplicate rows in SQL?", "hint": "GROUP BY.",
     "suggested_answer": "Group by the identifying columns and keep groups with HAVING COUNT(*) > 1."},
]}
THANK_YOU_REPLY = {"subject": "Thank you", "body": "Dear [Interviewer name],\n\nThank you for your time.\n\nBest regards,\n[Candidate Name]"}
SUMMARY_REPLY = {"summary": "Computer science student who builds data tools with Python and SQL."}
PREP_REPLY = {
    "likely_interview_questions": ["Tell me about a project."], "technical_topics_to_review": ["SQL"],
    "project_talking_points": ["Survey reporting tool"], "questions_to_ask_interviewer": ["What does success look like?"],
    "preparation_advice": ["Review the job description."],
}
ANALYSIS_REPLY = {
    "match_score": 0,
    "score_breakdown": {"technical_skills": 30, "experience_projects": 15, "education": 12, "role_relevance": 8, "preferred_qualifications": 5},
    "matching_skills": ["Python"], "missing_skills": ["Tableau"], "strengths": ["Reporting"], "gaps": ["Dashboards"],
    "improvement_suggestions": ["Learn Tableau."], "recommendation": "Apply.", "explanation": "Core skills match.",
}

INSIGHTS_REPLY = {
    "role_overview": "The role builds weekly reports for the product team.", "fit": [], "relevant": [],
    "requirements_to_review": [], "resume_emphasis": [], "interview_topics": [], "next_steps": [],
}
INSIGHTS_JOB_DESCRIPTION = (
    "Requirements:\n- Python\n- SQL\nBuild weekly reports for the product team and present them every Monday "
    "to the analytics group.\nContact the recruiter at hiring@example.org with questions."
)


def saved_discover_job():
    from database import database

    return database.save_discovered_job_to_db(
        title=JOB["title"], company=JOB["company"], description=INSIGHTS_JOB_DESCRIPTION, location="Remote",
        job_url="https://jobs.example.com/insights-privacy", source="Synthetic")


# (feature, reply, how to trigger it) - the six AI text features and the AI
# career insights. Phase 3G.1: the deprecated one-shot preparation and the
# one-step job analysis are retired (410, nothing sent:
# test_retired_features_send_nothing below). The client fixture confirms
# each writing request with the preview's consent key, like the page.
FEATURES = {
    "profile summary suggestion": (SUMMARY_REPLY, lambda c: c.client.post(
        "/profile/summary/suggest", json={"confirm": True, "text": "Draft summary: I like data. " + SALARY})),
    "cover letter (document)": (MATERIALS_REPLY, lambda c: c.client.post(
        f"/applications/{c.preparing}/documents/generate-cover-letter?confirm=true", json={})),
    "cover letter and resume suggestions (drawer)": (MATERIALS_REPLY, lambda c: c.client.post(
        f"/applications/{c.preparing}/generate-materials?confirm=true")),
    "form answers": (FORM_REPLY, lambda c: c.client.post(f"/applications/{c.preparing}/form-assistance?confirm=true")),
    "interview practice questions and suggested answers": (QUESTIONS_REPLY, lambda c: c.client.post(
        f"/applications/{c.interviewing}/interview-questions/generate?confirm=true", json={"round_id": c.round_id})),
    "thank-you note": (THANK_YOU_REPLY, lambda c: c.client.post(f"/interviews/{c.round_id}/thank-you/generate?confirm=true")),
    # Phase 3F: structured facts only (see services/career_insights.py).
    "AI career insights": (INSIGHTS_REPLY, lambda c: confirmed_insights(c.client, saved_discover_job())),
}


def confirmed_insights(client, job_id):
    """Confirm like the page does (Phase 3G): with the consent key of what the dialog showed."""
    key = client.get(f"/discovered-jobs/{job_id}/career-insights").json()["request"]["consent_key"]
    return client.post(f"/discovered-jobs/{job_id}/career-insights?confirm=true&consent={key}")


@pytest.mark.parametrize("feature", list(FEATURES))
def test_ai_payload_follows_the_privacy_contract(feature, candidate, monkeypatch):
    reply, trigger = FEATURES[feature]
    ai = RecordingAI(reply)
    monkeypatch.setattr(ai_service, "_get_client", lambda: ai)

    response = trigger(candidate)

    assert response.status_code in (200, 201), response.text
    assert len(ai.requests) == 1, "exactly one AI request per confirmed action"
    payload = json.dumps(ai.requests[0])
    assert leaks(payload) == [], f"{feature} sent: {leaks(payload)}"


# What each feature's payload MUST contain, so an empty or broken payload
# can never pass the leak check above.
CANDIDATE_FACTS = ("Python", "Example State University", "Survey reporting tool")
EXPECTED_IN_PAYLOAD = {
    "profile summary suggestion": CANDIDATE_FACTS + ("I like data",),
    "cover letter (document)": CANDIDATE_FACTS + (JOB["title"], JOB["company"], "weekly reports"),
    "cover letter and resume suggestions (drawer)": CANDIDATE_FACTS + (JOB["title"], JOB["company"]),
    "form answers": CANDIDATE_FACTS + (JOB["title"], JOB["company"]),
    "interview practice questions and suggested answers": CANDIDATE_FACTS + (JOB["title"], "Contoso Example", "Technical"),
    "thank-you note": (JOB["title"], "Contoso Example", "Technical"),
    # Facts, not names: the project and school are never sent.
    "AI career insights": ("Python", "SQL", JOB["title"], JOB["company"], "weekly reports", '\\"P1\\"', '\\"E1\\"'),
}
# Phase 3F: AI career insights send structured facts only - no resume
# text, school, employer or project names, and no recruiter contact.
NOT_IN_INSIGHTS = ("Example State University", "Survey reporting tool", "Survey Lab", "hiring@example.org",
                   "used by 12 students")
# The thank-you note gets no candidate material at all.
NOT_IN_THANK_YOU = CANDIDATE_FACTS


@pytest.mark.parametrize("feature", list(FEATURES))
def test_ai_payload_contains_what_the_contract_allows(feature, candidate, monkeypatch):
    reply, trigger = FEATURES[feature]
    ai = RecordingAI(reply)
    monkeypatch.setattr(ai_service, "_get_client", lambda: ai)

    assert trigger(candidate).status_code in (200, 201)
    payload = json.dumps(ai.requests[0])

    for expected in EXPECTED_IN_PAYLOAD[feature]:
        assert expected in payload, f"{feature} is missing {expected!r}"

    if feature == "thank-you note":
        for fact in NOT_IN_THANK_YOU:
            assert fact not in payload
    if feature == "AI career insights":
        for fact in NOT_IN_INSIGHTS:
            assert fact not in payload, f"AI career insights sent {fact!r}"

    # Personal circumstances leave a visible placeholder, never a half sentence.
    if feature not in ("thank-you note", "AI career insights"):
        assert "[personal detail removed]" in payload


RETIRED = {
    "deprecated one-shot interview preparation": (PREP_REPLY, lambda c: c.client.post(
        f"/applications/{c.interviewing}/interview-prep?confirm=true")),
    "job match analysis": (ANALYSIS_REPLY, lambda c: c.client.post("/ai-match?confirm=true", json=JOB)),
    "job reanalysis": (ANALYSIS_REPLY, lambda c: c.client.post(
        f"/discovered-jobs/{saved_discover_job()}/reanalyze?force=true&confirm=true")),
}


@pytest.mark.parametrize("feature", list(RETIRED))
def test_retired_features_send_nothing(feature, candidate, monkeypatch):
    reply, trigger = RETIRED[feature]
    ai = RecordingAI(reply)
    monkeypatch.setattr(ai_service, "_get_client", lambda: ai)

    response = trigger(candidate)

    assert response.status_code == 410
    assert ai.requests == []
    assert leaks(response.text) == []


def test_no_ai_request_without_an_explicit_action(candidate, monkeypatch):
    """Opening every read endpoint the pages use sends nothing to the AI."""
    ai = RecordingAI({})
    monkeypatch.setattr(ai_service, "_get_client", lambda: ai)
    c = candidate
    # Phase 3D: the Resume understanding view is read locally too.
    for path in ("/profile", "/profile/completeness", "/profile/resume", "/profile/resume-import", "/profile/evidence", "/dashboard",
                 "/applications", "/interviews", "/discovered-jobs", f"/applications/{c.preparing}/documents",
                 f"/applications/{c.preparing}/preparation", f"/applications/{c.interviewing}/interview-prep",
                 f"/applications/{c.preparing}/analysis"):
        c.client.get(path)
    # Phase 3F: job details, the saved insight and local trends are free.
    job_id = saved_discover_job()
    for path in (f"/discovered-jobs/{job_id}", f"/discovered-jobs/{job_id}/career-insights"):
        assert c.client.get(path).status_code == 200
    assert c.client.post("/job-trends", json={"scope": "discovered"}).status_code == 200
    # Insights refuse to run without confirm=true.
    assert c.client.post(f"/discovered-jobs/{job_id}/career-insights").status_code == 400
    # The summary suggestion refuses to run without confirm=true.
    assert c.client.post("/profile/summary/suggest", json={"text": "draft"}).status_code == 400
    assert ai.requests == []


# ---------------------------------------------------------
# Generated text cannot silently invent personal achievements
# ---------------------------------------------------------

INVENTED = "I led a team of 15 engineers at Globex Corporation and increased revenue by 40%."
TECHNICAL = "A LEFT JOIN keeps every row from the left table, even when the right table has no match."
USER_FACT = "I built a survey reporting tool in Python used by 12 students."
INVENTED_MARKERS = ("Globex", "40%", "15 engineers")

CLAIM_REPLIES = {
    "profile summary suggestion": {"summary": f"{USER_FACT} {TECHNICAL} {INVENTED}"},
    "cover letter (document)": {**MATERIALS_REPLY, "cover_letter": (
        f"Dear Hiring Team,\n\n{USER_FACT} {INVENTED}\n\n{TECHNICAL}\n\nSincerely,\n[Candidate Name]")},
    "cover letter and resume suggestions (drawer)": {**MATERIALS_REPLY,
        "cover_letter": f"Dear Hiring Team,\n\n{USER_FACT} {INVENTED} {TECHNICAL}\n\nSincerely,\n[Candidate Name]",
        "resume_suggestions": ["Mention that you led a team of 15 engineers at Globex Corporation.",
                               "Put the survey reporting tool first."]},
    "form answers": {**FORM_REPLY, "why_this_role": f"{USER_FACT} {INVENTED}", "relevant_experience": TECHNICAL},
    "interview practice questions and suggested answers": {"questions": [
        {"category": "technical", "question": "What does a LEFT JOIN do?", "hint": "Explain with an example.",
         "suggested_answer": f"{TECHNICAL} {USER_FACT} {INVENTED}"}]},
    "thank-you note": {"subject": "Thank you", "body": (
        f"Dear [Interviewer name],\n\nThank you for your time. {USER_FACT} {INVENTED} {TECHNICAL}\n\nBest regards,\n[Candidate Name]")},
}


def generated_text(feature, body, candidate):
    """Everything the user is shown (or that is stored) from one AI answer."""
    if feature == "profile summary suggestion":
        return body["suggestion"]
    if feature == "cover letter (document)":
        return " ".join(document["current"]["content"] for document in body["documents"])
    if feature == "cover letter and resume suggestions (drawer)":
        return body["materials"]["cover_letter"] + " " + " ".join(body["materials"]["resume_suggestions"])
    if feature == "form answers":
        return json.dumps(body["answers"])
    if feature == "interview practice questions and suggested answers":
        return " ".join(item["ai_suggestion"] for item in body["questions"] if item["source"] == "ai")
    return body["body"]


@pytest.mark.parametrize("feature", list(CLAIM_REPLIES))
def test_invented_claims_are_removed_visibly_and_valid_text_survives(feature, candidate, monkeypatch):
    ai = RecordingAI(CLAIM_REPLIES[feature])
    monkeypatch.setattr(ai_service, "_get_client", lambda: ai)

    response = FEATURES[feature][1](candidate)
    assert response.status_code in (200, 201), response.text
    body = response.json()
    text = generated_text(feature, body, candidate)

    # The invented achievement is gone, whole sentence...
    for marker in INVENTED_MARKERS:
        assert marker not in text, f"{feature} kept {marker!r}"
    # ...and never silently: the user is told something was removed.
    warnings = body.get("warnings") or [w for item in body.get("questions", []) for w in item.get("ai_warnings", [])]
    assert warnings, f"{feature} removed a claim without telling the user"

    # A valid technical explanation and the user's own fact are untouched.
    if feature != "cover letter and resume suggestions (drawer)" or TECHNICAL in CLAIM_REPLIES[feature]["cover_letter"]:
        assert TECHNICAL in text, f"{feature} damaged the technical explanation"
    assert USER_FACT in text, f"{feature} damaged the user's own fact"

    if feature == "cover letter and resume suggestions (drawer)":
        assert "Put the survey reporting tool first." in text


# ---------------------------------------------------------
# The personal-circumstance filter is narrow
# ---------------------------------------------------------

from services.privacy import PERSONAL_DETAIL_PLACEHOLDER, remove_personal_circumstances  # noqa: E402


@pytest.mark.parametrize("text", [
    "Built a salary dashboard for the HR team with Python.",
    "Won a hackathon sponsored by a regional bank.",
    "Options pricing project in Excel; opted into the honors track.",
    "Used a work queue to process 10,000 records per hour.",
    "Visualized citizen science data with Pandas.",
])
def test_ordinary_experience_is_never_removed(text):
    assert remove_personal_circumstances(text) == text


@pytest.mark.parametrize("text", [
    "I will need H-1B sponsorship.",
    "Currently on F-1 OPT.",
    "Authorized to work in the US.",
    "Work authorization: pending.",
    "Expected salary: 80k.",
    "Salary expectations are negotiable.",
    "Green card holder.",
    "US citizenship.",
])
def test_personal_circumstances_are_removed(text):
    assert remove_personal_circumstances(text) == PERSONAL_DETAIL_PLACEHOLDER


def test_only_the_sensitive_sentence_goes_and_lines_stay_in_place():
    text = "Skills: Python, SQL.\nBuilt reports weekly. Need visa sponsorship. Enjoy teaching.\nProjects: planner"
    assert remove_personal_circumstances(text) == (
        f"Skills: Python, SQL.\nBuilt reports weekly. {PERSONAL_DETAIL_PLACEHOLDER} Enjoy teaching.\nProjects: planner"
    )
