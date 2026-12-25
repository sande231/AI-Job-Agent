"""
Career areas (Phase 3E): which kind of work a job is, and which kinds of
work a candidate is aiming for, by fixed rules.

- A job's areas come from its title. Only when the title names no known
  area are the posting's first lines read ("You will build ..."). An
  unknown family of work stays unknown: it is never forced into the
  nearest area.
- A candidate's TARGET areas come from what they saved: Career areas
  and preferred job titles. An explicit choice always wins over the
  resume, so a career changer is matched against the work they are
  moving into. With neither saved, the most recent role titles and the
  headline are used, and the result says so.
- Their BACKGROUND areas are the areas of earlier roles that are not a
  target ("Your earlier work was in this area").
- Skills alone never decide an area: a marketer who wrote one Python
  script is not a software candidate.

Phase 3G.1:
- Areas for office and administrative work, customer service, human
  resources and healthcare administration, and wider title families for
  marketing, sales, accounting, operations, education and IT support. A
  job may have several areas ("Medical Receptionist" is administrative
  and healthcare administration work).
- With nothing saved, the inference reads several signals and says how
  sure it is (see candidate_areas): a recent role decides; the headline
  and the field of study only support (or, alone, give an uncertain
  guess); a role that ended long ago, and a campus or part-time job of a
  student, never decide the direction on their own.
- "Transferable": the job's area is one the candidate's target work
  carries over to (customer service and sales, teaching and training in
  HR), weaker than related.

alignment(): aligned / related / transferable / background / different /
unknown (direct, related, transferable, earlier work, unrelated,
uncertain). Related areas are neighbours (backend and full-stack), never
the same area. Specialisations of software engineering (frontend, backend,
full-stack, mobile) count as software engineering for someone aiming at
software engineering in general; the reverse is only related, because a
general software posting may not be the specialised work someone wants.

Nothing here is sent anywhere, stored or scored.
"""

import functools
import re

RULES_VERSION = "3g.4"

