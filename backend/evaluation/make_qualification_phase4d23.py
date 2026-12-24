"""
Phase 4D.2.3: writes the development qualification sets (labels 4d23.1,
ground_truth/phase4d23_qualification_policy.md): postings and the end-to-end
applicant set. Written before any reader, matching or display rule of Phase
4D.2.3 changes; the files are committed and pinned.

    venv/bin/python -m evaluation.make_qualification_phase4d23

Labels are computed here from the structure label and each synthetic
applicant's facts by the written rules (policy sections 3 and 4), never from
the app's output. Everything is synthetic.
"""

import json
from pathlib import Path

from evaluation.make_qualification_phase4d22 import DEGREES, RANK, _option

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"
LABELS_VERSION = "4d23.1"
POLICY = "ground_truth/phase4d23_qualification_policy.md"
KINDS = ("degree_no_experience", "experience_no_degree", "both", "neither_complete", "incomplete_education",
         "incomplete_employment", "degree_in_progress", "different_discipline", "transferable", "insufficient_duration",
         "experience_same_kind", "experience_unrelated", "related_field", "field_not_shown")


# ================================================================ posting labels

def label(structure, *, paths=None, req=None, pref=None, optional=None, unconf=None, fields=None, completed=False,
          conditional=False, clear=True, targeted="auto"):
    if targeted == "auto":
        if structure in ("alternative", "unclear"):
            targeted = "no_unconditional_years"
        elif req is not None:
            targeted = "keep_years"
        elif pref is not None or unconf is not None:
            targeted = "no_unconditional_years"
        else:
            targeted = None
    return {"structure": structure,
            "paths": None if paths is None else [[_option(t) for t in path] for path in paths],
            "clear": bool(clear and structure in ("alternative", "nested")), "required_years": req, "preferred_years": pref,
            "optional": optional, "unconfirmed_years": unconf, "fields": [f.lower() for f in fields] if fields else None,
            "completed": bool(completed), "targeted": targeted, "conditional": bool(conditional)}


def alt(*paths, fields=None, completed=False, conditional=False):
    return label("alternative", paths=list(paths), fields=fields, completed=completed, conditional=conditional)


def nested(req, *paths, fields=None):
    return label("nested", paths=list(paths), req=req, fields=fields)


def cum(req, fields=None, completed=False):
    return label("cumulative", req=req, fields=fields, completed=completed)


def plain(req=None, pref=None, optional=None, unconf=None, fields=None, targeted="auto", completed=False):
    return label("plain", req=req, pref=pref, optional=optional, unconf=unconf, fields=fields, targeted=targeted,
                 completed=completed)


def unclear(fields=None):
    return label("unclear", fields=fields)


def posting(cid, split, title, lines, lab, kinds):
    return {"id": cid, "area": split, "title": title, "description": "\n".join(lines), "expected": lab,
            "kinds": sorted(set(kinds))}


DEV_ABOUT = ["Who we are: a regional services group with offices in three towns.", "What we offer: health cover and paid volunteer days."]


