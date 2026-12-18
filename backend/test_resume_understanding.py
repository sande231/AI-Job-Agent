"""
Phase 3D: resume dates, durations, sections, records and skill evidence.
Synthetic text only; everything runs locally.
"""

import io
import json

import pytest

from services import resume_dates
from services.resume_understanding import reading_summary, understand_resume

REFERENCE = "2026-12-01"


def read(text):
    return understand_resume(text, reference_date=REFERENCE)


def summary(text):
    return reading_summary(read(text))


# ---------------------------------------------------------------- dates

@pytest.mark.parametrize("text,start,end,precision", [
    ("January 2024 – May 2025", "2024-01", "2025-05", ("month", "month")),
    ("Jan 2024 – Present", "2024-01", "present", ("month", "ongoing")),
    ("2022 – 2024", "2022", "2024", ("year", "year")),
    ("06/2023 – 08/2023", "2023-06", "2023-08", ("month", "month")),
    ("2024-01 – 2024-12", "2024-01", "2024-12", ("month", "month")),
    ("Summer 2025", "2025-summer", "2025-summer", ("season", "season")),
    ("Fall 2026", "2026-fall", "2026-fall", ("season", "season")),
    ("Since March 2024", "2024-03", "present", ("month", "ongoing")),
    ("03.2017 – 12.2020", "2017-03", "2020-12", ("month", "month")),
])
def test_date_formats_keep_their_precision(text, start, end, precision):
    found = resume_dates.find_date_range(text, REFERENCE)
    assert (found["start"], found["end"]) == (start, end)
    assert (found["start_precision"], found["end_precision"]) == precision
    assert found["original"] == text


def test_expected_date_is_not_a_completed_end():
    found = resume_dates.find_date_range("Expected May 2027", REFERENCE)
    assert found["start"] is None and found["end"] == "2027-05" and found["expected"]
    assert not found["future"]  # an expected date is not a future "completed" date
    assert resume_dates.record_duration(found, REFERENCE) is None


def test_year_only_and_season_dates_never_get_invented_months():
    years = resume_dates.find_date_range("2019 – 2022", REFERENCE)
    assert resume_dates.record_duration(years, REFERENCE) == {"range": [26, 48]}
    summer = resume_dates.find_date_range("Summer 2025", REFERENCE)
    # A summer is not assumed to be three months.
    assert resume_dates.record_duration(summer, REFERENCE) == {"range": [1, 4]}
    assert resume_dates.duration_text({"range": [1, 4]}) == "Between 1 month and 4 months"


def test_present_ends_in_the_injected_reference_month():
    found = resume_dates.find_date_range("Jan 2026 – Present", "2026-12-01")
    assert resume_dates.record_duration(found, "2026-12-01") == {"months": 12}
    later = resume_dates.find_date_range("Jan 2026 – Present", "2027-06-15")
    assert resume_dates.record_duration(later, "2027-06-15") == {"months": 18}


def test_overlapping_ranges_are_not_double_counted():
    ranges = [resume_dates.find_date_range(t, REFERENCE) for t in ("Jan 2024 – Dec 2024", "Jul 2024 – Jun 2025")]
    combined = resume_dates.combined_months(ranges, REFERENCE)
    assert combined["union_months"] == 18
    assert combined["sum_months"] == 24
    assert resume_dates.definitely_overlap(*ranges, REFERENCE)


def test_invalid_and_future_ranges_are_flagged_and_given_no_duration():
    backwards = resume_dates.find_date_range("Sep 2023 – Mar 2023", REFERENCE)
    assert backwards["invalid"] and resume_dates.record_duration(backwards, REFERENCE) is None
    future = resume_dates.find_date_range("Jan 2027 – Jun 2028", REFERENCE)
    assert future["future"] and resume_dates.record_duration(future, REFERENCE) is None


def test_year_ranges_that_only_might_overlap_are_not_called_overlaps():
    a = resume_dates.find_date_range("2018 – 2021", REFERENCE)
    b = resume_dates.find_date_range("2021 – Present", REFERENCE)
    assert not resume_dates.definitely_overlap(a, b, REFERENCE)


def test_numbers_that_are_not_dates_are_ignored():
    for text in ("Reduced latency from 900 ms to 300 ms", "Managed a $200,000 budget", "CS 4410 course project"):
        assert resume_dates.find_date_range(text, REFERENCE) is None


# ---------------------------------------------------------------- sections

