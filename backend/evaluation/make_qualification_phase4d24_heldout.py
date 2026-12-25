"""
Phase 4D.2.4: writes the FRESH HELD-OUT qualification sets (labels 4d24.1,
ground_truth/phase4d24_qualification_policy.md): postings and the end-to-end
applicant set. Written once, before any reader, matching, career-area or
display rule of Phase 4D.2.4 changes; the files are committed and pinned.

    venv/bin/python -m evaluation.make_qualification_phase4d24_heldout

Only evaluation/phase4d24_qualification.py --heldout-once and
--heldout-original read the files this writes. No development script or
exploratory tool imports this module. The sentence frames, industries,
occupations, degree fields and vocabulary are not those of any development
or earlier set; a test checks that no other qualification posting shares an
8-word sequence with these.
"""

from evaluation.make_qualification_phase4d23 import alt, cum, nested, plain, posting, unclear
from evaluation.make_qualification_phase4d24 import e2e, e2e_cases, write

HOLD_ABOUT = ["Who you'd join: an employee-owned utility and services partnership in the river valley.",
              "Rewards: shift differentials, tuition help and a sabbatical after five years of service with us."]

# Held-out vocabulary: (title, level, field, kind of work, years)
VOCAB = [
    ("Sonographer", "associate", "Diagnostic Medical Sonography", "ultrasound scanning", 2),
    ("Wildlife Technician", "bachelor", "Wildlife Biology", "wildlife surveys", 3),
    ("Water Treatment Operator", "associate", "Water Resources", "water treatment", 3),
    ("Probation Officer", "bachelor", "Criminology", "probation casework", 4),
    ("Occupational Therapy Aide", "associate", "Occupational Therapy", "rehabilitation therapy", 2),
    ("Actuarial Analyst", "bachelor", "Actuarial Science", "actuarial modeling", 3),
    ("CNC Machinist", "associate", "Machine Tool Technology", "CNC machining", 4),
    ("Translator", "bachelor", "Translation Studies", "translation", 3),
    ("Grants Manager", "master", "Public Administration", "grants administration", 5),
    ("Optician", "associate", "Opticianry", "eyewear fitting", 2),
    ("Land Surveyor", "bachelor", "Geomatics", "land surveying", 4),
    ("Event Planner", "bachelor", "Event Management", "event planning", 3),
    ("Pastry Chef", "associate", "Baking and Pastry Arts", "pastry production", 3),
    ("Paramedic", "associate", "Emergency Medical Services", "emergency medical response", 3),
    ("Industrial Designer", "bachelor", "Industrial Design", "product design", 4),
    ("Speech Therapy Assistant", "bachelor", "Communication Disorders", "speech therapy", 2),
    ("Loan Processor", "bachelor", "Finance", "mortgage processing", 3),
    ("Broadcast Technician", "associate", "Broadcast Technology", "broadcast engineering", 3),
    ("Forester", "bachelor", "Forestry", "timber cruising", 4),
    ("Medical Coder", "associate", "Health Information Technology", "medical coding", 2),
    ("Energy Auditor", "bachelor", "Environmental Engineering", "energy auditing", 3),
    ("Instructional Designer", "master", "Instructional Technology", "instructional design", 4),
]
DEG = {"associate": "an associate degree", "bachelor": "a bachelor's degree", "master": "a master's degree"}
DEGWORD = {"associate": "associate degree", "bachelor": "bachelor's degree", "master": "master's degree"}
PROGRAM = {"associate": "associate", "bachelor": "bachelor's", "master": "master's"}


def cap(s):
    return s[:1].upper() + s[1:]


def article(word):
    return "an" if word[:1].lower() in "aeiou" else "a"


# Held-out frames for clear alternatives: (frame, takes a field, conditional, completed)
FRAMES = [
    ("Applicants need {deg} in {field}, or {n} years doing {kind}.", True, False, False),
    ("{Deg} in {field} is our standard; {n} years of {kind} experience is an accepted alternative.", True, False, False),
    ("Minimum: {deg} in {field} OR {n} years of {kind} experience.", True, False, False),
    ("Lacking {deg}? {N} years of {kind} experience qualifies you as well.", False, True, False),
    ("{N} years of hands-on {kind} may be offered in place of {deg} in {field}.", True, False, False),
    ("You'll need one of the following: {deg} in {field}; or {n} years of {kind} experience.", True, False, False),
    ("{Deg} in {field}, unless you have {n} years of {kind} experience.", True, False, False),
    ("Those without {deg} should have {n} years of {kind} experience.", False, True, False),
    ("{Deg} in {field} (applicants with {n} years of {kind} experience may apply instead).", True, False, False),
    ("Required: {deg} in {field}, or alternatively {n} years of {kind} experience.", True, False, False),
    ("The {degword} requirement is waived for applicants who bring {n} years of {kind} experience.", False, False, False),
    ("{Deg} in {field} or {n}+ years of {kind} experience.", True, False, False),
    ("Graduates of {program_article} {field} {program} program, or professionals with {n} years of {kind} experience.", True, False, False),
    ("{Deg} in {field}; {n} years of {kind} experience will be accepted as equivalent.", True, False, False),
    ("You must have finished {deg} in {field}, or have {n} years of {kind} behind you.", True, False, True),
]
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 10: "ten"}