# key: (label, title pattern). Order matters only for display.
AREAS = {
    "software_engineering": ("Software engineering", r"\bsoftware\b|\bsde\b|\bprogrammer\b"),
    "frontend": ("Frontend development", r"\bfront[- ]?end\b|\bweb (?:developer|development|engineer)\b|\bui (?:engineer|developer)\b|\bjavascript developer\b|\breact developer\b"),
    "backend": ("Backend development", r"\bback[- ]?end\b|\bapi (?:engineer|developer)\b"),
    "full_stack": ("Full-stack development", r"\bfull[- ]?stack\b"),
    "mobile": ("Mobile development", r"\bmobile\b|\bios\b|\bandroid\b"),
    "data_science": ("Data science", r"\bdata scien|\bapplied scientist\b|\bdata science\b"),
    "data_analysis": ("Data analysis", r"\bdata analy|\bbusiness intelligence\b|\bbi (?:analyst|developer)\b|\banalytics\b|\breporting analyst\b|\bmarketing analyst\b|\bgrowth (?:marketing )?analyst\b|\bdata analytics\b"),
    "data_engineering": ("Data engineering", r"\bdata engineer|\betl developer\b|\banalytics engineer\b"),
    "machine_learning": ("Machine learning", r"\bmachine learning\b|\bml\b|\bmlops\b|\bnlp\b|\bcomputer vision\b|\bdeep learning\b"),
    "ai": ("AI engineering", r"\bai\b|\bgenerative\b|\bllms?\b|\bartificial intelligence\b"),
    "research": ("Research", r"\bresearch\b|\bscientist\b|\bph\.?d\.? (?:intern|resident)\b"),
    # Phase 4D.2.3: a security guard, patrol or screener is physical security, never cybersecurity (rules 3g.3).
    "cybersecurity": ("Cybersecurity", r"\bsecurity\b(?!\s+(?:guards?|patrol\w*|attendants?|screeners?|escorts?)\b)|\bcyber|\bsoc\b|\bpenetration\b|\bpen ?test|\bthreat\b|\binfosec\b"),
    "cloud": ("Cloud computing", r"\bcloud\b|\baws\b|\bazure\b"),
    "devops": ("DevOps", r"\bdevops\b|\bsite reliability\b|\bsre\b|\bplatform engineer|\binfrastructure engineer|\bdevsecops\b"),
    "it_support": ("IT support", r"\bit support\b|\bhelp ?desk\b|\bit technician\b|\bdesktop support\b|\bsystems? administrator\b|\bit specialist\b|\btechnical support\b|\bit\b(?= (?:analyst|associate|intern|manager|coordinator))|\bservice desk\b|\bcomputer (?:technician|support)\b|\bnetwork (?:technician|administrator)\b"),
    "product_management": ("Product management", r"\bproduct manag|\bproduct owner\b|\bassociate product\b|\bproduct lead\b"),
    "business_analysis": ("Business analysis", r"\bbusiness analy|\bbusiness systems analyst\b"),
    "marketing": ("Marketing", r"\bmarketing\b|\bseo\b|\bcontent (?:writer|strategist|specialist|creator|coordinator|manager|producer)\b|\bsocial media\b|\bbrand\b|\bcopy ?writer\b|\bcommunications (?:specialist|coordinator|associate|assistant)\b|\bpublic relations\b"),
    "sales": ("Sales", r"\bsales\b|\baccount executive\b|\bbusiness development\b|\bsdr\b|\baccount manager\b|\bretail (?:associate|specialist)\b"),
    "finance": ("Finance", r"\bfinancial analyst\b|\bfinance\b|\bfp&a\b|\binvestment\b|\bfinancial\b|\btreasury\b"),
    "accounting": ("Accounting", r"\baccountant\b|\baccounting\b|\bbookkeep|\bauditor\b|\bcpa\b|\baccounts (?:payable|receivable)\b|\bpayroll\b|\bbilling specialist\b(?<!medical billing specialist)"),
    "nursing": ("Nursing and healthcare", r"\bnurse\b|\bnursing\b|\brn\b|\bclinical\b(?! data)|\bmedical assistant\b|\bphysician\b|\bpharmac"),
    "education": ("Teaching and education", r"\bteacher\b|\binstructor\b|\btutor\b|\beducator\b|\bteaching\b|\bprofessor\b|\blecturer\b|\bpara(?:educator|professional)\b|\binstructional design|\beducation (?:program|coordinator|specialist)\b|\bcurriculum\b"),
    "design": ("Design", r"\bux\b|\bui/ux\b|\bdesigner\b|\buser experience\b"),
    "operations": ("Operations", r"\boperations\b|\blogistics\b|\bsupply chain\b|\bwarehouse\b|\binventory\b|\bdispatch|\bprocurement\b|\bpurchasing\b|\bshipping\b|\bproject coordinator\b"),
    # Phase 3G.1
    "administrative": ("Administrative and office support", r"\badministrative\b|\boffice (?:assistant|coordinator|manager|administrator|clerk|support|admin)\b|\breceptionist\b|\bfront desk\b|\bexecutive assistant\b|\bsecretary\b|\bdata entry\b|\b(?:records|file|office|general) clerk\b|\badmin assistant\b"),
    "customer_service": ("Customer service", r"\bcustomer (?:service|support|care|success|experience)\b|\bclient (?:services?|support)\b|\bcall cent(?:er|re)\b|\bcontact cent(?:er|re)\b|\bsupport (?:representative|specialist|associate|agent)\b|\bguest services\b|\bhelp center\b|\bcashier\b"),
    "human_resources": ("Human resources", r"\bhuman resources\b|\bhr\b|\brecruit|\btalent acquisition\b|\bpeople (?:operations|partner)\b|\bpayroll\b|\bbenefits (?:specialist|coordinator|administrator)\b|\bonboarding (?:specialist|coordinator)\b|\btraining (?:coordinator|specialist|manager)\b|\blearning and development\b|\bemployee relations\b"),
    "healthcare_admin": ("Healthcare administration", r"\bmedical (?:receptionist|office|billing|biller|coder|coding|records|secretary|administrative|scheduler|front desk)\b|\bpatient (?:services|access|coordinator|scheduler|registration|intake)\b|\bhealth information\b|\bhealth ?care admin|\bbilling and coding\b|\bclinic (?:coordinator|receptionist|administrator)\b|\bdental (?:receptionist|office|front desk)\b|\bpractice manager\b|\bunit secretary\b"),
}

_PATTERNS = {key: re.compile(pattern, re.IGNORECASE) for key, (_, pattern) in AREAS.items()}

# Words that mean software work only when nothing more specific is named:
# "Python Developer" is software engineering, "Security Engineering
# Manager" is security.
_GENERAL_SOFTWARE = re.compile(r"\bdeveloper\b|\bengineering manager\b|\bdevelopment engineer\b|\bcoding\b", re.IGNORECASE)