def dev_postings():
    c = []
    n = iter(range(1, 400))

    def add(title, text, lab, kinds):
        lines = text if isinstance(text, list) else [text]
        c.append(posting(f"DQ{next(n):03d}", "dev", title, [DEV_ABOUT[0], *lines, DEV_ABOUT[1]], lab, kinds))

    # ---- F1 required versus preferred (soft modality, positive requirement evidence)
    add("Account Executive", "We would be delighted if you came with three years of B2B sales experience.", plain(pref=3), ["preferred", "affect"])
    add("Inventory Analyst", "Two years of inventory control experience would really make you stand out.", plain(pref=2), ["preferred", "benefit"])
    add("Recruiter", "If you have four years of agency recruiting experience, that is a big advantage.", plain(pref=4), ["preferred", "hypothetical"])
    add("Copy Editor", "Should you have five years of newsroom experience, it will set you apart.", plain(pref=5), ["preferred", "hypothetical"])
    add("Dispatch Coordinator", "Candidates with two years of dispatch experience get a leg up.", plain(pref=2), ["preferred", "benefit"])
    add("UX Researcher", "We're excited to meet people who bring three years of usability research.", plain(pref=3), ["preferred", "affect"])
    add("Mechanic", "Three years of diesel repair experience gives you an edge.", plain(pref=3), ["preferred", "benefit"])
    add("Office Manager", "It would be wonderful if you had two years of office management experience.", plain(pref=2), ["preferred", "affect"])
    add("Lab Assistant", ["Requirements:", "- Must have 2 years of laboratory experience.", "- Lab safety training"], plain(req=2), ["required", "must"])
    add("Payroll Clerk", "Minimum of three years of payroll processing experience.", plain(req=3), ["required", "minimum"])
    add("Sales Associate", "You should have at least one year of retail experience.", plain(req=1), ["required", "should"])
    add("Dental Assistant", ["What you bring:", "- 2+ years of chairside dental assisting"], plain(req=2), ["required", "framing", "section"])
    add("Site Supervisor", "This position requires five years of construction supervision.", plain(req=5), ["required", "requires"])
    add("Accounts Clerk", ["Qualifications", "- Four years of accounts receivable work", "- Excel"], plain(req=4), ["required", "section"])
    add("Customer Care Lead", "You bring three years of call center experience and a calm manner.", plain(req=3), ["required", "framing"])
    add("Barista Trainer", "Three years of specialty coffee experience is essential.", plain(req=3), ["required", "essential"])
    add("Retail Planner", "The role suits someone with roughly four years in merchandising.", plain(unconf=4), ["unconfirmed"])
    add("Studio Coordinator", "Our last coordinator came to us with six years in production.", plain(targeted="no_unconditional_years"), ["ownership", "other_person"])
    add("Program Assistant", "Three years of nonprofit experience would be a bonus, though not essential.", plain(pref=3), ["preferred", "bonus"])
    add("Courier Lead", "We're happy to hear from people who have two years of delivery experience.", plain(pref=2), ["preferred", "affect"])

    # ---- F2 optional / no experience required
    add("Kitchen Porter", "You do not need any prior kitchen experience; we train every new starter.", plain(optional=True), ["optional", "negated_need"])
    add("Warehouse Associate", "Previous warehouse experience is not a requirement for this job.", plain(optional=True), ["optional", "not_a_requirement"])
    add("Tutor", "Teaching experience isn't necessary - enthusiasm matters more.", plain(optional=True), ["optional", "isnt_necessary"])
    add("Greeter", "No prior background in hospitality is needed.", plain(optional=True), ["optional", "no_background"])
    add("Trainee Technician", "Experience in the trade is not expected; full training is given.", plain(optional=True), ["optional", "not_expected"])
    add("Call Center Agent", "Prior experience? Not needed.", plain(optional=True), ["optional", "question"])
    add("Delivery Driver", "Experience is welcome but not required.", plain(optional=True), ["optional", "welcome_not_required"])
    add("Library Page", "We provide on-the-job training. Two years of library experience is required.", plain(req=2), ["training_does_not_waive", "required"])

    # ---- F3 other people's and the company's years
    add("Junior Planner", "Our planners average eight years of tenure, so you will learn quickly. One year of planning experience required.", plain(req=1), ["ownership", "average", "required"])
    add("Assistant Editor", "The founders bring thirty years of publishing experience to the team.", plain(targeted="no_unconditional_years"), ["ownership", "founders"])
    add("Field Technician", "We have been servicing boilers for 45 years.", plain(targeted="no_unconditional_years"), ["ownership", "company"])
    add("Nurse Aide", "Our nurses have an average of 12 years at the bedside.", plain(targeted="no_unconditional_years"), ["ownership", "staff_average"])
    add("Apprentice Carpenter", "You will be mentored by carpenters with over 20 years in the trade.", plain(targeted="no_unconditional_years"), ["ownership", "mentors"])
    add("Archivist", "The collection has grown for 60 years under our curators.", plain(targeted="no_unconditional_years"), ["ownership", "collection"])
    add("Store Associate", "Family owned for 3 generations and 70 years in business.", plain(targeted="no_unconditional_years"), ["ownership", "business"])
    add("Analyst", "Members of the team each have more than ten years in analytics.", plain(targeted="no_unconditional_years"), ["ownership", "team_members"])

    # ---- F4 parenthetical alternatives
    add("Bookkeeper", "An associate degree in Bookkeeping (or three years of bookkeeping experience).", alt(["associate"], [3], fields=["bookkeeping"]), ["alternative", "parenthetical"])
    add("Lab Coordinator", "A bachelor's degree in Chemistry (alternatively, four years of lab coordination experience).", alt(["bachelor"], [4], fields=["chemistry"]), ["alternative", "parenthetical", "alternatively"])
    add("Help Desk Analyst", "A degree in Information Technology (two years of help desk experience also accepted).", alt(["any"], [2], fields=["information technology"]), ["alternative", "parenthetical", "also_accepted"])
    add("Paralegal", "Paralegal certificate or associate degree in Legal Studies (or 3 years as a legal assistant).", alt(["associate"], [3], fields=["legal studies"]), ["alternative", "parenthetical"])

    # ---- F5 degree field
    add("Tax Preparer", "Graduates in Accounting or candidates with three years of tax experience may apply.", alt(["any"], [3], fields=["accounting"]), ["alternative", "field", "graduates_in"])
    add("Biostatistician", "Degree holders in Statistics or Biostatistics, or analysts with five years of experience, are invited to apply.", alt(["any"], [5], fields=["statistics", "biostatistics"]), ["alternative", "field", "holders_in"])
    add("Junior Accountant", "Bachelor's degree in Accounting required.", plain(fields=["accounting"]), ["field", "plain_degree"])
    add("Software Tester", "A degree with a major in Computer Science or a related field.", plain(fields=["computer science"]), ["field", "major_in", "related_field"])
    add("Policy Aide", "Applicants majoring in Political Science are encouraged; a completed BA in Political Science is required.", plain(fields=["political science"], completed=True), ["field", "majoring", "completed"])
    add("Geologist", "B.S. in Geology or Earth Science.", plain(fields=["geology", "earth science"]), ["field", "abbreviation"])

    # ---- F6 degree AND experience (cumulative)
    add("Treasury Analyst", "A degree in Finance as well as three years of treasury experience.", cum(3, fields=["finance"]), ["cumulative", "as_well_as"])
    add("Program Officer", "A bachelor's degree along with four years of grants experience.", cum(4), ["cumulative", "along_with"])
    add("Lab Manager", "A master's degree in Biology in addition to five years of lab management.", cum(5, fields=["biology"]), ["cumulative", "in_addition_to"])
    add("Controller", "CPA preferred. A bachelor's degree in Accounting combined with six years of accounting experience.", cum(6, fields=["accounting"]), ["cumulative", "combined_with"])
    add("Plant Engineer", "An engineering degree coupled with three years of plant experience.", cum(3), ["cumulative", "coupled_with"])
    add("HR Manager", "A degree in Human Resources together with five years of HR experience.", cum(5, fields=["human resources"]), ["cumulative", "together_with"])
    add("Data Engineer", "Bachelor's in Computer Science and also two years of data pipeline experience.", cum(2, fields=["computer science"]), ["cumulative", "and_also"])

    # ---- F7 degree OR equivalent experience, substitution with any subject
    add("Network Engineer", "We accept six years of network engineering work instead of the bachelor's degree requirement.", alt(["bachelor"], [6]), ["alternative", "substitution", "we_accept"])
    add("Compliance Analyst", "We will consider four years of compliance work in place of the degree.", alt(["any"], [4]), ["alternative", "substitution", "we_consider"])
    add("Office Coordinator", "Hiring managers may take three years of office experience in lieu of a degree.", alt(["any"], [3]), ["alternative", "substitution", "third_party_subject"])
    add("Systems Analyst", "Bachelor's degree or equivalent experience.", alt(["bachelor"], ["equivalent"]), ["alternative", "equivalent"])
    add("Project Coordinator", "A degree or an equivalent combination of education and experience.", alt(["any"], ["combination"]), ["alternative", "combination"])
    add("Records Clerk", "A bachelor's degree; failing that, four years of records management experience.", alt(["bachelor"], [4]), ["alternative", "failing_that"])
    add("Research Technician", "Four years of research experience can stand in for the bachelor's degree.", alt(["bachelor"], [4]), ["alternative", "stand_in"])
    add("IT Support Specialist", "Those who have not finished a degree need three years of IT support experience.", alt(["any"], [3], conditional=True), ["alternative", "condition", "not_finished"])

    # ---- F8 completed degree
    add("Engineering Intern", "A completed bachelor's degree in Civil Engineering or one year of civil design experience.", alt(["bachelor"], [1], fields=["civil engineering"], completed=True), ["alternative", "completed"])
    add("Graduate Analyst", "Applicants must have finished a bachelor's degree in Economics or have two years of analyst experience.", alt(["bachelor"], [2], fields=["economics"], completed=True), ["alternative", "completed", "finished"])
    add("Teacher", "An earned bachelor's degree in Education is required.", plain(fields=["education"], completed=True), ["completed", "earned"])
    add("Research Associate", "A conferred master's degree in Psychology or four years of research work.", alt(["master"], [4], fields=["psychology"], completed=True), ["alternative", "completed", "conferred"])

    # ---- F9/F10 years phrasing
    add("Childcare Lead", "An associate degree in Early Childhood Education or three years spent working in childcare.", alt(["associate"], [3], fields=["early childhood education"]), ["alternative", "spent_working"])
    add("Fleet Planner", "A bachelor's degree or five years working in fleet operations.", alt(["bachelor"], [5]), ["alternative", "years_working"])
    add("Event Planner", "Four years in the field, or a degree in Hospitality.", alt([4], ["any"], fields=["hospitality"]), ["alternative", "in_the_field", "years_first"])

    # ---- clear alternatives, other wordings (4D.2.2 families, new words)
    add("Network Technician", "Associate degree in Networking or 2 years of network support experience.", alt(["associate"], [2], fields=["networking"]), ["alternative", "or"])
    add("Quality Inspector", "Either a two-year degree in Quality Technology or three years of inspection work.", alt(["associate"], [3], fields=["quality technology"]), ["alternative", "either"])
    add("Planner", "A bachelor's degree. Alternatively, five years of production planning experience.", alt(["bachelor"], [5]), ["alternative", "alternatively", "adjacent"])
    add("Coordinator", "No degree? Four years of coordination experience works for us.", alt(["any"], [4], conditional=True), ["alternative", "question"])
    add("Underwriter", "Applicants without a bachelor's degree need five years of underwriting experience.", alt(["bachelor"], [5], conditional=True), ["alternative", "condition"])
    add("Administrator", ["You qualify with either:", "- a bachelor's degree in Business", "- four years of administrative experience"], alt(["bachelor"], [4], fields=["business"]), ["alternative", "list"])
    add("Purchasing Agent", "A degree in Supply Chain, or a high school diploma and four years of purchasing experience.", alt(["any"], [4], fields=["supply chain"]), ["alternative", "combined"])
    add("Financial Analyst", "MBA, or a bachelor's degree with three years of financial analysis.", alt(["master"], ["bachelor", 3]), ["alternative", "combined_path"])
    add("Translator", "We welcome graduates in Linguistics or translators with five years of experience.", alt(["any"], [5], fields=["linguistics"]), ["alternative", "people_paths", "field"])
    add("Surveyor", "Five years of survey experience may substitute for the degree in Surveying.", alt(["any"], [5], fields=["surveying"]), ["alternative", "substitution"])

    # ---- nested A AND (B OR C)
    add("Security Analyst", "Two years of SOC experience, plus a degree in Cybersecurity or two additional years of security work.", nested(2, ["any"], [2], fields=["cybersecurity"]), ["nested"])
    add("Payroll Specialist", "Three years of payroll experience and either a bachelor's degree or equivalent experience.", nested(3, ["bachelor"], ["equivalent"]), ["nested", "equivalent"])
    add("Clinical Supervisor", "Four years of clinical experience; in addition, a master's degree or three more years of supervision.", nested(4, ["master"], [3]), ["nested", "in_addition"])

    # ---- unclear
    add("Operations Lead", "Bachelor's degree and/or four years of operations experience.", unclear(), ["unclear", "and_or"])
    add("Analyst II", "A degree and two years or five years of experience.", unclear(), ["unclear", "ungrouped"])
    add("Estimator", "Year-for-year experience may replace the degree.", unclear(), ["unclear", "year_for_year"])

    # ---- plain cumulative/required with degrees (no alternative)
    add("Pharmacist", "Doctor of Pharmacy and a state license. Two years of retail pharmacy experience required.", plain(req=2), ["plain", "required"])
    add("Graphic Designer", "BFA in Graphic Design. 3+ years of agency experience.", plain(req=3, fields=["graphic design"]), ["plain", "framing", "field"])
    add("Courier", "A clean driving record. Experience preferred but not required.", plain(optional=True), ["optional", "preferred_not_required"])
    return c


