"""
Phase 4D.2.3: writes the FRESH HELD-OUT qualification sets (labels 4d23.1,
ground_truth/phase4d23_qualification_policy.md): postings and the end-to-end
applicant set. Written once, before any reader, matching or display rule of
Phase 4D.2.3 changes; the files are committed and pinned.

    venv/bin/python -m evaluation.make_qualification_phase4d23_heldout

Only evaluation/phase4d23_qualification.py --heldout-once and
--heldout-original read the files this writes. No development script or
exploratory tool imports this module. The sentence frames and vocabulary are
not those of any development or earlier set; a test checks that no other
qualification posting shares an 8-word sequence with these.
"""

from evaluation.make_qualification_phase4d23 import alt, cum, e2e, e2e_cases, label, nested, plain, posting, unclear, write

HOLD_ABOUT = ["About the organisation: a cooperative serving coastal and inland counties.",
              "Compensation and perks: pension plan, transit pass and four weeks of leave."]

# Held-out vocabulary: (title, level, field, kind of work, years)
VOCAB = [
    ("Radiology Technologist", "associate", "Radiologic Technology", "diagnostic imaging", 2),
    ("Fisheries Biologist", "bachelor", "Marine Biology", "fisheries fieldwork", 4),
    ("Environmental Specialist", "bachelor", "Environmental Science", "environmental monitoring", 3),
    ("Caseworker", "master", "Social Work", "casework", 6),
    ("Veterinary Technician", "associate", "Veterinary Technology", "veterinary clinic", 3),
    ("HVAC Installer", "associate", "HVAC Technology", "HVAC installation", 4),
    ("Quantitative Researcher", "bachelor", "Statistics", "quantitative research", 5),
    ("Welder Fabricator", "associate", "Welding Technology", "welding fabrication", 3),
    ("Curator", "master", "Museum Studies", "museum curation", 7),
    ("Corrections Officer", "bachelor", "Criminal Justice", "corrections", 4),
    ("Legal Assistant", "associate", "Paralegal Studies", "law firm", 2),
    ("Architectural Drafter", "bachelor", "Architecture", "architectural drafting", 5),
    ("Medical Assistant", "associate", "Medical Assisting", "clinical medical assisting", 2),
    ("Farm Manager", "bachelor", "Agriculture", "farm management", 4),
    ("Reporter", "bachelor", "Journalism", "news reporting", 3),
    ("Landscape Designer", "associate", "Horticulture", "landscape design", 3),
    ("Dietitian Assistant", "bachelor", "Dietetics", "nutrition counseling", 4),
    ("Strength Coach", "bachelor", "Kinesiology", "athletic coaching", 3),
    ("Video Editor", "bachelor", "Film Production", "video editing", 4),
    ("Flight Dispatcher", "associate", "Aviation", "flight operations", 3),
    ("Property Manager", "bachelor", "Real Estate", "property management", 5),
    ("Hotel Supervisor", "bachelor", "Hospitality Management", "hotel operations", 4),
]
DEG = {"associate": "an associate degree", "bachelor": "a bachelor's degree", "master": "a master's degree"}


def cap(s):
    return s[:1].upper() + s[1:]


# Held-out frames for clear alternatives: (frame, takes a field, conditional, completed)
FRAMES = [
    ("Candidates should hold {deg} in {field} or bring {n} years of {kind} experience.", True, False, False),
    ("Qualifying routes: {deg} in {field}, or {n} years of {kind} work.", True, False, False),
    ("{Deg} in {field} - or, failing a degree, {n} years of {kind}.", True, False, False),
    ("Holders of {deg} in {field}, or people with {n} years of {kind} experience, are eligible.", True, False, False),
    ("Instead of a degree, {n} years of {kind} experience is fine.", False, False, False),
    ("We'll treat {n} years of {kind} experience as equal to {deg} in {field}.", True, False, False),
    ("{Deg} in {field}; otherwise {n} years of {kind}.", True, False, False),
    ("If you lack {deg}, we expect {n} years of {kind} experience instead.", False, True, False),
    ("{N} years of {kind} can replace {deg} in {field}.", True, False, False),
    ("{Deg} in {field} (or {n} years' experience in {kind}).", True, False, False),
    ("{Deg} in {field} - or {n} years of {kind} experience - is required.", True, False, False),
    ("We hire people with {deg} in {field} or with {n} years of {kind} experience.", True, False, False),
    ("You must have completed {deg} in {field}, or worked {n} years in {kind}.", True, False, True),
    ("Either route works: {deg} in {field}, or {n} years in {kind}.", True, False, False),
    ("{Deg} in {field}. Candidates who instead have {n} years of {kind} experience will be considered.", True, False, False),
]
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 10: "ten"}