# What the words people type into "Career areas" mean, beyond the area
# labels themselves ("Data" covers every data area).
_SAVED_WORDS = {
    "software": {"software_engineering"},
    "software development": {"software_engineering"},
    "engineering": {"software_engineering"},
    "web": {"frontend"},
    "web development": {"frontend"},
    "data": {"data_analysis", "data_science", "data_engineering"},
    "analytics": {"data_analysis"},
    "ml": {"machine_learning"},
    "artificial intelligence": {"ai", "machine_learning"},
    "security": {"cybersecurity"},
    "devops": {"devops"},
    "it": {"it_support"},
    "product": {"product_management"},
    "healthcare": {"nursing", "healthcare_admin"},
    "health care": {"nursing", "healthcare_admin"},
    "teaching": {"education"},
    "ux": {"design"},
    # Phase 3G.1
    "administrative": {"administrative"},
    "administrative support": {"administrative"},
    "administration": {"administrative"},
    "admin": {"administrative"},
    "office": {"administrative"},
    "office work": {"administrative"},
    "office support": {"administrative"},
    "office administration": {"administrative"},
    "clerical": {"administrative"},
    "customer support": {"customer_service"},
    "client services": {"customer_service"},
    "hr": {"human_resources"},
    "people operations": {"human_resources"},
    "recruiting": {"human_resources"},
    "talent acquisition": {"human_resources"},
    "training": {"human_resources", "education"},
    "healthcare administration": {"healthcare_admin"},
    "health care administration": {"healthcare_admin"},
    "healthcare admin": {"healthcare_admin"},
    "medical office": {"healthcare_admin"},
    "medical administration": {"healthcare_admin"},
    "medical billing": {"healthcare_admin"},
    "logistics": {"operations"},
    "supply chain": {"operations"},
    "business operations": {"operations"},
    "accounting and finance": {"accounting", "finance"},
    "finance and accounting": {"accounting", "finance"},
    "bookkeeping": {"accounting"},
    "communications": {"marketing"},
    "content": {"marketing"},
    "retail": {"sales", "customer_service"},
}

# Software engineering specialisations (see the module docstring).
_SOFTWARE_KINDS = {"frontend", "backend", "full_stack", "mobile"}

# Neighbouring areas (symmetric). Related is never "the same".
_RELATED = [
    ("software_engineering", "devops"), ("software_engineering", "data_engineering"), ("software_engineering", "ai"),
    ("software_engineering", "cloud"),
    ("frontend", "full_stack"), ("backend", "full_stack"), ("frontend", "design"), ("frontend", "mobile"),
    ("backend", "data_engineering"), ("backend", "cloud"), ("backend", "devops"), ("backend", "ai"),
    ("data_science", "machine_learning"), ("data_science", "data_analysis"), ("data_science", "research"),
    ("data_science", "ai"), ("data_science", "data_engineering"),
    ("machine_learning", "ai"), ("machine_learning", "research"),
    ("data_analysis", "business_analysis"), ("data_analysis", "data_engineering"),
    ("cybersecurity", "it_support"), ("cybersecurity", "cloud"), ("cybersecurity", "devops"),
    ("cloud", "devops"), ("cloud", "it_support"),
    ("product_management", "business_analysis"),
    ("marketing", "sales"),
    ("finance", "accounting"), ("finance", "business_analysis"),
    # Phase 3G.1: the same kind of work in a neighbouring field.
    ("administrative", "healthcare_admin"),
    ("nursing", "healthcare_admin"),
]

# Phase 3G.1: work that carries over, weaker than related (different work
# where much of the day-to-day still applies). Symmetric.
_TRANSFERABLE = [
    ("customer_service", "administrative"), ("customer_service", "healthcare_admin"),
    ("administrative", "human_resources"), ("administrative", "operations"), ("administrative", "accounting"),
    ("education", "human_resources"), ("operations", "data_analysis"), ("marketing", "data_analysis"),
    ("it_support", "administrative"), ("customer_service", "it_support"), ("operations", "business_analysis"),
]
TRANSFERABLE = {}
for _a, _b in _TRANSFERABLE:
    TRANSFERABLE.setdefault(_a, set()).add(_b)
    TRANSFERABLE.setdefault(_b, set()).add(_a)

# Phase 3G.1: for counting years only - work in the first area is related
# experience for a job in the second (an accountant's analysis work for a
# data job), without making such jobs a match for the career areas.
EXPERIENCE_CARRIES_OVER = {("accounting", "data_analysis"), ("finance", "data_analysis"),
                           ("accounting", "business_analysis"), ("finance", "business_analysis")}