# ================================================================ applicant labels (policy section 3)

def _words(field):
    return {w[:6] for w in field.lower().replace("&", " ").split()
            if w not in ("of", "and", "in", "the", "science", "sciences", "studies", "technology", "management",
                         "administration", "arts", "applied", "engineering")}


def degree_option(level, post, edu):
    """M1 and M6: met / not_met / unknown for one degree option."""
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
        if any(mine.lower() == f or mine.lower() in f or f in mine.lower() for f in fields):
            return "met"
        if edu.get("relation") == "related":
            return "met" if post.get("related_ok") else "unknown"
        return "not_met"
    return "met"


def years_option(years, exp):
    if exp["verified_months"] >= years * 12:
        return "met"
    if exp["thin"] or not exp["complete"]:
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


# ================================================================ applicants

def _candidate(cid, kind, post, edu_line, edu, roles, exp, skills, note):
    sections = [{"heading": f"Synthetic Candidate {cid}", "lines": [roles[0].split(",")[0] if roles else post["title"]]}]
    if edu_line:
        sections.append({"heading": "Education", "lines": [edu_line]})
    if roles:
        sections.append({"heading": "Experience", "lines": roles})
    sections.append({"heading": "Skills", "lines": [", ".join(skills)]})
    return {
        "id": cid, "kind": kind, "facts": {"education": edu, "experience": exp, "note": note},
        "resume_sections": sections,
        "profile": {"headline": sections[0]["lines"][0], "career_goal": "", "education": "", "expected_graduation": "",
                    "skills": list(skills), "experience": [], "projects": [], "certifications": [], "languages": ["English"],
                    "preferred_job_titles": [], "employment_types": ["Internship" if post.get("intern") else "Full-time"],
                    "experience_level": "", "preferred_locations": [], "work_arrangements": [], "preferred_industries": [],
                    "preferred_technologies": [], "excluded_keywords": [], "career_areas": [], "preference_modes": {}},
    }


