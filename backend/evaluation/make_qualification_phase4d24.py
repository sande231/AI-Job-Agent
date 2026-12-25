"""
Phase 4D.2.4: writes the development qualification sets (labels 4d24.1,
ground_truth/phase4d24_qualification_policy.md): postings and the end-to-end
applicant set. Written before any reader, matching, career-area or display
rule of Phase 4D.2.4 changes; the files are committed and pinned.

    venv/bin/python -m evaluation.make_qualification_phase4d24

Labels are computed here from the structure label and each synthetic
applicant's facts by the written rules (policy sections 3 and 4), never from
the app's output. Everything is synthetic.
"""

import json
import re
from pathlib import Path

from evaluation.make_qualification_phase4d22 import RANK, _option
from evaluation.make_qualification_phase4d23 import alt, cum, nested, plain, posting, unclear

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"
LABELS_VERSION = "4d24.1"
POLICY = "ground_truth/phase4d24_qualification_policy.md"
KINDS = ("degree_no_experience", "experience_no_degree", "both", "neither_complete", "incomplete_education",
         "incomplete_employment", "degree_in_progress", "different_discipline", "transferable", "insufficient_duration",
         "experience_same_kind", "experience_unrelated", "related_field", "field_not_shown",
         "same_area_other_occupation", "comparable_duties", "student_with_experience", "changer_new_degree")
CATEGORIES = {
    "student": ("degree_in_progress", "student_with_experience"),
    "recent_graduate": ("degree_no_experience", "different_discipline", "related_field", "field_not_shown"),
    "experienced": ("experience_no_degree", "both", "experience_same_kind", "comparable_duties", "incomplete_employment"),
    "career_changer": ("transferable", "experience_unrelated", "same_area_other_occupation", "insufficient_duration",
                       "changer_new_degree"),
    "incomplete_profile": ("neither_complete", "incomplete_education"),
}
CATEGORY_OF = {kind: cat for cat, kinds in CATEGORIES.items() for kind in kinds}
# Abbreviations a posting may use for a field (policy D2); the label compares the written-out field.
FIELD_ABBREVIATIONS = {"it": "information technology", "cs": "computer science", "hr": "human resources",
                       "gis": "geographic information systems", "is": "information systems"}

DEV_ABOUT = ["About us: a member-owned services network across four districts.",
             "Benefits: dental cover, a learning budget and flexible Fridays."]


# ================================================================ applicant labels (policy sections 3 and 4)

def _field(value):
    value = str(value or "").lower().strip()
    return FIELD_ABBREVIATIONS.get(value, value)


def _same_field(mine, wanted):
    mine, wanted = _field(mine), _field(wanted)
    return mine == wanted or bool(re.search(rf"\b{re.escape(wanted)}\b", mine)) or bool(re.search(rf"\b{re.escape(mine)}\b", wanted))


def degree_option(level, post, edu):
    """M1 and M6 (kept): met / not_met / unknown for one degree option."""
    if not edu:
        return "unknown"
    if edu["level"] == "high_school":
        return "not_met"
    if edu["status"] == "in_progress":
        accepted = post.get("enrollment_ok") or (post.get("intern") and not post.get("completed_required"))
        if not accepted:
            return "not_met"
    need = 1 if level == "any" else RANK[level]
    if RANK[edu["level"]] < need:
        return "not_met"
    fields = post.get("fields") or []
    if fields:
        mine = edu.get("field")
        if not mine:
            return "unknown"
        if any(_same_field(mine, f) for f in fields):
            return "met"
        if edu.get("relation") == "related":
            return "met" if post.get("related_ok") else "unknown"
        return "not_met"
    return "met"


def years_option(years, exp):
    """Policy section 4: verified months meet the years; with related months, or an incomplete or thin record, the
    years need information; otherwise they are not met."""
    need = years * 12
    if exp["verified_months"] >= need:
        return "met"
    if exp["verified_months"] + exp.get("related_months", 0) >= need or exp["thin"] or not exp["complete"]:
        return "unknown"
    return "not_met"


def path_outcome(path, post, edu, exp):
    results = []
    for option in path:
        if "degree" in option:
            results.append(degree_option(option["degree"], post, edu))
        elif "years" in option:
            results.append(years_option(option["years"], exp))
        else:
            results.append("unknown")
    if "not_met" in results:
        return "not_met"
    return "met" if all(r == "met" for r in results) else "unknown"


def _path_kind(path):
    if all("degree" in o or "education" in o for o in path):
        return "degree"
    if all("years" in o or "experience" in o for o in path):
        return "experience"
    return "combined"


def alternative_label(post, edu, exp):
    outcomes = [(path, path_outcome(path, post, edu, exp)) for path in post["paths"]]
    met = [path for path, o in outcomes if o == "met"]
    if met:
        for wanted in ("degree", "experience", "combined"):
            if any(_path_kind(p) == wanted for p in met):
                return {"outcome": "met", "path": wanted}
    if all(o == "not_met" for _, o in outcomes):
        return {"outcome": "not_met", "path": None}
    return {"outcome": "needs_information", "path": None}


def applicant_label(post, edu, exp):
    structure = post["structure"]
    if structure == "unclear":
        return {"outcome": "needs_information", "path": None}
    if structure == "cumulative":
        parts = [degree_option(post["degree"], post, edu), years_option(post["req_years"], exp)]
    elif structure == "nested":
        inner = alternative_label(post, edu, exp)
        parts = [years_option(post["req_years"], exp), {"met": "met", "not_met": "not_met"}.get(inner["outcome"], "unknown")]
        if all(p == "met" for p in parts):
            return {"outcome": "met", "path": inner["path"]}
    elif structure == "degree_only":
        parts = [degree_option(post["degree"], post, edu)]
    else:
        return alternative_label(post, edu, exp)
    if "not_met" in parts:
        return {"outcome": "not_met", "path": None}
    return {"outcome": "met" if all(p == "met" for p in parts) else "needs_information", "path": None}