def heldout_postings():
    c = []
    n = iter(range(1, 400))

    def add(title, text, lab, kinds):
        lines = text if isinstance(text, list) else [text]
        c.append(posting(f"QZ{next(n):03d}", "heldout", title, [HOLD_ABOUT[0], *lines, HOLD_ABOUT[1]], lab, kinds))

    # ---- clear alternatives from the held-out frames (each frame four times, rotating vocabulary)
    k = 0
    for fi, (frame, has_field, conditional, completed) in enumerate(FRAMES):
        for rep in range(4):
            title, level, field, kind, years = VOCAB[k % len(VOCAB)]
            k += 3 if rep % 2 else 1
            number = str(years) if (fi + rep) % 2 else WORDS[years]
            text = frame.format(deg=DEG[level], Deg=cap(DEG[level]), field=field, kind=kind, n=number, N=cap(number))
            level_label = level if has_field or "{deg}" in frame or "{Deg}" in frame else "any"
            add(title, text, alt([level_label], [years], fields=[field] if has_field else None, completed=completed,
                                 conditional=conditional), ["alternative", f"frame{fi + 1:02d}"])

    # ---- clear alternatives, single wordings
    add("Outreach Coordinator", "Either route works for us: an MSW, or eight years in community outreach.", alt(["master"], [8]),
        ["alternative", "abbreviation"])
    add("Physicist", "Either a PhD in Physics, or a master's degree in Physics plus four years of research.",
        alt(["phd"], ["master", 4], fields=["physics"]), ["alternative", "combined_path"])
    add("Pharmacy Technician", "An associate degree (or 2 years' experience as a pharmacy technician).", alt(["associate"], [2]),
        ["alternative", "parenthetical"])
    add("PR Specialist", "A BA in Communications (alternatively 3 years in public relations).", alt(["bachelor"], [3], fields=["communications"]),
        ["alternative", "parenthetical", "alternatively"])
    add("Agronomist", "A degree in Agronomy - or 4 years of crop consulting - is expected.", alt(["any"], [4], fields=["agronomy"]),
        ["alternative", "dashes"])
    add("Registered Nurse", ["Bachelor's degree in Nursing.", "Candidates who instead have five years of clinical nursing experience will be considered."],
        alt(["bachelor"], [5], fields=["nursing"]), ["alternative", "adjacent", "instead"])
    add("Librarian", "Graduates of a Library Science master's program, or library staff with six years of experience.",
        alt(["master"], [6], fields=["library science"]), ["alternative", "graduates_of"])
    add("Court Clerk", "Not degreed? Then four years of court administration experience is what we need.", alt(["any"], [4], conditional=True),
        ["alternative", "question"])
    add("Claims Adjuster", "The degree requirement is waived for anyone with five years of claims adjusting.", alt(["any"], [5]),
        ["alternative", "waived"])
    add("Survey Technician", "Three years of land surveying will be accepted as a substitute for the associate degree.",
        alt(["associate"], [3]), ["alternative", "substitute"])

    # ---- degree or equivalent experience
    add("Business Analyst", "Bachelor's degree or comparable work history.", alt(["bachelor"], ["equivalent"]), ["alternative", "equivalent"])
    add("Service Planner", "A degree, or equivalent practical experience.", alt(["any"], ["equivalent"]), ["alternative", "equivalent"])
    add("Training Lead", "Bachelor's degree, or an equivalent mix of training and experience.", alt(["bachelor"], ["combination"]),
        ["alternative", "combination"])
    add("Facilities Planner", "An associate degree or equivalent professional experience.", alt(["associate"], ["equivalent"]),
        ["alternative", "equivalent"])

    # ---- preferred
    add("Development Officer", "Four years of grant writing experience would be a real asset.", plain(pref=4), ["preferred"])
    add("Front Desk Agent", "It helps if you've got two years of hotel experience.", plain(pref=2), ["preferred"])
    add("Fundraiser", "We'd value three years of nonprofit fundraising experience.", plain(pref=3), ["preferred"])
    add("Phone Agent", "Bonus if you've logged two years in a call center.", plain(pref=2), ["preferred"])
    add("Designer", "Ideal candidates will have five years of design experience.", plain(pref=5), ["preferred"])
    add("Field Sales Rep", "Applicants with three years of field sales experience will be prioritised.", plain(pref=3), ["preferred"])
    add("Gallery Assistant", "We'd particularly welcome four years of gallery experience.", plain(pref=4), ["preferred"])
    add("Bartender", "Two years of bartending experience would put you ahead.", plain(pref=2), ["preferred"])
    add("Fleet Coordinator", "Extra consideration goes to people with six years of fleet experience.", plain(pref=6), ["preferred"])
    add("Tutor Lead", "We'd be glad to see three years of tutoring experience.", plain(pref=3), ["preferred"])
    add("Logistics Assistant", "Experience of 4 years in logistics is desirable.", plain(pref=4), ["preferred"])
    add("Features Writer", "A track record of five years in journalism would be nice.", plain(pref=5), ["preferred"])

    # ---- required
    add("HVAC Technician", "Successful applicants will have at least four years of HVAC experience.", plain(req=4), ["required"])
    add("Vet Assistant", "Candidates need two years of veterinary experience.", plain(req=2), ["required"])
    add("Leasing Agent", "Applicants are expected to have three years of property management experience.", plain(req=3), ["required"])
    add("Roofer", ["Minimum qualifications:", "- 5 years in commercial roofing", "- Fall protection card"], plain(req=5), ["required", "section"])
    add("Night Auditor", "A minimum three years' experience in hotel operations.", plain(req=3), ["required"])
    add("Dispatcher", "You will have spent at least two years in a dispatch role.", plain(req=2), ["required"])
    add("Aircraft Mechanic", "Must bring six years of aviation maintenance experience.", plain(req=6), ["required"])
    add("Farmhand Lead", "Requirements include four years of farm work.", plain(req=4), ["required"])
    add("Corrections Sergeant", "Five years of corrections experience is mandatory.", plain(req=5), ["required"])
    add("Lab Courier", "Prior experience: 3 years (required).", plain(req=3), ["required"])
    add("Phlebotomist", "We require two years of phlebotomy experience.", plain(req=2), ["required"])
    add("Court Reporter", "Only applicants with four years of court reporting experience will be considered.", plain(req=4), ["required"])

    # ---- unconfirmed
    add("Merchandiser", "This role is a fit for someone with about four years in visual merchandising.", plain(unconf=4), ["unconfirmed"])

    # ---- optional / none needed
    add("Prep Cook", "Never worked in a kitchen? That's fine.", plain(optional=True), ["optional"])
    add("Picker", "We don't ask for previous experience.", plain(optional=True), ["optional"])
    add("Usher", "Experience: none needed.", plain(optional=True), ["optional"])
    add("Care Assistant", "Prior experience is not essential.", plain(optional=True), ["optional"])
    add("Mover", "You won't need prior experience to apply.", plain(optional=True), ["optional"])
    add("Sales Trainee", "No background in sales? No problem.", plain(optional=True), ["optional"])
    add("Parking Attendant", "Experience is a nice-to-have, not a must.", plain(optional=True), ["optional"])
    add("Groundskeeper", "Newcomers to the trade are encouraged to apply.", plain(optional=True), ["optional"])

    # ---- other people's and the organisation's years
    add("Delivery Driver II", "Our drivers average 11 years with the company.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Roofing Helper", "Our crew leaders have 15+ years in roofing.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Dental Receptionist", "The practice has served patients for 35 years.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Aerospace Technician", "Several of our engineers have spent 20 years in aerospace.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Volunteer Coordinator", "Our volunteers bring 25 years of combined experience.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Feed Store Clerk", "Trusted by local farmers for 80 years.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Junior Technician", "You'll shadow technicians with 10+ years of experience.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Office Junior", "Our partners have practised law for 30 years. One year of office experience is required.", plain(req=1), ["ownership", "required"])

    # ---- degree AND experience
    add("Brand Specialist", "A bachelor's degree in Marketing alongside three years of brand experience.", cum(3, fields=["marketing"]), ["cumulative"])
    add("Dental Hygienist", "Associate degree in Dental Hygiene plus 2 years of clinical work.", cum(2, fields=["dental hygiene"]), ["cumulative"])
    add("Clinical Social Worker", "A master's degree in Social Work and, in addition, two years of supervised practice.", cum(2, fields=["social work"]), ["cumulative"])
    add("Civil Designer", "Bachelor's degree in Civil Engineering with no fewer than four years of design experience.", cum(4, fields=["civil engineering"]), ["cumulative"])
    add("Audit Senior", "Both a degree in Finance and five years of audit experience are needed.", cum(5, fields=["finance"]), ["cumulative"])
    add("HVAC Lead", "An associate degree, on top of three years of HVAC work.", cum(3), ["cumulative"])
    add("News Editor", "A BA in Journalism; also, two years of newsroom experience.", cum(2, fields=["journalism"]), ["cumulative"])
    add("Procurement Officer", "A bachelor's degree and at least four years of procurement experience.", cum(4), ["cumulative"])
    add("Nursery Manager", "Alongside a degree in Horticulture, three years of nursery work.", cum(3, fields=["horticulture"]), ["cumulative"])
    add("Athletic Trainer", "Degree in Kinesiology, as well as two years coaching athletes.", cum(2, fields=["kinesiology"]), ["cumulative"])

    # ---- nested
    add("Dispatch Supervisor", "Three years of dispatch experience plus a degree in Logistics or comparable experience.",
        nested(3, ["any"], ["equivalent"], fields=["logistics"]), ["nested"])
    add("Charge Nurse", "Five years of nursing experience along with either a BSN or three further years of charge nurse work.",
        nested(5, ["bachelor"], [3]), ["nested"])
    add("Fabrication Lead", "Two years of welding plus an associate degree or another two years of fabrication.",
        nested(2, ["associate"], [2]), ["nested"])
    add("Audit Manager", "Six years of audit work, together with a master's degree or four more years in audit leadership.",
        nested(6, ["master"], [4]), ["nested"])

    # ---- unclear
    add("Admin Lead", "Associate degree and/or 2 years of office work.", unclear(), ["unclear"])
    add("Coordinator II", "Degree and three years or six years of experience.", unclear(), ["unclear"])
    add("Analyst III", "Year for year, experience may be counted toward the degree.", unclear(), ["unclear"])
    add("Planner II", "Bachelor's degree / five years of experience.", unclear(), ["unclear"])

    # ---- field and completed degree (plain)
    add("Nutritionist", "Bachelor's degree in Nutrition required.", plain(fields=["nutrition"]), ["field"])
    add("Mechanical Engineer", "Applicants must be graduates in Mechanical Engineering.", plain(fields=["mechanical engineering"]), ["field"])
    add("Research Scientist", "A degree in Physics, Mathematics or a closely related subject.", plain(fields=["physics", "mathematics"]), ["field"])
    add("Biology Teacher", "We are looking for Biology majors who have completed their degree.", plain(fields=["biology"], completed=True), ["field", "completed"])
    add("Chemist", "BSc Chemistry essential.", plain(fields=["chemistry"]), ["field"])
    add("Policy Analyst", "Master's in Public Policy.", plain(fields=["public policy"]), ["field"])
    return c