DATES = {
    "dev": {"done": "Aug 2014 - May 2018", "going": "Aug 2024 - May 2028 (expected)", "long": "Jan 2019 - Dec 2024",
            "short": "May 2025 - Oct 2025", "year": "2018 - 2024", "hs": "High School Diploma, Example Valley High School, 2013",
            "school": "Example State University", "college": "Example Community College"},
    "heldout": {"done": "Sep 2013 - Jun 2017", "going": "Sep 2025 - Jun 2029 (expected)", "long": "Mar 2018 - Feb 2024",
                "short": "Apr 2025 - Sep 2025", "year": "2017 - 2023",
                "hs": "High School Diploma, Example Ridge High School, 2012",
                "school": "Example Lakes University", "college": "Example Bay College"},
}
DEGREE_LINES = {
    "associate": "Associate of Science in {field}, {college}, {dates}",
    "bachelor": "B.S. {field}, {school}, {dates}",
    "bachelor_arts": "B.A. {field}, {school}, {dates}",
    "master": "M.S. {field}, {school}, {dates}",
    "phd": "Ph.D. {field}, {school}, {dates}",
}
NO_FIELD_LINES = {"associate": "Associate degree, {college}, {dates}", "bachelor": "Bachelor's degree, {school}, {dates}",
                  "bachelor_arts": "Bachelor's degree, {school}, {dates}", "master": "Master's degree, {school}, {dates}",
                  "phd": "Doctorate, {school}, {dates}"}


