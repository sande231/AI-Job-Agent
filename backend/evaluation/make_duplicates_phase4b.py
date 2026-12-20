"""
Phase 4B: builds the frozen duplicate-detection evaluation set.

Run once; the output is committed and pinned by SHA-256 in
test_phase4b_evaluation.py. Do not edit the output by hand, and do not
rerun after the decision policy is frozen (a change would show in the
pinned hashes).

    cd backend && venv/bin/python -m evaluation.make_duplicates_phase4b

Every employer, person, link and identifier is invented (example.*
domains). Nothing describes a real company.

How the set is built (see ground_truth/phase4b_label_guide.md):
  - Each company has a career area, an applicant-tracking setup (feed G,
    feed L, the public board, or none) and a handful of OPPORTUNITIES
    (underlying openings). Opportunities of one company are written from
    shared templates, on purpose: siblings differ by team, season,
    cohort, level, location or employment type, which gives realistic
    hard negatives.
  - Each opportunity is published as one or more SOURCE POSTINGS by five
    simulated providers, each with its own habits (fixed below, before any
    duplicate rule was written): what identifiers it gives, how it writes
    titles, companies and locations, whether descriptions are complete.
  - The truth (which opportunity a posting came from) is known by
    construction and stored apart from the postings
    (ground_truth/duplicates_phase4b_labels.json). Pairs whose evidence a
    careful reader could not settle from the postings alone are flagged
    ambiguous, with the reason.
  - Development and held-out data are split BY COMPANY (so no opportunity
    and no company template appears in both).
"""

import hashlib
import json
import random
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"
TRUTH = HERE / "ground_truth"
SEED = 4242

# ---------------------------------------------------------------------------
# The five simulated providers (their habits are fixed here, before rules).
# ---------------------------------------------------------------------------

PROVIDERS = {
    "board_a": {"name": "Aggregator A", "source_type": "aggregator"},
    "board_b": {"name": "Aggregator B", "source_type": "aggregator"},
    "feed_g": {"name": "Employer Feed G", "source_type": "employer_feed"},
    "feed_l": {"name": "Employer Feed L", "source_type": "employer_feed"},
    "public": {"name": "Public Board", "source_type": "public_board"},
}

STATES = {"MD": "Maryland", "VA": "Virginia", "TX": "Texas", "PA": "Pennsylvania", "NY": "New York",
          "IL": "Illinois", "GA": "Georgia", "CO": "Colorado", "WA": "Washington", "NC": "North Carolina",
          "OH": "Ohio", "MA": "Massachusetts", "DC": "District of Columbia", "CA": "California"}

CITIES = [("Baltimore", "MD"), ("Towson", "MD"), ("Columbia", "MD"), ("Silver Spring", "MD"), ("Arlington", "VA"),
          ("Richmond", "VA"), ("Austin", "TX"), ("Dallas", "TX"), ("Philadelphia", "PA"), ("Pittsburgh", "PA"),
          ("Albany", "NY"), ("Chicago", "IL"), ("Atlanta", "GA"), ("Denver", "CO"), ("Seattle", "WA"),
          ("Raleigh", "NC"), ("Columbus", "OH"), ("Boston", "MA"), ("Washington", "DC"), ("Sacramento", "CA")]

# ---------------------------------------------------------------------------
# Role templates by career area (hand-written).
# ---------------------------------------------------------------------------

