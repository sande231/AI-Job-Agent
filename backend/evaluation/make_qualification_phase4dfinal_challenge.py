"""
Phase 4D FINAL (qualification safety containment): writes the small CHALLENGE
sets (labels 4d24.1, ground_truth/phase4d24_qualification_policy.md, and
ground_truth/phase4dfinal_containment_policy.md): postings and an end-to-end
applicant set. Written once, BEFORE any safeguard (A-E) is implemented; the
files are committed and pinned.

    venv/bin/python -m evaluation.make_qualification_phase4dfinal_challenge

Only evaluation/phase4dfinal_qualification.py --challenge-once and
--challenge-original read the files this writes. They cover the five
structures of the containment policy (A degree details of an alternative,
B a degree that cannot be read, C a duty naming only the object of the work,
D degree and years in one statement with no clear relation, E years in a
descriptive sentence) with new occupations, fields and wording, plus plain
requirements whose years must stay mandatory (the cost of the safeguards).

Not independent: the same author wrote the safeguards' design (policy) and
these cases, knowing the five structures. They are a check against fitting
the exposed examples word for word, not real-world validation. Everything is
synthetic.
"""

from evaluation import make_qualification_phase4d24 as maker
from evaluation.make_qualification_phase4d23 import alt, cum, plain, posting, unclear
from evaluation.make_qualification_phase4d24 import e2e, e2e_cases

maker.DATES.setdefault("challenge", {
    "done": "Oct 2010 - Jul 2014", "recent": "Oct 2021 - Jul 2025", "going": "Oct 2025 - Jul 2029 (expected)",
    "long": "Nov 2018 - Oct 2024", "short": "Mar 2025 - Aug 2025", "year": "2018 - 2024",
    "hs": "High School Diploma, Example Orchard High School, 2009", "school": "Example Glacier University",
    "college": "Example Mesa College", "long_before": "Mar 2013 - Feb 2019"})

ABOUT = ["About the team: a cooperative of workshops and field crews serving four counties.",
         "Perks: a four-day week in winter and a yearly tool allowance."]