# Phase 4D.2.4 (rules 3g.4, comparable experience M7, approved by the owner): a broad area spans several occupations
# (a pharmacy cashier and a medical assistant are both healthcare work; a warehouse clerk and a logistics planner both
# operations), so being in the same broad area does not make two roles the same occupation. The occupations of each
# broad area, by title words; areas not listed here are one occupation each (software engineering and its kinds, the
# data areas, machine learning, AI, cloud, DevOps, cybersecurity, product management, business analysis).
OCCUPATIONS = {
    "nursing": [
        ("nurse", r"\b(?:registered |licensed |staff |charge |practical |vocational |travel |school |clinical )?nurse\b"
                  r"(?!\s+(?:aide|assistant|technician))|\bnursing\b(?!\s+(?:aide|assistant|home))|\brn\b|\blpn\b|\blvn\b"),
        ("nursing_assistant", r"\bcna\b|\bnurse aide\b|\bnursing (?:aide|assistant)\b|\bpatient care (?:tech|technician|assistant)\b"),
        ("medical_assistant", r"\bmedical assist|\bclinical (?:medical )?assist"),
        ("physician", r"\bphysician\b(?!\s+assistant)|\bdoctor\b"),
        ("physician_assistant", r"\bphysician assistant\b"),
        ("pharmacy", r"\bpharmacist\b|\bpharmacy (?:technician|tech|intern)\b"),
        ("clinical_research", r"\bclinical (?:research|trials?)\b"),
    ],
    "operations": [
        ("warehouse", r"\bwarehouse\b|\bpicker\b|\bpacker\b|\bforklift\b|\bstock(?:er| clerk| associate)\b|"
                      r"\binventory (?:clerk|associate)\b|\bshipping\b|\breceiving\b|\bmaterial handler\b"),
        ("logistics_planning", r"\blogistics\b|\bsupply chain\b|\b(?:demand|supply|inventory|production|materials?) "
                               r"(?:planner|planning|analyst|control)\b"),
        ("procurement", r"\bprocurement\b|\bpurchasing\b|\bbuyer\b"),
        ("dispatch", r"\bdispatch"),
        ("operations_management", r"\boperations\b"),
        ("project_coordination", r"\bproject coordinator\b"),
    ],
    "customer_service": [
        ("customer_support", r"\bcustomer (?:service|support|care|experience)\b|\bclient (?:services?|support)\b|"
                             r"\bcall cent(?:er|re)\b|\bcontact cent(?:er|re)\b|\bsupport (?:representative|specialist|associate|agent)\b|"
                             r"\bhelp center\b|\bguest services\b"),
        ("customer_success", r"\bcustomer success\b"),
        ("cashier", r"\bcashier\b"),
    ],
    "administrative": [
        ("reception", r"\breceptionist\b|\bfront desk\b"),
        ("office_administration", r"\badministrative\b|\boffice (?:assistant|coordinator|manager|administrator|clerk|support|admin)\b|"
                                  r"\badmin assistant\b|\bsecretary\b|\b(?:records|file|office|general) clerk\b"),
        ("executive_assistant", r"\bexecutive assistant\b"),
        ("data_entry", r"\bdata entry\b"),
    ],
    "healthcare_admin": [
        ("coding_billing", r"\bmedical (?:billing|biller|coder|coding|records)\b|\bbilling and coding\b|\bhealth information\b"),
        ("front_office", r"\bmedical (?:receptionist|office|secretary|administrative|scheduler|front desk)\b|"
                         r"\bpatient (?:services|access|coordinator|scheduler|registration|intake)\b|\bclinic (?:coordinator|receptionist)\b|"
                         r"\bdental (?:receptionist|office|front desk)\b|\bunit secretary\b"),
        ("practice_management", r"\bpractice manager\b|\bclinic administrator\b"),
    ],
    "education": [
        ("teaching", r"\bteacher\b(?!\s+(?:assistant|aide))|\beducator\b|\bteaching\b(?!\s+(?:assistant|aide))|\binstructor\b|"
                     r"\bprofessor\b|\blecturer\b"),
        ("tutoring", r"\btutor"),
        ("classroom_support", r"\bpara(?:educator|professional)\b|\bteach(?:er|ing) (?:assistant|aide)\b|\bclassroom (?:aide|assistant)\b"),
        ("instructional_design", r"\binstructional design|\bcurriculum\b"),
        ("education_program", r"\beducation (?:program|coordinator|specialist)\b"),
    ],
    "sales": [
        ("retail_sales", r"\bretail (?:associate|specialist)\b|\bsales (?:associate|clerk|floor)\b|\bstore associate\b"),
        ("business_sales", r"\baccount executive\b|\bbusiness development\b|\bsdr\b|\baccount manager\b|"
                           r"\bsales\b(?!\s+(?:associate|clerk|floor))"),
    ],
    "marketing": [
        ("content", r"\bcontent\b|\bcopy ?writer\b"),
        ("digital_marketing", r"\bseo\b|\bdigital marketing\b|\bsocial media\b|\bgrowth marketing\b"),
        ("brand", r"\bbrand\b"),
        ("communications", r"\bpublic relations\b|\bcommunications\b"),
        ("marketing_general", r"\bmarketing\b"),
    ],
    "human_resources": [
        ("recruiting", r"\brecruit|\btalent acquisition\b"),
        ("payroll", r"\bpayroll\b"),
        ("benefits", r"\bbenefits (?:specialist|coordinator|administrator|analyst)\b"),
        ("training", r"\btraining (?:coordinator|specialist|manager)\b|\blearning and development\b"),
        ("hr_general", r"\bhuman resources\b|\bhr\b|\bpeople (?:operations|partner)\b|\bemployee relations\b|"
                       r"\bonboarding (?:specialist|coordinator)\b"),
    ],
    "accounting": [
        ("accountant", r"\baccountant\b|\bcpa\b|\baccounting (?:associate|analyst|manager|specialist)\b"),
        ("bookkeeping", r"\bbookkeep|\baccounts (?:payable|receivable)\b|\baccounting (?:clerk|assistant)\b|\bbilling specialist\b"),
        ("audit", r"\bauditor\b|\baudit\b"),
        ("payroll", r"\bpayroll\b"),
    ],
    "finance": [
        ("financial_analysis", r"\bfinancial analyst\b|\bfp&a\b|\bfinance (?:analyst|associate|manager|specialist)\b"),
        ("treasury", r"\btreasury\b"),
        ("investment", r"\binvestment\b"),
    ],
    "research": [
        ("scientist", r"\bscientist\b|\bresearcher\b|\bresearch (?:scientist|fellow)\b"),
        ("research_support", r"\bresearch (?:assistant|associate|technician|coordinator|analyst)\b"),
    ],
    "it_support": [
        ("help_desk", r"\bhelp ?desk\b|\bservice desk\b|\bdesktop support\b|\b(?:it|technical|tech|computer|user) support\b|"
                      r"\bsupport technician\b|\bdesktop technician\b"),
        ("networking", r"\bnetwork(?:ing)?\b"),
        ("systems_administration", r"\bsys(?:tems?)? ?admin|\bsystems? administrator\b"),
        ("field_service", r"\bfield (?:service|technician)\b"),
    ],
    "design": [
        ("ux_design", r"\bux\b|\bui/ux\b|\buser experience\b|\binteraction designer\b|\bweb designer\b"),
        ("graphic_design", r"\bgraphic designer\b|\bvisual designer\b"),
        ("industrial_design", r"\bindustrial designer\b|\bproduct designer\b"),
        ("interior_design", r"\binterior designer\b"),
        ("landscape_design", r"\blandscape designer\b"),
        ("fashion_design", r"\bfashion designer\b"),
        ("instructional_design", r"\binstructional designer\b"),
    ],
}
BROAD_AREAS = frozenset(OCCUPATIONS)
_OCCUPATION_PATTERNS = {area: [(key, re.compile(pattern, re.IGNORECASE)) for key, pattern in items]
                        for area, items in OCCUPATIONS.items()}