def heldout_postings():
    c = []
    n = iter(range(1, 400))

    def add(title, text, lab, kinds):
        lines = text if isinstance(text, list) else [text]
        c.append(posting(f"QW{next(n):03d}", "heldout", title, [HOLD_ABOUT[0], *lines, HOLD_ABOUT[1]], lab, kinds))

    # ---- clear alternatives from the held-out frames (each frame four times, rotating vocabulary)
    k = 0
    for fi, (frame, has_field, conditional, completed) in enumerate(FRAMES):
        for rep in range(4):
            title, level, field, kind, years = VOCAB[k % len(VOCAB)]
            k += 5 if rep % 2 else 2
            number = str(years) if (fi + rep) % 2 else WORDS[years]
            program_word = PROGRAM[level]
            text = frame.format(deg=DEG[level], Deg=cap(DEG[level]), field=field, kind=kind, n=number, N=cap(number),
                                degword=DEGWORD[level], program=program_word, program_article=article(field))
            level_label = "any" if (conditional and "{deg}" not in frame) else level
            add(title, text, alt([level_label], [years], fields=[field] if has_field else None, completed=completed,
                                 conditional=conditional), ["alternative", f"frame{fi + 1:02d}"])

    # ---- clear alternatives and equivalents, single wordings
    add("Title Examiner", "Without a degree, you'd need five years of title search experience.", alt(["any"], [5], conditional=True),
        ["alternative", "conditional", "without"])
    add("Fire Inspector", "Short of a degree? Then four years of fire prevention work is the bar.", alt(["any"], [4], conditional=True),
        ["alternative", "question"])
    add("Claims Processor", "An equivalent blend of schooling and work history may substitute for the bachelor's degree.",
        alt(["bachelor"], ["combination"]), ["alternative", "combination", "blend"])
    add("Benefits Analyst", "Five years of benefits work, or any equivalent combination of training and experience.",
        alt([5], ["combination"]), ["alternative", "combination", "years_alternative"])
    add("Gallery Registrar", "The associate degree may be waived for applicants with substantial relevant experience.",
        alt(["associate"], ["equivalent"]), ["alternative", "waiver", "equivalent"])
    add("Lineworker", "Applicants with six years of line work are exempt from the associate degree requirement.",
        alt(["associate"], [6]), ["alternative", "waiver", "exempt"])
    add("Rail Conductor", "A degree in Transportation Management, or alternatively two years as a freight conductor.",
        alt(["any"], [2], fields=["transportation management"]), ["alternative", "alternatively"])
    add("Greenhouse Grower", "An associate degree in Horticultural Science - otherwise three years of greenhouse growing.",
        alt(["associate"], [3], fields=["horticultural science"]), ["alternative", "dash", "otherwise"])
    add("Database Administrator", "Bachelor's in Information Systems, or six years administering production databases.",
        alt(["bachelor"], [6], fields=["information systems"]), ["alternative"])
    add("Contracts Administrator", "A paralegal associate degree or, if you prefer, four years of contract administration.",
        alt(["associate"], [4]), ["alternative"])

    # ---- preferred
    add("Freight Broker", "Three years of freight brokerage experience would strengthen your application.", plain(pref=3), ["preferred"])
    add("Lab Chemist", "We would appreciate four years of analytical chemistry experience.", plain(pref=4), ["preferred"])
    add("Store Manager", "Retail leadership of five years is a plus.", plain(pref=5), ["preferred"])
    add("Sous Chef", "Two years running a line is advantageous.", plain(pref=2), ["preferred"])
    add("QA Engineer", "People who have done three years of test automation have an advantage.", plain(pref=3), ["preferred"])
    add("Translator II", "Ideally, you'll bring six years of legal translation.", plain(pref=6), ["preferred"])
    add("Surveying Aide", "Two years of survey crew work is welcome.", plain(pref=2), ["preferred"])
    add("Locksmith", "Four years at a lock shop would be a strong plus.", plain(pref=4), ["preferred"])
    add("Copywriter", "Three years of agency copywriting is preferred but not essential.", plain(pref=3), ["preferred"])
    add("Optometric Technician", "A couple of us would love to see two years in an optometry practice.", plain(pref=2), ["preferred"])

    # ---- required
    add("Water Plant Operator", "Candidates must show three years of water plant operations.", plain(req=3), ["required"])
    add("Machinist Lead", ["Essential criteria", "- Five years of CNC programming", "- Blueprint reading"], plain(req=5), ["required", "section"])
    add("Paramedic Supervisor", "A minimum of four years of field paramedic work is required.", plain(req=4), ["required"])
    add("Forestry Technician", "Applicants require two years of forestry fieldwork.", plain(req=2), ["required"])
    add("Translator Lead", "The position calls for at least six years of translation work.", plain(req=6), ["required"])
    add("Bakery Lead", "Experience required: three years in a commercial bakery.", plain(req=3), ["required"])
    add("Probation Supervisor", "Must have completed five years as a probation officer.", plain(req=5), ["required"])
    add("Coding Auditor", "We need someone with four years of coding audits under their belt.", plain(req=4), ["required"])
    add("Energy Analyst", "No fewer than three years of building energy analysis.", plain(req=3), ["required"])
    add("Grants Officer", "Applicants are required to have two years of grants experience.", plain(req=2), ["required"])
    add("Event Lead", "This post demands four years of event production.", plain(req=4), ["required"])
    add("Broadcast Engineer", "You should bring at least three years of broadcast systems work.", plain(req=3), ["required"])

    # ---- unconfirmed
    add("Merchandise Planner", "Someone with roughly four years in merchandise planning would fit this team.", plain(unconf=4), ["unconfirmed"])
    add("Fundraising Associate", "This seat typically goes to people with about three years in fundraising.", plain(unconf=3), ["unconfirmed"])
    add("Studio Manager", "The role tends to suit a person with five years in studio operations.", plain(unconf=5), ["unconfirmed"])

    # ---- optional / none needed
    add("Kitchen Helper", "Prior kitchen jobs aren't needed.", plain(optional=True), ["optional"])
    add("Stock Associate", "We don't require warehouse experience.", plain(optional=True), ["optional"])
    add("Tour Guide", "Guiding experience: not required.", plain(optional=True), ["optional"])
    add("Recycling Sorter", "First job? Welcome aboard - no experience necessary.", plain(optional=True), ["optional"])
    add("Lifeguard Trainee", "Experience isn't a must for this role.", plain(optional=True), ["optional"])
    add("Mail Carrier Assistant", "You can start with zero experience.", plain(optional=True), ["optional"])

    # ---- other people's and the organisation's years
    add("Junior Forester", "Our foresters have managed these woodlands for 40 years.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Paramedic Trainee", "Your preceptors average 12 years on the ambulance.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Bakery Clerk", "The bakery has been family run for 90 years.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Assistant Surveyor", "Our survey chiefs each bring 18 years of fieldwork.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Translation Intern", "Linguists on our team have translated for 25 years.", plain(targeted="no_unconditional_years"), ["ownership"])
    add("Lab Helper", "The lab has run assays for 30 years. One year of lab experience is required.", plain(req=1), ["ownership", "required"])

    # ---- degree AND experience
    add("Sonography Lead", "An associate degree in Diagnostic Medical Sonography and three years of scanning.",
        cum(3, fields=["diagnostic medical sonography"]), ["cumulative"])
    add("Actuary", "A bachelor's degree in Actuarial Science together with four years of pricing work.",
        cum(4, fields=["actuarial science"]), ["cumulative"])
    add("Senior Machinist", "Associate degree in Machine Tool Technology, plus six years of shop experience.",
        cum(6, fields=["machine tool technology"]), ["cumulative"])
    add("Program Officer", "A master's degree in Public Administration combined with three years of program work.",
        cum(3, fields=["public administration"]), ["cumulative"])
    add("Lead Optician", "An associate degree in Opticianry, coupled with two years of dispensing.", cum(2, fields=["opticianry"]),
        ["cumulative"])
    add("Survey Party Chief", "Bachelor's degree in Geomatics and a minimum of five years of field surveying.",
        cum(5, fields=["geomatics"]), ["cumulative"])
    add("Energy Engineer", "A bachelor's degree in Environmental Engineering; in addition, three years of audits.",
        cum(3, fields=["environmental engineering"]), ["cumulative"])
    add("Coding Supervisor", "Health Information Technology associate degree with four years of medical coding.",
        cum(4, fields=["health information technology"]), ["cumulative"])
    add("Design Manager", "Industrial Design degree, and seven years of product design experience.", cum(7, fields=["industrial design"]),
        ["cumulative"])
    add("Senior Translator", "Translation Studies degree as well as five years translating contracts.", cum(5, fields=["translation studies"]),
        ["cumulative"])

    # ---- nested
    add("Fleet Supervisor", "Four years of fleet maintenance experience along with an associate degree or comparable experience.",
        nested(4, ["associate"], ["equivalent"]), ["nested", "equivalent"])
    add("Paramedic Captain", "Six years of EMS work plus a bachelor's degree or two extra years of EMS leadership.",
        nested(6, ["bachelor"], [2]), ["nested"])
    add("Lab Manager", "Three years of lab supervision, and either a master's degree or three additional years of bench work.",
        nested(3, ["master"], [3]), ["nested"])
    add("Planning Supervisor", "Five years of event planning together with a degree in Hospitality or equivalent experience.",
        nested(5, ["any"], ["equivalent"], fields=["hospitality"]), ["nested", "equivalent"])
    add("Senior Underwriter", "Seven years of underwriting, plus a bachelor's degree or four further years of underwriting.",
        nested(7, ["bachelor"], [4]), ["nested"])

    # ---- unclear
    add("Fabricator II", "Associate degree in Welding / three years of fabrication work.", unclear(), ["unclear", "slash"])
    add("Coordinator III", "Bachelor's degree / six years of related coordination experience.", unclear(), ["unclear", "slash"])
    add("Specialist II", "A degree plus two years, or else four years, in the field.", unclear(), ["unclear"])
    add("Associate IV", "Education and experience may be combined at the hiring manager's discretion.", unclear(), ["unclear"])
    add("Technician III", "An associate degree and/or three years in the trade.", unclear(), ["unclear"])

    # ---- field and completed degree (plain)
    add("Exercise Physiologist", "Kinesiology majors who have already completed their degree are invited.",
        plain(fields=["kinesiology"], completed=True), ["field", "completed", "majors"])
    add("Clinical Nurse", "Graduates of a Nursing program.", plain(fields=["nursing"]), ["field", "graduates_of"])
    add("Hydrogeologist", "Applicants holding a degree in Geology or Earth Science.", plain(fields=["geology", "earth science"]),
        ["field", "holding"])
    add("Health Educator", "Holders of a Public Health degree.", plain(fields=["public health"]), ["field", "holders"])
    add("Software Engineer", "Bachelor's degree in CS required.", plain(fields=["cs"]), ["field", "abbreviation"])
    add("Interpreter", "A degree in Linguistics is essential.", plain(fields=["linguistics"]), ["field"])
    add("Economist", "Graduates of an Economics master's program.", plain(fields=["economics"]), ["field", "graduates_of"])
    add("Art Teacher", "Fine Arts majors who have completed their degree.", plain(fields=["fine arts"], completed=True),
        ["field", "completed", "majors"])
    add("HR Coordinator", "A bachelor's degree in HR or Psychology.", plain(fields=["hr", "psychology"]), ["field", "abbreviation"])
    add("Geographer", "A completed master's degree in Geography.", plain(fields=["geography"], completed=True), ["field", "completed"])
    return c