def related_only(post, edu, exp, lab):
    """True when the label needs information only because of related experience (policy D1)."""
    if lab["outcome"] != "needs_information" or not exp.get("related_months") or not exp["complete"] or exp["thin"]:
        return False
    if post["structure"] not in ("alternative", "nested", "cumulative"):
        return False
    without = dict(exp, related_months=0)
    return applicant_label(post, edu, without)["outcome"] == "not_met"


# ================================================================ applicants

def _candidate(cid, kind, post, edu_line, edu, roles, exp, skills, note):
    sections = [{"heading": f"Synthetic Candidate {cid}", "lines": [roles[0].split(",")[0] if roles else post["title"]]}]
    if edu_line:
        sections.append({"heading": "Education", "lines": [edu_line]})
    if roles:
        sections.append({"heading": "Experience", "lines": roles})
    sections.append({"heading": "Skills", "lines": [", ".join(skills)]})
    return {
        "id": cid, "kind": kind, "category": CATEGORY_OF[kind], "facts": {"education": edu, "experience": exp, "note": note},
        "resume_sections": sections,
        "profile": {"headline": sections[0]["lines"][0], "career_goal": "", "education": "", "expected_graduation": "",
                    "skills": list(skills), "experience": [], "projects": [], "certifications": [], "languages": ["English"],
                    "preferred_job_titles": [], "employment_types": ["Internship" if post.get("intern") else "Full-time"],
                    "experience_level": "", "preferred_locations": [], "work_arrangements": [], "preferred_industries": [],
                    "preferred_technologies": [], "excluded_keywords": [], "career_areas": [], "preference_modes": {}},
    }


DATES = {
    "dev": {"done": "Aug 2012 - May 2016", "recent": "Aug 2021 - May 2025", "going": "Aug 2024 - May 2028 (expected)",
            "long": "Feb 2019 - Jan 2025", "short": "Jun 2025 - Nov 2025", "year": "2019 - 2025",
            "hs": "High School Diploma, Example Hills High School, 2011", "school": "Example Prairie University",
            "college": "Example Delta College", "long_before": "Jan 2015 - Dec 2020"},
    "heldout": {"done": "Sep 2011 - Jun 2015", "recent": "Sep 2021 - Jun 2025", "going": "Sep 2025 - Jun 2029 (expected)",
                "long": "Jul 2018 - Jun 2024", "short": "May 2025 - Oct 2025", "year": "2018 - 2024",
                "hs": "High School Diploma, Example Harbor High School, 2010", "school": "Example Summit University",
                "college": "Example Canyon College", "long_before": "Feb 2014 - Jan 2020"},
}
DEGREE_LINES = {
    "associate": "Associate of Science in {field}, {college}, {dates}",
    "associate_arts": "Associate of Arts in {field}, {college}, {dates}",
    "bachelor": "B.S. {field}, {school}, {dates}",
    "bachelor_arts": "B.A. {field}, {school}, {dates}",
    "master": "M.S. {field}, {school}, {dates}",
    "master_arts": "M.A. {field}, {school}, {dates}",
    "phd": "Ph.D. {field}, {school}, {dates}",
}
NO_FIELD_LINES = {"associate": "Associate degree, {college}, {dates}", "associate_arts": "Associate degree, {college}, {dates}",
                  "bachelor": "Bachelor's degree, {school}, {dates}", "bachelor_arts": "Bachelor's degree, {school}, {dates}",
                  "master": "Master's degree, {school}, {dates}", "master_arts": "Master's degree, {school}, {dates}",
                  "phd": "Doctorate, {school}, {dates}"}
LONG, SHORT = 72, 6


def candidates_for(post, prefix, split):
    """The eighteen applicant kinds (policy section 4) for one posting structure."""
    d = DATES[split]
    style, level, skills = post["degree_style"], post["level"], post["skills"]

    def line(field, dates, no_field=False):
        template = (NO_FIELD_LINES if no_field else DEGREE_LINES)[style]
        return template.format(field=field, dates=dates, school=d["school"], college=d["college"])

    def edu(field, status="completed", relation=None):
        return {"level": level, "field": field, "status": status, **({"relation": relation} if relation else {})}

    def exp(verified=0, related=0, complete=True):
        return {"verified_months": verified, "related_months": related, "complete": complete, "thin": False}

    hs = {"level": "high_school", "field": None, "status": "completed"}
    role, kind_role, unrelated_role = post["role"], post["kind_role"], post["unrelated_role"]
    f, other, related = post["field"], post["unrelated_field"], post["related_field"]
    duty, transfer, other_role, duty_kind = post["duty"], post["transfer"], post["other_role"], post["duty_kind"]
    out = []

    def c(n, kind, edu_line, education, roles, experience, note):
        out.append(_candidate(f"{prefix}-{n:02d}", kind, post, edu_line, education, roles, experience, skills, note))

    work = [f"{role}, Example Works, {d['long']}", f"- {duty}"]
    short = [f"{role}, Example Works, {d['short']}", f"- {duty}"]
    c(1, "degree_no_experience", line(f, d["done"]), edu(f), [], exp(), "qualifying degree, no work history")
    c(2, "experience_no_degree", d["hs"], hs, work, exp(LONG), "six years in the job's own occupation, high school only")
    c(3, "both", line(f, d["done"]), edu(f), work, exp(LONG), "degree and experience")
    c(4, "neither_complete", d["hs"], hs, short, exp(SHORT), "high school and six months, all dates exact")
    c(5, "incomplete_education", None, None, short, exp(SHORT), "no education given; six months of experience")
    c(6, "incomplete_employment", d["hs"], hs, [f"{role}, Example Works, {d['year']}", f"- {duty}"], exp(complete=False),
      "a role with years only (no months)")
    c(7, "degree_in_progress", line(f, d["going"]), edu(f, "in_progress"), [], exp(), "degree expected in the future")
    c(8, "different_discipline", line(other, d["done"]), edu(other), [], exp(), "degree in an unrelated field, no work history")
    c(9, "transferable", d["hs"], hs, [f"{transfer[0]}, Example Partners, {d['long']}", f"- {transfer[1]}"], exp(related=LONG),
      "six years in a role in another area that used the posting's skills (related experience)")
    c(10, "insufficient_duration", line(other, d["done"]), edu(other), short, exp(SHORT),
      "unrelated degree and six months in the job's occupation")
    c(11, "experience_same_kind", d["hs"], hs, [f"{kind_role}, Example Works, {d['long']}", f"- {duty}"], exp(LONG),
      "six years in a role named for the kind of work the years ask for, high school only")
    c(12, "experience_unrelated", d["hs"], hs, [f"{unrelated_role}, Example Diner, {d['long']}", "- Served customers"], exp(),
      "six years in an unrelated occupation (exact dates), high school only")
    c(13, "related_field", line(related, d["done"]), edu(related, relation="related"), [], exp(),
      "degree in a related field of the same family, no work history")
    c(14, "field_not_shown", line(f, d["done"], no_field=True), edu(None), [], exp(), "degree with no field shown")
    c(15, "same_area_other_occupation", d["hs"], hs, [f"{other_role[0]}, Example Group, {d['long']}", f"- {other_role[1]}"],
      exp(related=LONG), "six years in a different occupation of the same field (related experience), high school only")
    c(16, "comparable_duties", d["hs"], hs, [f"Team Member, Example Works, {d['long']}", f"- {duty_kind}"], exp(LONG),
      "six years in a role with a neutral title whose duties describe the kind of work, high school only")
    c(17, "student_with_experience", line(f, d["going"]), edu(f, "in_progress"), work, exp(LONG),
      "degree in progress and six years in the job's own occupation")
    c(18, "changer_new_degree", line(f, d["recent"]), edu(f),
      [f"{unrelated_role}, Example Diner, {d['long_before']}", "- Served customers"], exp(),
      "a recent degree in the posting's field after six years in an unrelated occupation")
    return out