def heldout_e2e_posts():
    return [
        e2e("EZ01", "Radiology Technologist", "Candidates should hold an associate degree in Radiologic Technology or bring two years of diagnostic imaging experience.",
            [["associate"], [2]], field="Radiologic Technology", unrelated="Philosophy", related="Nuclear Medicine Technology", level="associate",
            skills=["X-ray", "Patient positioning", "PACS"], duty="Took X-rays and positioned patients", transfer=("Hospital Porter", "Moved patients to X-ray"),
            kind_role="Imaging Technician", unrelated_role="Barista"),
        e2e("EZ02", "Fisheries Biologist", "Qualifying routes: a bachelor's degree in Marine Biology, or four years of fisheries fieldwork.",
            [["bachelor"], [4]], field="Marine Biology", unrelated="Accounting", related="Zoology", skills=["Fish surveys", "GIS", "Sampling"],
            duty="Ran fish surveys and sampling", transfer=("Boat Deckhand", "Helped with fish sampling"), kind_role="Fisheries Technician",
            unrelated_role="Retail Cashier"),
        e2e("EZ03", "Caseworker", "Holders of a master's degree in Social Work, or people with six years of casework experience, are eligible.",
            [["master"], [6]], field="Social Work", unrelated="Geology", related="Psychology", level="master",
            skills=["Case notes", "Home visits", "Referrals"], duty="Wrote case notes and made home visits", transfer=("Church Volunteer", "Made referrals"),
            kind_role="Case Manager", unrelated_role="Forklift Driver"),
        e2e("EZ04", "Claims Adjuster", "Instead of a degree, five years of claims adjusting experience is fine.", [["any"], [5]], fields=[],
            field="Business", unrelated="Music", related="Finance", skills=["Claims", "Estimates", "Negotiation"], duty="Adjusted auto claims and wrote estimates",
            transfer=("Car Rental Agent", "Wrote damage estimates"), kind_role="Claims Examiner", unrelated_role="Hair Stylist"),
        e2e("EZ05", "Veterinary Technician", "We'll treat three years of veterinary clinic experience as equal to an associate degree in Veterinary Technology.",
            [["associate"], [3]], field="Veterinary Technology", unrelated="History", related="Animal Science", level="associate",
            skills=["Animal handling", "Lab samples", "Anesthesia monitoring"], duty="Handled animals and monitored anesthesia",
            transfer=("Pet Store Clerk", "Handled animals"), kind_role="Veterinary Assistant", unrelated_role="Bank Teller"),
        e2e("EZ06", "HVAC Installer", "An associate degree in HVAC Technology; otherwise 4 years of HVAC installation.", [["associate"], [4]],
            field="HVAC Technology", unrelated="Literature", related="Electrical Technology", level="associate",
            skills=["Ductwork", "Refrigerant", "Thermostats"], duty="Installed ductwork and charged refrigerant",
            transfer=("Hardware Store Clerk", "Sold thermostats"), kind_role="HVAC Technician", unrelated_role="Waiter"),
        e2e("EZ07", "Quantitative Researcher", "If you lack a bachelor's degree, we expect five years of quantitative research experience instead.",
            [["bachelor"], [5]], fields=[], field="Statistics", unrelated="Dance", related="Mathematics", skills=["R", "Regression", "Surveys"],
            duty="Ran regression models in R", transfer=("Call Center Agent", "Ran customer surveys"), kind_role="Research Analyst",
            unrelated_role="Painter"),
        e2e("EZ08", "Curator", "In lieu of the master's degree in Museum Studies, ten years of museum curation experience.", [["master"], [10]],
            field="Museum Studies", unrelated="Chemistry", related="Art History", level="master",
            skills=["Exhibitions", "Collections", "Cataloguing"], duty="Curated exhibitions and catalogued collections",
            transfer=("Gallery Shop Clerk", "Catalogued stock"), kind_role="Collections Manager", unrelated_role="Truck Driver"),
        e2e("EZ09", "Legal Assistant", "A completed associate degree in Paralegal Studies or two years of law firm experience.", [["associate"], [2]],
            field="Paralegal Studies", unrelated="Biology", related="Legal Studies", level="associate", completed_required=True,
            skills=["Filings", "Legal research", "Calendars"], duty="Prepared filings and kept court calendars",
            transfer=("Office Receptionist", "Kept calendars"), kind_role="Paralegal", unrelated_role="Line Cook"),
        e2e("EZ10", "Accounting Associate", "You must have completed a bachelor's degree in Accounting, or worked four years in public accounting.",
            [["bachelor"], [4]], field="Accounting", unrelated="Theatre", related="Finance", completed_required=True,
            skills=["Audits", "Tax", "Excel"], duty="Prepared audits and tax workpapers", transfer=("Store Clerk", "Counted the till in Excel"),
            kind_role="Staff Accountant", unrelated_role="Lifeguard"),
        e2e("EZ11", "Architectural Drafter", "A bachelor's degree in Architecture (or 5 years' experience in architectural drafting).",
            [["bachelor"], [5]], field="Architecture", unrelated="Nursing", related="Interior Design", skills=["Revit", "AutoCAD", "Details"],
            duty="Drew construction details in Revit", transfer=("Furniture Salesperson", "Sketched room layouts"), kind_role="CAD Drafter",
            unrelated_role="Security Guard"),
        e2e("EZ12", "Medical Assistant", "We hire people with an associate degree in Medical Assisting or with two years of clinical medical assisting experience.",
            [["associate"], [2]], field="Medical Assisting", unrelated="Economics", related="Health Sciences", level="associate",
            skills=["Vitals", "EHR", "Scheduling"], duty="Took vitals and updated the EHR", transfer=("Pharmacy Cashier", "Scheduled pickups"),
            kind_role="Clinical Assistant", unrelated_role="Janitor"),
        e2e("EZ13", "Farm Manager", "Either route works: a bachelor's degree in Agriculture, or 4 years in farm management.", [["bachelor"], [4]],
            field="Agriculture", unrelated="Film Studies", related="Agronomy", skills=["Crop planning", "Equipment", "Payroll"],
            duty="Planned crops and managed equipment", transfer=("Garden Center Clerk", "Advised on crops"), kind_role="Farm Supervisor",
            unrelated_role="Receptionist"),
        e2e("EZ14", "Reporter", ["A bachelor's degree in Journalism.", "Candidates who instead have three years of news reporting experience will be considered."],
            [["bachelor"], [3]], field="Journalism", unrelated="Physics", related="Communications", skills=["Interviews", "AP style", "Deadlines"],
            duty="Reported local news to deadline", transfer=("Blog Writer", "Wrote posts to deadline"), kind_role="News Writer",
            unrelated_role="Mechanic", heading="What we look for:"),
        e2e("EZ15", "Brand Specialist", "A bachelor's degree in Marketing alongside three years of brand experience.", structure="cumulative",
            req_years=3, degree="bachelor", field="Marketing", unrelated="Chemistry", related="Advertising",
            skills=["Brand guidelines", "Campaigns", "Analytics"], duty="Ran brand campaigns and analytics",
            transfer=("Event Volunteer", "Promoted campaigns"), kind_role="Brand Coordinator", unrelated_role="Plumber"),
        e2e("EZ16", "Audit Senior", "Both a degree in Finance and five years of audit experience are needed.", structure="cumulative",
            req_years=5, degree="any", field="Finance", unrelated="Sculpture", related="Accounting", skills=["Audits", "Controls", "Sampling"],
            duty="Led audits and tested controls", transfer=("Bank Teller", "Followed cash controls"), kind_role="Internal Auditor",
            unrelated_role="Chef"),
        e2e("EZ17", "Civil Designer", "Bachelor's degree in Civil Engineering with no fewer than four years of design experience.",
            structure="cumulative", req_years=4, degree="bachelor", field="Civil Engineering", unrelated="Music", related="Structural Engineering",
            skills=["Civil 3D", "Grading", "Drainage"], duty="Designed grading and drainage in Civil 3D", transfer=("Surveyor Helper", "Held survey rods"),
            kind_role="Civil Engineering Technician", unrelated_role="Server"),
        e2e("EZ18", "Nutritionist", "Bachelor's degree in Nutrition required.", structure="degree_only", degree="bachelor", field="Nutrition",
            unrelated="Graphic Design", related="Dietetics", skills=["Meal plans", "Counseling", "Charting"], duty="Wrote meal plans and counseled clients",
            transfer=("Gym Receptionist", "Gave meal tips"), kind_role="Diet Technician", unrelated_role="Cashier"),
        e2e("EZ19", "Research Scientist", "A degree in Physics, Mathematics or a closely related subject.", structure="degree_only", degree="any",
            fields=["physics", "mathematics"], field="Physics", unrelated="Marketing", related="Astronomy", related_ok=True,
            skills=["Python", "Modeling", "Papers"], duty="Built physics models in Python", transfer=("Tutor", "Taught maths"),
            kind_role="Research Assistant", unrelated_role="Florist"),
        e2e("EZ20", "Mechanical Engineer", "Applicants must be graduates in Mechanical Engineering.", structure="degree_only", degree="any",
            field="Mechanical Engineering", unrelated="English", related="Aerospace Engineering", skills=["SolidWorks", "Tolerancing", "Testing"],
            duty="Designed parts in SolidWorks", transfer=("Machine Shop Helper", "Measured parts"), kind_role="Design Engineer",
            unrelated_role="Bartender"),
        e2e("EZ21", "Charge Nurse", "Five years of nursing experience along with either a BSN or three further years of charge nurse work.",
            [["bachelor"], [3]], structure="nested", req_years=5, fields=[], field="Nursing", unrelated="Economics", related="Health Sciences",
            skills=["Triage", "Staffing", "Charting"], duty="Led triage, staffing and charting", transfer=("Medical Receptionist", "Charted intake"),
            kind_role="Staff Nurse", unrelated_role="Courier"),
        e2e("EZ22", "Admin Lead", "Associate degree and/or 2 years of office work.", structure="unclear", fields=[], field="Business",
            unrelated="Biology", related="Management", level="associate", skills=["Scheduling", "Records", "Phones"],
            duty="Kept schedules and records", transfer=("Host", "Answered phones"), kind_role="Office Administrator", unrelated_role="Welder"),
        e2e("EZ23", "Pharmacy Technician", "An associate degree (or 2 years' experience as a pharmacy technician).", [["associate"], [2]],
            fields=[], field="Pharmacy Technology", unrelated="Theatre", related="Chemistry", level="associate",
            skills=["Dispensing", "Inventory", "Insurance claims"], duty="Dispensed prescriptions and kept inventory",
            transfer=("Grocery Clerk", "Kept inventory"), kind_role="Pharmacy Clerk", unrelated_role="Landscaper"),
        e2e("EZ24", "PR Specialist", "A BA in Communications (alternatively 3 years in public relations).", [["bachelor"], [3]],
            field="Communications", unrelated="Chemistry", related="Journalism", style="bachelor_arts",
            skills=["Press releases", "Media lists", "Events"], duty="Wrote press releases and pitched media",
            transfer=("Event Host", "Ran events"), kind_role="Public Relations Coordinator", unrelated_role="Carpenter"),
        e2e("EZ25", "Court Clerk", "Not degreed? Then four years of court administration experience is what we need.", [["any"], [4]],
            fields=[], field="Criminal Justice", unrelated="Art", related="Legal Studies", skills=["Dockets", "Filing", "Records"],
            duty="Kept court dockets and records", transfer=("Library Aide", "Filed records"), kind_role="Court Administrator",
            unrelated_role="Baker"),
        e2e("EZ26", "Claims Examiner", "The degree requirement is waived for anyone with five years of claims adjusting.", [["any"], [5]],
            fields=[], field="Business", unrelated="Music", related="Finance", skills=["Claims", "Coverage", "Fraud checks"],
            duty="Examined claims for coverage and fraud", transfer=("Bank Clerk", "Checked for fraud"), kind_role="Claims Adjuster",
            unrelated_role="Gardener"),
        e2e("EZ27", "Biology Teacher", "We are looking for Biology majors who have completed their degree.", structure="degree_only",
            degree="any", field="Biology", unrelated="Accounting", related="Ecology", completed_required=True,
            skills=["Lesson plans", "Labs", "Grading"], duty="Taught biology labs and graded work", transfer=("Camp Leader", "Led nature walks"),
            kind_role="Science Teacher", unrelated_role="Delivery Driver"),
        e2e("EZ28", "Dispatch Supervisor", "Three years of dispatch experience plus a degree in Logistics or comparable experience.",
            [["any"], ["equivalent"]], structure="nested", req_years=3, field="Logistics", unrelated="Poetry", related="Supply Chain",
            skills=["Routing", "Radios", "Scheduling"], duty="Dispatched drivers by radio and scheduled routes",
            transfer=("Taxi Driver", "Took radio calls"), kind_role="Dispatcher", unrelated_role="Nanny"),
        e2e("EZ29", "Landscape Designer", "Three years of landscape design can replace an associate degree in Horticulture.", [["associate"], [3]],
            field="Horticulture", unrelated="Statistics", related="Botany", level="associate", skills=["Planting plans", "CAD", "Irrigation"],
            duty="Drew planting plans and irrigation", transfer=("Garden Center Clerk", "Advised on plants"), kind_role="Landscape Technician",
            unrelated_role="Teller"),
        e2e("EZ30", "Dental Hygienist", "Associate degree in Dental Hygiene plus 2 years of clinical work.", structure="cumulative",
            req_years=2, degree="associate", field="Dental Hygiene", unrelated="History", related="Dental Assisting", level="associate",
            skills=["Cleanings", "X-rays", "Charting"], duty="Cleaned teeth and took X-rays", transfer=("Dental Receptionist", "Charted visits"),
            kind_role="Hygienist", unrelated_role="Cook"),
        e2e("EZ31", "Video Editor", "Video Editor II: a bachelor's degree in Film Production - or, failing a degree, four years of video editing.",
            [["bachelor"], [4]], field="Film Production", unrelated="Nursing", related="Media Studies", skills=["Premiere", "Color", "Sound"],
            duty="Edited video in Premiere and graded color", transfer=("Wedding Photographer", "Edited clips"), kind_role="Assistant Editor",
            role="Video Editor", unrelated_role="Stocker"),
        e2e("EZ32", "Hotel Supervisor", "Holders of a bachelor's degree in Hospitality Management, or people with four years of hotel operations experience, are eligible.",
            [["bachelor"], [4]], field="Hospitality Management", unrelated="Physics", related="Tourism", skills=["Front desk", "Rostering", "Guest service"],
            duty="Ran the front desk and staff rosters", transfer=("Restaurant Host", "Greeted guests"), kind_role="Front Office Manager",
            role="Senior Hotel Supervisor", unrelated_role="Machinist"),
    ]


def main():
    write("qualification_phase4d23_heldout.json", heldout_postings(), "heldout")
    write("qualification_phase4d23_e2e_heldout.json", e2e_cases(heldout_e2e_posts(), "heldout"), "heldout")


if __name__ == "__main__":
    main()