def test_heading_variants_spacing_case_and_dates():
    result = read(
        "Synthetic Person\n"
        "Headline line\n"
        "W O R K   E X P E R I E N C E\n"
        "Analyst, Example Co, Jan 2024 – Present\n"
        "technical skills:\n"
        "Python, SQL\n"
        "Projects (2023 – 2025)\n"
        "Planner — Built a planner in React\n"
        "MISC STUFF HERE\n"
        "Something the reader does not know\n"
    )
    kinds = [(s["heading"], s["kind"]) for s in result["sections"]]
    assert kinds == [("WORK EXPERIENCE", "experience"), ("technical skills", "skills"),
                     ("Projects", "projects"), ("MISC STUFF HERE", "unknown")]
    # Nothing is dropped: the headline and the unknown section stay visible.
    assert result["unlabelled"] == ["Headline line"]
    assert result["unknown_sections"] == [{"heading": "MISC STUFF HERE", "lines": ["Something the reader does not know"]}]


def test_page_markers_are_not_content():
    result = read("Synthetic Person\nSkills\nPython, SQL\nPage 1 of 2\nSQL\n")
    assert all("Page" not in quote for e in result["skills"].values() for quote in [i["quote"] for i in e["evidence"]])


# ---------------------------------------------------------------- experience

def test_experience_kinds_dates_and_part_time():
    result = read(
        "Synthetic Person\nExperience\n"
        "Teaching Assistant, Example University, Jan 2025 – Present\n"
        "Data Intern, Example Co (Jun 2025 – Aug 2025)\n"
        "Barista, Example Coffee, Jun 2020 – Present (part-time)\n"
        "Software Engineer (contract), Example Group, 2016 – 2017\n"
        "Freelance Web Developer — Self-employed — Jul 2024 – Jun 2025\n"
        "Bootcamp Student, Example Academy, Sep 2024 – Mar 2025\n"
    )
    got = [(e["title"], e["kind"], e["part_time"]) for e in result["experience"]]
    assert got == [
        ("Teaching Assistant", "teaching", False), ("Data Intern", "internship", False),
        ("Barista", "employment", True), ("Software Engineer", "contract", False),
        ("Freelance Web Developer", "freelance", False), ("Bootcamp Student", "training", False),
    ]
    # Part-time is noted, never converted; training is not work.
    totals = result["durations"]
    assert totals["professional"]["uncertain_records"] == 1  # the year-only contract
    assert totals["total_work"]["records"] == 5


def test_an_academic_project_is_not_employment():
    result = read("Synthetic Person\nProjects\nMovie Recommender — Developed a Flask recommendation system for a university course\n")
    assert result["experience"] == []
    project = result["projects"][0]
    assert project["category"] == "academic" and project["technologies"] == ["Flask"]
    assert result["skills"]["Flask"]["kinds"] == ["project"]


def test_project_title_description_and_technologies():
    result = read("Synthetic Person\nProjects\nStudy Planner — Built a React frontend and a FastAPI backend. "
                  "Implemented authentication and stored schedules in PostgreSQL.\n")
    project = result["projects"][0]
    assert project["title"] == "Study Planner"
    assert project["technologies"] == ["React", "FastAPI", "PostgreSQL"]


def test_own_work_team_work_and_assisting_stay_distinct():
    result = read(
        "Synthetic Person\nProjects\n"
        "Parking App (capstone, team of 5) — Our team built an Android app in Kotlin. I assisted with the Firebase backend.\n"
        "Inventory (team of 4) — Our team built a Django app; I designed the MySQL schema\n"
    )
    first, second = result["projects"]
    assert first["team"] == "team" and first["technologies"] == ["Firebase"]
    assert second["technologies"] == ["MySQL"]
    assert result["skills"]["Kotlin"]["kinds"] == [] and result["skills"]["Kotlin"]["not_credited"][0]["reason"] == "team_context"
    assert first["individual_contribution"] == ["I assisted with the Firebase backend."]


@pytest.mark.parametrize("line,skill,reason", [
    ("Interested in learning Kubernetes", "Kubernetes", "interest"),
    ("Currently learning React", "React", "learning"),
    ("No prior experience with Docker", "Docker", "negated"),
    ("Plan to learn Go next year", "Go", "planned"),
])
def test_interest_learning_negation_and_plans_are_not_use(line, skill, reason):
    result = summary(f"Synthetic Person\nSummary\n{line}\n")
    assert skill not in result["skills"]
    assert result["not_credited"][skill] == [reason]


