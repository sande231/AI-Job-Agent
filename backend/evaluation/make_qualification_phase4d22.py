"""
Phase 4D.2.2: writes the development and regression qualification sets and
the development end-to-end applicant set (labels 4d22.1,
ground_truth/phase4d22_qualification_policy.md). Run once, before any reader
or matching rule of Phase 4D.2.2 changes. The files it writes are committed
and pinned.

    venv/bin/python -m evaluation.make_qualification_phase4d22

The held-out sets are written by evaluation/make_qualification_phase4d22_heldout.py,
which imports the helpers below. This module never imports that one.

Synthetic postings and candidates only. Every label is written next to the
text it labels. End-to-end labels come from the policy's section 5 rule,
applied to each candidate's declared facts and the labelled structure.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"
LABELS_VERSION = "4d22.1"
POLICY = "ground_truth/phase4d22_qualification_policy.md"
DEGREES = ("associate", "bachelor", "master", "phd", "any")
RANK = {"high_school": 0, "associate": 1, "bachelor": 2, "master": 3, "phd": 4}
FAMILIES = [
    {"computer science", "computer engineering", "software engineering", "information technology", "information systems",
     "computer information systems", "data science", "cybersecurity", "computing"},
    {"data science", "statistics", "mathematics", "applied mathematics", "computer science", "economics", "analytics"},
    {"business administration", "business", "finance", "accounting", "economics", "marketing", "management"},
    {"nursing", "health sciences", "public health"},
    {"biology", "bioinformatics", "computational biology", "chemistry"},
    {"electrical engineering", "computer engineering"},
]


# ================================================================ labels

def _option(token):
    if isinstance(token, (int, float)):
        return {"years": token}
    if token in DEGREES:
        return {"degree": token}
    if token in ("equivalent", "combination"):
        return {"experience": token}
    if token == "edu_equivalent":
        return {"education": "equivalent"}
    raise ValueError(token)


def expected(structure, *, paths=None, clear=True, req=None, pref=None, optional=None, targeted=None, conditional=False):
    return {"structure": structure,
            "paths": None if paths is None else [[_option(t) for t in path] for path in paths],
            "clear": bool(clear and structure in ("alternative", "nested")), "required_years": req, "preferred_years": pref,
            "optional": optional, "targeted": targeted, "conditional": bool(conditional)}


def alt(*paths, conditional=False, targeted="no_unconditional_years"):
    return expected("alternative", paths=list(paths), targeted=targeted, conditional=conditional)


def nested(req, *paths):
    return expected("nested", paths=list(paths), req=req, targeted="keep_years")


def cum(req, targeted="keep_years"):
    return expected("cumulative", req=req, targeted=targeted if req is not None else None)


def unclear():
    return expected("unclear", targeted="no_unconditional_years")


def plain(req=None, pref=None, optional=None, targeted=None):
    if targeted is None:
        targeted = "keep_years" if req is not None else "no_unconditional_years" if pref is not None else None
    return expected("plain", req=req, pref=pref, optional=optional, targeted=targeted)


def posting(cid, area, title, lines, label, kinds):
    return {"id": cid, "area": area, "title": title, "description": "\n".join(lines), "expected": label,
            "kinds": sorted(set(kinds))}


DEV_ABOUT = ["Overview: the team builds tools for local clients.", "Perks: dental cover and a learning budget."]


def dev_postings():
    c = []
    n = iter(range(1, 300))

    def add(title, text, label, kinds, area="dev"):
        lines = text if isinstance(text, list) else [text]
        c.append(posting(f"DV{next(n):03d}", area, title, [DEV_ABOUT[0], *lines, DEV_ABOUT[1]], label, kinds))

    # ---- clear alternatives
    add("Network Technician", "Associate degree in Networking or 2 years of network support experience.",
        alt(["associate"], [2]), ["alternative", "or"])
    add("Logistics Coordinator", "A university degree, or 4 years of professional experience in logistics.",
        alt(["any"], [4]), ["alternative", "or", "generic_degree"])
    add("Financial Analyst", "Bachelor's in Finance or five years of financial analysis experience.",
        alt(["bachelor"], [5]), ["alternative", "or"])
    add("Construction Estimator", "Six years of hands-on carpentry work or a two-year degree in construction technology.",
        alt([6], ["associate"]), ["alternative", "or", "years_first", "two_year_degree"])
    add("Data Scientist", "MS in Data Science or 4+ years of analytics experience.", alt(["master"], [4]),
        ["alternative", "or", "abbreviation"])
    add("Research Chemist", "PhD in Chemistry or 8 years of laboratory research experience.", alt(["phd"], [8]),
        ["alternative", "or"])
    add("Clinical Coordinator", "Either a bachelor's degree in Nursing or three years of clinical experience.",
        alt(["bachelor"], [3]), ["alternative", "either"])
    add("Office Administrator", "You need either a college degree or two years of office experience.", alt(["any"], [2]),
        ["alternative", "either"])
    add("Store Supervisor", "Either an associate degree plus one year of experience or three years of experience in retail.",
        alt(["associate", 1], [3]), ["alternative", "either", "combined_path"])
    add("Research Economist", "A master's degree in Economics. Alternatively, a bachelor's degree with three years of economic research.",
        alt(["master"], ["bachelor", 3]), ["alternative", "alternatively", "adjacent_sentences", "combined_path"])
    add("Compliance Analyst", "Bachelor's degree required; alternatively, four years of equivalent experience.",
        alt(["bachelor"], [4]), ["alternative", "alternatively", "clause"])
    add("Senior Scientist", "A doctoral degree, or alternatively a master's degree with five years of industry experience.",
        alt(["phd"], ["master", 5]), ["alternative", "alternatively", "combined_path"])
    add("Program Assistant", "Four years of relevant experience will be considered in lieu of a degree.", alt(["any"], [4], conditional=True),
        ["alternative", "substitution", "in_lieu"])
    add("Paralegal", "Instead of a degree, applicants may offer three years of paralegal experience.", alt(["any"], [3], conditional=True),
        ["alternative", "substitution", "instead"])
    add("Warehouse Lead", "Two years of warehouse supervision in place of the associate degree.", alt(["associate"], [2], conditional=True),
        ["alternative", "substitution", "in_place"])
    add("Staff Accountant", ["Bachelor's degree in Accounting.", "Five years of accounting experience may be accepted instead."],
        alt(["bachelor"], [5], conditional=True), ["alternative", "substitution", "adjacent_sentences"])
    add("Case Worker", "Relevant work experience of 3 years can be used in place of a degree.", alt(["any"], [3], conditional=True),
        ["alternative", "substitution", "in_place"])
    add("Business Analyst", "Three years of experience may substitute for the bachelor's degree.", alt(["bachelor"], [3], conditional=True),
        ["alternative", "substitution"])
    add("Systems Technician", ["An associate degree is required.", "Two years of IT experience may be substituted for the degree."],
        alt(["associate"], [2], conditional=True), ["alternative", "substitution", "adjacent_sentences", "passive"])
    add("Training Specialist", "Professional experience of four years may substitute for formal education.",
        alt(["any"], [4], conditional=True), ["alternative", "substitution"])
    add("Marketing Specialist", "A degree in Marketing is preferred; 3 years of marketing experience can substitute.",
        alt(["any"], [3], conditional=True), ["alternative", "substitution", "bare_substitute"])
    add("Policy Advisor", "Five years of progressive experience may be substituted for the master's degree.",
        alt(["master"], [5], conditional=True), ["alternative", "substitution", "passive"])
    add("Field Technician", "Two years of hands-on experience can replace the associate degree.", alt(["associate"], [2], conditional=True),
        ["alternative", "replace"])
    add("Purchasing Agent", "The degree requirement may be satisfied by four years of related work experience.",
        alt(["any"], [4], conditional=True), ["alternative", "satisfy"])
    add("Support Engineer", "Candidates with three years of support experience may also qualify without a degree.",
        alt(["any"], [3], conditional=True), ["alternative", "qualify", "condition"])
    add("Lab Technician", ["Bachelor's degree in Biology.", "Equivalent laboratory experience of four years will also satisfy this requirement."],
        alt(["bachelor"], [4], conditional=True), ["alternative", "satisfy", "adjacent_sentences"])
    add("Tutor", "Three years of tutoring experience may replace the teaching degree.", alt(["any"], [3], conditional=True),
        ["alternative", "replace"])
    add("Plant Engineer", "Applicants without a bachelor's degree must have six years of relevant experience.",
        alt(["bachelor"], [6], conditional=True), ["alternative", "condition"])
    add("Service Representative", "If you do not have a degree, we require four years of customer service experience.",
        alt(["any"], [4], conditional=True), ["alternative", "condition"])
    add("Bookkeeper", "Candidates who don't hold a degree need at least three years of bookkeeping experience.",
        alt(["any"], [3], conditional=True), ["alternative", "condition"])
    add("Surveyor", "Non-degreed applicants need five years of field experience.", alt(["any"], [5], conditional=True),
        ["alternative", "condition"])
    add("Help Desk Analyst", "Don't have a degree? Three years of help desk work also counts.", alt(["any"], [3], conditional=True),
        ["alternative", "condition", "question"])
    add("Quality Analyst", "A bachelor's degree is expected; however, four years of relevant experience will be accepted in its place.",
        alt(["bachelor"], [4], conditional=True), ["alternative", "however", "substitution"])
    add("Drafter", "We look for a degree in Engineering, however two years of drafting experience is acceptable instead.",
        alt(["any"], [2], conditional=True), ["alternative", "however", "substitution"])
    add("Electronics Technician", "An associate degree in Electronics (or two years of repair experience).", alt(["associate"], [2]),
        ["alternative", "parentheses"])
    add("Operations Analyst", "Four years of related experience (or a bachelor's degree in a related field).", alt([4], ["bachelor"]),
        ["alternative", "parentheses", "years_first"])
    add("Project Coordinator", "A bachelor's degree and 2 years of experience, or an associate degree and 4 years of experience.",
        alt(["bachelor", 2], ["associate", 4]), ["alternative", "combined_path"])
    add("Research Associate", "Master's degree plus one year of research, or bachelor's degree plus three years of research experience.",
        alt(["master", 1], ["bachelor", 3]), ["alternative", "combined_path"])
    add("Operations Manager", "MBA with 2 years of management experience, or 6 years of management experience.",
        alt(["master", 2], [6]), ["alternative", "combined_path", "mba"])
    add("Principal Investigator",
        "A PhD, or a master's degree and three years of postdoctoral experience, or a bachelor's degree and six years of experience.",
        alt(["phd"], ["master", 3], ["bachelor", 6]), ["alternative", "combined_path", "three_paths"])
    add("Systems Administrator",
        "One of the following: a bachelor's degree; an associate degree and two years of experience; or four years of experience.",
        alt(["bachelor"], ["associate", 2], [4]), ["alternative", "enumeration", "three_paths"])
    add("IT Specialist", ["Qualifications (any one of the following):", "- Bachelor's degree in Information Technology",
                          "- Associate degree and 2 years of IT experience", "- 5 years of IT experience"],
        alt(["bachelor"], ["associate", 2], [5]), ["alternative", "enumeration", "bullets", "three_paths"])
    add("Data Engineer", "Any of these paths: master's degree, bachelor's degree plus 2 years on the job, or five years in data engineering.",
        alt(["master"], ["bachelor", 2], [5]), ["alternative", "enumeration", "three_paths"])
    add("Accounts Clerk", ["Requirements:", "- Bachelor's degree in Accounting, or", "- 4 years of bookkeeping experience", "- Excel"],
        alt(["bachelor"], [4]), ["alternative", "bullets"])
    add("Reporter", ["Requirements:", "- A degree in Journalism", "- OR three years of newsroom experience", "- AP style"],
        alt(["any"], [3]), ["alternative", "bullets"])
    add("Graphic Designer", "A degree in Graphic Design or comparable professional experience.", alt(["any"], ["equivalent"]),
        ["alternative", "equivalent"])
    add("Program Manager", "Bachelor's degree or an equivalent combination of training and experience.",
        alt(["bachelor"], ["combination"]), ["alternative", "combination"])
    add("Records Clerk", "Associate degree or equivalent work history.", alt(["associate"], ["equivalent"]),
        ["alternative", "equivalent"])
    add("Field Engineer", "We welcome graduates holding a bachelor's degree or technicians with four years of field experience.",
        alt(["bachelor"], [4]), ["alternative", "people_words"])
    add("Desktop Technician", "Applicants with an associate degree or those with three years of experience are encouraged to apply.",
        alt(["associate"], [3]), ["alternative", "people_words"])
    add("PR Coordinator", "A BA in Communications or 3 years of public relations experience.", alt(["bachelor"], [3]),
        ["alternative", "abbreviation"])
    add("Statistician", "An MSc in Statistics, or five years of statistical modelling experience.", alt(["master"], [5]),
        ["alternative", "abbreviation"])
    add("Security Officer", "A four-year degree or four years of military or professional experience.", alt(["bachelor"], [4]),
        ["alternative", "four_year_degree", "or_inside_kind"])
    add("Line Cook", "Two-year degree in Culinary Arts or 3 years of kitchen experience.", alt(["associate"], [3]),
        ["alternative", "two_year_degree"])

    # ---- nested: A AND (B OR C)
    add("Data Analyst", "Three years of SQL experience, plus a bachelor's degree or equivalent experience.",
        nested(3, ["bachelor"], ["equivalent"]), ["nested"])
    add("Sales Manager", ["At least two years of sales experience.",
                          "In addition, a bachelor's degree or three years of retail management experience."],
        nested(2, ["bachelor"], [3]), ["nested", "adjacent_sentences"])
    add("Python Developer", "Two years of Python experience, plus either a CS degree or two more years of software work.",
        nested(2, ["any"], [2]), ["nested", "either"])

    # ---- cumulative
    add("Auditor", "Bachelor's degree in Accounting and three years of audit experience.", cum(3), ["cumulative"])
    add("HVAC Technician", "An associate degree plus 2 years of experience in HVAC.", cum(2), ["cumulative"])
    add("Policy Analyst", "Master's degree with at least five years of policy experience.", cum(5), ["cumulative"])
    add("Project Coordinator II", "Bachelor's degree, along with four years of project coordination experience.", cum(4), ["cumulative"])
    add("Payroll Specialist", "Requires a bachelor's degree and a minimum of 3 years' experience in payroll.", cum(3),
        ["cumulative", "possessive"])
    add("Retail Manager", "A college degree combined with two years of retail management.", cum(2), ["cumulative"])
    add("Social Worker", "Degree in Social Work plus one year of casework experience.", cum(1), ["cumulative"])
    add("Charge Nurse", "Requires four years of nursing experience, along with a bachelor's degree in Nursing or an equivalent qualification.",
        cum(4), ["cumulative", "education_choice"])
    add("Software Engineer", "You must hold a bachelor's degree and bring 6+ years of software engineering experience.", cum(6),
        ["cumulative"])
    add("Veterinary Technician", ["Associate degree required.", "Two years of veterinary experience also required."], cum(2),
        ["cumulative", "adjacent_sentences"])
    add("Design Engineer", "BS in Mechanical Engineering and 5 years of design experience.", cum(5), ["cumulative", "abbreviation"])
    add("Grant Writer", "A master's degree; in addition, three years of grant writing experience.", cum(3), ["cumulative", "clause"])

    # ---- unclear
    add("Logistics Analyst", "Bachelor's degree and/or 3 years of experience in logistics.", unclear(), ["unclear", "and_or"])
    add("Reporting Analyst", "Degree or experience in finance and two years of reporting.", unclear(), ["unclear", "ungrouped"])
    add("Office Coordinator", "An associate degree and two years or four years of experience.", unclear(), ["unclear", "ungrouped"])
    add("Research Assistant", "Education may be substituted for experience on a year-for-year basis.", unclear(),
        ["unclear", "year_for_year"])
    add("Support Technician", "Experience can substitute for the degree requirement.", unclear(), ["unclear", "no_number"])
    add("Lab Scientist", "MS and/or 5 years of research experience.", unclear(), ["unclear", "and_or", "abbreviation"])

    # ---- preferred
    add("CRM Administrator", "Bonus points if you have 3 years of Salesforce experience.", plain(pref=3), ["preferred"])
    add("Volunteer Coordinator", "We would love to see one year of nonprofit experience.", plain(pref=1), ["preferred"])
    add("Event Planner", "Two years of event planning experience would be beneficial.", plain(pref=2), ["preferred"])
    add("Receptionist", "A year of front-desk experience is a strong plus.", plain(pref=1), ["preferred", "a_year"])
    add("Product Manager", "Ideally, you bring four years of product management experience.", plain(pref=4), ["preferred"])
    add("Engineering Co-op", "Previous co-op experience preferred.", plain(targeted="no_unconditional_years"), ["preferred", "internship"])
    add("Shift Supervisor", "Supervisory experience is desirable.", plain(targeted="no_unconditional_years"), ["preferred", "no_years"])
    add("Unit Clerk", "Three or more years in a hospital setting would be an advantage.", plain(pref=3), ["preferred"])
    add("Learning Assistant", "It helps to have two years of tutoring experience.", plain(pref=2), ["preferred"])
    add("Platform Engineer", "Nice to have: 2+ years of Kubernetes experience.", plain(pref=2), ["preferred"])

    # ---- optional
    add("Warehouse Associate", "No prior warehouse experience is needed.", plain(optional=True, targeted="no_unconditional_years"),
        ["optional"])
    add("Barista", "Experience is welcome but not required.", plain(optional=True, targeted="no_unconditional_years"), ["optional"])
    add("Sales Associate", "Prior experience is optional; full training is provided.", plain(optional=True, targeted="no_unconditional_years"),
        ["optional"])
    add("Delivery Driver", ["We provide training.", "Two years of driving experience are required."], plain(req=2),
        ["optional", "training_not_waiver"])

    # ---- ownership
    add("Intake Coordinator", ["Our clinic has served the city for 40 years.", "You need 2 years of patient intake experience."],
        plain(req=2), ["ownership", "organisation"])
    add("Junior Consultant", "Our consultants average 12 years of industry experience.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("Apprentice Electrician", "Shadow mentors who have 10 years of experience in the trade.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("Startup Analyst", "The founders bring 25 years of combined expertise.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("Bakery Assistant", "A family business with 60 years of history.", plain(targeted="no_unconditional_years"),
        ["ownership", "organisation"])
    add("Marketing Assistant", "You will report to a director with 15 years of experience.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("Repair Technician", ["Train alongside technicians with over 20 years in the field.",
                              "At least one year of repair experience is required."], plain(req=1), ["ownership", "other_people"])
    add("Insurance Clerk", "Trusted by customers for 30 years, our firm is growing.", plain(targeted="no_unconditional_years"),
        ["ownership", "organisation"])

    # ---- plain mandatory
    add("Procurement Specialist", "Minimum of four years' experience in procurement.", plain(req=4), ["plain", "possessive"])
    add("Desktop Support", "You must have at least 3 years of experience supporting Windows.", plain(req=3), ["plain"])
    add("HR Manager", "Seven years of progressive HR experience required.", plain(req=7), ["plain", "written_number"])
    add("Call Center Agent", "Two (2) years of experience in a call center.", plain(req=2), ["plain", "two_parenthesised"])
    add("Backend Developer", "5+ yrs of backend development experience.", plain(req=5), ["plain", "abbreviation"])
    add("Cashier", "A minimum of one year of cash-handling experience is required.", plain(req=1), ["plain", "a_minimum"])
    add("Accountant", "Requires 3-5 years of accounting experience.", plain(req=3), ["plain", "range"])
    add("Account Executive", "Proven ten-year track record in commercial sales.", plain(req=10), ["plain", "hyphenated"])

    # ---- not every "or"
    add("Mathematician", "A degree in Mathematics or a related discipline.", plain(), ["not_alternative", "related_field"])
    add("Data Engineer II", "SQL or Python, plus three years of data experience.", plain(req=3), ["not_alternative", "skill_or"])
    add("Customer Advocate", "On-site or remote work is possible.", plain(), ["not_alternative", "arrangement"])
    add("Physicist", "A bachelor's or master's degree in Physics.", plain(), ["not_alternative", "education_only"])
    return c


def regression_postings():
    """The 4D.2.1 regression set, the owner's Phase 4D.2.2 examples word for word, and the 20 exposed 4D.2.1 held-out misses."""
    c = []
    old = json.loads((DATASET / "qualification_phase4d21_regression.json").read_text(encoding="utf-8"))
    for case in old["cases"]:
        e = dict(case["expected"])
        e.setdefault("conditional", "substitution" in case["kinds"])
        c.append(dict(case, expected=e, kinds=sorted(set(case["kinds"]) | {"phase4d21_regression"})))

    def add(cid, title, text, label, kinds):
        c.append(posting(cid, "regression", title, text if isinstance(text, list) else [text], label, kinds + ["brief_4d22"]))

    # The owner's examples (Phase 4D.2.2 brief, sections 5 to 8), word for word.
    add("B-05-1", "Analyst", "A master's degree and two years of experience, or a bachelor's degree and four years.",
        alt(["master", 2], ["bachelor", 4]), ["alternative", "combined_path"])
    add("B-06-1", "Analyst", "A doctorate; alternatively, a master's degree and four years of experience.",
        alt(["phd"], ["master", 4]), ["alternative", "alternatively"])
    add("B-06-2", "Analyst", "Three years of hands-on work can replace the degree requirement.", alt(["any"], [3], conditional=True),
        ["alternative", "replace"])
    add("B-06-3", "Analyst", "An MBA or seven years of progressive management experience.", alt(["master"], [7]),
        ["alternative", "mba"])
    add("B-06-4", "Analyst", "Applicants who lack a degree need five years of professional experience.",
        alt(["any"], [5], conditional=True), ["alternative", "condition"])
    add("B-06-5", "Analyst", "No degree? Two years of relevant experience also qualifies.", alt(["any"], [2], conditional=True),
        ["alternative", "condition", "question"])
    add("B-06-6", "Analyst", "A relevant degree (or three years of comparable experience) is required.", alt(["any"], [3]),
        ["alternative", "parentheses"])
    add("B-06-7", "Analyst", "Computer science or a related field.", plain(), ["not_alternative", "related_field"])
    add("B-06-8", "Analyst", "Python or Java, plus two years of experience.", plain(req=2), ["not_alternative", "skill_or"])
    add("B-06-9", "Analyst", "Remote or hybrid.", plain(), ["not_alternative", "arrangement"])
    add("B-07-R1", "Analyst", "A minimum of six years' experience.", plain(req=6), ["plain", "possessive"])
    add("B-07-R2", "Analyst", "Candidates must have three years.", plain(req=3), ["plain"])
    add("B-07-R3", "Analyst", "Bachelor's degree with at least two years.", cum(2), ["cumulative"])
    add("B-07-R4", "Analyst", "Requires two years of experience.", plain(req=2), ["plain"])
    add("B-07-R5", "Analyst", "Five years of relevant experience required.", plain(req=5), ["plain"])
    add("B-07-P1", "Analyst", "Bonus points for two years of experience.", plain(pref=2), ["preferred"])
    add("B-07-P2", "Analyst", "A year in a customer-facing role is a plus.", plain(pref=1), ["preferred", "a_year"])
    add("B-07-P3", "Analyst", "We'd love to see two or more years.", plain(pref=2), ["preferred"])
    add("B-07-P4", "Analyst", "One year would be beneficial.", plain(pref=1), ["preferred"])
    add("B-07-P5", "Analyst", "Experience is desirable.", plain(targeted="no_unconditional_years"), ["preferred", "no_years"])
    add("B-07-P6", "Analyst", "Previous internship experience preferred.", plain(targeted="no_unconditional_years"),
        ["preferred", "internship"])
    add("B-07-O1", "Analyst", "No prior experience is necessary.", plain(optional=True, targeted="no_unconditional_years"), ["optional"])
    add("B-07-O2", "Analyst", "Experience is helpful but not required.", plain(optional=True, targeted="no_unconditional_years"),
        ["optional"])
    add("B-07-O3", "Analyst", "Training is provided.", plain(optional=True, targeted="no_unconditional_years"), ["optional"])
    add("B-07-O4", "Analyst", "Previous experience is optional.", plain(optional=True, targeted="no_unconditional_years"), ["optional"])
    add("B-07-O5", "Analyst", ["Training is provided.", "Requires two years of experience."], plain(req=2),
        ["optional", "training_not_waiver"])
    add("B-08-1", "Analyst", "With 50 years in business.", plain(targeted="no_unconditional_years"), ["ownership", "organisation"])
    add("B-08-2", "Analyst", "Our team has 30 years of combined experience.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("B-08-3", "Analyst", "Learn from veterans with 15 years of experience.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("B-08-4", "Analyst", "Work alongside specialists who bring 20 years.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("B-08-5", "Analyst", "Our senior developers average ten years.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("B-08-6", "Analyst", "An established employer operating for 25 years.", plain(targeted="no_unconditional_years"),
        ["ownership", "organisation"])
    add("B-08-7", "Analyst", "Report to an experienced manager with 12 years.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("B-08-8", "Analyst", ["Join a company with 50 years in business.", "Applicants must have two years of experience."],
        plain(req=2), ["ownership", "organisation", "mixed"])
    add("B-08-9", "Analyst", ["A degree or three years of experience is acceptable.", "Learn from veterans with fifteen years."],
        alt(["any"], [3]), ["alternative", "ownership", "mixed"])
    # The 20 exposed Phase 4D.2.1 held-out misses, their original text and labels (never fresh validation).
    exposed = json.loads((DATASET / "qualification_phase4d21_heldout.json").read_text(encoding="utf-8"))
    misses = ("QH009", "QH010", "QH014", "QH016", "QH018", "QH019", "QH020", "QH021", "QH022", "QH023",
              "QH033", "QH036", "QH037", "QH041", "QH043", "QH046", "QH049", "QH050", "QH053", "QH061")
    for case in exposed["cases"]:
        if case["id"] in misses:
            e = dict(case["expected"])
            e.setdefault("conditional", "substitution" in case["kinds"] or "question" in case["kinds"])
            c.append(dict(case, id=f"X-{case['id']}", area="regression", expected=e,
                          kinds=sorted(set(case["kinds"]) | {"phase4d21_heldout_exposed"})))
    return c


# ================================================================ applicants (end to end)

def _same_family(a, b):
    a, b = a.lower(), b.lower()
    return a == b or a in b or b in a or any(a in fam and b in fam for fam in FAMILIES)


def degree_option(level, fields, edu, post):
    """Policy section 5 (M1): met / not_met / unknown for one education option."""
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
    if fields:
        if not edu.get("field"):
            return "unknown"
        if not any(_same_family(edu["field"], f) for f in fields):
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
            results.append(degree_option(option["degree"], post["fields"], edu, post))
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
        parts = [degree_option(post["degree"], post["fields"], edu, post), years_option(post["req_years"], exp)]
    elif structure == "nested":
        inner = alternative_label(post, edu, exp)
        parts = [years_option(post["req_years"], exp),
                 {"met": "met", "not_met": "not_met"}.get(inner["outcome"], "unknown")]
        if all(p == "met" for p in parts):
            return {"outcome": "met", "path": inner["path"]}
    else:
        return alternative_label(post, edu, exp)
    if "not_met" in parts:
        return {"outcome": "not_met", "path": None}
    return {"outcome": "met" if all(p == "met" for p in parts) else "needs_information", "path": None}


def _candidate(cid, kind, post, edu_line, edu, roles, exp, skills, note):
    sections = [{"heading": f"Synthetic Candidate {cid}", "lines": [post["role"]]}]
    if edu_line:
        sections.append({"heading": "Education", "lines": [edu_line]})
    if roles:
        sections.append({"heading": "Experience", "lines": roles})
    sections.append({"heading": "Skills", "lines": [", ".join(skills)]})
    return {
        "id": cid, "kind": kind, "facts": {"education": edu, "experience": exp, "note": note},
        "resume_sections": sections,
        "profile": {"headline": post["role"], "career_goal": "", "education": "", "expected_graduation": "",
                    "skills": list(skills), "experience": [], "projects": [], "certifications": [], "languages": ["English"],
                    "preferred_job_titles": [], "employment_types": ["Internship" if post.get("intern") else "Full-time"],
                    "experience_level": "", "preferred_locations": [], "work_arrangements": [], "preferred_industries": [],
                    "preferred_technologies": [], "excluded_keywords": [], "career_areas": [], "preference_modes": {}},
    }


DATES = {
    "dev": {"done": "Aug 2016 - May 2020", "going": "Aug 2024 - May 2028 (expected)", "long": "Feb 2019 - Jan 2025",
            "short": "Jun 2025 - Nov 2025", "year": "2017 - 2023",
            "hs": "High School Diploma, Example North High School, 2015"},
    "heldout": {"done": "Sep 2015 - Jun 2019", "going": "Sep 2025 - Jun 2029 (expected)", "long": "Apr 2018 - Mar 2024",
                "short": "Mar 2025 - Aug 2025", "year": "2016 - 2022",
                "hs": "High School Diploma, Example Harbor High School, 2014"},
}


def candidates_for(post, prefix, split):
    """The ten candidate kinds of the Phase 4D.2.1 brief, for one posting structure."""
    d = DATES[split]
    f, role, other, transfer = post["field"], post["role"], post["unrelated_field"], post["transfer_role"]
    deg, level, skills = post["degree_line"], post["candidate_level"], post["skills"]
    long_m, short_m = 72, 6
    complete = {"verified_months": 0, "complete": True, "thin": False}
    out = []

    def c(n, kind, edu_line, edu, roles, exp, note):
        out.append(_candidate(f"{prefix}-{n:02d}", kind, post, edu_line, edu, roles, exp, skills, note))

    done_line = deg.format(field=f, dates=d["done"])
    work = [f"{role}, Example Works, {d['long']}", f"- {post['duty']}"]
    short = [f"{role}, Example Works, {d['short']}", f"- {post['duty']}"]
    c(1, "degree_no_experience", done_line, {"level": level, "field": f, "status": "completed"}, [], dict(complete),
      "qualifying degree, no work history")
    c(2, "experience_no_degree", d["hs"], {"level": "high_school", "field": None, "status": "completed"}, work,
      {"verified_months": long_m, "complete": True, "thin": False}, "six years of comparable experience, high school only")
    c(3, "both", done_line, {"level": level, "field": f, "status": "completed"}, work,
      {"verified_months": long_m, "complete": True, "thin": False}, "degree and experience")
    c(4, "neither_complete", d["hs"], {"level": "high_school", "field": None, "status": "completed"}, short,
      {"verified_months": short_m, "complete": True, "thin": False}, "high school and six months, all dates exact")
    c(5, "incomplete_education", None, None, short, {"verified_months": short_m, "complete": True, "thin": False},
      "no education given; six months of experience")
    c(6, "incomplete_employment", d["hs"], {"level": "high_school", "field": None, "status": "completed"},
      [f"{role}, Example Works, {d['year']}", f"- {post['duty']}"], {"verified_months": 0, "complete": False, "thin": False},
      "a role with years only (no months)")
    c(7, "degree_in_progress", deg.format(field=f, dates=d["going"]), {"level": level, "field": f, "status": "in_progress"}, [],
      dict(complete), "degree expected in the future, no work history")
    c(8, "different_discipline", deg.format(field=other, dates=d["done"]), {"level": level, "field": other, "status": "completed"},
      [], dict(complete), "degree in an unrelated field, no work history")
    c(9, "transferable", d["hs"], {"level": "high_school", "field": None, "status": "completed"},
      [f"{transfer[0]}, Example Partners, {d['long']}", f"- {transfer[1]}"],
      {"verified_months": 0, "complete": False, "thin": False}, "a role in another area that used the posting's skills")
    c(10, "insufficient_duration", deg.format(field=other, dates=d["done"]), {"level": level, "field": other, "status": "completed"},
      short, {"verified_months": short_m, "complete": True, "thin": False}, "unrelated degree and six months of experience")
    return out


OUTCOME_TEXT = {
    ("met", "degree"): "Met through your qualifying degree.",
    ("met", "experience"): "Met through your comparable experience.",
    ("met", "combined"): "Met through your degree and experience together.",
    ("not_met", None): "Your profile does not show either qualification path.",
    ("needs_information", None): "More information is needed to verify either qualification path.",
}


def e2e_cases(posts, split):
    cases = []
    for post in posts:
        job = {"id": post["id"], "title": post["title"], "company": f"Example {post['title']} Co", "location": "Baltimore, MD",
               "source": "Synthetic", "job_url": f"https://jobs.example.com/{post['id'].lower()}",
               "description": "\n".join(post["lines"]), "search_details": {"created": "2026-11-20"}}
        structure = {k: post.get(k) for k in ("structure", "paths", "req_years", "degree", "fields", "intern", "completed_required",
                                              "enrollment_ok")}
        for cand in candidates_for(post, post["id"], split):
            label = applicant_label(post, cand["facts"]["education"], cand["facts"]["experience"])
            if post["structure"] in ("alternative", "nested") or (post["structure"] == "unclear"):
                text = OUTCOME_TEXT.get((label["outcome"], label["path"])) if post["structure"] == "alternative" else None
            else:
                text = None
            cases.append({"id": cand["id"], "job": job, "candidate": cand, "expected": dict(label, outcome_text=text),
                          "structure": structure})
    return cases


BS = "B.S. {field}, Example State University, {dates}"
BA = "B.A. {field}, Example State University, {dates}"
AS = "Associate of Science in {field}, Example Community College, {dates}"
MS = "M.S. {field}, Example State University, {dates}"
PHD = "Ph.D. {field}, Example State University, {dates}"


def e2e(eid, title, requirement, paths=None, *, structure="alternative", field, unrelated, degree_line=BS, level="bachelor",
        skills, duty, transfer, fields=None, req_years=None, degree=None, intern=False, completed_required=False,
        enrollment_ok=False, role=None, extra=()):
    lines = ["Requirements:", *(requirement if isinstance(requirement, list) else [f"- {requirement}"]),
             *[f"- {s}" for s in skills], *extra]
    return {"id": eid, "title": title, "role": role or title, "structure": structure, "lines": lines,
            "paths": [[_option(t) for t in p] for p in (paths or [])], "req_years": req_years, "degree": degree,
            "fields": [x.lower() for x in (fields if fields is not None else [field])], "field": field, "unrelated_field": unrelated,
            "degree_line": degree_line, "candidate_level": level, "skills": skills, "duty": duty, "transfer_role": transfer,
            "intern": intern, "completed_required": completed_required, "enrollment_ok": enrollment_ok}


def dev_e2e_posts():
    return [
        e2e("ED01", "Network Analyst", "Associate degree in Information Technology or 3 years of network administration experience.",
            [["associate"], [3]], field="Information Technology", unrelated="Music", degree_line=AS, level="associate",
            skills=["Cisco", "VPN", "Firewalls"], duty="Configured Cisco switches, VPN tunnels and firewalls",
            transfer=("Retail Associate", "Set up Cisco routers and VPN access for the store")),
        e2e("ED02", "Bookkeeper", "Bachelor's in Accounting; alternatively, four years of bookkeeping experience.",
            [["bachelor"], [4]], field="Accounting", unrelated="Theatre", skills=["QuickBooks", "Excel", "Payroll"],
            duty="Kept QuickBooks books and Excel ledgers", transfer=("Office Assistant", "Ran payroll and QuickBooks entries")),
        e2e("ED03", "Data Analyst", "MS in Statistics, or a bachelor's degree in Statistics with two years of data analysis experience.",
            [["master"], ["bachelor", 2]], field="Statistics", unrelated="Art History", skills=["SQL", "R", "Tableau"],
            duty="Built SQL and R reports with Tableau dashboards", transfer=("Lab Assistant", "Wrote R scripts and SQL queries")),
        e2e("ED04", "Support Specialist", "Four years of help desk experience may substitute for the degree.",
            [["bachelor"], [4]], field="Information Systems", unrelated="Dance",
            extra=["Bachelor's degree in Information Systems."], skills=["Windows", "Active Directory", "Ticketing"],
            duty="Resolved Windows and Active Directory tickets", transfer=("Bank Teller", "Managed Windows accounts and ticketing")),
        e2e("ED05", "Operations Analyst", "Applicants without a degree need five years of operations experience.",
            [["any"], [5]], fields=[], field="Business Administration", unrelated="Music",
            skills=["Excel", "Scheduling", "Process improvement"], duty="Improved scheduling processes with Excel models",
            transfer=("Restaurant Shift Lead", "Built Excel schedules and led process improvement")),
        e2e("ED06", "Marketing Coordinator", "A degree in Marketing or comparable professional experience.",
            [["any"], ["equivalent"]], field="Marketing", unrelated="Chemistry", degree_line=BA,
            skills=["SEO", "Google Analytics", "Copywriting"], duty="Ran SEO campaigns and Google Analytics reports",
            transfer=("Sales Associate", "Wrote product copy and tracked Google Analytics")),
        e2e("ED07", "Software Developer",
            "A master's degree in Computer Science and one year of experience, or a bachelor's degree in Computer Science and three years of software development experience.",
            [["master", 1], ["bachelor", 3]], field="Computer Science", unrelated="History", skills=["Python", "JavaScript", "Git"],
            duty="Built Python services and JavaScript front ends", transfer=("Lab Technician", "Wrote Python and JavaScript tools")),
        e2e("ED08", "Staff Accountant", "Bachelor's degree in Accounting and 2 years of accounting experience.",
            structure="cumulative", req_years=2, degree="bachelor", field="Accounting", unrelated="Theatre",
            skills=["GAAP", "Reconciliations", "QuickBooks"], duty="Prepared GAAP reconciliations in QuickBooks",
            transfer=("Office Assistant", "Kept QuickBooks records and reconciliations")),
        e2e("ED09", "Lab Technician", "An associate degree in Biology (or two years of laboratory experience).",
            [["associate"], [2]], field="Biology", unrelated="Economics", degree_line=AS, level="associate",
            skills=["PCR", "Pipetting", "Sample prep"], duty="Ran PCR and sample prep in the lab",
            transfer=("Kitchen Assistant", "Measured samples with pipetting and prep routines")),
        e2e("ED10", "Field Service Technician", "Non-degreed applicants need four years of field service experience.",
            [["any"], [4]], fields=[], field="Mechanical Engineering", unrelated="Music",
            skills=["Diagnostics", "Hydraulics", "Preventive maintenance"], duty="Ran diagnostics and hydraulics repairs",
            transfer=("Farm Hand", "Did preventive maintenance and hydraulics checks on equipment")),
        e2e("ED11", "Compliance Officer", "Bachelor's degree and/or 3 years of compliance experience.",
            structure="unclear", field="Finance", unrelated="Theatre", skills=["AML", "KYC", "Audit"],
            duty="Ran AML and KYC reviews", transfer=("Bank Teller", "Checked KYC documents and AML flags")),
        e2e("ED12", "Engineering Intern", "Completed bachelor's degree in Mechanical Engineering or 1 year of engineering experience.",
            [["bachelor"], [1]], field="Mechanical Engineering", unrelated="Music", skills=["CAD", "SolidWorks", "GD&T"],
            duty="Drew parts in SolidWorks CAD with GD&T", transfer=("Machinist", "Read GD&T drawings and CAD files"),
            intern=True, completed_required=True, role="Engineering Intern"),
        e2e("ED13", "IT Intern", "Associate degree in Information Technology or 1 year of help desk experience.",
            [["associate"], [1]], field="Information Technology", unrelated="Music", degree_line=AS, level="associate",
            skills=["Windows", "Networking", "Ticketing"], duty="Answered Windows and networking tickets",
            transfer=("Cashier", "Fixed Windows registers and logged tickets"), intern=True, role="IT Intern"),
        e2e("ED14", "Research Assistant", "A PhD in Biology, or a master's degree in Biology with three years of research experience.",
            [["phd"], ["master", 3]], field="Biology", unrelated="History", degree_line=MS, level="master",
            skills=["Cell culture", "Microscopy", "Statistics"], duty="Ran cell culture and microscopy studies",
            transfer=("Veterinary Assistant", "Prepared microscopy slides and cell culture media")),
        e2e("ED15", "Payroll Analyst", "Two years of payroll experience, plus a bachelor's degree or equivalent experience.",
            [["bachelor"], ["equivalent"]], structure="nested", req_years=2, field="Accounting", unrelated="Music",
            skills=["ADP", "Payroll", "Excel"], duty="Ran ADP payroll and Excel audits",
            transfer=("Office Manager", "Processed ADP payroll and Excel timesheets")),
        e2e("ED16", "HR Generalist", "If you do not hold a degree, we require three years of human resources experience.",
            [["any"], [3]], fields=[], field="Human Resources", unrelated="Physics", skills=["Onboarding", "HRIS", "Benefits"],
            duty="Ran onboarding and benefits in the HRIS", transfer=("Receptionist", "Entered onboarding data into the HRIS")),
        e2e("ED17", "Sales Engineer", "An MBA or six years of technical sales experience.", [["master"], [6]], field="Business Administration",
            unrelated="Art", degree_line=MS, level="master", fields=[], skills=["CRM", "Demos", "Proposals"],
            duty="Ran CRM pipelines, demos and proposals", transfer=("Teacher", "Gave demos and wrote proposals for the school")),
        e2e("ED18", "Junior Developer", ["Qualifications (any one of the following):", "- Bachelor's degree in Computer Science",
                                         "- Associate degree in Computer Science and 2 years of programming experience",
                                         "- 4 years of programming experience"],
            [["bachelor"], ["associate", 2], [4]], field="Computer Science", unrelated="History", skills=["Java", "SQL", "Git"],
            duty="Built Java and SQL features in Git", transfer=("Data Entry Clerk", "Wrote SQL queries and Java macros")),
        e2e("ED19", "Paralegal", ["Requirements:", "- A paralegal degree, or", "- 3 years of paralegal experience"],
            [["any"], [3]], fields=[], field="Paralegal Studies", unrelated="Chemistry", degree_line=AS, level="associate",
            skills=["Legal research", "Drafting", "E-filing"], duty="Did legal research, drafting and e-filing",
            transfer=("Office Clerk", "Handled e-filing and drafting for a law office")),
        e2e("ED20", "Statistician II", "A degree in Statistics with two years or four years of experience.",
            structure="unclear", field="Statistics", unrelated="Music", skills=["SAS", "R", "Modeling"],
            duty="Built SAS and R models", transfer=("Analyst", "Wrote SAS reports")),
        e2e("ED21", "Quality Technician", "A bachelor's degree is preferred; however, three years of quality control experience will be accepted in its place.",
            [["bachelor"], [3]], field="Industrial Engineering", unrelated="Music", fields=[],
            skills=["Inspection", "SPC", "Calipers"], duty="Ran SPC inspections with calipers",
            transfer=("Assembler", "Checked parts with calipers and SPC charts")),
        e2e("ED22", "Clinical Analyst", "Bachelor's degree in Nursing or Health Sciences, or 5 years of clinical informatics experience.",
            [["bachelor"], [5]], fields=["Nursing", "Health Sciences"], field="Nursing", unrelated="Music",
            skills=["Epic", "HL7", "Workflows"], duty="Built Epic workflows and HL7 interfaces",
            transfer=("Medical Receptionist", "Scheduled in Epic and mapped HL7 workflows")),
        e2e("ED23", "Data Intern", "A degree in Data Science (currently enrolled students welcome) or 1 year of data experience.",
            [["any"], [1]], field="Data Science", unrelated="Music", skills=["Python", "Pandas", "SQL"],
            duty="Cleaned data with Python, Pandas and SQL", transfer=("Barista", "Tracked sales in SQL and Python"),
            intern=True, enrollment_ok=True, role="Data Intern"),
        e2e("ED24", "Accounts Manager", "Bachelor's degree with at least five years of account management experience.",
            structure="cumulative", req_years=5, degree="bachelor", field="Business Administration", unrelated="Physics", fields=[],
            skills=["Negotiation", "CRM", "Forecasting"], duty="Managed CRM accounts and forecasting",
            transfer=("Teacher", "Negotiated budgets and forecasting")),
        e2e("ED25", "Electrician", "A two-year degree in Electrical Technology or 4 years of electrical work.",
            [["associate"], [4]], field="Electrical Technology", unrelated="Theatre", degree_line=AS, level="associate",
            skills=["Wiring", "NEC", "Conduit"], duty="Ran conduit and wiring to NEC code",
            transfer=("Handyman", "Did wiring and conduit work to NEC code")),
        e2e("ED26", "Policy Researcher", "Candidates who lack a master's degree need six years of policy research experience.",
            [["master"], [6]], field="Public Policy", unrelated="Dance", degree_line=MS, level="master", fields=[],
            skills=["Policy analysis", "Stata", "Writing"], duty="Wrote policy analysis with Stata",
            transfer=("Journalist", "Wrote policy analysis pieces")),
        e2e("ED27", "Security Analyst", "Three years of SOC experience, plus either a degree in Cybersecurity or two years of additional security experience.",
            [["any"], [2]], structure="nested", req_years=3, field="Cybersecurity", unrelated="Music",
            skills=["SIEM", "Incident response", "Splunk"], duty="Ran SIEM triage and incident response in Splunk",
            transfer=("IT Support", "Watched Splunk alerts and SIEM tickets")),
        e2e("ED28", "Technical Writer", "A BA in English or Communications, or three years of technical writing experience.",
            [["bachelor"], [3]], fields=["English", "Communications"], field="English", unrelated="Chemistry", degree_line=BA,
            skills=["Documentation", "Markdown", "Style guides"], duty="Wrote documentation in Markdown to style guides",
            transfer=("Teacher", "Wrote style guides and documentation for the school")),
        e2e("ED29", "Logistics Planner", "We welcome graduates with a bachelor's degree or planners with four years of logistics experience.",
            [["bachelor"], [4]], field="Supply Chain Management", unrelated="Music", fields=[],
            skills=["SAP", "Forecasting", "Routing"], duty="Planned routing and forecasting in SAP",
            transfer=("Warehouse Clerk", "Entered routing in SAP")),
        e2e("ED30", "Dental Office Manager", "Four years of dental office experience will be considered in lieu of a degree.",
            [["any"], [4]], fields=[], field="Health Administration", unrelated="Physics",
            skills=["Dentrix", "Billing", "Scheduling"], duty="Ran Dentrix billing and scheduling",
            transfer=("Retail Manager", "Ran billing and scheduling for the store")),
    ]


def write(name, cases, split):
    data = {"labels_version": LABELS_VERSION, "split": split, "policy": POLICY, "cases": cases}
    (DATASET / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{name}: {len(cases)} cases")


def main():
    write("qualification_phase4d22_dev.json", dev_postings(), "dev")
    write("qualification_phase4d22_regression.json", regression_postings(), "regression")
    write("qualification_phase4d22_e2e_dev.json", e2e_cases(dev_e2e_posts(), "dev"), "dev")


if __name__ == "__main__":
    main()