def candidates_for(post, prefix, split):
    """The fourteen applicant kinds (policy section 4) for one posting structure."""
    d = DATES[split]
    style, level, skills = post["degree_style"], post["level"], post["skills"]
    rank_level = level

    def line(field, dates, no_field=False):
        template = (NO_FIELD_LINES if no_field else DEGREE_LINES)[style]
        return template.format(field=field, dates=dates, school=d["school"], college=d["college"])

    def edu(field, status="completed", relation=None):
        return {"level": rank_level, "field": field, "status": status, **({"relation": relation} if relation else {})}

    hs = {"level": "high_school", "field": None, "status": "completed"}
    long_exp = {"verified_months": 72, "complete": True, "thin": False}
    zero = {"verified_months": 0, "complete": True, "thin": False}
    short_exp = {"verified_months": 6, "complete": True, "thin": False}
    role, kind_role, unrelated_role = post["role"], post["kind_role"], post["unrelated_role"]
    f, other, related = post["field"], post["unrelated_field"], post["related_field"]
    duty, transfer = post["duty"], post["transfer"]
    out = []

    def c(n, kind, edu_line, education, roles, exp, note):
        out.append(_candidate(f"{prefix}-{n:02d}", kind, post, edu_line, education, roles, exp, skills, note))

    work = [f"{role}, Example Works, {d['long']}", f"- {duty}"]
    short = [f"{role}, Example Works, {d['short']}", f"- {duty}"]
    c(1, "degree_no_experience", line(f, d["done"]), edu(f), [], dict(zero), "qualifying degree, no work history")
    c(2, "experience_no_degree", d["hs"], hs, work, dict(long_exp), "six years in the job's own occupation, high school only")
    c(3, "both", line(f, d["done"]), edu(f), work, dict(long_exp), "degree and experience")
    c(4, "neither_complete", d["hs"], hs, short, dict(short_exp), "high school and six months, all dates exact")
    c(5, "incomplete_education", None, None, short, dict(short_exp), "no education given; six months of experience")
    c(6, "incomplete_employment", d["hs"], hs, [f"{role}, Example Works, {d['year']}", f"- {duty}"],
      {"verified_months": 0, "complete": False, "thin": False}, "a role with years only (no months)")
    c(7, "degree_in_progress", line(f, d["going"]), edu(f, "in_progress"), [], dict(zero), "degree expected in the future")
    c(8, "different_discipline", line(other, d["done"]), edu(other), [], dict(zero), "degree in an unrelated field, no work history")
    c(9, "transferable", d["hs"], hs, [f"{transfer[0]}, Example Partners, {d['long']}", f"- {transfer[1]}"],
      {"verified_months": 0, "complete": False, "thin": False}, "a role in another area that used the posting's skills")
    c(10, "insufficient_duration", line(other, d["done"]), edu(other), short, dict(short_exp),
      "unrelated degree and six months of experience")
    c(11, "experience_same_kind", d["hs"], hs, [f"{kind_role}, Example Works, {d['long']}", f"- {duty}"], dict(long_exp),
      "six years in a role named for the kind of work the years ask for, high school only")
    c(12, "experience_unrelated", d["hs"], hs, [f"{unrelated_role}, Example Diner, {d['long']}", "- Served customers"],
      dict(zero), "six years in an unrelated occupation (exact dates), high school only")
    c(13, "related_field", line(related, d["done"]), edu(related, relation="related"), [], dict(zero),
      "degree in a related field of the same family, no work history")
    c(14, "field_not_shown", line(f, d["done"], no_field=True), edu(None), [], dict(zero), "degree with no field shown")
    return out


OUTCOME_TEXT = {
    ("met", "degree"): "Met through your qualifying degree.",
    ("met", "experience"): "Met through your comparable experience.",
    ("met", "combined"): "Met through your degree and experience together.",
    ("not_met", None): "Your profile does not show either qualification path.",
    ("needs_information", None): "More information is needed to verify either qualification path.",
}