def test_a_team_that_used_a_tool_is_not_the_candidates_use():
    result = summary("Synthetic Person\nExperience\nAnalyst, Example Co, Jan 2024 – Present\n- Worked with a team that used AWS\n")
    assert "AWS" not in result["skills"] and result["not_credited"]["AWS"] == ["team_context"]


# ---------------------------------------------------------------- stuffing

def test_twenty_repetitions_give_one_credit_and_a_neutral_note():
    result = read("Synthetic Person\nSkills\n" + ", ".join(["Python"] * 20) + "\n")
    assert result["skills"]["Python"]["kinds"] == ["listed"]
    assert result["stuffing"]["repeated_skills"] == {"Python": 20}


def test_keyword_list_is_kept_separate_and_real_work_still_counts():
    result = read(
        "Synthetic Person\nExperience\nMarketing Manager, Example Brand, Jan 2021 – Present\n"
        "- Report campaign results in Excel\nKeywords\nPython Java AWS Kubernetes\n"
    )
    assert result["skills"]["Excel"]["kinds"] == ["employment"]
    assert result["skills"]["Python"]["kinds"] == ["keyword_list"]
    assert result["stuffing"]["keyword_section"] is True
    words = json.dumps(result).lower()
    for judgement in ("dishonest", "lying", "fake", "fraud", "cheat"):
        assert judgement not in words


def test_copied_requirements_give_no_summary_credit():
    result = summary("Synthetic Person\nSummary\nRequirements: 5+ years of experience with Java and Kafka. AWS is a plus.\n")
    assert result["skills"] == {}
    assert result["stuffing"]["copied_requirements"] is True


def test_stated_years_are_self_reported_never_verified_and_no_proficiency_is_kept():
    result = read("Synthetic Person\nSummary\nExpert in Python with 10 years of experience\n")
    python = result["skills"]["Python"]
    assert python["duration"]["basis"] == "stated" and python["duration"]["text"] == "10 years"
    assert not {"level", "proficiency", "rating", "score", "confidence"} & set(python)


# ---------------------------------------------------------------- education and certifications

@pytest.mark.parametrize("line,level,status", [
    ("B.S. Computer Science, expected May 2027", "bachelor", "in_progress"),
    ("Completed coursework toward a B.S. in Biology (2018 – 2020)", "bachelor", "incomplete"),
    ("Abitur, Example Gymnasium, Germany, 2017", "other", "completed"),
    ("Diploma in Electronics, Example Polytechnic College (India), 2016", "diploma", "completed"),
    ("GED, 2014", "high_school", "completed"),
])
def test_education_levels_are_kept_as_written(line, level, status):
    [entry] = read(f"Synthetic Person\nEducation\n{line}\n")["education"]
    assert (entry["level"], entry["status"]) == (level, status)


def test_coursework_alone_is_not_a_degree():
    result = read("Synthetic Person\nEducation\nComputer Science coursework: Data Structures, Algorithms\n")
    assert result["education"] == []
    assert result["skills"]["Data Structures"]["kinds"] == ["coursework"]


def test_education_gives_no_citizenship_or_work_authorization_fields():
    result = read("Synthetic Person\nEducation\nB.Tech Information Technology, Example Institute (India), 2023\n")
    keys = set(result["education"][0])
    assert not {k for k in keys if any(w in k for w in ("citizen", "visa", "authoriz", "immigra", "country", "nationality"))}


@pytest.mark.parametrize("line,status", [
    ("AWS Certified Developer – Associate (2023)", "earned"),
    ("Preparing for AWS certification", "exam_prep"),
    ("Completed an AWS course", "course"),
    ("CompTIA A+ (expired Jan 2022)", "expired"),
    ("Certified ScrumMaster — in progress", "in_progress"),
    ("Plan to take the PMP exam in 2027", "planned"),
])
def test_certification_statuses(line, status):
    [entry] = read(f"Synthetic Person\nCertifications\n{line}\n")["certifications"]
    assert entry["status"] == status


def test_only_an_earned_certification_supports_a_skill():
    result = read("Synthetic Person\nCertifications\nPreparing for AWS certification\nAzure Fundamentals (expired 2023)\n")
    assert result["skills"]["AWS"]["kinds"] == [] and result["skills"]["Azure"]["kinds"] == []


# ---------------------------------------------------------------- rules added after the first held-out run (3d.2)