@functools.lru_cache(maxsize=4096)
def occupations_in(area, text):
    """The occupations of a broad area a title (or a posting's words) names; empty for an area of one occupation."""
    return {key for key, pattern in _OCCUPATION_PATTERNS.get(area, ()) if pattern.search(text or "")}


# The occupation named like its area: years "of operations / marketing / human resources experience" ask for work in
# the area, not for one occupation of it.
_AREA_NAMED = {"operations": "operations_management", "marketing": "marketing_general", "human_resources": "hr_general"}


def same_occupation(areas, role_title, job_title, years_text=""):
    """
    Phase 4D.2.4 (M7 b, d): is a role in one of the shared areas the same kind of work as the job? True for an area of
    one occupation, and when the years name the area itself rather than an occupation of it ("2+ years of healthcare
    administration experience"); otherwise only when the role's title and the job's title (or the kind of work its
    years name) name the same occupation of that area.
    """
    for area in areas:
        if area not in BROAD_AREAS:
            return True
        named = occupations_in(area, years_text or "")
        if area in areas_in_title(years_text or "") and named <= {_AREA_NAMED.get(area)}:
            return True
        role = occupations_in(area, role_title or "")
        if role & (occupations_in(area, job_title or "") | named):
            return True
    return False


# Phase 4D.2.4 (M7): common occupations outside every career area this app knows. A role whose title names one of these
# is recognised work of another kind: for a job in a recognised career area (or one naming another of these kinds) it is
# not comparable experience unless its title or duties name the job's work.
OTHER_OCCUPATIONS = {
    "food_service": r"\bcooks?\b|\bchef\b|\bbaker\b|\bbarista\b|\bbartender\b|\bwait(?:er|ress|staff)\b|\bdishwasher\b|"
                    r"\bbusser\b|\bkitchen\b|\bfood (?:service|prep|preparation)\b|\bcatering\b|\bline cook\b|"
                    r"^\s*server\s*$|\bbanquet server\b|\brestaurant server\b",
    "personal_care": r"\bbarber\b|\bhair ?(?:stylist|dresser)\b|\bhairdresser\b|\bcosmetologist\b|\bnail technician\b|"
                     r"\besthetician\b|\bnanny\b|\bbabysitter\b|\bau pair\b",
    "trades": r"\bcarpenter\b|\bplumber\b|\belectrician\b|\bwelder\b|\broofer\b|\bhouse painter\b|^\s*painter\s*$|"
              r"\bmechanic\b|\bmachinist\b|\bmason\b|\bpipefitter\b|\bconstruction (?:worker|laborer)\b",
    "cleaning": r"\bjanitor\b|\bcustodian\b|\bhousekeeper\b|\bcleaner\b",
    "driving": r"\b(?:delivery|truck|taxi|bus|van|rideshare) driver\b|\bcourier\b|\bmover\b|\bchauffeur\b",
    "protective": r"\bsecurity (?:guard|officer)\b|\blifeguard\b|\bbouncer\b",
    "grounds": r"\bgardener\b|\blandscaper\b|\bgroundskeeper\b",
    "craft": r"\bflorist\b|\btailor\b|\bseamstress\b",
}
_OTHER_PATTERNS = {key: re.compile(pattern, re.IGNORECASE) for key, pattern in OTHER_OCCUPATIONS.items()}