AREAS = {
    "software_internship": {
        "titles": ["Software Engineering Intern", "Software Engineer Intern", "Backend Engineering Intern"],
        "teams": ["Payments", "Search", "Mobile", "Platform", "Developer Tools", "Checkout"],
        "duties": ["build and test REST APIs in Python", "fix bugs reported by the support team",
                   "write unit and integration tests", "review pull requests with a mentor",
                   "improve the performance of database queries", "add logging and metrics to services",
                   "pair with engineers on new features", "document internal tools for other teams"],
        "quals": ["pursuing a degree in computer science or a related field", "experience with Python, Java or Go",
                  "familiarity with Git and code review", "comfort with SQL", "a class project that shipped working code"],
        "intern": True,
    },
    "data_science": {
        "titles": ["Data Scientist", "Data Analyst", "Analytics Engineer"],
        "teams": ["Marketing Analytics", "Supply Chain", "Risk", "Product Insights", "Customer Growth"],
        "duties": ["build forecasting models in Python", "write SQL to prepare clean datasets",
                   "design and analyze A/B tests", "build dashboards in Tableau",
                   "present findings to business partners", "automate weekly reporting",
                   "partner with engineers to productionize models", "monitor data quality issues"],
        "quals": ["a degree in statistics, mathematics or a related field", "strong SQL and Python",
                  "experience with regression and classification", "clear written communication",
                  "experience with experiment design"],
    },
    "ai": {
        "titles": ["Machine Learning Engineer", "AI Engineer", "Applied Scientist"],
        "teams": ["Recommendations", "Document Understanding", "Speech", "Fraud Detection", "Search Ranking"],
        "duties": ["train and evaluate machine learning models", "build data pipelines for model training",
                   "deploy models behind low-latency APIs", "evaluate model fairness and robustness",
                   "write clear experiment reports", "tune retrieval and ranking systems",
                   "monitor models in production", "collaborate with product managers on requirements"],
        "quals": ["experience with PyTorch or TensorFlow", "strong Python", "a degree in computer science or related field",
                  "experience shipping models to production", "understanding of evaluation metrics"],
    },
    "cybersecurity": {
        "titles": ["Security Analyst", "SOC Analyst", "Cybersecurity Engineer"],
        "teams": ["Threat Detection", "Incident Response", "Cloud Security", "Identity", "Vulnerability Management"],
        "duties": ["triage alerts in the SIEM", "investigate phishing reports", "run vulnerability scans and track fixes",
                   "write detection rules", "support incident response exercises", "review firewall and access changes",
                   "harden cloud configurations", "document runbooks for the on-call team"],
        "quals": ["Security+ or an equivalent certification", "familiarity with Splunk or a similar SIEM",
                  "networking fundamentals", "scripting in Python or PowerShell", "calm under pressure"],
    },
    "it_support": {
        "titles": ["IT Support Specialist", "Help Desk Technician", "Desktop Support Technician"],
        "teams": ["Service Desk", "Field Services", "End User Computing", "Onboarding"],
        "duties": ["resolve help desk tickets by phone and chat", "image and deploy laptops", "reset passwords in Active Directory",
                   "set up conference room equipment", "maintain the hardware inventory", "document fixes in the knowledge base",
                   "support new hires on their first day", "escalate network issues to the infrastructure team"],
        "quals": ["CompTIA A+ or equivalent experience", "Windows and macOS troubleshooting", "customer service skills",
                  "Microsoft 365 administration basics", "a valid driver's license for site visits"],
    },
    "administration": {
        "titles": ["Administrative Assistant", "Office Coordinator", "Executive Assistant"],
        "teams": ["Finance Office", "Human Resources", "Facilities", "Executive Office", "Legal"],
        "duties": ["manage calendars and schedule meetings", "prepare documents and meeting minutes",
                   "order office supplies", "greet visitors and answer phones", "process expense reports",
                   "coordinate travel arrangements", "maintain filing systems", "support event planning"],
        "quals": ["two years of office experience", "Microsoft Word, Excel and Outlook", "strong organization",
                  "professional phone manner", "attention to detail"],
    },
    "finance": {
        "titles": ["Staff Accountant", "Financial Analyst", "Accounts Payable Specialist"],
        "teams": ["Corporate Finance", "Revenue", "Treasury", "Payroll", "Planning"],
        "duties": ["reconcile general ledger accounts", "process vendor invoices", "prepare month-end journal entries",
                   "build budget variance reports", "support the annual audit", "maintain fixed asset records",
                   "analyze cash flow forecasts", "answer vendor payment questions"],
        "quals": ["a bachelor's degree in accounting or finance", "advanced Excel", "experience with an ERP system",
                  "knowledge of GAAP", "accuracy with numbers"],
    },
    "customer_support": {
        "titles": ["Customer Support Representative", "Customer Success Associate", "Call Center Representative"],
        "teams": ["Billing", "Technical Support", "Onboarding", "Retention", "Small Business"],
        "duties": ["answer customer calls and chats", "resolve billing questions", "log cases in the CRM",
                   "escalate technical issues", "follow up on open tickets", "explain product features",
                   "process returns and refunds", "share customer feedback with the product team"],
        "quals": ["one year of customer service experience", "clear spoken and written English", "patience and empathy",
                  "comfort with a CRM", "typing 40 words per minute"],
    },
    "marketing": {
        "titles": ["Marketing Coordinator", "Digital Marketing Specialist", "Content Marketing Associate"],
        "teams": ["Brand", "Lifecycle", "Social Media", "Events", "Partner Marketing"],
        "duties": ["plan and schedule social media posts", "write email campaigns", "track campaign performance",
                   "coordinate trade show logistics", "update website content", "manage the content calendar",
                   "work with designers on assets", "report weekly marketing metrics"],
        "quals": ["a degree in marketing or communications", "experience with Google Analytics", "strong writing",
                  "familiarity with HubSpot or Mailchimp", "organized and deadline-driven"],
    },
    "healthcare_admin": {
        "titles": ["Patient Access Representative", "Medical Office Coordinator", "Health Information Specialist"],
        "teams": ["Cardiology Clinic", "Emergency Department", "Pediatrics", "Radiology", "Outpatient Surgery"],
        "duties": ["register patients and verify insurance", "schedule appointments", "collect copays",
                   "maintain electronic health records", "answer patient questions by phone", "process referrals",
                   "protect patient privacy under HIPAA", "coordinate with nurses and physicians"],
        "quals": ["one year of medical office experience", "knowledge of medical terminology", "experience with Epic or Cerner",
                  "customer service skills", "high school diploma or equivalent"],
    },
    "education": {
        "titles": ["Instructional Assistant", "Academic Advisor", "Curriculum Coordinator"],
        "teams": ["Elementary Programs", "Adult Education", "STEM Outreach", "Student Services", "Special Education"],
        "duties": ["support classroom instruction", "advise students on course selection", "track student progress",
                   "prepare learning materials", "coordinate tutoring sessions", "communicate with families",
                   "organize enrichment programs", "maintain student records"],
        "quals": ["a bachelor's degree in education or a related field", "experience working with students",
                  "strong communication", "organization skills", "a background check"],
    },
    "operations": {
        "titles": ["Operations Coordinator", "Logistics Associate", "Warehouse Supervisor"],
        "teams": ["Inbound", "Outbound", "Inventory Control", "Fleet", "Fulfillment"],
        "duties": ["coordinate daily shipments", "track inventory levels", "schedule shift coverage",
                   "resolve carrier delays", "enforce safety procedures", "prepare operations reports",
                   "train new associates", "improve picking and packing processes"],
        "quals": ["two years of operations experience", "comfort with warehouse systems", "forklift certification is a plus",
                  "problem solving", "ability to lift 50 pounds"],
    },
}