def test_a_lowercase_school_word_is_not_an_institution():
    result = read("Synthetic Person\nEducation\nTook some community college classes toward an A.A. in History\n"
                  "Example Valley College, A.S. Biology, 2019\n")
    institutions = [entry["institution"] for entry in result["education"]]
    assert "Example Valley College" in institutions
    assert not any(name and name.lower().startswith(("took", "some", "community college classes")) for name in institutions)


def test_an_em_dash_ends_a_certification_name():
    [entry] = read("Synthetic Person\nCertifications\nExample Cloud Practitioner (ECP) — Example Vendor, 2024\n")["certifications"]
    assert entry["name"] == "Example Cloud Practitioner (ECP)" and entry["status"] == "earned"


def test_a_sentence_without_a_title_is_a_description_and_keeps_its_own_clause():
    result = read("Synthetic Person\nProjects\nWeather Dashboard — Personal project\n"
                  "Classmates wrote the Angular screens; I wrote the Flask API\n")
    assert result["skills"]["Flask"]["kinds"] == ["project"]
    assert result["skills"]["Angular"]["kinds"] == []
    assert len(result["projects"]) == 1


@pytest.mark.parametrize("line,level,major", [
    # The named foreign qualifications keep the field after en / de / in.
    ("Licence de Mathématiques, Example Université, 2018", "other", "Mathématiques"),
    # Accented letters belong to the field (rules 3d.4; it was dropped before).
    ("Master of Science in Économie, Example School, 2020", "master", "Économie"),
    ("Diplom in Elektrotechnik, Example Universität, 2015", "diploma", "Elektrotechnik"),
])
def test_a_field_written_in_another_language_is_kept_as_written(line, level, major):
    [entry] = read(f"Synthetic Person\nEducation\n{line}\n")["education"]
    assert (entry["level"], entry["major"], entry["status"]) == (level, major, "completed")


def test_coursework_joined_onto_an_education_line_is_split_off():
    result = read("Synthetic Person\nEducation\nExample Tech Institute, B.S. Physics, 2025 Coursework: Statistics, Deep Learning\n")
    [entry] = result["education"]
    assert entry["institution"] == "Example Tech Institute" and entry["major"] == "Physics"
    assert result["skills"]["Deep Learning"]["kinds"] == ["coursework"]


# ---------------------------------------------------------------- traceability

def test_every_quote_is_the_exact_text_at_its_offsets():
    from evaluation import dataset

    for split in dataset.PHASE3D_SPLITS:
        for resume in dataset.resumes_phase3d(split):
            result = read(resume["text"])
            for entry in result["skills"].values():
                for item in entry["evidence"] + entry["not_credited"]:
                    assert resume["text"][item["start"]:item["end"]] == item["quote"], (resume["id"], item)


def test_empty_and_tiny_text_is_handled():
    assert read("")["sections"] == [] and read("")["has_text"] is False
    assert read("Just a name\n")["skills"] == {}


# ---------------------------------------------------------------- PDFs

def _pdf(name):
    from evaluation import dataset

    return dataset.resume_pdf_path_phase3d(name).read_bytes()


def test_two_column_pdf_is_read_column_by_column():
    from services.resume_parser import extract_pdf

    result = extract_pdf(io.BytesIO(_pdf("R08_two_column.pdf")))
    assert result["layout"] == "two_column"
    lines = result["text"].splitlines()
    assert lines[0] == "Synthetic Candidate R08"
    assert "M.S. Statistics, Example Research University, 2019" in lines
    assert "• Trained gradient-boosting and neural network models in Python with Scikit-learn and PyTorch" in lines


def test_repeated_page_headers_and_footers_are_removed():
    from services.resume_parser import extract_pdf

    result = extract_pdf(io.BytesIO(_pdf("R06_multi_page.pdf")))
    assert result["pages"] == 2 and result["removed_lines"] == 3
    assert "Page 1 of 2" not in result["text"] and result["text"].count("· Resume") == 1


def test_scanned_and_broken_pdfs():
    from pypdf.errors import PdfReadError

    from services.resume_parser import extract_pdf

    assert extract_pdf(io.BytesIO(_pdf("dev_image_only.pdf")))["text"] == ""
    assert extract_pdf(io.BytesIO(_pdf("dev_empty.pdf")))["text"] == ""
    with pytest.raises(PdfReadError):
        extract_pdf(io.BytesIO(_pdf("dev_corrupted.pdf")))