@functools.lru_cache(maxsize=4096)
def other_occupation(title):
    """The kind of work outside every career area a title names (food_service, trades, ...), or None."""
    for key, pattern in _OTHER_PATTERNS.items():
        if pattern.search(title or ""):
            return key
    return None


def experience_carries_over(role_area, job_area):
    return job_area in TRANSFERABLE.get(role_area, set()) or job_area in RELATED.get(role_area, set()) or \
        (role_area, job_area) in EXPERIENCE_CARRIES_OVER
RELATED = {}
for _a, _b in _RELATED:
    RELATED.setdefault(_a, set()).add(_b)
    RELATED.setdefault(_b, set()).add(_a)

ALIGNMENT_LABELS = {
    "aligned": "Matches your career areas",
    "related": "Related to your career areas",
    "transferable": "Your target work carries over",
    "background": "Matches your earlier work, not your current target",
    "different": "A different career area",
    "unknown": "Career area unclear",
}

# Used by the ranking: lower is better. Phase 3G.1 adds "transferable"
# between related and earlier work; the others keep their order.
ALIGNMENT_ORDER = {"aligned": 0, "related": 1, "transferable": 2, "background": 3, "unknown": 4, "different": 5}


def label(key):
    return AREAS[key][0] if key in AREAS else key


def areas_in_title(title):
    """Area keys a job title or a saved title names (may be empty)."""
    text = title or ""
    found = {key for key, pattern in _PATTERNS.items() if pattern.search(text)}
    if not found and _GENERAL_SOFTWARE.search(text):
        found = {"software_engineering"}
    # "Software Engineer, Backend" is backend work; the general area is
    # implied by the specialisation.
    if found & _SOFTWARE_KINDS:
        found.discard("software_engineering")
    # "Data Science Intern" also matches "science"-free patterns only once;
    # "Research Scientist, Machine Learning" stays research + ML.
    if "data_science" in found:
        found.discard("research")
    if "data_engineering" in found:
        found.discard("software_engineering")
    if "cybersecurity" in found and "cloud" in found and re.search(r"\bcloud security\b", text, re.IGNORECASE):
        found.discard("cloud")
    if "marketing" in found and "data_analysis" in found and not re.search(r"\banaly", text, re.IGNORECASE):
        found.discard("data_analysis")
    # Phase 3G.1: "Technical Support Representative" is IT support work
    # with customers; "Medical Billing Specialist" is healthcare
    # administration, not general accounting.
    if "healthcare_admin" in found:
        found.discard("accounting")
    if "it_support" in found and "customer_service" in found and not re.search(r"\bcustomer\b|\bclient\b", text, re.IGNORECASE):
        found.discard("customer_service")
    return found


_FIRST_LINES = 6


def job_areas(title, description=""):
    """
    {"areas": [keys], "source": "title" | "description" | None}. The
    description is read only when the title names no area.
    """
    found = areas_in_title(title)
    if found:
        return {"areas": sorted(found), "source": "title"}
    lines = [line for line in (description or "").splitlines() if line.strip()][:_FIRST_LINES]
    found = set()
    for line in lines:
        found |= areas_in_title(line)
    # A single passing word in a long description is not enough: only
    # one clear area is taken from the description.
    if len(found) == 1:
        return {"areas": sorted(found), "source": "description"}
    return {"areas": [], "source": None}