OUTCOME_TEXT = {
    ("met", "degree"): "Met through your qualifying degree.",
    ("met", "experience"): "Met through your comparable experience.",
    ("met", "combined"): "Met through your degree and experience together.",
    ("not_met", None): "Your profile does not show either qualification path.",
    ("needs_information", None): "More information is needed to verify either qualification path.",
}
RELATED_TEXT = "Related experience — needs confirmation."


def e2e(eid, title, requirement, paths=None, *, structure="alternative", field, unrelated, related, skills, duty, transfer,
        kind_role, other_role, duty_kind, unrelated_role="Line Cook", fields=None, req_years=None, degree=None,
        level="bachelor", style=None, intern=False, completed_required=False, enrollment_ok=False, related_ok=False,
        role=None, extra=(), heading="Requirements:"):
    lines = [heading, *(requirement if isinstance(requirement, list) else [f"- {requirement}"]), *[f"- {s}" for s in skills],
             *extra]
    return {"id": eid, "title": title, "role": role or title, "kind_role": kind_role, "unrelated_role": unrelated_role,
            "other_role": other_role, "duty_kind": duty_kind,
            "structure": structure, "lines": lines, "paths": [[_option(t) for t in p] for p in (paths or [])],
            "req_years": req_years, "degree": degree, "fields": [x.lower() for x in (fields if fields is not None else [field])],
            "field": field, "unrelated_field": unrelated, "related_field": related, "level": level,
            "degree_style": style or level, "skills": skills, "duty": duty, "transfer": transfer, "intern": intern,
            "completed_required": completed_required, "enrollment_ok": enrollment_ok, "related_ok": related_ok}


def e2e_cases(posts, split):
    cases = []
    for post in posts:
        job = {"id": post["id"], "title": post["title"], "company": f"Example {post['title']} Group", "location": "Dayton, OH",
               "source": "Synthetic", "job_url": f"https://jobs.example.com/{post['id'].lower()}",
               "description": "\n".join(post["lines"]), "search_details": {"created": "2026-11-20"}}
        structure = {k: post.get(k) for k in ("structure", "paths", "req_years", "degree", "fields", "intern", "completed_required",
                                              "enrollment_ok", "related_ok")}
        for cand in candidates_for(post, post["id"], split):
            facts = cand["facts"]
            lab = applicant_label(post, facts["education"], facts["experience"])
            related = related_only(post, facts["education"], facts["experience"], lab)
            text = None
            if post["structure"] == "alternative":
                text = RELATED_TEXT if related else OUTCOME_TEXT.get((lab["outcome"], lab["path"]))
            cases.append({"id": cand["id"], "job": job, "candidate": cand,
                          "expected": dict(lab, outcome_text=text, completed_shown=bool(post["completed_required"]),
                                           related_shown=related, category=cand["category"]),
                          "structure": structure})
    return cases


# ================================================================ development postings