EXPERIENCED = {"data_science", "ai", "cybersecurity", "finance", "operations"}

COMPANY_WORDS = ["Northwind", "Bluefin", "Harborview", "Copperline", "Meridian", "Tallgrass", "Silverleaf", "Redwood",
                 "Lakeshore", "Brightpath", "Ironbridge", "Cedarbrook", "Summitview", "Pinecrest", "Riverbend",
                 "Stonegate", "Goldcrest", "Maplewood", "Clearwater", "Highland", "Oakridge", "Westbrook", "Fairhaven",
                 "Larkspur", "Granite", "Juniper", "Willowmere", "Foxglove", "Kestrel", "Bramble", "Hollis", "Ashford",
                 "Marlow", "Prairie", "Seabright", "Thornfield", "Evergreen", "Windward", "Crescent", "Bellmont",
                 "Corbel", "Dunmore", "Elmstead", "Fenwick", "Glenrock", "Halcyon", "Ivybridge", "Jasper"]
COMPANY_TAILS = {"software_internship": "Software", "data_science": "Analytics", "ai": "AI Labs",
                 "cybersecurity": "Security", "it_support": "IT Services", "administration": "Partners",
                 "finance": "Financial", "customer_support": "Telecom", "marketing": "Media",
                 "healthcare_admin": "Health", "education": "Public Schools", "operations": "Logistics"}
LEGAL = ["Inc.", "LLC", "Corporation", "Group", "Co."]
PUBLIC_AREAS = {"education", "healthcare_admin", "administration", "it_support"}

INTROS = [
    "{c} has served its community for more than 40 years and is proud of a culture built on trust.",
    "At {c}, we believe great work starts with great people, and we invest in every member of our team.",
    "{c} is a growing organization with offices across the region and a mission to make everyday life easier.",
]
EEO = ("{c} is an equal opportunity employer. All qualified applicants will receive consideration for employment "
       "without regard to race, color, religion, sex, sexual orientation, gender identity, national origin, disability "
       "or veteran status. Reasonable accommodations are available on request.")
BENEFITS = ("Benefits include medical, dental and vision insurance, a 401(k) plan with company match, paid time off "
            "and tuition assistance.")


class Gen:
    def __init__(self):
        self.r = random.Random(SEED)
        self.counter = 0

    def num(self, digits):
        return str(self.r.randrange(10 ** (digits - 1), 10 ** digits))

    def uid(self):
        return str(uuid.UUID(int=self.r.getrandbits(128), version=4))


# ---------------------------------------------------------------------------
# Companies and opportunities
# ---------------------------------------------------------------------------