def saved_area_keys(text):
    """Area keys for one saved "Career areas" entry ("Backend", "Data")."""
    words = " ".join((text or "").lower().replace("-", " ").split())
    if not words:
        return set()
    for key, (name, _) in AREAS.items():
        if words == name.lower().replace("-", " ") or words == key.replace("_", " "):
            return {key}
    if words in _SAVED_WORDS:
        return set(_SAVED_WORDS[words])
    found = areas_in_title(text)
    if found:
        return found
    for word, keys in _SAVED_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", words):
            return set(keys)
    return set()


# Phase 3G.1: fields of study as a supporting signal (never on their own
# a confident direction). Matched as whole words in the field.
_FIELD_AREAS = [
    (r"\bcomputer science\b|\bsoftware engineering\b|\bcomputer engineering\b", {"software_engineering"}),
    (r"\bdata science\b", {"data_science", "data_analysis"}),
    (r"\bstatistics\b|\banalytics\b|\bapplied math", {"data_analysis", "data_science"}),
    (r"\binformation technology\b|\binformation systems\b", {"it_support"}),
    (r"\bcyber ?security\b|\binformation security\b", {"cybersecurity"}),
    (r"\bmarketing\b|\bcommunications?\b|\bjournalism\b|\bpublic relations\b", {"marketing"}),
    (r"\baccounting\b", {"accounting"}),
    (r"\bfinance\b", {"finance"}),
    (r"\bhuman resource", {"human_resources"}),
    (r"\bnursing\b", {"nursing"}),
    (r"\bhealth (?:care |services )?(?:administration|management|information)", {"healthcare_admin"}),
    (r"\beducation\b|\bteaching\b", {"education"}),
    (r"\bsupply chain\b|\blogistics\b", {"operations"}),
    (r"\bbusiness(?: administration| management)?\b(?! (?:analytics|information))", {"business_analysis"}),
]
# A role that ended more than this many months before the reference
# month is earlier work: it never decides the direction.
RECENT_MONTHS = 24
_CAMPUS_KINDS = {"research", "teaching"}
_NOT_WORK = {"volunteer", "training"}


def field_areas(text):
    found = set()
    for pattern, keys in _FIELD_AREAS:
        if re.search(pattern, text or "", re.IGNORECASE):
            found |= keys
    return found


def _role(item):
    """A role title or a timeline row, as a dict."""
    if isinstance(item, dict):
        return item
    return {"title": item, "kind": "employment", "end": None, "part_time": False}


def _months_since(end, reference):
    """Months from a role's end ('YYYY-MM', 'present', None) to the reference month index; None if unknown."""
    if end == "present":
        return 0
    if not end or reference is None:
        return None
    match = re.match(r"(\d{4})-(\d{2})", str(end))
    if not match:
        return None
    return reference - (int(match.group(1)) * 12 + int(match.group(2)) - 1)