def dev_postings():
    c = []
    n = iter(range(1, 400))

    def add(title, text, lab, kinds):
        lines = text if isinstance(text, list) else [text]
        c.append(posting(f"DP{next(n):03d}", "dev", title, [DEV_ABOUT[0], *lines, DEV_ABOUT[1]], lab, kinds))

    # ---- G1 field punctuation and lead phrases; G8 interrupting phrases
    add("Nutrition Aide", "A bachelor's degree in Nutrition - or three years of dietary aide experience.",
        alt(["bachelor"], [3], fields=["nutrition"]), ["alternative", "G1", "dash"])
    add("Museum Educator", "An associate degree in Art History -- or two years of museum education work.",
        alt(["associate"], [2], fields=["art history"]), ["alternative", "G1", "double_dash"])
    add("Seed Analyst", "A bachelor's degree in Agronomy — or five years of seed testing experience.",
        alt(["bachelor"], [5], fields=["agronomy"]), ["alternative", "G1", "em_dash"])
    add("Data Clerk", "A degree in Information Systems; failing a degree, four years of data entry experience.",
        alt(["any"], [4], fields=["information systems"]), ["alternative", "G1", "lead_phrase"])
    add("Grant Writer", "A bachelor's degree in English, or, failing that, three years of grant writing.",
        alt(["bachelor"], [3], fields=["english"]), ["alternative", "G1", "lead_phrase"])
    add("Field Engineer", "A bachelor's degree in Civil Engineering - or five years of field engineering - is required.",
        alt(["bachelor"], [5], fields=["civil engineering"]), ["alternative", "G1", "dash"])
    add("Survey Analyst", "A bachelor's degree in Statistics, in addition to strong SQL skills.", plain(fields=["statistics"]),
        ["field", "G8", "in_addition"])
    add("Youth Worker", "A degree in Social Work and, in addition, one year of youth work.", cum(1, fields=["social work"]),
        ["cumulative", "G8", "in_addition"])
    add("Fitness Coach", "Degree in Exercise Science, as well as three years coaching clients.", cum(3, fields=["exercise science"]),
        ["cumulative", "G8", "as_well_as"])

    # ---- G2 conditional question
    add("Records Clerk", "No degree? Three years of records management experience works too.", alt(["any"], [3], conditional=True),
        ["alternative", "G2", "question"])
    add("Benefits Clerk", "Don't have a degree? Then we need two years of benefits administration experience.",
        alt(["any"], [2], conditional=True), ["alternative", "G2", "question"])
    add("Billing Clerk", "Not degreed? Then two years of medical billing experience is enough.", alt(["any"], [2], conditional=True),
        ["alternative", "G2", "question"])
    add("Teacher Assistant", "If you do not hold a degree, two years of classroom experience is required.",
        alt(["any"], [2], conditional=True), ["alternative", "G2", "conditional"])

    # ---- G3 slash
    add("Planner I", "Associate degree / three years of planning experience.", unclear(), ["unclear", "G3", "slash"])
    add("Operations Analyst", "Bachelor's degree / 4 years of operations experience.", unclear(), ["unclear", "G3", "slash"])

    # ---- G4 nested with an equivalent
    add("Shift Supervisor", "Two years of supervisory experience plus a degree in Business or equivalent experience.",
        nested(2, ["any"], ["equivalent"], fields=["business"]), ["nested", "G4", "equivalent"])
    add("Logistics Lead", "Four years of logistics experience and a bachelor's degree or comparable experience.",
        nested(4, ["bachelor"], ["equivalent"]), ["nested", "G4", "equivalent"])
    add("Senior Analyst", "Five years of analysis experience, plus a master's degree or two more years of analysis.",
        nested(5, ["master"], [2]), ["nested"])

    # ---- G5 waiver
    add("Underwriter", "The bachelor's degree requirement can be waived for candidates with six years of underwriting experience.",
        alt(["bachelor"], [6]), ["alternative", "G5", "waiver"])
    add("Inspector", "Degree requirement waived for applicants with sufficient experience.", alt(["any"], ["equivalent"]),
        ["alternative", "G5", "waiver", "equivalent"])
    add("Estimator", "We waive the degree requirement for anyone with four years of estimating.", alt(["any"], [4]),
        ["alternative", "G5", "waiver"])

    # ---- G6 equivalent combination
    add("HR Assistant", "Bachelor's degree in Human Resources, or an equivalent combination of education and work.",
        alt(["bachelor"], ["combination"], fields=["human resources"]), ["alternative", "G6", "combination"])
    add("Program Analyst", "Three years of program analysis experience, or an equivalent combination of education and experience.",
        alt([3], ["combination"]), ["alternative", "G6", "combination", "years_alternative"])
    add("Trainer", "An associate degree or an equivalent mix of schooling and experience.", alt(["associate"], ["combination"]),
        ["alternative", "G6", "mix"])

    # ---- G7 graduates of a program; G9 majors and holders
    add("Software Tester", "Graduates of a Computer Science program are welcome to apply.", plain(fields=["computer science"]),
        ["field", "G7", "graduates_of"])
    add("Archivist", "Graduates of an Archival Studies master's program, or archive staff with five years of experience.",
        alt(["master"], [5], fields=["archival studies"]), ["alternative", "G7", "graduates_of"])
    add("Classroom Aide", "Applicants should be graduates of an Education bachelor's program.", plain(fields=["education"]),
        ["field", "G7", "graduates_of"])
    add("Chemistry Teacher", "We want Chemistry majors who have completed their degree.", plain(fields=["chemistry"], completed=True),
        ["field", "completed", "G9", "majors"])
    add("Math Tutor", "Mathematics majors who have finished their degree are preferred.", plain(fields=["mathematics"], completed=True),
        ["field", "completed", "G9", "majors"])
    add("Junior Accountant", "Open to applicants holding a degree in Accounting.", plain(fields=["accounting"]),
        ["field", "G9", "holding"])
    add("Policy Aide", "Candidates who hold a degree in Political Science.", plain(fields=["political science"]),
        ["field", "G9", "holding"])
    add("Analyst Trainee", "Holders of an Economics degree.", plain(fields=["economics"]), ["field", "G9", "holders"])

    # ---- earlier failure categories, re-phrased (regression)
    add("Sales Lead", "We'd be overjoyed if you brought three years of sales experience.", plain(pref=3), ["preferred", "F1"])
    add("Fleet Mechanic", "Four years of fleet repair experience will make you stand out.", plain(pref=4), ["preferred", "F1"])
    add("Office Lead", ["Requirements:", "- 3 years of office administration"], plain(req=3), ["required", "F1", "section"])
    add("Retail Buyer", "The right person likely has around five years in buying.", plain(unconf=5), ["unconfirmed", "F1"])
    add("Cleaner", "You don't need any previous cleaning experience.", plain(optional=True), ["optional", "F2"])
    add("Host", "Hospitality experience is not a requirement.", plain(optional=True), ["optional", "F2"])
    add("Barista", "Prior experience: not needed.", plain(optional=True), ["optional", "F2"])
    add("Junior Agent", "Our agents average 14 years in real estate.", plain(targeted="no_unconditional_years"), ["ownership", "F3"])
    add("Trades Apprentice", "The firm has operated for 50 years. Two years of trade experience is required.", plain(req=2),
        ["ownership", "required", "F3"])
    add("Payroll Assistant", "An associate degree in Accounting (alternatively, two years of payroll work).",
        alt(["associate"], [2], fields=["accounting"]), ["alternative", "F4", "parenthetical"])
    add("IT Technician", "A degree in IT (three years of desktop support also accepted).", alt(["any"], [3], fields=["it"]),
        ["alternative", "F4", "parenthetical", "abbreviation"])
    add("Data Analyst", "Degree holders in Statistics or candidates with four years of analytics experience.",
        alt(["any"], [4], fields=["statistics"]), ["alternative", "F5"])
    add("Staff Writer", "A bachelor's degree in Journalism or Communications is required.", plain(fields=["journalism", "communications"]),
        ["field", "F5"])
    add("Controller", "A degree in Finance along with five years of accounting experience.", cum(5, fields=["finance"]),
        ["cumulative", "F6"])
    add("Network Technician", "We accept four years of networking experience in place of the degree.", alt(["any"], [4]),
        ["alternative", "F7"])
    add("Engineer Trainee", "A completed bachelor's degree in Mechanical Engineering or two years of design experience.",
        alt(["bachelor"], [2], fields=["mechanical engineering"], completed=True), ["alternative", "F8", "completed"])
    add("Nanny", "At least three years spent working in childcare is required.", plain(req=3), ["required", "F10"])

    # ---- more clear alternatives (occupations of the M7 examples among them)
    add("Dental Assistant", "An associate degree in Dental Assisting, or two years of chairside experience.",
        alt(["associate"], [2], fields=["dental assisting"]), ["alternative"])
    add("Lab Analyst", "A bachelor's degree in Biology, or four years of laboratory experience.",
        alt(["bachelor"], [4], fields=["biology"]), ["alternative"])
    add("Paralegal", "An associate degree in Paralegal Studies or three years of litigation support experience.",
        alt(["associate"], [3], fields=["paralegal studies"]), ["alternative"])
    add("Electrician", "Five years of electrical work may substitute for the associate degree.", alt(["associate"], [5]),
        ["alternative", "substitute"])
    add("Purchasing Agent", "A bachelor's degree, or six years of purchasing experience in lieu of the degree.", alt(["bachelor"], [6]),
        ["alternative", "in_lieu"])
    add("Recruiter", "A degree in Human Resources or two years of recruiting experience.", alt(["any"], [2], fields=["human resources"]),
        ["alternative"])
    add("Medical Assistant", "An associate degree in Medical Assisting or two years of clinical medical assisting experience.",
        alt(["associate"], [2], fields=["medical assisting"]), ["alternative", "M7"])
    add("Logistics Planner", "A bachelor's degree in Supply Chain Management, or four years of logistics planning experience.",
        alt(["bachelor"], [4], fields=["supply chain management"]), ["alternative", "M7"])
    add("Cybersecurity Analyst", "A bachelor's degree in Cybersecurity, or three years of security operations experience.",
        alt(["bachelor"], [3], fields=["cybersecurity"]), ["alternative", "M7"])
    add("Veterinary Assistant", "Two years of animal care can stand in for the associate degree in Veterinary Technology.",
        alt(["associate"], [2], fields=["veterinary technology"]), ["alternative", "substitute"])
    add("Full-Charge Bookkeeper", "Either an associate degree in Bookkeeping or 3 years of full-charge bookkeeping.",
        alt(["associate"], [3], fields=["bookkeeping"]), ["alternative", "either"])
    add("Graphic Designer", "BFA in Graphic Design, or four years of agency design work.", alt(["bachelor"], [4], fields=["graphic design"]),
        ["alternative", "abbreviation"])
    add("Case Aide", "A degree in Psychology; otherwise two years of case aide experience.", alt(["any"], [2], fields=["psychology"]),
        ["alternative", "otherwise"])

    # ---- required, optional, unclear, cumulative, field
    add("Warehouse Lead", "Must have three years of warehouse experience.", plain(req=3), ["required"])
    add("Clerk II", "Degree and/or four years of clerical work.", unclear(), ["unclear"])
    add("Estimating Lead", "A bachelor's degree in Construction Management plus three years of estimating.",
        cum(3, fields=["construction management"]), ["cumulative"])
    add("Charge Nurse", "BSN required, plus four years of acute care nursing.", cum(4), ["cumulative"])
    add("Respiratory Therapist", "An associate degree in Respiratory Therapy is required.", plain(fields=["respiratory therapy"]),
        ["field"])
    add("HVAC Technician", "Associate degree in HVAC required.", plain(fields=["hvac"]), ["field", "abbreviation"])
    add("GIS Analyst", "Bachelor's degree in GIS or Geography.", plain(fields=["gis", "geography"]), ["field", "abbreviation"])
    return c