def heldout_e2e_posts():
    return [
        e2e("EW01", "Sonographer", "Applicants need an associate degree in Diagnostic Medical Sonography, or two years doing ultrasound scanning.",
            [["associate"], [2]], field="Diagnostic Medical Sonography", unrelated="Philosophy", related="Radiologic Technology",
            level="associate", skills=["Ultrasound", "Doppler", "Patient prep"], duty="Performed abdominal ultrasound and Doppler studies",
            transfer=("Hospital Transporter", "Prepped patients for imaging"), kind_role="Ultrasound Technician",
            other_role=("Radiology Scheduler", "Booked imaging appointments"), duty_kind="Did ultrasound scanning for an outpatient clinic",
            unrelated_role="Bakery Clerk"),
        e2e("EW02", "Wildlife Technician", "A bachelor's degree in Wildlife Biology is our standard; three years of wildlife surveys experience is an accepted alternative.",
            [["bachelor"], [3]], field="Wildlife Biology", unrelated="Accounting", related="Ecology", skills=["Radio telemetry", "Field surveys", "GIS"],
            duty="Ran telemetry and field surveys", transfer=("Hunting Guide", "Tracked deer herds"), kind_role="Wildlife Survey Crew Member",
            other_role=("Park Ticket Booth Attendant", "Sold park passes"), duty_kind="Carried out wildlife surveys for the state",
            unrelated_role="Call Center Agent"),
        e2e("EW03", "Water Treatment Operator", "Minimum: an associate degree in Water Resources OR 3 years of water treatment experience.",
            [["associate"], [3]], field="Water Resources", unrelated="French", related="Environmental Science", level="associate",
            skills=["Chlorination", "SCADA", "Sampling"], duty="Ran chlorination and SCADA checks", transfer=("Pool Maintenance Worker", "Balanced pool chlorine"),
            kind_role="Water Treatment Technician", other_role=("Utility Meter Reader", "Read water meters"),
            duty_kind="Handled water treatment shifts at a municipal plant", unrelated_role="Waiter"),
        e2e("EW04", "Probation Officer", "Lacking a bachelor's degree? Four years of probation casework experience qualifies you as well.",
            [["bachelor"], [4]], fields=[], field="Criminology", unrelated="Music", related="Sociology", skills=["Case plans", "Risk assessments", "Court reports"],
            duty="Wrote case plans and court reports", transfer=("Youth Shelter Worker", "Did risk assessments"), kind_role="Probation Caseworker",
            other_role=("Court Bailiff", "Kept order in the courtroom"), duty_kind="Managed probation casework for adult clients",
            unrelated_role="Pastry Cook"),
        e2e("EW05", "Occupational Therapy Aide", "Two years of hands-on rehabilitation therapy may be offered in place of an associate degree in Occupational Therapy.",
            [["associate"], [2]], field="Occupational Therapy", unrelated="Accounting", related="Kinesiology", level="associate",
            skills=["Therapy setups", "Patient transfers", "Exercise logs"], duty="Set up therapy sessions and logged exercises",
            transfer=("Nursing Home Activities Aide", "Led exercise groups"), kind_role="Rehabilitation Aide",
            other_role=("Clinic Receptionist", "Checked patients in"), duty_kind="Assisted with rehabilitation therapy sessions",
            unrelated_role="Truck Driver"),
        e2e("EW06", "Actuarial Analyst", "You'll need one of the following: a bachelor's degree in Actuarial Science; or 3 years of actuarial modeling experience.",
            [["bachelor"], [3]], field="Actuarial Science", unrelated="Theatre", related="Statistics", skills=["Excel", "Loss models", "SQL"],
            duty="Built loss models in Excel and SQL", transfer=("Retail Pricing Clerk", "Updated prices in Excel"), kind_role="Actuarial Assistant",
            other_role=("Insurance Sales Agent", "Sold home policies"), duty_kind="Did actuarial modeling for auto lines",
            unrelated_role="Landscaper"),
        e2e("EW07", "CNC Machinist", "An associate degree in Machine Tool Technology, unless you have four years of CNC machining experience.",
            [["associate"], [4]], field="Machine Tool Technology", unrelated="History", related="Manufacturing Technology", level="associate",
            skills=["G-code", "Mazak", "Micrometers"], duty="Programmed Mazak lathes in G-code", transfer=("Auto Parts Clerk", "Measured parts with micrometers"),
            kind_role="CNC Operator", other_role=("Production Line Packer", "Packed finished parts"), duty_kind="Ran CNC machining jobs on lathes",
            unrelated_role="Server"),
        e2e("EW08", "Translator", "Those without a bachelor's degree should have three years of translation experience.", [["bachelor"], [3]],
            fields=[], field="Translation Studies", unrelated="Chemistry", related="Linguistics", skills=["Spanish", "CAT tools", "Proofreading"],
            duty="Translated contracts from Spanish", transfer=("Bilingual Bank Teller", "Explained forms in Spanish"), kind_role="Translation Specialist",
            other_role=("Language School Receptionist", "Enrolled students"), duty_kind="Did translation of legal documents",
            unrelated_role="Roofer"),
        e2e("EW09", "Grants Manager", "A master's degree in Public Administration (applicants with five years of grants administration experience may apply instead).",
            [["master"], [5]], field="Public Administration", unrelated="Dance", related="Political Science", level="master",
            skills=["Grant budgets", "Reporting", "Compliance"], duty="Managed grant budgets and compliance", transfer=("Office Manager", "Kept budgets"),
            kind_role="Grants Administrator", other_role=("Nonprofit Receptionist", "Answered donor calls"),
            duty_kind="Handled grants administration for a foundation", unrelated_role="Barber"),
        e2e("EW10", "Optician", "Required: an associate degree in Opticianry, or alternatively 2 years of eyewear fitting experience.",
            [["associate"], [2]], field="Opticianry", unrelated="Physics", related="Optometric Technology", level="associate",
            skills=["Frame fitting", "Lensometer", "Insurance"], duty="Fitted frames and read lensometers", transfer=("Jewelry Sales Clerk", "Adjusted fittings"),
            kind_role="Eyewear Fitter", other_role=("Optometry Front Desk Clerk", "Booked eye exams"), duty_kind="Did eyewear fitting for walk-in patients",
            unrelated_role="Forklift Driver"),
        e2e("EW11", "Lineworker", "Applicants with six years of line work are exempt from the associate degree requirement.", [["associate"], [6]],
            fields=[], field="Electrical Technology", unrelated="Literature", related="Electrical Engineering", level="associate",
            skills=["Bucket trucks", "Splicing", "Safety"], duty="Spliced lines from bucket trucks", transfer=("Tree Trimmer", "Worked near power lines"),
            kind_role="Line Technician", other_role=("Utility Meter Reader", "Read power meters"), duty_kind="Did overhead line work for the utility",
            unrelated_role="Hostess"),
        e2e("EW12", "Event Planner", "A bachelor's degree in Event Management or 3+ years of event planning experience.", [["bachelor"], [3]],
            field="Event Management", unrelated="Geology", related="Hospitality Management", skills=["Vendor contracts", "Budgets", "Run sheets"],
            duty="Planned conferences and vendor contracts", transfer=("Restaurant Manager", "Booked private events"), kind_role="Event Coordinator",
            other_role=("Hotel Housekeeper", "Cleaned guest rooms"), duty_kind="Ran event planning for weddings and galas",
            unrelated_role="Mechanic"),
        e2e("EW13", "Pastry Chef", "Graduates of a Baking and Pastry Arts associate program, or professionals with three years of pastry production experience.",
            [["associate"], [3]], field="Baking and Pastry Arts", unrelated="Economics", related="Culinary Arts", level="associate",
            skills=["Laminated dough", "Plating", "Food safety"], duty="Made laminated dough and plated desserts", transfer=("Coffee Shop Barista", "Plated pastries"),
            kind_role="Pastry Cook", other_role=("Restaurant Host", "Seated guests"), duty_kind="Led pastry production for a hotel kitchen",
            unrelated_role="Accounts Clerk"),
        e2e("EW14", "Paramedic", "An associate degree in Emergency Medical Services; three years of emergency medical response experience will be accepted as equivalent.",
            [["associate"], [3]], field="Emergency Medical Services", unrelated="Art History", related="Nursing", level="associate",
            skills=["ACLS", "Airway management", "Patient care reports"], duty="Ran ACLS calls and wrote patient care reports",
            transfer=("Lifeguard", "Gave first aid"), kind_role="Emergency Medical Technician", other_role=("Ambulance Dispatcher", "Took 911 calls"),
            duty_kind="Provided emergency medical response on a busy ambulance", unrelated_role="Cashier"),
        e2e("EW15", "Industrial Designer", "You must have finished a bachelor's degree in Industrial Design, or have four years of product design behind you.",
            [["bachelor"], [4]], field="Industrial Design", unrelated="Biology", related="Graphic Design", completed_required=True,
            skills=["Sketching", "Rhino", "Prototyping"], duty="Sketched and prototyped consumer products", transfer=("Furniture Builder", "Built prototypes"),
            kind_role="Product Designer", other_role=("Factory Assembler", "Assembled kettles"), duty_kind="Did product design for kitchen appliances",
            unrelated_role="Nanny"),
        e2e("EW16", "Speech Therapy Assistant", "Without a degree, you'd need five years of speech therapy experience.", [["any"], [5]], fields=[],
            field="Communication Disorders", unrelated="Engineering", related="Psychology", skills=["Articulation drills", "Session notes", "AAC"],
            duty="Ran articulation drills and wrote session notes", transfer=("Preschool Teacher", "Read with children"),
            kind_role="Speech Therapy Aide", other_role=("School Secretary", "Took attendance"), duty_kind="Supported speech therapy sessions for children",
            unrelated_role="Plumber"),
        e2e("EW17", "Loan Processor", "An equivalent blend of schooling and work history may substitute for the bachelor's degree.",
            [["bachelor"], ["combination"]], fields=[], field="Finance", unrelated="Music", related="Accounting",
            skills=["Underwriting files", "Encompass", "Disclosures"], duty="Prepared files in Encompass", transfer=("Car Sales Clerk", "Prepared loan forms"),
            kind_role="Mortgage Processor", other_role=("Bank Teller", "Cashed checks"), duty_kind="Did mortgage processing for a credit union",
            unrelated_role="Chef"),
        e2e("EW18", "Broadcast Technician", "Four years of broadcast engineering along with an associate degree or comparable experience.",
            [["associate"], ["equivalent"]], structure="nested", req_years=4, fields=[], field="Broadcast Technology", unrelated="Nursing",
            related="Electronics Technology", level="associate", skills=["Transmitters", "Audio consoles", "Signal flow"],
            duty="Maintained transmitters and audio consoles", transfer=("Church AV Volunteer Lead", "Ran audio consoles"),
            kind_role="Broadcast Engineer", other_role=("Radio Ad Salesperson", "Sold airtime"), duty_kind="Did broadcast engineering for two stations",
            unrelated_role="Groundskeeper"),
        e2e("EW19", "Forester", "Associate degree in Forestry / four years of timber cruising.", structure="unclear", fields=[], field="Forestry",
            unrelated="Marketing", related="Environmental Science", level="associate", skills=["Timber cruising", "GPS", "Inventory"],
            duty="Cruised timber stands", transfer=("Landscaper", "Identified trees"), kind_role="Timber Cruiser",
            other_role=("Sawmill Laborer", "Stacked lumber"), duty_kind="Did timber cruising across state forests", unrelated_role="Teller"),
        e2e("EW20", "Medical Coder", "Health Information Technology associate degree with two years of medical coding.", structure="cumulative",
            req_years=2, degree="associate", field="Health Information Technology", unrelated="Theatre", related="Health Information Management",
            level="associate", skills=["ICD-10", "CPT", "Audits"], duty="Coded charts in ICD-10 and CPT", transfer=("Insurance Call Agent", "Explained CPT codes"),
            kind_role="Coding Specialist", other_role=("Medical Receptionist", "Checked patients in"), duty_kind="Did medical coding for an orthopedic group",
            unrelated_role="Stocker"),
        e2e("EW21", "Energy Auditor", "A bachelor's degree in Environmental Engineering; in addition, three years of energy auditing.",
            structure="cumulative", req_years=3, degree="bachelor", field="Environmental Engineering", unrelated="Music",
            related="Mechanical Engineering", skills=["Blower door tests", "Energy models", "Reports"], duty="Ran blower door tests and energy models",
            transfer=("Insulation Installer", "Sealed attics"), kind_role="Energy Audit Technician",
            other_role=("Utility Call Center Agent", "Took billing calls"), duty_kind="Performed energy auditing of homes", unrelated_role="Bartender"),
        e2e("EW22", "Instructional Designer", "Instructional Technology degree, and four years of instructional design experience.",
            structure="cumulative", req_years=4, degree="any", field="Instructional Technology", unrelated="Chemistry", related="Education",
            level="master", style="master_arts", skills=["Storyboards", "Articulate", "LMS"], duty="Built Articulate courses for the LMS",
            transfer=("Corporate Trainer", "Ran classroom training"), kind_role="E-Learning Designer",
            other_role=("School Secretary", "Kept student files"), duty_kind="Did instructional design for online courses",
            unrelated_role="Courier"),
        e2e("EW23", "Exercise Physiologist", "Kinesiology majors who have already completed their degree are invited.", structure="degree_only",
            degree="any", field="Kinesiology", unrelated="Accounting", related="Exercise Science", completed_required=True,
            skills=["Stress tests", "Exercise plans", "Charting"], duty="Ran stress tests and wrote exercise plans", transfer=("Gym Floor Attendant", "Spotted lifters"),
            kind_role="Exercise Specialist", other_role=("Gym Receptionist", "Checked members in"), duty_kind="Led cardiac rehab exercise sessions",
            unrelated_role="Painter"),
        e2e("EW24", "Clinical Nurse", "Graduates of a Nursing program.", structure="degree_only", degree="any", field="Nursing",
            unrelated="Economics", related="Health Sciences", skills=["Med passes", "Assessments", "Charting"], duty="Passed meds and charted assessments",
            transfer=("Home Health Aide", "Charted vitals"), kind_role="Staff Nurse", other_role=("Hospital Unit Clerk", "Answered unit phones"),
            duty_kind="Did bedside nursing care", unrelated_role="Carpenter"),
        e2e("EW25", "Hydrogeologist", "Applicants holding a degree in Geology or Earth Science.", structure="degree_only", degree="any",
            fields=["geology", "earth science"], field="Geology", unrelated="English", related="Environmental Science",
            skills=["Well logs", "Groundwater models", "Field sampling"], duty="Logged wells and modeled groundwater",
            transfer=("Well Driller Helper", "Collected samples"), kind_role="Geology Technician", other_role=("Mining Truck Driver", "Hauled ore"),
            duty_kind="Did hydrogeology fieldwork", unrelated_role="Server"),
        e2e("EW26", "Economist", "Graduates of an Economics master's program.", structure="degree_only", degree="master", field="Economics",
            unrelated="Sculpture", related="Statistics", level="master", style="master_arts", skills=["Stata", "Forecasting", "Policy briefs"],
            duty="Built forecasts in Stata", transfer=("Bank Analyst", "Wrote briefs"), kind_role="Economic Analyst",
            other_role=("Research Assistant", "Ran surveys"), duty_kind="Did economic forecasting", unrelated_role="Cook"),
        e2e("EW27", "Art Teacher", "Fine Arts majors who have completed their degree.", structure="degree_only", degree="any", field="Fine Arts",
            unrelated="Accounting", related="Art History", completed_required=True, style="bachelor_arts",
            skills=["Unit planning", "Ceramics", "Classroom management"], duty="Taught ceramics and drawing classes",
            transfer=("Art Supply Clerk", "Ran craft demos"), kind_role="Art Instructor", other_role=("School Bus Monitor", "Supervised riders"),
            duty_kind="Taught art lessons to middle schoolers", unrelated_role="Welder"),
        e2e("EW28", "Fire Inspector", "Short of a degree? Then four years of fire prevention work is the bar.", [["any"], [4]], fields=[],
            field="Fire Science", unrelated="Dance", related="Emergency Management", skills=["Code inspections", "Sprinkler tests", "Reports"],
            duty="Inspected buildings for fire code", transfer=("Security Patrol Officer", "Checked fire doors"), kind_role="Fire Prevention Officer",
            other_role=("Fire Station Cook", "Cooked crew meals"), duty_kind="Did fire prevention inspections", unrelated_role="Florist"),
        e2e("EW29", "Gallery Registrar", "The associate degree may be waived for applicants with substantial relevant experience.",
            [["associate"], ["equivalent"]], fields=[], field="Museum Studies", unrelated="Physics", related="Art History", level="associate",
            skills=["Loans", "Condition reports", "Collections database"], duty="Wrote condition reports and managed loans",
            transfer=("Auction House Porter", "Handled artworks"), kind_role="Collections Registrar",
            other_role=("Museum Security Guard", "Patrolled galleries"), duty_kind="Did registrar work for traveling exhibitions",
            unrelated_role="Mover"),
        e2e("EW30", "Benefits Analyst", "Five years of benefits work, or any equivalent combination of training and experience.",
            [[5], ["combination"]], fields=[], field="Human Resources", unrelated="Biology", related="Business Administration",
            skills=["Open enrollment", "Benefits audits", "Excel"], duty="Ran open enrollment and benefits audits",
            transfer=("Insurance Call Agent", "Explained plan options"), kind_role="Benefits Specialist",
            other_role=("Recruiting Coordinator", "Scheduled interviews"), duty_kind="Handled benefits administration for 900 staff",
            unrelated_role="Lifeguard"),
        e2e("EW31", "Rail Conductor", "A degree in Transportation Management, or alternatively two years as a freight conductor.",
            [["any"], [2]], field="Transportation Management", unrelated="Poetry", related="Logistics",
            skills=["Switching", "Air brake tests", "Track warrants"], duty="Switched cars and ran air brake tests",
            transfer=("Bus Driver", "Did pre-trip brake tests"), kind_role="Freight Conductor", other_role=("Station Ticket Agent", "Sold tickets"),
            duty_kind="Worked freight trains as conductor", role="Conductor", unrelated_role="Hair Stylist"),
        e2e("EW32", "Database Administrator", "Bachelor's in Information Systems, or six years administering production databases.",
            [["bachelor"], [6]], field="Information Systems", unrelated="History", related="Computer Science",
            skills=["PostgreSQL", "Backups", "Query tuning"], duty="Tuned PostgreSQL queries and ran backups",
            transfer=("Data Entry Lead", "Ran nightly backups"), kind_role="Database Engineer", other_role=("Help Desk Technician", "Reset passwords"),
            duty_kind="Administered production databases on PostgreSQL", unrelated_role="Janitor"),
        e2e("EW33", "Greenhouse Grower", "An associate degree in Horticultural Science - otherwise three years of greenhouse growing.",
            [["associate"], [3]], field="Horticultural Science", unrelated="Theatre", related="Agriculture", level="associate",
            skills=["Fertigation", "Pest scouting", "Climate control"], duty="Managed fertigation and pest scouting",
            transfer=("Garden Center Clerk", "Advised on pests"), kind_role="Greenhouse Technician",
            other_role=("Garden Center Cashier", "Rang up plants"), duty_kind="Did greenhouse growing of vegetable starts",
            unrelated_role="Bank Teller"),
        e2e("EW34", "Title Examiner", "Without a degree, you'd need five years of title search experience.", [["any"], [5]], fields=[],
            field="Real Estate", unrelated="Chemistry", related="Finance", skills=["Chain of title", "Liens", "County records"],
            duty="Searched chains of title and liens", transfer=("Courthouse Records Clerk", "Pulled county records"),
            kind_role="Title Searcher", other_role=("Real Estate Photographer", "Photographed listings"),
            duty_kind="Did title search work for closings", unrelated_role="Baker"),
    ]


def main():
    write("qualification_phase4d24_heldout.json", heldout_postings(), "heldout")
    write("qualification_phase4d24_e2e_heldout.json", e2e_cases(heldout_e2e_posts(), "heldout"), "heldout")


if __name__ == "__main__":
    main()