def candidate_areas(profile, roles=(), reference=None, fields=(), enrolled=False):
    """
    {"targets": [keys], "target_source": "saved" | "resume" | None,
     "confidence": "stated" | "inferred" | "uncertain" | None,
     "signals": [{"source", "areas"}], "background": [keys],
     "unrecognized": [saved entries that name no known area], "text"}.

    roles: role titles or timeline rows (title, kind, end, part_time), most
    recent first. reference: the month index (year * 12 + month - 1).
    fields: fields of study.
    enrolled: a current student.

    Explicit choices (Career areas, preferred job titles) always win.
    With nothing saved (Phase 3G.1):
    - a recent role (current, or ended within RECENT_MONTHS) decides,
      except a campus job (research, teaching) or a part-time job of a
      current student, which only supports;
    - the headline and the field of study only support a role; alone,
      they give an uncertain guess;
    - when the signals disagree, all of them are kept and the result is
      uncertain;
    - a role that ended long ago is earlier work (background), never the
      direction.
    """
    profile = profile or {}
    targets, unrecognized = set(), []
    for entry in profile.get("career_areas") or []:
        keys = saved_area_keys(entry)
        if keys:
            targets |= keys
        elif str(entry).strip():
            unrecognized.append(str(entry).strip())
    for title in profile.get("preferred_job_titles") or []:
        targets |= areas_in_title(title)
    source = "saved" if targets or unrecognized else None
    confidence = "stated" if source else None
    signals = []

    rows = [_role(r) for r in roles]
    role_areas = [areas_in_title(r.get("title") or "") for r in rows]
    if not targets and not unrecognized:
        deciding, supporting = set(), set()
        for row, found in zip(rows, role_areas):
            if not found or row.get("kind") in _NOT_WORK:
                continue
            since = _months_since(row.get("end"), reference)
            if since is not None and since > RECENT_MONTHS:
                continue
            if enrolled and (row.get("kind") in _CAMPUS_KINDS or row.get("part_time")):
                supporting |= found
                signals.append({"source": "student_role", "areas": sorted(found)})
                continue
            deciding = set(found)
            signals.append({"source": "recent_role", "areas": sorted(found)})
            break
        headline = areas_in_title(profile.get("headline") or "")
        if headline:
            signals.append({"source": "headline", "areas": sorted(headline)})
        studied = set()
        for field in fields:
            studied |= field_areas(field)
        if studied:
            signals.append({"source": "field_of_study", "areas": sorted(studied)})
        if deciding:
            targets = set(deciding)
            others = (headline | supporting)
            agree = not others or bool(others & deciding) or any(
                a in RELATED.get(d, set()) or _covers(d, a) or _covers(a, d) for a in others for d in deciding)
            confidence = "inferred" if agree else "uncertain"
            if not agree:
                targets |= others
        else:
            # No recent role: every weak signal together is a guess, always
            # shown as uncertain - the headline, the field of study, a
            # student's campus job and the most recent older role. The older
            # role never decides the direction: it is left out when the
            # headline (the person's own words now) names an area.
            earlier = set()
            for row, found in zip(rows, role_areas):
                if headline:
                    break
                if found and row.get("kind") not in _NOT_WORK and not found <= supporting:
                    earlier = set(found)
                    signals.append({"source": "earlier_role", "areas": sorted(found)})
                    break
            if headline | supporting | studied | earlier:
                targets = headline | supporting | studied | earlier
                confidence = "uncertain"
        if targets:
            source = "resume"
    background = set()
    for found in role_areas:
        background |= found
    background -= targets
    names = ", ".join(label(a) for a in sorted(targets))
    text = {
        "stated": f"From your saved career areas: {names}." if names else "From your saved career areas.",
        "inferred": f"Inferred from your recent work: {names}. Save career areas to choose for yourself.",
        "uncertain": f"A guess from your resume ({names}); the signals are weak or disagree. Save career areas to choose for yourself.",
    }.get(confidence, "No career area saved, and the resume does not make one clear.")
    return {"targets": sorted(targets), "target_source": source, "confidence": confidence, "signals": signals,
            "background": sorted(background), "unrecognized": unrecognized, "text": text}


def _covers(target, area):
    """Is the job's area the target itself, or a kind of it?"""
    return target == area or (target == "software_engineering" and area in _SOFTWARE_KINDS)


def alignment(candidate, job, job_title=""):
    """
    {"status": aligned / related / background / different / unknown,
     "label", "job_areas", "matched": [area keys], "text"}.
    """
    targets = set(candidate["targets"])
    areas = set(job["areas"])
    job_labels = [label(a) for a in sorted(areas)]

    def result(status, matched, text):
        return {"status": status, "label": ALIGNMENT_LABELS[status], "job_areas": job_labels,
                "matched": [label(a) for a in sorted(matched)], "text": text}

    # Saved entries this app does not know ("Climate tech"): compared by
    # their words with the job title, nothing more.
    title = (job_title or "").lower()
    for entry in candidate.get("unrecognized") or []:
        words = [w for w in re.findall(r"[a-z0-9+#]+", entry.lower()) if len(w) > 2]
        if words and all(re.search(rf"\b{re.escape(w)}\b", title) for w in words):
            return result("aligned", set(), f'The title includes "{entry}", one of your career areas.')

    if not areas:
        return result("unknown", set(), "The posting does not make its area of work clear.")
    if not targets:
        return result("unknown", set(), "Add career areas or preferred job titles to compare areas of work.")

    same = {a for a in areas if any(_covers(t, a) for t in targets)}
    if same:
        return result("aligned", same, f"{', '.join(label(a) for a in sorted(same))} - one of your career areas.")
    near = {a for a in areas if any(a in RELATED.get(t, set()) or _covers(a, t) for t in targets)}
    if near:
        return result("related", near, f"{', '.join(label(a) for a in sorted(near))} is related to your career areas.")
    carried = {a for a in areas if any(a in TRANSFERABLE.get(t, set()) for t in targets)}
    if carried:
        return result("transferable", carried,
                      f"{', '.join(label(a) for a in sorted(carried))} is different work, but much of your target "
                      "work carries over to it.")
    past = areas & set(candidate["background"])
    if past:
        return result("background", past,
                      f"{', '.join(label(a) for a in sorted(past))} matches earlier roles in your resume, "
                      "not the career areas you are aiming for.")
    return result("different", set(), f"{', '.join(job_labels)} is not one of your career areas.")