def e2e(eid, title, requirement, paths=None, *, structure="alternative", field, unrelated, related, skills, duty, transfer,
        kind_role, unrelated_role="Line Cook", fields=None, req_years=None, degree=None, level="bachelor", style=None,
        intern=False, completed_required=False, enrollment_ok=False, related_ok=False, role=None, extra=(), heading="Requirements:"):
    lines = [heading, *(requirement if isinstance(requirement, list) else [f"- {requirement}"]), *[f"- {s}" for s in skills],
             *extra]
    return {"id": eid, "title": title, "role": role or title, "kind_role": kind_role, "unrelated_role": unrelated_role,
            "structure": structure, "lines": lines, "paths": [[_option(t) for t in p] for p in (paths or [])],
            "req_years": req_years, "degree": degree, "fields": [x.lower() for x in (fields if fields is not None else [field])],
            "field": field, "unrelated_field": unrelated, "related_field": related, "level": level,
            "degree_style": style or level, "skills": skills, "duty": duty, "transfer": transfer, "intern": intern,
            "completed_required": completed_required, "enrollment_ok": enrollment_ok, "related_ok": related_ok}


def e2e_cases(posts, split):
    cases = []
    for post in posts:
        job = {"id": post["id"], "title": post["title"], "company": f"Example {post['title']} Group", "location": "Columbus, OH",
               "source": "Synthetic", "job_url": f"https://jobs.example.com/{post['id'].lower()}",
               "description": "\n".join(post["lines"]), "search_details": {"created": "2026-11-20"}}
        structure = {k: post.get(k) for k in ("structure", "paths", "req_years", "degree", "fields", "intern", "completed_required",
                                              "enrollment_ok", "related_ok")}
        for cand in candidates_for(post, post["id"], split):
            lab = applicant_label(post, cand["facts"]["education"], cand["facts"]["experience"])
            text = OUTCOME_TEXT.get((lab["outcome"], lab["path"])) if post["structure"] == "alternative" else None
            cases.append({"id": cand["id"], "job": job, "candidate": cand,
                          "expected": dict(lab, outcome_text=text, completed_shown=bool(post["completed_required"])),
                          "structure": structure})
    return cases