def challenge_postings():
    c = []
    n = iter(range(1, 200))

    def add(title, lines, lab, kinds, heading=True):
        lines = lines if isinstance(lines, list) else [lines]
        body = (["What you bring:"] + [f"- {x}" for x in lines]) if heading else lines
        c.append(posting(f"XC{next(n):03d}", "challenge", title, [ABOUT[0], *body, ABOUT[1]], lab, kinds))

    # ---- A: an alternative whose degree path is stated in the sentence before it
    add("Dental Lab Technician", "Associate degree in Dental Laboratory Technology. No degree? Five years of crown fabrication "
        "experience instead.", alt(["associate"], [5], fields=["Dental Laboratory Technology"], conditional=True), ["A", "question"])
    add("Museum Registrar", "A master's degree in Museum Studies is needed. The degree can be waived for applicants with six years "
        "of collections management experience.", alt(["master"], [6], fields=["Museum Studies"]), ["A", "waiver"])
    add("Court Reporter", "Associate degree in Court Reporting. Lacking that degree, four years of stenography work also qualifies.",
        alt(["associate"], [4], fields=["Court Reporting"], conditional=True), ["A", "lacking"])
    add("Sign Language Interpreter", "Bachelor's degree in Interpreting. If you have no degree, then seven years of ASL "
        "interpreting experience.", alt(["bachelor"], [7], fields=["Interpreting"], conditional=True), ["A", "if_no_degree"])
    add("Golf Course Superintendent", "A bachelor's degree in Turfgrass Science. We can set this aside for applicants with five "
        "years of greenkeeping experience.", alt(["bachelor"], [5], fields=["Turfgrass Science"]), ["A", "set_aside"])
    add("Locomotive Engineer", "An associate degree in Rail Operations. No degree? Then six years of freight train experience.",
        alt(["associate"], [6], fields=["Rail Operations"], conditional=True), ["A", "question"], heading=False)

    # ---- B: a degree the posting asks for but this app cannot read
    add("Brewery Technician", "Fermentation Science degree and two years of brewhouse experience.",
        cum(2, fields=["Fermentation Science"]), ["B", "no_article"])
    add("Arborist", "Urban Forestry degree, plus three years of tree climbing experience.", cum(3, fields=["Urban Forestry"]),
        ["B", "no_article"])
    add("Bookbinder", "Book Arts degree required.", plain(fields=["Book Arts"]), ["B", "no_article", "degree_only"])
    add("Perfusionist", "Degree: Perfusion Science (four-year).", plain(fields=["Perfusion Science"]), ["B", "label"])

    # ---- D: degree and years in one statement with no clear relation
    add("Hydrologist", "A bachelor's degree in Hydrology is what we usually ask for; five years of stream gauging experience is "
        "treated the same way.", alt(["bachelor"], [5], fields=["Hydrology"]), ["D", "copula"])
    add("Piano Technician", "Applicants who have eight years of piano tuning behind them do not need the associate degree in Piano "
        "Technology.", alt(["associate"], [8], fields=["Piano Technology"]), ["D", "do_not_need"])
    add("Tour Guide", "Never finished a degree? Then three years of tour guiding experience will count.",
        alt(["any"], [3], conditional=True), ["D", "question"])
    add("Cartographer", "Bachelor's degree in Geography is the usual route, though four years of map production work is "
        "also a route in.", alt(["bachelor"], [4], fields=["Geography"]), ["D", "copula"])
    add("Farrier", "A certificate or associate degree in Farrier Science counts, and so do five years of hoof care experience.",
        alt(["associate"], [5], fields=["Farrier Science"]), ["D", "so_do"])
    add("Audiology Assistant", "An associate degree in Hearing Science; two years of hearing aid fitting experience may be "
        "considered as well.", alt(["associate"], [2], fields=["Hearing Science"]), ["D", "considered"])

    # ---- E: years in a descriptive sentence (under "What you bring:" or in a paragraph)
    add("Ship Pilot", "Four years of harbor piloting experience would round out your profile nicely.", plain(pref=4),
        ["E", "descriptive"])
    add("Tax Preparer", "Two years of tax season work is something we notice.", plain(pref=2), ["E", "descriptive"])
    add("Catering Manager", "Three years of banquet experience goes a long way here.", plain(pref=3), ["E", "descriptive"])
    add("Dispatcher", "Experience of two years in fleet dispatch counts in your favour.", plain(pref=2), ["E", "descriptive"])
    add("Lab Courier", "We have seen people with one year of courier work do well in this job.", plain(unconf=1),
        ["E", "descriptive"], heading=False)
    add("Glazier", "Three years of glass installation is what most of our crew started with.", plain(unconf=3),
        ["E", "descriptive"])

    # ---- Plain requirements whose years must stay mandatory (recall)
    add("Locksmith", "Five years of locksmithing experience.", plain(req=5), ["keep", "bare_item"])
    add("Stenographer", "At least four years of court reporting experience is required.", plain(req=4), ["keep", "obligation"])
    add("Bindery Operator", "Candidates must bring three years of bindery experience.", plain(req=3), ["keep", "obligation"])
    add("ASL Interpreter", "Four years of sign language interpreting experience is essential.", plain(req=4), ["keep", "essential"])
    add("Brewer", "Three years of brewing experience is expected.", plain(req=3), ["keep", "expected"])
    add("Perfusion Tech", "A bachelor's degree in Perfusion Science and two years of clinical perfusion experience.",
        cum(2, fields=["Perfusion Science"]), ["keep", "cumulative"])
    add("Lab Chemist", "Bachelor's degree in Chemistry, 3+ years of lab experience.", cum(3, fields=["Chemistry"]),
        ["keep", "comma_list"])
    add("Credit Analyst", "Bachelor's degree in Finance is required; 4 years of credit analysis experience is also required.",
        cum(4, fields=["Finance"]), ["keep", "both_required"])
    add("Surveyor", "Bachelor's degree in Surveying. 3+ years of boundary survey experience.", cum(3, fields=["Surveying"]),
        ["keep", "two_sentences"])
    add("Arborist Lead", "You have five years of tree care experience and a valid driver's license.", plain(req=5),
        ["keep", "you_have"])
    add("Fleet Manager", "Minimum of six years of fleet operations experience.", plain(req=6), ["keep", "minimum"])

    # ---- Clear alternatives that must stay clear
    add("Tax Associate", "An associate degree in Accounting, or four years of tax preparation experience.",
        alt(["associate"], [4], fields=["Accounting"]), ["alternative", "keep"])
    add("Archivist", "A master's degree in Archival Studies or five years of archives experience.",
        alt(["master"], [5], fields=["Archival Studies"]), ["alternative", "keep"])
    add("Unclear Coordinator", "Degree and/or four years of program coordination experience.", unclear(), ["unclear", "keep"])
    return c


