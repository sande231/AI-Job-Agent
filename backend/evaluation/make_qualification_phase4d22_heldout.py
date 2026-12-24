"""
Phase 4D.2.2: writes the FRESH HELD-OUT qualification sets (labels 4d22.1,
ground_truth/phase4d22_qualification_policy.md): postings and the end-to-end
applicant set. Run once, before any reader or matching rule of Phase 4D.2.2
changes; the files are committed and pinned.

    venv/bin/python -m evaluation.make_qualification_phase4d22_heldout

Only evaluation/phase4d22_qualification.py --heldout-once and
--heldout-original read the files this writes. No development script or
exploratory tool imports this module. It is written in sentence frames and
vocabulary that the development set does not use; a test checks that no
development or regression posting shares an 8-word sequence with these.
"""

from evaluation.make_qualification_phase4d22 import (AS, BA, BS, MS, alt, cum, e2e, e2e_cases, nested, plain, posting, unclear,
                                                     write)

HOLD_ABOUT = ["Company snapshot: we run community programs across the region.", "Package: retirement matching and tuition support."]


def heldout_postings():
    c = []
    n = iter(range(1, 300))

    def add(title, text, label, kinds):
        lines = text if isinstance(text, list) else [text]
        c.append(posting(f"QX{next(n):03d}", "heldout", title, [HOLD_ABOUT[0], *lines, HOLD_ABOUT[1]], label, kinds))

    # ---- clear alternatives
    add("Medical Coder", "Education: Associate degree in Health Information Management OR 2 years of medical coding experience.",
        alt(["associate"], [2]), ["alternative", "or"])
    add("Firmware Engineer", "Bachelor of Science in Computer Engineering or 4 years of embedded systems work.", alt(["bachelor"], [4]),
        ["alternative", "or", "degree_name"])
    add("Brand Strategist", "The successful applicant will have a university degree or 5 years' professional experience in marketing.",
        alt(["any"], [5]), ["alternative", "or", "possessive"])
    add("Epidemiologist", "Minimum qualifications: master's in Public Health or six years of epidemiology experience.",
        alt(["master"], [6]), ["alternative", "or"])
    add("Clinical Researcher", "Essential: a doctorate in Psychology or ten years of clinical research.", alt(["phd"], [10]),
        ["alternative", "or"])
    add("Pharmacy Technician", "What you'll need: an associate's degree or 12 months of pharmacy technician experience.",
        alt(["associate"], [1]), ["alternative", "or", "months"])
    add("GIS Analyst", "Candidates should hold either an undergraduate degree in Geography or 3 years of GIS mapping experience.",
        alt(["bachelor"], [3]), ["alternative", "either"])
    add("Lab Aide", "Either: a B.S. in Biology, or two years working in a research lab.", alt(["bachelor"], [2]),
        ["alternative", "either"])
    add("Credit Analyst",
        "Applicants are expected to hold a bachelor's degree in Economics; alternatively, five years in financial services will be considered.",
        alt(["bachelor"], [5]), ["alternative", "alternatively"])
    add("Applied Physicist", ["A Ph.D. in Physics is ideal.", "Alternatively, an M.S. with four years of applied research experience."],
        alt(["phd"], ["master", 4]), ["alternative", "alternatively", "adjacent_sentences", "combined_path"])
    add("Program Director", "Master's degree, or alternatively 8 years of progressively responsible experience.", alt(["master"], [8]),
        ["alternative", "alternatively"])
    add("Inventory Analyst", "Equivalent experience of four years is accepted in lieu of the bachelor's degree.",
        alt(["bachelor"], [4], conditional=True), ["alternative", "substitution", "in_lieu"])
    add("Team Supervisor", "In place of a college degree, we accept three years of supervisory experience.",
        alt(["any"], [3], conditional=True), ["alternative", "substitution", "in_place"])
    add("Plant Coordinator", "Six years of operations experience may be considered instead of a degree.",
        alt(["any"], [6], conditional=True), ["alternative", "substitution", "instead"])
    add("Learning Aide", "Two years of paid tutoring can be accepted in place of an associate degree.",
        alt(["associate"], [2], conditional=True), ["alternative", "substitution", "in_place"])
    add("QC Inspector", "We accept 4 years of quality control work instead of the B.S. requirement.",
        alt(["bachelor"], [4], conditional=True), ["alternative", "substitution", "instead"])
    add("Respiratory Therapist", ["Associate degree in Respiratory Therapy.",
                                  "Three years of respiratory care experience may be substituted for the degree."],
        alt(["associate"], [3], conditional=True), ["alternative", "substitution", "adjacent_sentences"])
    add("Budget Analyst", "Bachelor's degree preferred; five years of experience may substitute.", alt(["bachelor"], [5], conditional=True),
        ["alternative", "substitution", "bare_substitute"])
    add("Planning Director", "A master's degree is required, though seven years of experience can be substituted.",
        alt(["master"], [7], conditional=True), ["alternative", "substitution", "though"])
    add("Estimator", "Up to four years of relevant experience may be substituted for the required bachelor's degree.",
        alt(["bachelor"], [4], conditional=True), ["alternative", "substitution", "up_to"])
    add("Maintenance Planner", "A college degree is preferred, but four years of work in the trades will replace it.",
        alt(["any"], [4], conditional=True), ["alternative", "replace", "pronoun"])
    add("Veterinary Assistant", "Three years of veterinary assistant experience satisfies the education requirement.",
        alt(["any"], [3], conditional=True), ["alternative", "satisfy"])
    add("Construction Manager", "Those with five years of construction management experience qualify even without a degree.",
        alt(["any"], [5], conditional=True), ["alternative", "qualify", "condition"])
    add("Systems Support", "An associate degree is needed; two years of documented IT support may also meet this requirement.",
        alt(["associate"], [2], conditional=True), ["alternative", "meet", "pronoun"])
    add("Process Engineer", "Where no degree is held, a minimum of six years of relevant experience is required.",
        alt(["any"], [6], conditional=True), ["alternative", "condition"])
    add("Retail Trainer", "People without a college degree are welcome if they have four years of retail experience.",
        alt(["any"], [4], conditional=True), ["alternative", "condition"])
    add("Controls Engineer", "In the absence of a bachelor's degree, applicants must show five years of engineering experience.",
        alt(["bachelor"], [5], conditional=True), ["alternative", "condition"])
    add("Inside Sales Rep", "No college degree? No problem — three years of sales experience works too.",
        alt(["any"], [3], conditional=True), ["alternative", "condition", "question"])
    add("Field Service Lead", "Lacking a degree, candidates need seven years of field service experience.",
        alt(["any"], [7], conditional=True), ["alternative", "condition"])
    add("Support Associate", "If you never finished a degree, two years of hands-on customer support will do.",
        alt(["any"], [2], conditional=True), ["alternative", "condition"])
    add("Art Director", ["Ideally you have a degree in Design.", "However, three years of agency experience is equally acceptable."],
        alt(["any"], [3], conditional=True), ["alternative", "however", "adjacent_sentences"])
    add("Safety Engineer", "A bachelor's degree is required; however, applicants with six years of directly related experience may be considered.",
        alt(["bachelor"], [6], conditional=True), ["alternative", "however"])
    add("Payroll Clerk", "Applicants need an associate degree in Accounting (alternatively, three years of payroll experience).",
        alt(["associate"], [3]), ["alternative", "parentheses", "alternatively"])
    add("Logistics Analyst II", "Four years of related work (or a bachelor's degree) is expected.", alt([4], ["bachelor"]),
        ["alternative", "parentheses", "years_first"])
    add("Front Office Manager", ["We ask for a degree in Hospitality.", "Candidates with five years of hotel experience can apply instead."],
        alt(["any"], [5], conditional=True), ["alternative", "adjacent_sentences", "instead"])
    add("Care Coordinator", ["Holds a degree in Nursing.", "Or: three years as a licensed practical nurse."], alt(["any"], [3]),
        ["alternative", "adjacent_sentences", "leading_or"])
    add("Buyer", ["Must have:", "- A bachelor's degree in Supply Chain Management", "- or 5 years of procurement experience",
                  "- SAP experience"], alt(["bachelor"], [5]), ["alternative", "bullets"])
    add("Repair Technician II", ["Requirements", "- Associate degree in Electronics or", "- three years of electronics repair experience"],
        alt(["associate"], [3]), ["alternative", "bullets"])
    add("Librarian", ["You qualify with one of these:", "- A master's degree in Library Science",
                      "- A bachelor's degree plus 3 years of library experience", "- 7 years of library experience"],
        alt(["master"], ["bachelor", 3], [7]), ["alternative", "bullets", "enumeration", "three_paths"])
    add("Research Fellow",
        "Accepted backgrounds: a PhD; a master's qualification plus 2 years' work; or a bachelor's degree combined with five years of experience.",
        alt(["phd"], ["master", 2], ["bachelor", 5]), ["alternative", "enumeration", "three_paths"])
    add("Operations Associate", "Any one of: a BA or BS, an associate degree with 2 years of experience, or four years working in operations.",
        alt(["bachelor"], ["associate", 2], [4]), ["alternative", "enumeration", "three_paths", "abbreviation"])
    add("Loan Officer", "An MBA and three years in banking, or a bachelor's degree and seven years in banking.",
        alt(["master", 3], ["bachelor", 7]), ["alternative", "combined_path", "mba"])
    add("Admin Assistant", "Associate degree combined with one year of experience, or two years of experience alone.",
        alt(["associate", 1], [2]), ["alternative", "combined_path"])
    add("Program Analyst", "Bachelor's degree plus 2 years, or master's degree plus 1 year, of relevant experience.",
        alt(["bachelor", 2], ["master", 1]), ["alternative", "combined_path", "distributive"])
    add("Lead Scientist",
        "A doctorate, a master's degree and 3 years in research roles, or a bachelor's degree and 6 years in research roles.",
        alt(["phd"], ["master", 3], ["bachelor", 6]), ["alternative", "combined_path", "three_paths"])
    add("Hotel Manager", "A degree in Hospitality Management or equivalent industry experience.", alt(["any"], ["equivalent"]),
        ["alternative", "equivalent"])
    add("Program Officer", "Bachelor's degree or any equivalent combination of education and experience.",
        alt(["bachelor"], ["combination"]), ["alternative", "combination"])
    add("Admissions Counselor", "An associate degree or comparable experience.", alt(["associate"], ["equivalent"]),
        ["alternative", "equivalent"])
    add("Clinical Supervisor", "We are open to graduates with a master's degree or practitioners with eight years of experience.",
        alt(["master"], [8]), ["alternative", "people_words"])
    add("Tax Preparer", "Degree holders or candidates with three years of tax preparation experience may apply.", alt(["any"], [3]),
        ["alternative", "people_words"])
    add("Finance Manager", "An MBA, or seven years managing budgets above $1M.", alt(["master"], [7]), ["alternative", "mba"])
    add("Security Coordinator", "A four-year degree in any field or four years of military service.", alt(["bachelor"], [4]),
        ["alternative", "four_year_degree"])
    add("Childcare Lead", "An associate's or bachelor's degree, or three years spent working in childcare.", alt(["associate"], [3]),
        ["alternative", "education_choice"])
    add("Copywriter", "Bachelor of Arts in English or 3 years of copywriting experience.", alt(["bachelor"], [3]),
        ["alternative", "degree_name"])
    add("Account Coordinator", "Equivalent experience may substitute for the degree.", alt(["any"], ["equivalent"], conditional=True),
        ["alternative", "substitution", "equivalent"])
    add("Lab Assistant", "Join specialists with 30 years of combined experience; a degree or 3 years of lab experience is required.",
        alt(["any"], [3]), ["alternative", "ownership", "mixed"])

    # ---- nested
    add("Payroll Lead", "Four years of payroll experience, plus an associate degree or two more years of experience.",
        nested(4, ["associate"], [2]), ["nested"])
    add("Java Engineer",
        "Three years of Java development; in addition, either a bachelor's degree in Computer Science or two years of further experience.",
        nested(3, ["bachelor"], [2]), ["nested", "clause"])
    add("CNC Machinist", "Requires 2 years of CNC operation, as well as a technical degree or one year of machining experience.",
        nested(2, ["any"], [1]), ["nested"])
    add("Lab Manager", ["At least five years of lab work.", "Additionally, a master's degree or three years of supervisory experience."],
        nested(5, ["master"], [3]), ["nested", "adjacent_sentences"])

    # ---- cumulative
    add("Site Engineer", "A bachelor's degree in Civil Engineering together with four years of site experience is required.", cum(4),
        ["cumulative"])
    add("Clinical Social Worker", "Master's degree in Social Work and at least two years of post-graduate experience.", cum(2),
        ["cumulative"])
    add("Dental Assistant", "Associate degree; also 3 years of dental assisting experience.", cum(3), ["cumulative", "clause"])
    add("Staff Nurse", "BSN plus 1 year of acute care experience.", cum(1), ["cumulative", "abbreviation"])
    add("Sales Director", "You will need a degree and a minimum of five years in sales leadership.", cum(5), ["cumulative"])
    add("Procurement Lead", "Bachelor's degree, with 3+ years of experience in procurement.", cum(3), ["cumulative"])
    add("Treasury Analyst", "A degree in Finance as well as six years of treasury experience.", cum(6), ["cumulative"])
    add("Management Consultant", "The role requires an MBA and four years of consulting experience.", cum(4), ["cumulative", "mba"])
    add("Postdoctoral Lead", ["Doctorate required.", "Five years of postdoctoral research also required."], cum(5),
        ["cumulative", "adjacent_sentences"])
    add("Electrical Foreman", "Associate degree with no less than two years of electrical experience.", cum(2), ["cumulative"])
    add("Policy Lead", "A graduate degree accompanied by three years of policy analysis experience.", cum(3), ["cumulative"])
    add("HR Business Partner", "Bachelor's degree or equivalent education, plus four years of HR experience.", cum(4),
        ["cumulative", "education_choice"])

    # ---- unclear
    add("Phlebotomist", "Associate degree and/or two years of experience in phlebotomy.", unclear(), ["unclear", "and_or"])
    add("QA Tester", "A degree and three years or five years of experience in software testing.", unclear(), ["unclear", "ungrouped"])
    add("Research Coordinator", "Experience may be used in place of education year for year.", unclear(), ["unclear", "year_for_year"])
    add("Editor", "BA and/or 4 years of editorial experience.", unclear(), ["unclear", "and_or", "abbreviation"])
    add("Program Aide", "A degree with experience or four years of experience.", unclear(), ["unclear", "no_number"])
    add("Office Lead", "Education and experience may be combined to meet the requirement.", unclear(), ["unclear", "no_number"])
    add("Data Steward", "MS and/or 6 years of experience in a data role.", unclear(), ["unclear", "and_or", "abbreviation"])
    add("Records Analyst", "Education may be substituted for experience at a rate of one year for one year.", unclear(),
        ["unclear", "year_for_year"])

    # ---- preferred
    add("Grant Coordinator", "Two years of grant writing experience is a big plus.", plain(pref=2), ["preferred"])
    add("Growth Associate", "Extra credit for one year of startup experience.", plain(pref=1), ["preferred"])
    add("Payments Analyst", "Experience of 3+ years in fintech is preferred but not essential.", plain(pref=3), ["preferred"])
    add("UX Researcher", "We'd be thrilled if you had four years of UX research experience.", plain(pref=4), ["preferred"])
    add("Teaching Assistant", "A year or more of classroom experience would help.", plain(pref=1), ["preferred", "a_year"])
    add("SAP Consultant", "Desirable: 5 years of experience with SAP.", plain(pref=5), ["preferred"])
    add("Interpreter", "Knowledge of Spanish is an asset, as is one year of interpreting experience.", plain(pref=1), ["preferred"])
    add("Camp Counselor", "Applicants with two years of camp counseling experience will stand out.", plain(pref=2), ["preferred"])
    add("Plumbing Helper", "Prior apprenticeship experience is valued.", plain(targeted="no_unconditional_years"),
        ["preferred", "no_years"])
    add("Lab Intern", "Three years of lab experience is advantageous.", plain(pref=3), ["preferred"])

    # ---- optional
    add("Stock Associate", "You don't need any previous experience.", plain(optional=True, targeted="no_unconditional_years"),
        ["optional"])
    add("Kitchen Helper", "Experience is not a requirement; we teach everything on the job.",
        plain(optional=True, targeted="no_unconditional_years"), ["optional"])
    add("Store Clerk", "Prior retail experience isn't necessary.", plain(optional=True, targeted="no_unconditional_years"), ["optional"])
    add("Courier", ["Paid training provided.", "At least 1 year of driving experience is required."], plain(req=1),
        ["optional", "training_not_waiver"])

    # ---- ownership
    add("Community Liaison", "We have been serving the community for 75 years.", plain(targeted="no_unconditional_years"),
        ["ownership", "organisation"])
    add("Junior Engineer", "Collaborate with engineers averaging 14 years of experience.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("Strategy Analyst", "Our leadership team brings a combined 40 years of expertise.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("Staffing Coordinator", "Founded over 35 years ago, our agency places nurses across Maryland.",
        plain(targeted="no_unconditional_years"), ["ownership", "organisation"])
    add("Sales Trainee", "Get coached by a sales director with 18 years in the industry.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])
    add("Legal Assistant", ["Partner with attorneys who have 25+ years of courtroom experience.",
                            "Applicants must have 2 years of paralegal experience."], plain(req=2), ["ownership", "other_people"])
    add("Events Assistant", "Celebrating 100 years in business this spring.", plain(targeted="no_unconditional_years"),
        ["ownership", "organisation"])
    add("Warehouse Trainee", "Supervisors here average nine years of tenure.", plain(targeted="no_unconditional_years"),
        ["ownership", "other_people"])

    # ---- plain mandatory
    add("Pastry Chef", "At least five years' experience as a pastry chef.", plain(req=5), ["plain", "possessive"])
    add("Internal Auditor", "Candidates are required to have 3 years of experience in auditing.", plain(req=3), ["plain"])
    add("Project Manager", "A minimum of eight (8) years of project management experience.", plain(req=8),
        ["plain", "two_parenthesised"])
    add("District Manager", "Six-plus years of experience managing retail stores.", plain(req=6), ["plain", "hyphenated"])
    add("Title Examiner", "Requires 2 to 4 years of experience in title insurance.", plain(req=2), ["plain", "range"])
    add("Welder", "Must bring no fewer than four years of experience as a welder.", plain(req=4), ["plain"])
    add("Clinical Manager", "Twelve years of experience leading clinical teams is mandatory.", plain(req=12), ["plain"])
    add("Account Manager", "Proven 5-year track record in B2B sales.", plain(req=5), ["plain", "hyphenated"])
    add("Contact Center Agent", "1+ year of experience in a call center environment.", plain(req=1), ["plain"])
    add("HVAC Installer", "Three years of hands-on experience with HVAC systems.", plain(req=3), ["plain"])

    # ---- not every "or"
    add("Chemist", "A degree in Chemistry or Biochemistry.", plain(), ["not_alternative", "field_or"])
    add("Android Developer", "Java or Kotlin, plus four years of mobile development experience.", plain(req=4),
        ["not_alternative", "skill_or"])
    add("Analyst Relations", "This position is hybrid or fully remote.", plain(), ["not_alternative", "arrangement"])
    add("Property Manager", "Three or four years of experience in property management.", plain(req=3), ["not_alternative", "range"])
    add("Biostatistician", "A master's or doctoral degree in Statistics.", plain(), ["not_alternative", "education_only"])
    return c


def heldout_e2e_posts():
    return [
        e2e("EH01", "Medical Coder II", "Education: Associate degree in Health Information Management OR 3 years of coding experience.",
            [["associate"], [3]], field="Health Information Management", unrelated="Music", degree_line=AS, level="associate",
            skills=["ICD-10", "CPT", "Auditing"], duty="Coded ICD-10 and CPT charts and audits",
            transfer=("Billing Clerk", "Checked CPT and ICD-10 codes on bills")),
        e2e("EH02", "Embedded Engineer", "Bachelor of Science in Electrical Engineering or 5 years of embedded systems work.",
            [["bachelor"], [5]], field="Electrical Engineering", unrelated="History", skills=["C", "RTOS", "Oscilloscopes"],
            duty="Wrote C firmware on an RTOS and debugged with oscilloscopes",
            transfer=("Electronics Hobby Club Lead", "Built C projects with oscilloscopes")),
        e2e("EH03", "Grants Manager", "In place of a college degree, we accept four years of grants management experience.",
            [["any"], [4]], fields=[], field="Public Administration", unrelated="Physics", skills=["Budgets", "Reporting", "Compliance"],
            duty="Managed grant budgets, reporting and compliance", transfer=("Office Manager", "Kept budgets and compliance reports")),
        e2e("EH04", "Research Analyst", ["You qualify with one of these:", "- A master's degree in Economics",
                                         "- A bachelor's degree in Economics plus 2 years of research experience",
                                         "- 6 years of research experience"],
            [["master"], ["bachelor", 2], [6]], field="Economics", unrelated="Dance", skills=["Stata", "Regression", "Surveys"],
            duty="Ran Stata regression analyses on surveys", transfer=("Journalist", "Analysed surveys with regression")),
        e2e("EH05", "IT Technician", "Lacking a degree, candidates need three years of desktop support experience.",
            [["any"], [3]], fields=[], field="Information Technology", unrelated="Music", skills=["Windows", "Imaging", "Printers"],
            duty="Imaged Windows laptops and fixed printers", transfer=("Library Aide", "Fixed printers and Windows kiosks")),
        e2e("EH06", "Brand Manager", "An MBA, or five years of brand management.", [["master"], [5]], fields=[],
            field="Business Administration", unrelated="Biology", degree_line=MS, level="master",
            skills=["Positioning", "Market research", "Budgets"], duty="Owned positioning, market research and budgets",
            transfer=("Store Manager", "Ran market research and budgets for the store")),
        e2e("EH07", "Clinical Educator", ["A Ph.D. in Nursing is ideal.", "Alternatively, an M.S. in Nursing with three years of teaching experience."],
            [["phd"], ["master", 3]], field="Nursing", unrelated="Music", degree_line=MS, level="master",
            skills=["Curriculum", "Simulation", "Assessment"], duty="Built curriculum, simulation labs and assessment",
            transfer=("Corporate Trainer", "Designed curriculum and assessment")),
        e2e("EH08", "Facilities Supervisor", "A four-year degree or five years of facilities experience.", [["bachelor"], [5]], fields=[],
            field="Facilities Management", unrelated="Poetry", skills=["Maintenance", "Vendors", "Safety"],
            duty="Ran maintenance, vendors and safety programs", transfer=("Hotel Clerk", "Coordinated vendors and safety checks")),
        e2e("EH09", "Respiratory Care Lead", ["Associate degree in Respiratory Therapy.",
                                              "Four years of respiratory care experience may be substituted for the degree."],
            [["associate"], [4]], field="Respiratory Therapy", unrelated="Theatre", degree_line=AS, level="associate",
            skills=["Ventilators", "ABG", "Charting"], duty="Managed ventilators, ABG draws and charting",
            transfer=("EMT", "Ran ABG checks and charting on calls")),
        e2e("EH10", "Payroll Supervisor", "Associate degree combined with two years of experience, or five years of payroll experience alone.",
            [["associate", 2], [5]], fields=[], field="Accounting", unrelated="Music", degree_line=AS, level="associate",
            skills=["ADP", "Tax filings", "Audits"], duty="Ran ADP payroll, tax filings and audits",
            transfer=("Office Clerk", "Prepared tax filings and audits")),
        e2e("EH11", "Systems Engineer", "We accept 5 years of systems engineering work instead of the B.S. requirement.",
            [["bachelor"], [5]], fields=[], field="Systems Engineering", unrelated="Music", extra=["B.S. in an engineering discipline."],
            skills=["Requirements", "MBSE", "Testing"], duty="Wrote requirements, MBSE models and tests",
            transfer=("QA Analyst", "Wrote requirements and tests")),
        e2e("EH12", "Social Services Aide", "People without a college degree are welcome if they have three years of case management experience.",
            [["any"], [3]], fields=[], field="Social Work", unrelated="Physics", skills=["Case notes", "Intake", "Referrals"],
            duty="Wrote case notes and handled intake and referrals", transfer=("Receptionist", "Handled intake and referrals")),
        e2e("EH13", "Design Lead", ["Ideally you have a degree in Graphic Design.", "However, four years of agency design experience is equally acceptable."],
            [["any"], [4]], field="Graphic Design", unrelated="Chemistry", degree_line=BA,
            skills=["Figma", "Typography", "Branding"], duty="Designed branding and typography in Figma",
            transfer=("Print Shop Clerk", "Laid out typography and branding")),
        e2e("EH14", "Tax Associate", "Degree holders in Accounting or candidates with two years of tax experience may apply.",
            [["any"], [2]], field="Accounting", unrelated="Dance", skills=["Tax returns", "Excel", "IRS rules"],
            duty="Prepared tax returns in Excel under IRS rules", transfer=("Bank Teller", "Explained IRS rules and Excel forms")),
        e2e("EH15", "Supply Planner", ["Must have:", "- A bachelor's degree in Supply Chain Management", "- or 4 years of supply planning experience"],
            [["bachelor"], [4]], field="Supply Chain Management", unrelated="Music", skills=["MRP", "Forecasting", "Excel"],
            duty="Ran MRP forecasting in Excel", transfer=("Retail Clerk", "Forecast stock in Excel")),
        e2e("EH16", "Editorial Lead", "BA and/or 3 years of editorial experience.", structure="unclear", field="English",
            unrelated="Physics", degree_line=BA, skills=["Editing", "AP style", "CMS"], duty="Edited stories in the CMS to AP style",
            transfer=("Teacher", "Edited newsletters in AP style")),
        e2e("EH17", "Machining Lead", "Requires 3 years of CNC operation, as well as a technical degree or two years of programming experience.",
            [["any"], [2]], structure="nested", req_years=3, fields=[], field="Manufacturing Technology", unrelated="Music",
            degree_line=AS, level="associate", skills=["CNC", "G-code", "Blueprints"], duty="Ran CNC machines from G-code and blueprints",
            transfer=("Hobbyist", "Wrote G-code from blueprints")),
        e2e("EH18", "Graduate Engineering Intern", "A completed bachelor's degree in Civil Engineering, or 1 year of civil design experience.",
            [["bachelor"], [1]], field="Civil Engineering", unrelated="Music", skills=["AutoCAD", "Surveying", "Drainage"],
            duty="Drew drainage plans in AutoCAD from surveys", transfer=("Landscaper", "Read surveys and drainage plans"),
            intern=True, completed_required=True, role="Engineering Intern"),
        e2e("EH19", "Support Intern", "An associate degree in Computer Networking or one year of IT support.",
            [["associate"], [1]], field="Computer Networking", unrelated="Theatre", degree_line=AS, level="associate",
            skills=["Routers", "Switches", "Ticketing"], duty="Configured routers and switches and logged tickets",
            transfer=("Cashier", "Reset routers and logged tickets"), intern=True, role="Support Intern"),
        e2e("EH20", "Analytics Intern", "A degree in Statistics (students currently enrolled are encouraged) or one year of analytics experience.",
            [["any"], [1]], field="Statistics", unrelated="Music", skills=["R", "SQL", "Excel"], duty="Built R and SQL reports in Excel",
            transfer=("Barista", "Tracked sales in Excel"), intern=True, enrollment_ok=True, role="Analytics Intern"),
        e2e("EH21", "Clinical Program Manager", "Master's degree in Public Health and at least three years of program management experience.",
            structure="cumulative", req_years=3, degree="master", field="Public Health", unrelated="Theatre", degree_line=MS,
            level="master", skills=["Program evaluation", "Budgets", "Grants"], duty="Ran program evaluation, budgets and grants",
            transfer=("Teacher", "Ran grants and budgets for the school")),
        e2e("EH22", "Treasury Specialist", "A degree in Finance as well as four years of treasury experience.",
            structure="cumulative", req_years=4, degree="any", field="Finance", unrelated="Music",
            skills=["Cash management", "Forecasting", "Banking"], duty="Ran cash management, forecasting and banking",
            transfer=("Bank Teller", "Handled cash management and banking")),
        e2e("EH23", "Survey Researcher", "A degree and two years or five years of survey research experience.",
            structure="unclear", field="Sociology", unrelated="Physics", skills=["Qualtrics", "Sampling", "SPSS"],
            duty="Ran Qualtrics surveys with sampling and SPSS", transfer=("Marketing Assistant", "Ran Qualtrics surveys")),
        e2e("EH24", "Senior Lab Analyst", ["At least four years of lab work.", "Additionally, a master's degree in Chemistry or two years of supervisory experience."],
            [["master"], [2]], structure="nested", req_years=4, field="Chemistry", unrelated="History", degree_line=MS, level="master",
            skills=["HPLC", "GC-MS", "LIMS"], duty="Ran HPLC and GC-MS work in LIMS", transfer=("Brewery Tech", "Ran GC-MS checks")),
        e2e("EH25", "Customer Success Manager", "No college degree? No problem — four years of customer success experience works too.",
            [["any"], [4]], fields=[], field="Communications", unrelated="Physics", skills=["Onboarding", "Renewals", "CRM"],
            duty="Owned onboarding and renewals in the CRM", transfer=("Retail Associate", "Handled renewals in the CRM")),
        e2e("EH26", "Pharmacy Lead", "What you'll need: an associate's degree in Pharmacy Technology or 24 months of pharmacy technician experience.",
            [["associate"], [2]], field="Pharmacy Technology", unrelated="Music", degree_line=AS, level="associate",
            skills=["Dispensing", "Inventory", "Insurance claims"], duty="Ran dispensing, inventory and insurance claims",
            transfer=("Store Clerk", "Managed inventory and insurance forms")),
        e2e("EH27", "Library Director", "A doctorate, a master's degree in Library Science with three years of library leadership, or a bachelor's degree with six years of library leadership.",
            [["phd"], ["master", 3], ["bachelor", 6]], fields=["Library Science"], field="Library Science", unrelated="Physics",
            degree_line=MS, level="master", skills=["Collections", "Budgets", "Staffing"], duty="Led collections, budgets and staffing",
            transfer=("Bookstore Manager", "Managed collections and staffing")),
        e2e("EH28", "Security Specialist", "Up to five years of relevant experience may be substituted for the required bachelor's degree.",
            [["bachelor"], [5]], fields=[], field="Criminal Justice", unrelated="Music", skills=["Access control", "CCTV", "Patrols"],
            duty="Ran access control, CCTV and patrols", transfer=("Event Staff", "Watched CCTV and access control")),
        e2e("EH29", "Translator", "We are open to graduates with a bachelor's degree in Spanish or translators with four years of experience.",
            [["bachelor"], [4]], field="Spanish", unrelated="Physics", degree_line=BA, skills=["Translation", "CAT tools", "Proofreading"],
            duty="Translated and proofread with CAT tools", transfer=("Tour Guide", "Did translation and proofreading for tours")),
        e2e("EH30", "Safety Manager", "A bachelor's degree in Occupational Safety is required; however, applicants with six years of directly related experience may be considered.",
            [["bachelor"], [6]], field="Occupational Safety", unrelated="Music", skills=["OSHA", "Audits", "Training"],
            duty="Ran OSHA audits and training", transfer=("Shift Lead", "Ran OSHA training")),
    ]


def main():
    write("qualification_phase4d22_heldout.json", heldout_postings(), "heldout")
    write("qualification_phase4d22_e2e_heldout.json", e2e_cases(heldout_e2e_posts(), "heldout"), "heldout")


if __name__ == "__main__":
    main()