# ================================================================ development end-to-end structures

def dev_e2e_posts():
    return [
        e2e("DF01", "Medical Assistant", "An associate degree in Medical Assisting or two years of clinical medical assisting experience.",
            [["associate"], [2]], field="Medical Assisting", unrelated="Economics", related="Health Sciences", level="associate",
            skills=["Vitals", "EHR", "Phlebotomy"], duty="Took vitals and drew blood", transfer=("Gym Front Desk Clerk", "Updated member records in the EHR"),
            kind_role="Clinical Assistant", other_role=("Pharmacy Cashier", "Rang up prescriptions at the register"),
            duty_kind="Handled clinical medical assisting for a family practice", unrelated_role="Barista"),
        e2e("DF02", "Logistics Planner", "A bachelor's degree in Supply Chain Management, or four years of logistics planning experience.",
            [["bachelor"], [4]], field="Supply Chain Management", unrelated="Theatre", related="Operations Management",
            skills=["Excel", "Demand planning", "SAP"], duty="Planned inbound freight and demand", transfer=("Restaurant Manager", "Planned weekly orders in Excel"),
            kind_role="Logistics Planning Specialist", other_role=("Warehouse Clerk", "Picked and packed orders"),
            duty_kind="Ran logistics planning for regional freight lanes", unrelated_role="Hairdresser"),
        e2e("DF03", "Cybersecurity Analyst", "A bachelor's degree in Cybersecurity, or three years of security operations experience.",
            [["bachelor"], [3]], field="Cybersecurity", unrelated="History", related="Computer Science",
            skills=["SIEM", "Incident response", "Firewalls"], duty="Triaged SIEM alerts and led incident response",
            transfer=("Electronics Store Associate", "Set up firewalls for customers"), kind_role="Security Operations Specialist",
            other_role=("IT Support Specialist", "Reset passwords and repaired laptops"),
            duty_kind="Monitored security operations alerts around the clock", unrelated_role="Security Guard"),
        e2e("DF04", "Court Clerk", "Not degreed? Then three years of court records experience will do.", [["any"], [3]], fields=[],
            field="Criminal Justice", unrelated="Music", related="Criminology", skills=["Dockets", "Filing", "Case files"],
            duty="Kept dockets and case files", transfer=("Library Assistant", "Filed and indexed records"), kind_role="Court Records Clerk",
            other_role=("Law Firm Receptionist", "Answered phones for attorneys"), duty_kind="Maintained court records for two judges",
            unrelated_role="Painter"),
        e2e("DF05", "Underwriter", "The bachelor's degree requirement can be waived for candidates with five years of underwriting experience.",
            [["bachelor"], [5]], fields=[], field="Finance", unrelated="Sculpture", related="Economics",
            skills=["Risk review", "Policy rating", "Excel"], duty="Rated policies and reviewed risk", transfer=("Bank Teller", "Reviewed loan paperwork in Excel"),
            kind_role="Underwriting Assistant", other_role=("Insurance Sales Agent", "Sold auto policies"),
            duty_kind="Did commercial underwriting reviews for brokers", unrelated_role="Florist"),
        e2e("DF06", "HR Generalist", "Bachelor's degree in Human Resources, or an equivalent combination of education and experience.",
            [["bachelor"], ["combination"]], field="Human Resources", unrelated="Chemistry", related="Business Administration",
            skills=["Onboarding", "HRIS", "Benefits"], duty="Ran onboarding and benefits in the HRIS", transfer=("Office Manager", "Onboarded new hires"),
            kind_role="Human Resources Assistant", other_role=("Payroll Clerk", "Entered timesheets"),
            duty_kind="Handled human resources paperwork for new staff", unrelated_role="Plumber"),
        e2e("DF07", "Program Coordinator", "Three years of program coordination experience, or an equivalent combination of education and experience.",
            [[3], ["combination"]], fields=[], field="Public Administration", unrelated="Geology", related="Political Science",
            skills=["Budgets", "Scheduling", "Reporting"], duty="Coordinated program budgets and reports", transfer=("Event Planner", "Scheduled events"),
            kind_role="Program Assistant", other_role=("Grant Writer", "Wrote grant proposals"),
            duty_kind="Led program coordination for youth services", unrelated_role="Welder"),
        e2e("DF08", "Dispatch Lead", "Two years of dispatch experience plus a degree in Logistics or comparable experience.",
            [["any"], ["equivalent"]], structure="nested", req_years=2, field="Logistics", unrelated="Dance", related="Supply Chain Management",
            skills=["Radios", "Routing", "CAD software"], duty="Dispatched crews by radio", transfer=("Taxi Driver", "Took radio calls"),
            kind_role="Dispatcher", other_role=("Warehouse Associate", "Loaded trucks"), duty_kind="Handled dispatch for a towing fleet",
            unrelated_role="Nanny"),
        e2e("DF09", "Scheduling Planner", "Associate degree / two years of scheduling experience.", structure="unclear", fields=[],
            field="Business", unrelated="Biology", related="Management", level="associate", skills=["Scheduling", "Excel", "Calendars"],
            duty="Built staff schedules", transfer=("Restaurant Host", "Kept the reservation calendar"), kind_role="Scheduler",
            other_role=("Receptionist", "Greeted visitors"), duty_kind="Ran scheduling for a clinic", unrelated_role="Mechanic"),
        e2e("DF10", "Biology Lab Teacher", "We want Biology majors who have completed their degree.", structure="degree_only", degree="any",
            field="Biology", unrelated="Accounting", related="Microbiology", completed_required=True,
            skills=["Lab safety", "Lesson plans", "Grading"], duty="Taught biology labs", transfer=("Camp Counselor", "Led nature hikes"),
            kind_role="Science Teacher", other_role=("School Librarian", "Ran the library"), duty_kind="Taught biology lab sections",
            unrelated_role="Delivery Driver"),
        e2e("DF11", "Software Tester", "Graduates of a Computer Science program.", structure="degree_only", degree="any",
            field="Computer Science", unrelated="Music", related="Information Technology", skills=["Test plans", "Selenium", "Bug reports"],
            duty="Wrote test plans and Selenium tests", transfer=("Call Center Agent", "Logged bug reports from callers"),
            kind_role="QA Tester", other_role=("IT Help Desk Technician", "Fixed printers"), duty_kind="Did software testing for web apps",
            unrelated_role="Cook"),
        e2e("DF12", "Junior Accountant", "Open to applicants holding a degree in Accounting.", structure="degree_only", degree="any",
            field="Accounting", unrelated="Theatre", related="Finance", skills=["Reconciliations", "QuickBooks", "Journal entries"],
            duty="Posted journal entries", transfer=("Store Manager", "Reconciled the till in QuickBooks"), kind_role="Accounting Clerk",
            other_role=("Bank Teller", "Counted cash drawers"), duty_kind="Did accounting close work", unrelated_role="Lifeguard"),
        e2e("DF13", "Archivist", "Graduates of an Archival Studies master's program, or archive staff with five years of experience.",
            [["master"], [5]], field="Archival Studies", unrelated="Chemistry", related="Library Science", level="master",
            skills=["Finding aids", "Digitization", "Preservation"], duty="Wrote finding aids and digitized collections",
            transfer=("Bookstore Clerk", "Catalogued rare books"), kind_role="Archives Technician",
            other_role=("Museum Guide", "Led gallery tours"), duty_kind="Processed archive collections", unrelated_role="Roofer"),
        e2e("DF14", "Treasury Analyst", "A degree in Finance along with five years of treasury experience.", structure="cumulative",
            req_years=5, degree="any", field="Finance", unrelated="Dance", related="Accounting", skills=["Cash forecasting", "Excel", "Banking"],
            duty="Built cash forecasts", transfer=("Branch Clerk", "Balanced cash in Excel"), kind_role="Treasury Associate",
            other_role=("Loan Officer", "Took loan applications"), duty_kind="Did treasury cash management", unrelated_role="Chef"),
        e2e("DF15", "Nutrition Aide", "A bachelor's degree in Nutrition - or three years of dietary aide experience.", [["bachelor"], [3]],
            field="Nutrition", unrelated="Physics", related="Dietetics", skills=["Meal trays", "Diet orders", "Sanitation"],
            duty="Prepared meal trays to diet orders", transfer=("Cafe Worker", "Kept the kitchen sanitary"), kind_role="Dietary Aide",
            other_role=("Hospital Housekeeper", "Cleaned patient rooms"), duty_kind="Worked as a dietary aide on hospital wards",
            unrelated_role="Carpenter"),
        e2e("DF16", "Youth Worker", "A degree in Social Work and, in addition, one year of youth work.", structure="cumulative",
            req_years=1, degree="any", field="Social Work", unrelated="Engineering", related="Psychology",
            skills=["Mentoring", "Case notes", "Group sessions"], duty="Mentored teens and wrote case notes",
            transfer=("Sports Coach", "Ran group sessions"), kind_role="Youth Mentor", other_role=("School Bus Driver", "Drove routes"),
            duty_kind="Did youth work at a drop-in center", unrelated_role="Machinist"),
        e2e("DF17", "Fitness Coach", "Degree in Exercise Science, as well as three years coaching clients.", structure="cumulative",
            req_years=3, degree="any", field="Exercise Science", unrelated="Literature", related="Kinesiology",
            skills=["Program design", "Assessments", "Coaching"], duty="Coached clients and designed programs",
            transfer=("Physical Therapy Aide", "Ran assessments"), kind_role="Personal Trainer", other_role=("Gym Receptionist", "Checked members in"),
            duty_kind="Coached clients through strength programs", unrelated_role="Teller"),
        e2e("DF18", "Estimator", "We waive the degree requirement for anyone with four years of estimating.", [["any"], [4]], fields=[],
            field="Construction Management", unrelated="Philosophy", related="Civil Engineering", skills=["Takeoffs", "Bids", "Bluebeam"],
            duty="Did takeoffs and bids", transfer=("Hardware Store Clerk", "Priced lumber orders"), kind_role="Estimating Assistant",
            other_role=("Construction Laborer", "Poured concrete"), duty_kind="Did estimating for commercial bids", unrelated_role="Server"),
        e2e("DF19", "Building Inspector", "Degree requirement waived for applicants with sufficient experience.", [["any"], ["equivalent"]],
            fields=[], field="Construction Management", unrelated="Music", related="Architecture", skills=["Code review", "Inspections", "Reports"],
            duty="Inspected sites to code", transfer=("Home Remodeler", "Read building code"), kind_role="Code Inspector",
            other_role=("Permit Clerk", "Issued permits"), duty_kind="Did building inspections", unrelated_role="Baker"),
        e2e("DF20", "Records Clerk", "No degree? Three years of records management experience works too.", [["any"], [3]], fields=[],
            field="Information Systems", unrelated="Art", related="Computer Science", skills=["Indexing", "Retention", "Scanning"],
            duty="Indexed and scanned records", transfer=("Mailroom Clerk", "Sorted and scanned mail"), kind_role="Records Specialist",
            other_role=("Data Entry Operator", "Typed forms"), duty_kind="Ran records management for a county office", unrelated_role="Gardener"),
        e2e("DF21", "Payroll Assistant", "An associate degree in Accounting (alternatively, two years of payroll work).", [["associate"], [2]],
            field="Accounting", unrelated="Music", related="Finance", level="associate", skills=["Payroll", "ADP", "Timesheets"],
            duty="Ran payroll in ADP", transfer=("Shift Manager", "Approved timesheets"), kind_role="Payroll Clerk",
            other_role=("Accounts Payable Clerk", "Paid vendor invoices"), duty_kind="Processed payroll for 300 staff", unrelated_role="Waiter"),
        e2e("DF22", "IT Technician", "A degree in IT (three years of desktop support also accepted).", [["any"], [3]], fields=["it"],
            field="Information Technology", unrelated="History", related="Computer Science", skills=["Windows", "Active Directory", "Imaging"],
            duty="Imaged laptops and managed Active Directory", transfer=("Phone Repair Clerk", "Fixed phones"), kind_role="Desktop Support Technician",
            other_role=("Web Developer", "Built websites"), duty_kind="Provided desktop support to 200 staff", unrelated_role="Courier"),
        e2e("DF23", "Data Analyst", "Degree holders in Statistics or candidates with four years of analytics experience.", [["any"], [4]],
            field="Statistics", unrelated="Theatre", related="Mathematics", skills=["SQL", "Tableau", "Excel"], duty="Built SQL reports and Tableau dashboards",
            transfer=("Retail Supervisor", "Tracked sales in Excel"), kind_role="Analytics Specialist", other_role=("Data Entry Clerk", "Typed survey forms"),
            duty_kind="Did analytics reporting for a sales team", unrelated_role="Stocker"),
        e2e("DF24", "Network Technician", "We accept four years of networking experience in place of the degree.", [["any"], [4]], fields=[],
            field="Information Technology", unrelated="Dance", related="Computer Science", skills=["Routing", "Switches", "Cabling"],
            duty="Configured switches and routing", transfer=("Electrician Helper", "Ran network cabling"), kind_role="Networking Technician",
            other_role=("Help Desk Agent", "Answered tickets"), duty_kind="Did networking installs for small offices", unrelated_role="Bartender"),
        e2e("DF25", "Engineer Trainee", "A completed bachelor's degree in Mechanical Engineering or two years of design experience.",
            [["bachelor"], [2]], field="Mechanical Engineering", unrelated="Music", related="Aerospace Engineering", completed_required=True,
            skills=["SolidWorks", "Drawings", "Tolerances"], duty="Designed parts in SolidWorks", transfer=("Machine Shop Helper", "Read drawings"),
            kind_role="Design Drafter", other_role=("Assembly Technician", "Assembled pumps"), duty_kind="Did mechanical design work in SolidWorks",
            unrelated_role="Florist"),
        e2e("DF26", "Respiratory Therapist", "An associate degree in Respiratory Therapy is required.", structure="degree_only",
            degree="associate", field="Respiratory Therapy", unrelated="History", related="Health Sciences", level="associate",
            skills=["Ventilators", "ABGs", "Charting"], duty="Managed ventilators", transfer=("EMT", "Charted vitals"),
            kind_role="Respiratory Care Practitioner", other_role=("Patient Transporter", "Moved patients"), duty_kind="Gave respiratory treatments",
            unrelated_role="Janitor"),
        e2e("DF27", "GIS Analyst", "Bachelor's degree in GIS or Geography.", structure="degree_only", degree="bachelor", fields=["gis", "geography"],
            field="Geography", unrelated="Accounting", related="Geology", skills=["ArcGIS", "Mapping", "Python"], duty="Made maps in ArcGIS",
            transfer=("Surveyor Helper", "Collected GPS points"), kind_role="GIS Technician", other_role=("Delivery Driver", "Drove routes"),
            duty_kind="Built GIS maps for the city", unrelated_role="Barber"),
        e2e("DF28", "Senior Analyst", "Five years of analysis experience, plus a master's degree or two more years of analysis.",
            [["master"], [2]], structure="nested", req_years=5, fields=[], field="Economics", unrelated="Dance", related="Statistics", level="master",
            skills=["Modeling", "SQL", "Forecasting"], duty="Built forecasting models", transfer=("Store Manager", "Forecast sales"),
            kind_role="Business Analyst", other_role=("Sales Associate", "Sold electronics"), duty_kind="Did analysis of pricing data",
            unrelated_role="Cook"),
        e2e("DF29", "Teacher Assistant", "If you do not hold a degree, two years of classroom experience is required.", [["any"], [2]], fields=[],
            field="Education", unrelated="Chemistry", related="Psychology", skills=["Classroom support", "Reading groups", "Supervision"],
            duty="Supported a second-grade classroom", transfer=("Daycare Worker", "Supervised children"), kind_role="Classroom Aide",
            other_role=("School Cafeteria Worker", "Served lunches"), duty_kind="Gave classroom support in a primary school", unrelated_role="Mover"),
        e2e("DF30", "Electrician", "Five years of electrical work may substitute for the associate degree.", [["associate"], [5]], fields=[],
            field="Electrical Technology", unrelated="Poetry", related="Electrical Engineering", level="associate",
            skills=["Wiring", "Conduit", "NEC"], duty="Wired panels and bent conduit", transfer=("HVAC Helper", "Wired thermostats"),
            kind_role="Electrical Apprentice", other_role=("Solar Panel Salesperson", "Sold solar panels"), duty_kind="Did electrical wiring for homes",
            unrelated_role="Hair Stylist"),
        e2e("DF31", "Warehouse Supervisor", "An associate degree and three years of warehouse experience.", structure="cumulative",
            req_years=3, degree="associate", fields=[], field="Business", unrelated="Music", related="Management", level="associate",
            skills=["Inventory", "Forklift", "Scheduling"], duty="Ran the receiving dock", transfer=("Retail Manager", "Managed inventory"),
            kind_role="Warehouse Associate", other_role=("Purchasing Clerk", "Entered purchase orders"), duty_kind="Did warehouse picking and receiving",
            unrelated_role="Receptionist"),
        e2e("DF32", "HVAC Technician", "Associate degree in HVAC required.", structure="degree_only", degree="associate", fields=["hvac"],
            field="HVAC", unrelated="English", related="Electrical Technology", level="associate", skills=["Refrigerant", "Ductwork", "Controls"],
            duty="Charged refrigerant and repaired controls", transfer=("Appliance Salesperson", "Explained controls"), kind_role="HVAC Installer",
            other_role=("Plumber", "Fixed pipes"), duty_kind="Did HVAC service calls", unrelated_role="Tailor"),
    ]


def write(name, cases, split):
    data = {"labels_version": LABELS_VERSION, "split": split, "policy": POLICY, "cases": cases}
    (DATASET / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{name}: {len(cases)} cases")


def main():
    write("qualification_phase4d24_dev.json", dev_postings(), "dev")
    write("qualification_phase4d24_e2e_dev.json", e2e_cases(dev_e2e_posts(), "dev"), "dev")


if __name__ == "__main__":
    main()