def make_companies(g):
    areas = list(AREAS)
    words = list(COMPANY_WORDS)
    g.r.shuffle(words)
    companies = []
    for index in range(48):
        area = areas[index % len(areas)]
        word = words[index]
        name = f"{word} {COMPANY_TAILS[area]}"
        if index % 11 == 3:
            name = name.replace("e", "é", 1) if "e" in name else name  # a Unicode spelling
        ats = ["feed_g", "feed_l", "feed_g", "feed_l", None][index % 5]
        if area in PUBLIC_AREAS and index // 12 < 2:
            ats = "public"
        companies.append({
            "name": name,
            "legal": LEGAL[index % len(LEGAL)],
            "slug": word.lower(),
            "area": area,
            "ats": ats,
            "intro_first": index % 2 == 0,  # whether descriptions start with the company introduction
            # By company, in blocks of 12: each split has every career area.
            "split": "dev" if (index // 12) % 2 == 0 else "heldout",
        })
    return companies


def sentence_list(items):
    return "; ".join(items)


def opportunity_text(company, area, title, team, duties, quals, location_text, extra=""):
    """The employer's full description (plain text with bullet lines)."""
    intro = INTROS[hash_index(company["name"], len(INTROS))].format(c=company["name"])
    role = (f"The {team} team is hiring a {title} to join us in {location_text}. "
            f"In this role you will work closely with the {team} group on day-to-day priorities. {extra}").strip()
    body = ["What you will do:"] + [f"- {d.capitalize()}." for d in duties] + ["What you bring:"] + \
        [f"- {q.capitalize()}." for q in quals]
    parts = ([intro, role] if company["intro_first"] else [role, intro]) + body + \
        [BENEFITS, EEO.format(c=company["name"])]
    return "\n".join(parts)


def hash_index(text, n):
    return int(hashlib.sha256(text.encode()).hexdigest(), 16) % n


def city_text(city, state):
    return f"{city}, {state}"


def make_opportunities(g, company):
    """3-8 opportunities per company, with deliberate siblings (hard negatives)."""
    area = company["area"]
    spec = AREAS[area]
    r = g.r
    home = CITIES[hash_index(company["name"], len(CITIES))]
    opportunities = []

    def new(title, team, location, **extra):
        duties = r.sample(spec["duties"], 5)
        quals = r.sample(spec["quals"], 3)
        opp = {
            "company": company, "area": area, "title": title, "team": team, "location": location,
            "duties": duties, "quals": quals, "tags": [], "req": None, "remote_region": None,
            "employment": "internship" if spec.get("intern") or "Intern" in title else "full_time",
            "posted_day": r.randrange(1, 25), "salary": None, "multi": None, "extra": "",
        }
        opp.update(extra)
        if r.random() < 0.5:
            low = r.choice([18, 22, 25, 30]) if opp["employment"] == "internship" else r.choice([45, 52, 60, 75, 90])
            opp["salary"] = (low * 1000, int(low * 1000 * 1.2)) if low > 40 else (low, low + 4)
        opportunities.append(opp)
        return opp

    base_title = spec["titles"][hash_index(company["slug"], len(spec["titles"]))]
    teams = list(spec["teams"])
    r.shuffle(teams)
    loc = {"kind": "city", "city": home}

    # 1. Two openings with the same title and location for separate teams
    #    (same template): the classic hard negative.
    a = new(base_title, teams[0], loc)
    b = new(base_title, teams[1], loc)
    a["tags"].append("separate_teams")
    b["tags"].append("separate_teams")
    a["sibling_of"] = b["sibling_of"] = None

    # 2. Area-specific sibling kinds.
    if spec.get("intern"):
        s1 = new(f"{base_title} - Summer 2027", teams[2], loc)
        s2 = new(f"{base_title} - Fall 2027", teams[2], loc, duties=s1["duties"], quals=s1["quals"])
        s1["tags"].append("seasonal")
        s2["tags"].append("seasonal")
        g1 = new("Software Engineer, New Grad 2026", teams[3], {"kind": "remote", "region": "US"})
        g2 = new("Software Engineer, New Grad 2027", teams[3], {"kind": "remote", "region": "US"},
                 duties=g1["duties"], quals=g1["quals"])
        for o in (g1, g2):
            o["tags"].append("cohort")
            o["employment"] = "full_time"
    elif area in EXPERIENCED:
        j = new(f"Junior {base_title}", teams[2], loc)
        s = new(f"Senior {base_title}", teams[2], loc, duties=j["duties"], quals=j["quals"])
        j["tags"].append("levels")
        s["tags"].append("levels")
        i = new(f"{base_title} Intern", teams[3], loc)
        i["tags"].append("intern_vs_full_time")
        i["employment"] = "internship"
    else:
        other_city = CITIES[(CITIES.index(home) + 3) % len(CITIES)]
        l1 = new(base_title, teams[2], {"kind": "city", "city": home})
        l2 = new(base_title, teams[2], {"kind": "city", "city": other_city}, duties=l1["duties"], quals=l1["quals"])
        l1["tags"].append("location_specific")
        l2["tags"].append("location_specific")
        p = new(f"{base_title} (Part-Time)", teams[3], loc)
        p["tags"].append("part_time")
        p["employment"] = "part_time"

    # 3. Remote openings with different regional restrictions.
    if hash_index(company["slug"] + "r", 3) == 0:
        ru = new(base_title, teams[4 % len(teams)], {"kind": "remote", "region": "US"})
        rc = new(base_title, teams[4 % len(teams)], {"kind": "remote", "region": "Canada"},
                 duties=ru["duties"], quals=ru["quals"])
        ru["tags"].append("remote_regions")
        rc["tags"].append("remote_regions")

    # 4. A multi-location opening (one requisition, two cities).
    if hash_index(company["slug"] + "m", 2) == 0:
        second = CITIES[(CITIES.index(home) + 1) % len(CITIES)]
        m = new(spec["titles"][(spec["titles"].index(base_title) + 1) % 3], teams[1],
                {"kind": "multi", "cities": [home, second]})
        m["tags"].append("multi_location")

    # 5. A cancelled-and-recreated requisition: same text, new requisition.
    if hash_index(company["slug"] + "x", 3) == 0 and company["ats"] in ("feed_g", "public"):
        old = new(spec["titles"][(spec["titles"].index(base_title) + 2) % 3], teams[0], loc)
        recreated = new(old["title"], old["team"], loc, duties=old["duties"], quals=old["quals"],
                        posted_day=min(old["posted_day"] + 3, 28))
        old["tags"].append("recreated_requisition")
        recreated["tags"].append("recreated_requisition")
        old["recreated_pair"] = recreated["recreated_pair"] = True

    # 6. Two openings with an IDENTICAL template (same title, location and
    #    text, separate requisitions): indistinguishable without identifiers.
    if hash_index(company["slug"] + "t", 4) == 0:
        t1 = new(base_title, teams[0], loc, duties=a["duties"], quals=a["quals"])
        t1["tags"].append("identical_template")
        a["tags"].append("identical_template")
        t1["identical_to"] = id(a)
        a["identical_to"] = id(t1)

    for o in opportunities:
        o["location_text"] = location_display(o["location"])
    return opportunities


def location_display(loc):
    if loc["kind"] == "city":
        return city_text(*loc["city"])
    if loc["kind"] == "remote":
        return f"Remote ({loc['region']})"
    return " and ".join(city_text(*c) for c in loc["cities"])


# ---------------------------------------------------------------------------
# Provider renderings
# ---------------------------------------------------------------------------

def strip_lines(text):
    return " ".join(line.lstrip("- ").strip() for line in text.split("\n"))


def snippet(text, g, limit=None):
    plain = strip_lines(text)
    limit = limit or g.r.randrange(260, 480)
    if len(plain) <= limit:
        return plain
    cut = plain[:limit].rsplit(" ", 1)[0]
    return cut + "…"


def html_of(text):
    out, items = [], []
    for line in text.split("\n"):
        if line.startswith("- "):
            items.append(f"<li>{line[2:]}</li>")
            continue
        if items:
            out.append("<ul>" + "".join(items) + "</ul>")
            items = []
        out.append(f"<p>{line}</p>")
    if items:
        out.append("<ul>" + "".join(items) + "</ul>")
    return "".join(out).replace("401(k)", "401(k)&nbsp;").replace(" & ", " &amp; ")


ABBREVIATIONS = [("Senior", "Sr."), ("Junior", "Jr."), ("Engineering", "Eng."), ("Administrative", "Admin"),
                 ("Representative", "Rep"), ("Specialist", "Spec."), ("Coordinator", "Coord."),
                 ("Technician", "Tech"), ("Assistant", "Asst.")]


def title_variant(g, title, provider):
    r = g.r
    t = title
    if provider == "board_a":
        if r.random() < 0.35:
            for long, short in ABBREVIATIONS:
                if long in t:
                    t = t.replace(long, short)
                    break
        if r.random() < 0.15:
            t = t.upper()
        if r.random() < 0.2:
            t = t.replace(" - ", " – ").replace(", ", " - ")
    elif provider == "board_b":
        if r.random() < 0.25:
            t = t.replace(" - ", " / ").replace("(Part-Time)", "- Part Time")
        if r.random() < 0.15:
            t = "  " + t.lower() + " "
    return t


def company_variant(g, company, provider):
    name = company["name"]
    r = g.r
    if provider == "board_a":
        roll = r.random()
        if roll < 0.35:
            return f"{name} {company['legal']}"
        if roll < 0.45:
            return name.upper()
        if roll < 0.55 and "é" in name:
            return name.replace("é", "e")
    if provider == "board_b":
        roll = r.random()
        if roll < 0.25:
            return f"{name}, {company['legal'].rstrip('.')}"
        if roll < 0.31:
            # An abbreviation of the company (initials).
            return "".join(word[0] for word in name.split()).upper()
    if provider == "feed_l" and r.random() < 0.3:
        return name.replace(" and ", " & ")
    return name


def location_variant(g, opp, provider, city=None):
    loc = opp["location"]
    r = g.r
    if loc["kind"] == "remote":
        region = loc["region"]
        return {"board_a": "Remote" if region == "US" and r.random() < 0.5 else f"Remote - {region}",
                "board_b": f"Remote ({region} only)", "feed_g": f"Remote - {region}",
                "feed_l": f"Remote, {region}", "public": f"Remote - {region}"}[provider]
    cities = [city] if city else (loc["cities"] if loc["kind"] == "multi" else [loc["city"]])
    hybrid = hash_index(opp["company"]["slug"] + opp["title"], 3) == 0
    if provider == "board_a":
        return "; ".join(f"{c}, {STATES[s]}" for c, s in cities)
    if provider == "board_b":
        text = " / ".join(f"{c}, {s}" for c, s in cities)
        return text + (" (Hybrid)" if hybrid and r.random() < 0.5 else "")
    if provider == "feed_g":
        text = "; ".join(f"{c}, {s}" for c, s in cities)
        return ("Hybrid - " + text) if hybrid else text
    if provider == "feed_l":
        return "; ".join(f"{c}, {STATES[s]}, United States" for c, s in cities)
    return "; ".join(f"{c}, {s}" for c, s in cities)


def posted(day, shift):
    return f"2026-11-{min(28, day + shift):02d}T{9 + shift:02d}:00:00Z"


class Builder:
    def __init__(self, g):
        self.g = g
        self.postings = []
        self.truth = {}

    def add(self, opp, split, provider, **fields):
        self.g.counter += 1
        pid = f"{split}-{self.g.counter:04d}"
        meta = PROVIDERS[provider]
        record = {
            "posting_id": pid, "kind": "live", "provider": provider, "provider_name": meta["name"],
            "source_type": meta["source_type"], "provider_job_id": None, "title": None, "company": None,
            "location": None, "description": None, "description_partial": False, "posting_url": None,
            "application_url": None, "requisition_id": None, "posted_at": None, "employment_type": None,
            "salary_min": None, "salary_max": None, "salary_currency": None, "salary_period": None,
        }
        record.update(fields)
        self.postings.append(record)
        self.truth[pid] = {"opportunity": opp["opp_id"], "split": split, "area": opp["area"],
                           "tags": list(opp["tags"]), "agency": bool(fields.pop("_agency", False))}
        return record


def employer_ids(g, opp, company):
    """The opportunity's own identifiers on its employer's system."""
    if opp.get("employer_ids"):
        return opp["employer_ids"]
    ids = {"req": None, "g_id": None, "l_id": None, "public_id": None}
    if company["ats"] == "feed_g":
        ids["g_id"] = g.num(7)
        if g.r.random() < 0.6:
            ids["req"] = f"R-{g.num(5)}"
    elif company["ats"] == "feed_l":
        ids["l_id"] = g.uid()
        if g.r.random() < 0.3:
            ids["req"] = f"REQ-{g.num(4)}"
    elif company["ats"] == "public":
        ids["public_id"] = g.num(9)
        ids["req"] = f"ANN-27-{g.num(4)}"
    opp["employer_ids"] = ids
    return ids


def employer_urls(company, ids):
    urls = {}
    if ids["g_id"]:
        urls["canonical"] = f"https://jobs.ats-g.example/{company['slug']}/jobs/{ids['g_id']}"
        urls["alt"] = f"https://www.{company['slug']}.example/careers/openings?gh_jid={ids['g_id']}"
    elif ids["l_id"]:
        urls["canonical"] = f"https://jobs.ats-l.example/{company['slug']}/{ids['l_id']}"
        urls["alt"] = urls["canonical"] + "/apply"
    elif ids["public_id"]:
        urls["canonical"] = f"https://www.gov-board.example/job/{ids['public_id']}"
        urls["alt"] = urls["canonical"] + "?utm_source=boardb&utm_medium=feed"
    return urls


def render(builder, opp, split, plan):
    """Publish one opportunity on the providers in plan."""
    g, r = builder.g, builder.g.r
    company = opp["company"]
    full = opportunity_text(company, opp["area"], opp["title"], opp["team"], opp["duties"], opp["quals"],
                            opp["location_text"], opp.get("extra", ""))
    ids = employer_ids(g, opp, company)
    urls = employer_urls(company, ids)
    salary = opp["salary"]
    day = opp["posted_day"]

    for provider in plan:
        if provider == "feed_g":
            builder.add(opp, split, "feed_g", provider_job_id=ids["g_id"], title=opp["title"],
                        company=company_variant(g, company, provider), location=location_variant(g, opp, provider),
                        description=html_of(full), posting_url=urls["canonical"], application_url=urls["canonical"],
                        requisition_id=ids["req"], posted_at=posted(day, 0))
        elif provider == "feed_l":
            builder.add(opp, split, "feed_l", provider_job_id=ids["l_id"], title=opp["title"],
                        company=company_variant(g, company, provider), location=location_variant(g, opp, provider),
                        description=full, posting_url=urls["canonical"], application_url=urls["alt"],
                        requisition_id=ids["req"], posted_at=posted(day, 0),
                        employment_type={"internship": "Intern", "full_time": "Full-time",
                                         "part_time": "Part-time"}[opp["employment"]])
        elif provider == "public":
            builder.add(opp, split, "public", provider_job_id=ids["public_id"], title=opp["title"],
                        company=company_variant(g, company, provider), location=location_variant(g, opp, provider),
                        description=strip_lines(full), posting_url=urls["canonical"], application_url=urls["canonical"],
                        requisition_id=ids["req"], posted_at=posted(day, 0),
                        salary_min=salary[0] if salary else None, salary_max=salary[1] if salary else None,
                        salary_currency="USD" if salary else None,
                        salary_period=("per hour" if salary and salary[0] < 1000 else "per year") if salary else None,
                        employment_type="Full-time" if opp["employment"] != "part_time" else "Part-time")
        elif provider.startswith("board_a"):
            # Aggregator A: its own redirect link, a snippet, no requisition.
            cities = opp["location"]["cities"] if opp["location"]["kind"] == "multi" and provider == "board_a_split" else [None]
            for city in cities:
                ad = g.num(10)
                builder.add(opp, split, "board_a", provider_job_id=ad, title=title_variant(g, opp["title"], "board_a"),
                            company=company_variant(g, company, "board_a"),
                            location=location_variant(g, opp, "board_a", city=city),
                            description=snippet(full, g), description_partial=True,
                            posting_url=f"https://www.board-a.example/land/ad/{ad}?se={g.num(6)}&v={r.randrange(1, 9)}",
                            posted_at=posted(day, r.randrange(0, 3)),
                            employment_type={"internship": "full_time", "full_time": "full_time",
                                             "part_time": "part_time"}[opp["employment"]] if r.random() < 0.6 else None,
                            salary_min=salary[0] if salary and r.random() < 0.5 else None,
                            salary_max=salary[1] if salary and r.random() < 0.5 else None)
        elif provider == "board_b":
            own = f"bb-{g.num(6)}"
            partial = r.random() < 0.6
            application = None
            if urls and r.random() < 0.7:
                application = urls["alt"] if r.random() < 0.5 else urls["canonical"]
                if r.random() < 0.3:
                    application += ("&" if "?" in application else "?") + "utm_campaign=jobs"
            elif not urls:
                application = (f"https://www.{company['slug']}.example/careers" if r.random() < 0.5
                               else f"https://www.{company['slug']}.example/apply")
            empty = r.random() < 0.06
            builder.add(opp, split, "board_b", provider_job_id=own, title=title_variant(g, opp["title"], "board_b"),
                        company=company_variant(g, company, "board_b"), location=location_variant(g, opp, "board_b"),
                        description="" if empty else (snippet(full, g, r.randrange(500, 900)) if partial else strip_lines(full)),
                        description_partial=partial and not empty,
                        posting_url=f"https://board-b.example/jobs/{own}?ref=feed",
                        application_url=application,
                        requisition_id=ids["req"] if ids["req"] and r.random() < 0.5 else None,
                        posted_at=posted(day, r.randrange(0, 5)))


def provider_plan(g, opp):
    """Which providers publish this opportunity (habits fixed before rules)."""
    r = g.r
    company = opp["company"]
    plan = []
    feed = company["ats"]
    if feed and r.random() < 0.9:
        plan.append(feed)
    if r.random() < 0.6:
        plan.append("board_a_split" if opp["location"]["kind"] == "multi" else "board_a")
    if r.random() < 0.5:
        plan.append("board_b")
    if not plan:
        plan.append("board_b" if r.random() < 0.5 else "board_a")
    return plan


def build():
    g = Gen()
    builder = Builder(g)
    companies = make_companies(g)
    opps = []
    for company in companies:
        for index, opp in enumerate(make_opportunities(g, company)):
            opp["opp_id"] = f"opp-{company['split']}-{len(opps) + 1:03d}"
            opp["split"] = company["split"]
            opps.append(opp)

    for opp in opps:
        render(builder, opp, opp["split"], provider_plan(g, opp))

    # Reposts on Aggregator A with a new ad id and link (same opportunity).
    for opp in opps[::9]:
        opp["tags"].append("repost")
        render(builder, opp, opp["split"], ["board_a"])

    # Feed G reposts under a new job id, same requisition (changed URL).
    for opp in [o for o in opps if o["company"]["ats"] == "feed_g" and (o.get("employer_ids") or {}).get("req")][::5]:
        old_ids = dict(opp["employer_ids"])
        opp["employer_ids"] = {**old_ids, "g_id": g.num(7)}
        opp["tags"].append("repost_new_url")
        render(builder, opp, opp["split"], ["feed_g"])

    # Staffing-agency listings of an employer's opening (same opportunity,
    # listed by a staffing agency under its own name).
    agencies = {"dev": "Summit Staffing Partners", "heldout": "Keystone Talent Solutions"}
    for opp in [o for o in opps if o["area"] in ("finance", "administration", "customer_support", "it_support")][::3]:
        full = opportunity_text(opp["company"], opp["area"], opp["title"], opp["team"], opp["duties"], opp["quals"],
                                opp["location_text"])
        body = full.replace(opp["company"]["name"], "our client")
        opp["tags"].append("agency_listing")
        own = f"bb-{g.num(6)}"
        record = builder.add(opp, opp["split"], "board_b", provider_job_id=own, title=opp["title"],
                             company=agencies[opp["split"]], location=location_variant(g, opp, "board_b"),
                             description=strip_lines(body), posting_url=f"https://board-b.example/jobs/{own}?ref=feed",
                             application_url=f"https://www.{agencies[opp['split']].split()[0].lower()}-staffing.example/apply",
                             posted_at=posted(opp["posted_day"], 2))
        builder.truth[record["posting_id"]]["agency"] = True

    # Different employers using the same posting template (distinct).
    template_pairs = []
    for split in ("dev", "heldout"):
        same = [c for c in companies if c["split"] == split and c["area"] in ("healthcare_admin", "customer_support",
                                                                              "administration", "operations")]
        for first, second in zip(same[::2], same[1::2]):
            spec = AREAS[first["area"]]
            title = spec["titles"][0]
            duties, quals = spec["duties"][:5], spec["quals"][:3]
            pair = []
            for company in (first, second):
                opp = {"company": company, "area": company["area"], "title": title, "team": spec["teams"][0],
                       "location": {"kind": "city", "city": CITIES[0]}, "duties": duties, "quals": quals,
                       "tags": ["shared_template_other_employer"], "salary": None, "posted_day": 10,
                       "employment": "full_time", "extra": "", "opp_id": f"opp-{split}-{len(opps) + 1:03d}",
                       "split": split}
                opp["location_text"] = location_display(opp["location"])
                opps.append(opp)
                render(builder, opp, split, ["board_a", "board_b"])
                pair.append(opp)
            template_pairs.append(pair)

    # Sample jobs whose text copies a live posting: sample data is never an
    # opportunity, so never the same as a live posting.
    for split in ("dev", "heldout"):
        live = [p for p in builder.postings if builder.truth[p["posting_id"]]["split"] == split][:: 60][:4]
        for source in live:
            g.counter += 1
            pid = f"{split}-{g.counter:04d}"
            builder.postings.append({**source, "posting_id": pid, "kind": "sample", "provider": "sample",
                                     "provider_name": "Sample Jobs", "source_type": "sample",
                                     "provider_job_id": f"sample-{g.counter}", "requisition_id": None,
                                     "posting_url": f"https://example.com/sample-jobs/{g.counter}",
                                     "application_url": None})
            builder.truth[pid] = {"opportunity": f"sample-{pid}", "split": split, "area": "sample",
                                  "tags": ["sample"], "agency": False}

    return companies, opps, builder


# ---------------------------------------------------------------------------
# Pair labels
# ---------------------------------------------------------------------------

def company_of(posting, by_pid_opp):
    return by_pid_opp[posting["posting_id"]]["company"]["name"] if posting["posting_id"] in by_pid_opp else None


def label_pairs(builder, opps):
    truth = builder.truth
    by_opp = {o["opp_id"]: o for o in opps}
    postings = builder.postings
    by_pid = {p["posting_id"]: p for p in postings}
    pairs = []
    for split in ("dev", "heldout"):
        items = [p for p in postings if truth[p["posting_id"]]["split"] == split]
        def employer(p):
            t = truth[p["posting_id"]]
            if t["area"] == "sample":
                return "sample:" + p["title"]
            return by_opp[t["opportunity"]]["company"]["name"]
        groups = {}
        for p in items:
            groups.setdefault(employer(p), []).append(p)
        chosen = set()
        # (1) every pair within one employer (the hard pairs);
        for members in groups.values():
            for i, a in enumerate(members):
                for b in members[i + 1:]:
                    chosen.add((a["posting_id"], b["posting_id"]))
        # (2) every pair involving an agency listing or a sample job and a
        #     posting of the same title; (3) shared templates across employers;
        #     (4) a deterministic sample of same-title pairs across employers.
        by_title = {}
        for p in items:
            key = " ".join(by_opp[truth[p["posting_id"]]["opportunity"]]["title"].lower().split()) \
                if truth[p["posting_id"]]["area"] != "sample" else p["title"].lower()
            by_title.setdefault(key, []).append(p)
        for members in by_title.values():
            for i, a in enumerate(members):
                for b in members[i + 1:]:
                    key = tuple(sorted((a["posting_id"], b["posting_id"])))
                    special = (truth[a["posting_id"]]["agency"] or truth[b["posting_id"]]["agency"] or
                               "sample" in truth[a["posting_id"]]["tags"] or "sample" in truth[b["posting_id"]]["tags"] or
                               "shared_template_other_employer" in truth[a["posting_id"]]["tags"])
                    if special or hash_index(key[0] + key[1], 7) == 0:
                        chosen.add(key)
        for a_id, b_id in sorted(chosen):
            ta, tb = truth[a_id], truth[b_id]
            same = ta["opportunity"] == tb["opportunity"]
            reasons = ambiguity(ta, tb, by_opp, same, by_pid[a_id], by_pid[b_id])
            pairs.append({"a": a_id, "b": b_id, "split": split, "label": "duplicate" if same else "distinct",
                          "ambiguous": bool(reasons), "ambiguous_reason": reasons or None,
                          "cases": sorted(set(ta["tags"]) | set(tb["tags"]))})
    return pairs


def ambiguity(ta, tb, by_opp, same, pa, pb):
    """Why a careful reader could not settle this pair from the postings alone."""
    if ta["agency"] != tb["agency"] and same:
        return "a staffing agency's listing: nothing in it verifies which employer it recruits for"
    if not same and ta["area"] != "sample" and tb["area"] != "sample":
        oa, ob = by_opp[ta["opportunity"]], by_opp[tb["opportunity"]]
        if oa.get("recreated_pair") and ob.get("recreated_pair") and oa["title"] == ob["title"] \
                and oa["company"] is ob["company"]:
            return "a cancelled requisition recreated under a new number: a reader may call it the same role"
        if oa.get("identical_to") == id(ob) and not (pa["requisition_id"] and pb["requisition_id"]):
            return "two openings with identical title, location and text; only identifiers (when shown) tell them apart"
    return ""


# ---------------------------------------------------------------------------

def main():
    companies, opps, builder = build()
    pairs = label_pairs(builder, opps)
    truth = builder.truth
    for split in ("dev", "heldout"):
        items = [p for p in builder.postings if truth[p["posting_id"]]["split"] == split]
        (DATASET / f"duplicates_phase4b_{split}.json").write_text(json.dumps(
            {"about": f"Phase 4B duplicate evaluation, {split} split: source postings as the app would store "
                      "them (synthetic, invented employers, example.* links). The truth is in "
                      "ground_truth/duplicates_phase4b_labels.json.",
             "postings": items}, indent=1, ensure_ascii=False) + "\n")
    labels = {
        "about": "Phase 4B duplicate labels (truth by construction; see phase4b_label_guide.md). Frozen.",
        "postings": truth,
        "pairs": pairs,
    }
    # One posting / one pair per line (readable diffs, smaller file).
    lines = ["{", f' "about": {json.dumps(labels["about"])},', ' "postings": {']
    items = list(truth.items())
    for index, (pid, value) in enumerate(items):
        lines.append(f"  {json.dumps(pid)}: {json.dumps(value, ensure_ascii=False)}" + ("," if index < len(items) - 1 else ""))
    lines += [" },", ' "pairs": [']
    for index, pair in enumerate(pairs):
        lines.append("  " + json.dumps(pair, ensure_ascii=False) + ("," if index < len(pairs) - 1 else ""))
    lines += [" ]", "}"]
    (TRUTH / "duplicates_phase4b_labels.json").write_text("\n".join(lines) + "\n")
    stats = {}
    for split in ("dev", "heldout"):
        sp = [p for p in builder.postings if truth[p["posting_id"]]["split"] == split]
        so = {truth[p["posting_id"]]["opportunity"] for p in sp}
        pp = [p for p in pairs if p["split"] == split]
        stats[split] = {"postings": len(sp), "opportunities": len(so),
                        "companies": len({c["name"] for c in companies if c["split"] == split}),
                        "pairs": len(pp), "duplicate_pairs": sum(p["label"] == "duplicate" for p in pp),
                        "ambiguous_pairs": sum(p["ambiguous"] for p in pp),
                        "providers": {name: sum(p["provider"] == name for p in sp)
                                      for name in sorted({p["provider"] for p in sp})}}
        sizes = {}
        for opp in so:
            n = sum(truth[p["posting_id"]]["opportunity"] == opp for p in sp)
            sizes[n] = sizes.get(n, 0) + 1
        stats[split]["postings_per_opportunity"] = dict(sorted(sizes.items()))
        cases = {}
        for p in pp:
            for c in p["cases"]:
                cases[c] = cases.get(c, 0) + 1
        stats[split]["pairs_by_case"] = dict(sorted(cases.items()))
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