def dev_e2e_posts():
    T = ("Cashier", "Balanced the till and kept the shelves stocked")
    return [
        e2e("DE01", "Bookkeeper", "An associate degree in Accounting (or three years of bookkeeping experience).", [["associate"], [3]],
            field="Accounting", unrelated="Theatre", related="Finance", level="associate", skills=["QuickBooks", "Reconciliation", "Payroll"],
            duty="Kept the books in QuickBooks and reconciled accounts", transfer=("Shop Assistant", "Reconciled the till in QuickBooks"),
            kind_role="Accounting Clerk"),
        e2e("DE02", "Tax Preparer", "Graduates in Accounting or candidates with three years of tax experience may apply.", [["any"], [3]],
            field="Accounting", unrelated="Sculpture", related="Economics", skills=["Tax returns", "Excel", "IRS forms"],
            duty="Prepared individual tax returns", transfer=("Bank Teller", "Explained IRS forms to customers"), kind_role="Tax Clerk"),
        e2e("DE03", "Treasury Analyst", "A degree in Finance as well as three years of treasury experience.", structure="cumulative",
            req_years=3, degree="any", field="Finance", unrelated="Dance", related="Accounting", skills=["Cash forecasting", "Excel", "Banking"],
            duty="Built cash forecasts and managed bank relationships", transfer=("Branch Clerk", "Balanced bank cash in Excel"),
            kind_role="Treasury Clerk"),
        e2e("DE04", "Network Engineer", "We accept six years of network engineering work instead of the bachelor's degree requirement.",
            [["bachelor"], [6]], fields=[], field="Networking", unrelated="Poetry", related="Information Technology",
            skills=["Routing", "Firewalls", "VLANs"], duty="Configured routing, firewalls and VLANs",
            transfer=("Electronics Store Clerk", "Explained routers and firewalls to buyers"), kind_role="Network Administrator"),
        e2e("DE05", "Engineering Intern", "A completed bachelor's degree in Civil Engineering, or one year of civil design experience.",
            [["bachelor"], [1]], field="Civil Engineering", unrelated="Music", related="Structural Engineering",
            skills=["AutoCAD", "Site plans", "Surveying"], duty="Drew civil site plans in AutoCAD", transfer=("Drafting Hobbyist", "Drew plans in AutoCAD"),
            kind_role="Civil Drafter", intern=True, completed_required=True, related_ok=False),
        e2e("DE06", "Childcare Lead", "An associate degree in Early Childhood Education or three years spent working in childcare.",
            [["associate"], [3]], field="Early Childhood Education", unrelated="Geology", related="Elementary Education", level="associate",
            skills=["Lesson plans", "Child safety", "Parent communication"], duty="Planned lessons and kept children safe",
            transfer=("Camp Counselor", "Planned activities and kept campers safe"), kind_role="Childcare Worker"),
        e2e("DE07", "Junior Accountant", "Bachelor's degree in Accounting required.", structure="degree_only", degree="bachelor",
            field="Accounting", unrelated="Art History", related="Finance", skills=["Journal entries", "Excel", "Reconciliation"],
            duty="Posted journal entries and reconciled accounts", transfer=("Store Clerk", "Reconciled receipts in Excel"),
            kind_role="Accounting Clerk"),
        e2e("DE08", "Software Tester", "A bachelor's degree in Computer Science or a related field.", structure="degree_only",
            degree="bachelor", field="Computer Science", unrelated="Painting", related="Software Engineering", related_ok=True,
            skills=["Test plans", "Selenium", "Bug tracking"], duty="Wrote test plans and Selenium tests",
            transfer=("Game Club Volunteer", "Logged bugs in games"), kind_role="QA Tester"),
        e2e("DE09", "Program Officer", "A bachelor's degree along with four years of grants experience.", structure="cumulative",
            req_years=4, degree="bachelor", fields=[], field="Public Administration", unrelated="Chemistry", related="Political Science",
            skills=["Grant writing", "Budgets", "Reporting"], duty="Wrote grants and managed budgets", transfer=("Volunteer Lead", "Wrote small grants"),
            kind_role="Grants Coordinator"),
        e2e("DE10", "Compliance Analyst", "We will consider four years of compliance work in place of the degree.", [["any"], [4]], fields=[],
            field="Business Administration", unrelated="Dance", related="Finance", skills=["Audits", "Policies", "Risk"],
            duty="Ran compliance audits and wrote policies", transfer=("Bank Teller", "Followed audit policies"), kind_role="Compliance Officer"),
        e2e("DE11", "Records Clerk", "A bachelor's degree; failing that, four years of records management experience.", [["bachelor"], [4]],
            fields=[], field="Information Science", unrelated="Sculpture", related="Library Science", skills=["Filing", "Retention", "Scanning"],
            duty="Managed records retention and scanning", transfer=("Library Aide", "Filed and scanned documents"), kind_role="Records Coordinator"),
        e2e("DE12", "Research Technician", "Four years of research experience can stand in for the bachelor's degree in Biology.",
            [["bachelor"], [4]], field="Biology", unrelated="Accounting", related="Biochemistry",
            skills=["PCR", "Cell culture", "Lab notebooks"], duty="Ran PCR and cell culture experiments", transfer=("Pharmacy Clerk", "Kept careful records"),
            kind_role="Research Assistant"),
        e2e("DE13", "IT Support Specialist", "Those who have not finished a degree need three years of IT support experience.",
            [["any"], [3]], fields=[], field="Information Technology", unrelated="Theatre", related="Computer Science",
            skills=["Windows", "Ticketing", "Active Directory"], duty="Resolved Windows tickets and managed Active Directory",
            transfer=("Retail Associate", "Fixed Windows tills"), kind_role="Help Desk Technician"),
        e2e("DE14", "Graduate Analyst", "Applicants must have finished a bachelor's degree in Economics or have two years of analyst experience.",
            [["bachelor"], [2]], field="Economics", unrelated="Ceramics", related="Finance", completed_required=True,
            skills=["Excel", "Forecasting", "Reporting"], duty="Built forecasts and reports in Excel", transfer=("Shop Supervisor", "Reported sales in Excel"),
            kind_role="Business Analyst"),
        e2e("DE15", "Translator", "We welcome graduates in Linguistics or translators with five years of experience.", [["any"], [5]],
            field="Linguistics", unrelated="Physics", related="Modern Languages", skills=["Spanish", "CAT tools", "Proofreading"],
            duty="Translated Spanish documents with CAT tools", transfer=("Tour Guide", "Spoke Spanish with visitors"), kind_role="Interpreter",
            role="Translator"),
        e2e("DE16", "Security Analyst", "Two years of SOC experience, plus a degree in Cybersecurity or two additional years of security work.",
            [["any"], [2]], structure="nested", req_years=2, field="Cybersecurity", unrelated="Dance", related="Computer Science",
            skills=["SIEM", "Incident response", "Firewalls"], duty="Triaged SIEM alerts and led incident response",
            transfer=("Store Security Guard", "Watched cameras and reported incidents"), kind_role="SOC Analyst"),
        e2e("DE17", "Purchasing Agent", "A degree in Supply Chain, or a high school diploma and four years of purchasing experience.",
            [["any"], [4]], field="Supply Chain", unrelated="Music", related="Logistics", skills=["Sourcing", "Negotiation", "ERP"],
            duty="Sourced suppliers and negotiated contracts in the ERP", transfer=("Restaurant Manager", "Ordered supplies"),
            kind_role="Buyer"),
        e2e("DE18", "Underwriter", "Applicants without a bachelor's degree need five years of underwriting experience.", [["bachelor"], [5]],
            fields=[], field="Finance", unrelated="Theatre", related="Economics", skills=["Risk analysis", "Credit", "Excel"],
            duty="Analysed credit risk for loan files", transfer=("Bank Teller", "Checked credit files"), kind_role="Credit Analyst"),
        e2e("DE19", "Lab Manager", "A master's degree in Biology in addition to five years of lab management.", structure="cumulative",
            req_years=5, degree="master", field="Biology", unrelated="History", related="Microbiology", level="master",
            skills=["Lab safety", "Budgets", "Staff scheduling"], duty="Managed lab safety, budgets and staff",
            transfer=("Restaurant Manager", "Scheduled staff and budgets"), kind_role="Laboratory Supervisor"),
        e2e("DE20", "Event Planner", "Four years in the field, or a degree in Hospitality.", [[4], ["any"]], field="Hospitality",
            unrelated="Physics", related="Tourism", skills=["Vendors", "Budgets", "Logistics"], duty="Planned events, vendors and budgets",
            transfer=("Office Assistant", "Booked vendors for parties"), kind_role="Event Coordinator"),
        e2e("DE21", "Financial Analyst", "MBA, or a bachelor's degree with three years of financial analysis.", [["master"], ["bachelor", 3]],
            fields=[], field="Business Administration", unrelated="Dance", related="Finance", level="master",
            skills=["Modeling", "Excel", "Variance analysis"], duty="Built financial models and variance analysis",
            transfer=("Store Manager", "Analysed store budgets in Excel"), kind_role="Financial Analyst"),
        e2e("DE22", "Operations Lead", "Bachelor's degree and/or four years of operations experience.", structure="unclear", fields=[],
            field="Business", unrelated="Poetry", related="Management", skills=["Scheduling", "KPIs", "Process"],
            duty="Ran scheduling and KPIs", transfer=("Shift Lead", "Tracked shift KPIs"), kind_role="Operations Supervisor"),
        e2e("DE23", "Help Desk Analyst", "A degree in Information Technology (two years of help desk experience also accepted).",
            [["any"], [2]], field="Information Technology", unrelated="Music", related="Computer Science",
            skills=["Windows", "Ticketing", "Printers"], duty="Answered help desk tickets and fixed printers", transfer=T, kind_role="Help Desk Technician"),
        e2e("DE24", "Research Associate", "A conferred master's degree in Psychology or four years of research work.", [["master"], [4]],
            field="Psychology", unrelated="Accounting", related="Cognitive Science", level="master", completed_required=True,
            skills=["SPSS", "Surveys", "Literature reviews"], duty="Ran surveys and analysed them in SPSS",
            transfer=("Marketing Assistant", "Ran customer surveys"), kind_role="Research Assistant"),
        e2e("DE25", "HR Manager", "A degree in Human Resources together with five years of HR experience.", structure="cumulative",
            req_years=5, degree="any", field="Human Resources", unrelated="Astronomy", related="Business Administration",
            skills=["Recruiting", "Benefits", "Employee relations"], duty="Ran recruiting, benefits and employee relations",
            transfer=("Store Manager", "Hired and trained staff"), kind_role="HR Generalist"),
        e2e("DE26", "Coordinator", "No degree? Four years of coordination experience works for us.", [["any"], [4]], fields=[],
            field="Communications", unrelated="Chemistry", related="Public Relations", skills=["Calendars", "Travel", "Vendors"],
            duty="Coordinated calendars, travel and vendors", transfer=("Receptionist", "Booked travel"), kind_role="Project Coordinator"),
        e2e("DE27", "Systems Analyst", "Bachelor's degree or equivalent experience.", [["bachelor"], ["equivalent"]], fields=[],
            field="Information Systems", unrelated="Dance", related="Computer Science", skills=["Requirements", "SQL", "Testing"],
            duty="Wrote requirements and tested SQL reports", transfer=("Bank Clerk", "Tested reports"), kind_role="Business Systems Analyst"),
        e2e("DE28", "Data Intern", "A degree in Data Science (currently enrolled students welcome) or one year of data experience.",
            [["any"], [1]], field="Data Science", unrelated="Theatre", related="Statistics", intern=True, enrollment_ok=True,
            skills=["Python", "SQL", "Dashboards"], duty="Built SQL dashboards and Python scripts", transfer=("Library Aide", "Kept Python lists"),
            kind_role="Data Analyst", role="Data Intern"),
        e2e("DE29", "Graphic Designer", "BFA in Graphic Design. 3+ years of agency experience.", structure="cumulative", req_years=3,
            degree="bachelor", field="Graphic Design", unrelated="Chemistry", related="Illustration",
            skills=["Illustrator", "Layout", "Branding"], duty="Designed layouts and brands in Illustrator",
            transfer=("Print Shop Clerk", "Laid out flyers"), kind_role="Production Artist"),
        e2e("DE30", "Payroll Specialist", "Three years of payroll experience and either a bachelor's degree or equivalent experience.",
            [["bachelor"], ["equivalent"]], structure="nested", req_years=3, fields=[], field="Accounting", unrelated="Music",
            related="Finance", skills=["ADP", "Tax filings", "Excel"], duty="Ran ADP payroll and tax filings",
            transfer=("Office Assistant", "Kept timesheets in Excel"), kind_role="Payroll Clerk"),
    ]


def write(name, cases, split):
    data = {"labels_version": LABELS_VERSION, "split": split, "policy": POLICY, "cases": cases}
    (DATASET / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{name}: {len(cases)} cases")


def main():
    write("qualification_phase4d23_dev.json", dev_postings(), "dev")
    write("qualification_phase4d23_e2e_dev.json", e2e_cases(dev_e2e_posts(), "dev"), "dev")


if __name__ == "__main__":
    main()