def challenge_e2e_posts():
    return [
        # A
        e2e("XE01", "Dental Lab Technician", "Associate degree in Dental Laboratory Technology. No degree? Five years of crown "
            "fabrication experience instead.", [["associate"], [5]], field="Dental Laboratory Technology", unrelated="Philosophy",
            related="Dental Hygiene", level="associate", skills=["Crowns", "Wax-ups", "Porcelain"],
            duty="Fabricated porcelain crowns and wax-ups", transfer=("Jewelry Repair Clerk", "Polished porcelain pieces"),
            kind_role="Crown Fabrication Technician", other_role=("Dental Office Receptionist", "Booked cleanings"),
            duty_kind="Did crown fabrication for a dental lab", unrelated_role="Parking Attendant"),
        e2e("XE02", "Museum Registrar", "A master's degree in Museum Studies is needed. The degree can be waived for applicants "
            "with six years of collections management experience.", [["master"], [6]], field="Museum Studies",
            unrelated="Mechanical Engineering", related="Art History", level="master",
            skills=["Accession records", "Loans", "Condition reports"], duty="Kept accession records and wrote condition reports",
            transfer=("Library Clerk", "Shelved rare books"), kind_role="Collections Manager",
            other_role=("Museum Gift Shop Clerk", "Sold catalogues"), duty_kind="Ran collections management for a county museum",
            unrelated_role="Bus Driver"),
        e2e("XE03", "Court Reporter", "Associate degree in Court Reporting. Lacking that degree, four years of stenography work "
            "also qualifies.", [["associate"], [4]], field="Court Reporting", unrelated="Zoology", related="Paralegal Studies",
            level="associate", skills=["Stenotype", "Transcripts", "Realtime captioning"],
            duty="Took stenotype records and produced transcripts", transfer=("Medical Transcriptionist", "Typed clinic dictation"),
            kind_role="Stenographer", other_role=("Courthouse Clerk", "Filed motions"), duty_kind="Did stenography work for depositions",
            unrelated_role="Florist"),
        # B
        e2e("XE04", "Brewery Technician", "Fermentation Science degree and two years of brewhouse experience.", structure="cumulative",
            req_years=2, degree="any", field="Fermentation Science", unrelated="Sociology", related="Food Science",
            skills=["Wort boiling", "Yeast pitching", "CIP"], duty="Boiled wort and ran CIP cycles",
            transfer=("Winery Cellar Hand", "Cleaned tanks"), kind_role="Brewhouse Operator",
            other_role=("Taproom Server", "Poured beer for guests"), duty_kind="Ran brewhouse shifts for a craft brewery",
            unrelated_role="Receptionist"),
        e2e("XE05", "Arborist", "Urban Forestry degree, plus three years of tree climbing experience.", structure="cumulative",
            req_years=3, degree="any", field="Urban Forestry", unrelated="Accounting", related="Horticulture",
            skills=["Rigging", "Chainsaw", "Tree risk assessment"], duty="Rigged limbs and assessed tree risk",
            transfer=("Window Washer", "Worked at height in harnesses"), kind_role="Tree Climber",
            other_role=("Garden Center Cashier", "Sold saplings"), duty_kind="Did tree climbing for a city crew",
            unrelated_role="Teller"),
        # C (the related role's duty names only the object of the work)
        e2e("XE06", "Dietary Manager", "A bachelor's degree in Dietetics or 3+ years of menu planning experience.", [["bachelor"], [3]],
            field="Dietetics", unrelated="Astronomy", related="Nutrition", skills=["Menus", "Food costs", "Allergen charts"],
            duty="Planned menus and tracked food costs", transfer=("Grocery Stocker", "Changed the deli menu boards"),
            kind_role="Menu Planner", other_role=("Cafeteria Cashier", "Rang up meals"),
            duty_kind="Planned weekly menus for a care home kitchen", unrelated_role="Locksmith"),
        e2e("XE07", "Volunteer Coordinator", "A bachelor's degree in Nonprofit Management or 4 years of volunteer coordination "
            "experience.", [["bachelor"], [4]], field="Nonprofit Management", unrelated="Chemistry", related="Social Work",
            skills=["Rosters", "Onboarding", "Recognition events"], duty="Built rosters and onboarded volunteers",
            transfer=("Church Greeter", "Welcomed volunteers at the door"), kind_role="Volunteer Program Coordinator",
            other_role=("Food Bank Driver", "Delivered food boxes"), duty_kind="Coordinated weekend volunteers for a food bank",
            unrelated_role="Welder"),
        e2e("XE08", "Property Manager", "A bachelor's degree in Real Estate Management, or five full years of property management experience.",
            [["bachelor"], [5]], field="Real Estate Management", unrelated="Music", related="Business Administration",
            skills=["Leases", "Rent rolls", "Vendor bids"], duty="Managed leases, rent rolls and vendor bids",
            transfer=("Real Estate Photographer", "Photographed rental properties"), kind_role="Property Management Associate",
            other_role=("Apartment Leasing Agent", "Showed units"), duty_kind="Managed rental properties for an owner group",
            unrelated_role="Barista"),
        # D
        e2e("XE09", "Hydrologist", "A bachelor's degree in Hydrology is what we usually ask for; five years of stream gauging "
            "experience is treated the same way.", [["bachelor"], [5]], field="Hydrology", unrelated="Theatre",
            related="Geology", skills=["Stream gauging", "HEC-RAS", "Water sampling"], duty="Ran stream gauging and HEC-RAS models",
            transfer=("Fishing Guide", "Read river levels"), kind_role="Stream Gauging Technician",
            other_role=("Water Utility Billing Clerk", "Sent water bills"), duty_kind="Did stream gauging for the state survey",
            unrelated_role="Cook"),
        e2e("XE10", "Piano Technician", "Applicants who have eight years of piano tuning behind them do not need the associate "
            "degree in Piano Technology.", [["associate"], [8]], fields=[], field="Piano Technology", unrelated="Biology",
            related="Music", level="associate", skills=["Tuning", "Regulation", "Voicing"], duty="Tuned and regulated grand pianos",
            transfer=("Guitar Shop Clerk", "Restrung guitars"), kind_role="Piano Tuner",
            other_role=("Music Store Cashier", "Sold sheet music"), duty_kind="Did piano tuning for schools and churches",
            unrelated_role="Painter"),
        e2e("XE11", "Tour Guide", "Never finished a degree? Then three years of tour guiding experience will count.",
            [["any"], [3]], fields=[], field="Tourism", unrelated="Physics", related="History",
            skills=["Storytelling", "Group safety", "Route planning"], duty="Led walking tours and planned routes",
            transfer=("Museum Docent Volunteer", "Explained exhibits"), kind_role="Tour Leader",
            other_role=("Hotel Concierge", "Booked tours for guests"), duty_kind="Did tour guiding for a city tours company",
            unrelated_role="Plumber"),
        # E
        e2e("XE12", "Cartographer", ["- A bachelor's degree in Cartography.",
                                     "- Two years of GIS mapping experience would round out your profile nicely."],
            structure="degree_only", degree="bachelor", field="Cartography", unrelated="Dance", related="Geography",
            skills=["ArcGIS", "Map layouts", "Symbology"], duty="Built ArcGIS map layouts", transfer=("Print Shop Clerk", "Printed maps"),
            kind_role="GIS Mapping Technician", other_role=("Survey Office Clerk", "Filed plats"),
            duty_kind="Did GIS mapping for a county office", unrelated_role="Security Guard"),
        # Legitimate cases whose recognition must stay
        e2e("XE13", "Perfusion Technologist", "A bachelor's degree in Perfusion Science and two years of clinical perfusion "
            "experience.", structure="cumulative", req_years=2, degree="bachelor", field="Perfusion Science", unrelated="Marketing",
            related="Biomedical Engineering", skills=["Bypass circuits", "ECMO", "Blood gases"], duty="Primed bypass circuits and ran ECMO",
            transfer=("Lab Courier", "Delivered blood samples"), kind_role="Perfusion Assistant",
            other_role=("Surgical Scheduler", "Booked operating rooms"), duty_kind="Did clinical perfusion for cardiac surgery",
            unrelated_role="Carpenter"),
        e2e("XE14", "Tax Associate", "An associate degree in Accounting, or four years of tax preparation experience.",
            [["associate"], [4]], field="Accounting", unrelated="Film Studies", related="Finance", level="associate",
            skills=["Tax returns", "Schedules", "Client interviews"], duty="Prepared tax returns and schedules",
            transfer=("Bank Teller", "Explained account fees"), kind_role="Tax Preparer",
            other_role=("Insurance Clerk", "Filed claims"), duty_kind="Did tax preparation for small businesses",
            unrelated_role="Housekeeper"),
    ]


def main():
    maker.write("qualification_phase4dfinal_challenge.json", challenge_postings(), "challenge")
    maker.write("qualification_phase4dfinal_e2e_challenge.json", e2e_cases(challenge_e2e_posts(), "challenge"), "challenge")


if __name__ == "__main__":
    main()
