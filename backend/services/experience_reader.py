"""
Whose level and whose years a posting states (Phase 4D.2).

The posting reader (services/job_understanding.py) and local matching
(services/job_matching.py) ask the same two questions here:

- title_level(title): the level the advertised job title states. Matching
  and the reader use this one function, so the level shown and the level
  matched agree. A range ("Junior to Senior", "Mid/Senior") is ambiguous:
  no level.
- text_level(sentence): a level a sentence states about THIS opening ("This
  is an entry-level role", "We are hiring a senior security engineer", "As a
  senior engineer, you will ...", "ideal for recent graduates"). Words about
  anyone else never count:
  - other people (senior engineers, managers, mentors, directors,
    customers);
  - reporting lines;
  - future roles;
  - academic standing ("college junior or senior");
  - responsibilities ("lead a small project");
  - salary comparisons.
- years_owner(clause, start, end): whether the years in a clause are asked of
  the applicant, or are other people's experience ("Our engineers have 10
  years of experience", "a manager who has 15 years of experience") or the
  organisation's history ("Our company has 25 years of industry experience",
  "Founded 20 years ago").

Levels use the matching scale the engine already had for job titles
(LEVEL_WORDS in services/job_matching.py):
- 0: intern, apprentice;
- 1: new grad, entry, junior;
- 2: mid;
- 3: senior;
- 4: staff or principal, lead;
- 5: manager of engineering, software, security or data; director or executive
  (a manager of another department has no place on it; see TITLE_LEVELS).

Rules: the Phase 4D.2 attribution policy, described in
docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md. No AI, no network. Unusual wording
can be missed: then nothing is attributed (the level stays unknown), rather
than guessed.
"""

import re

# History:
# - (none): Phase 3C.1 to 4D.1. The level was the first level word found in
#   the title or ANY sentence ("Our senior engineers earn ..." -> senior), and
#   any years near "experience" counted, whoever they belonged to.
# - 4d2.1: Phase 4D.2. Title first, then statements about the opening only.
#   Other people's and the organisation's years are not the applicant's.
# - 4d21.1: Phase 4D.2.1. A student position ("Student Assistant") is said
#   as such (student_position); people with years who guide the applicant
#   ("Mentors with 8 years of experience will guide you") are other people.
# - 4d21.2: Phase 4D.2.2. More framings of other people's and the
#   organisation's years ("veterans with 15 years", "who average ten years",
#   "50 years in business"); docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md.
# - 4d21.5: Phase 4D FINAL. Unchanged here; the version follows the posting
#   reader's (the safeguards A-E change how years are read there).
RULES_VERSION = "4d21.5"

LEVEL_NUMBER = {"intern": 0, "apprentice": 0, "new_grad": 1, "entry": 1, "junior": 1, "mid": 2, "senior": 3,
                "staff": 4, "lead": 4, "manager": 5, "director": 5}
LEVEL_NAMES = {"intern": "Internship or student position", "apprentice": "Apprenticeship", "new_grad": "New graduates",
               "entry": "Entry level", "junior": "Junior", "mid": "Mid level", "senior": "Senior",
               "staff": "Staff or principal", "lead": "Lead", "manager": "Manager", "director": "Director or executive"}

_I = re.IGNORECASE
_MANAGED = (
    r"engineering|software|it|security|data|accounting|finance|payroll|billing|operations|office|store|clinic|practice|"
    r"customer (?:service|support|success|care)|support|service desk|sales|marketing|hr|human resources|facilities|"
    r"warehouse|restaurant|general|people|team|contact cent(?:er|re)|call cent(?:er|re)"
)

# Title levels, strongest first: (name, matching level, pattern). The Phase
# 3E-4D.1 matching patterns (services/job_matching.py _TITLE_LEVELS), plus
# student positions and graduate programmes, minus words that are not levels
# there ("Senior Care", "Lead Generation", "Staff Auditor"). A manager of a
# department ("Office Manager", "Marketing Manager") is shown as a manager,
# but has no place on the matching scale: its one step for "manager or
# director" put office and marketing managers next to directors, ranking
# them far above their own holders (Phase 4D.2 ranking check: RC07, HC15,
# CE20). Matching keeps judging them from the rest of the title or the years
# asked for, as before.
TITLE_LEVELS = [
    ("intern", 0, re.compile(
        r"\bintern(?:ship)?s?\b|\bco-?op\b|\bstudent (?:worker|assistant|employee|intern|technician|analyst|associate|developer)\b"
        r"|\bgraduate (?:research |teaching )?assistant(?:ship)?\b|\bteaching assistant\b", _I)),
    ("apprentice", 0, re.compile(r"\bapprentice(?:ship)?s?\b", _I)),
    ("director", 5, re.compile(r"\bdirector\b|\bhead of\b|\bvice president\b|\bvp\b|\bchief\b", _I)),
    ("manager", 5, re.compile(
        r"\bsecurity engineering manager\b|\bengineering manager\b|\bmanager,? (?:engineering|software|security|data)\b", _I)),
    ("manager", None, re.compile(r"\b(?:" + _MANAGED + r")\s+manager\b|\bmanager of\b", _I)),
    ("staff", 4, re.compile(
        r"\bstaff\b(?!\s+(?:accountant|auditor|nurse|writer|assistant|photographer|attorney|member))|\bprincipal\b|\barchitect\b", _I)),
    ("lead", 4, re.compile(r"\blead\b(?!\s+generation)", _I)),
    ("senior", 3, re.compile(
        r"\bsenior\b(?!\s+(?:care|living|services|center|centre|citizens?|home|housing|community|patients?|residents?))"
        r"|\bsr\.?(?=\s|$)|\biii\b", _I)),
    ("new_grad", 1, re.compile(
        r"\bnew grad(?:uate)?s?\b|\bgraduate (?:programme|program|scheme|analyst|engineer|software|developer|data|trainee|"
        r"intake|consultant|accountant|scientist)\b", _I)),
    ("junior", 1, re.compile(r"\bjunior\b|\bjr\.?(?=\s|$)", _I)),
    ("entry", 1, re.compile(
        r"\bentry[- ]level\b|\bassociate\b|\b(?:analyst|engineer|developer|technician|specialist|representative|"
        r"administrator|assistant) i\b", _I)),
    ("mid", 2, re.compile(r"\bii\b|\bmid[- ]level\b", _I)),
]

# Phase 4D.2.1: a student position ("Student Assistant, IT Services") stays
# at the intern level for matching, but is not an internship and is not
# called one.
_STUDENT_TITLE = re.compile(
    r"\bstudent (?:worker|assistant|employee|technician|analyst|associate|developer)\b"
    r"|\bgraduate (?:research |teaching )?assistant(?:ship)?\b|\bteaching assistant\b", _I)
_INTERNSHIP_TITLE = re.compile(r"\bintern(?:ship)?s?\b|\bco-?op\b", _I)


def student_position(title):
    """True when the title names a student's position that is not an internship or co-op."""
    title = title or ""
    return bool(_STUDENT_TITLE.search(title)) and not _INTERNSHIP_TITLE.search(title)


# Two level words joined as a range: the title does not decide.
_LEVEL_WORD = r"(?:intern|entry(?:[- ]level)?|junior|jr\.?|mid(?:[- ]level)?|senior|sr\.?|staff|principal|lead)"
_TITLE_RANGE = re.compile(r"\b" + _LEVEL_WORD + r"\s*(?:/|\bto\b|\bor\b|-|–)\s*" + _LEVEL_WORD + r"\b", _I)


def title_level(title):
    """
    (name, number): the level the title states and its place on the matching
    scale. ("ambiguous", None) for a range; (None, None) when the title states
    no level. The number is the first one the title gives, so "Senior IT
    Manager" is a manager at matching level 3 (from "Senior"), and "Office
    Manager" a manager with no matching level (None).
    """
    title = title or ""
    if _TITLE_RANGE.search(title):
        return "ambiguous", None
    name = number = None
    for level, value, pattern in TITLE_LEVELS:
        if pattern.search(title):
            name = name or level
            if value is not None:
                return name, value
    return name, number


# ---------------------------------------------------------------- statements about the opening

_TEXT_WORDS = {
    "intern": r"internship|co-?op",
    "apprentice": r"apprenticeship",
    "new_grad": r"new[- ]grad(?:uate)?",
    "entry": r"entry[- ]level|entry level",
    "junior": r"junior",
    "mid": r"mid[- ]level|mid level",
    "senior": r"senior",
    "staff": r"staff|principal",
    "lead": r"lead",
    "manager": r"management|manager",
    "director": r"director|executive",
}
_ROLE = r"(?:role|position|job|opening|opportunity|post|vacancy)"


def _statements(word):
    return [
        # "This is an entry-level position", "This is a senior position with ...".
        re.compile(r"\b(?:this|it)\s+is\s+(?:an?\s+)?(?:" + word + r")(?:[- ]level)?\s+" + _ROLE + r"\b", _I),
        # "The role is entry level", "The coordinator position is an entry level opening".
        re.compile(r"\b(?:the|this)\s+(?:[\w-]+\s+){0,2}?" + _ROLE + r"\s+is\s+(?:an?\s+)?(?:" + word + r")\b", _I),
        # "We are hiring a senior security engineer", "We are hiring an entry-level representative".
        re.compile(r"\b(?:hiring|seeking|recruiting|looking for)\s+(?:an?\s+)(?:" + word + r")\b(?![- ](?:engineers|managers|staff|leaders))", _I),
        # "As a senior engineer, you will ...".
        re.compile(r"(?:^|[.;:]\s*)as\s+an?\s+(?:" + word + r")\b", _I),
        # "This entry-level position offers ...".
        re.compile(r"\bthis\s+(?:[\w-]+\s+)?(?:" + word + r")(?:[- ]level)?\s+" + _ROLE + r"\b", _I),
        # A fragment that is only the level: "Entry-level position.", "Onsite, entry-level.", "Remote, junior-friendly."
        re.compile(r"^\s*(?:[\w/-]+,\s*){0,3}(?:an?\s+)?(?:paid\s+)?(?:" + word + r")(?:[- ](?:level|friendly))?"
                   r"(?:\s+" + _ROLE + r")?\s*[.!]?\s*$", _I),
    ]


_TEXT_PATTERNS = [(name, _statements(word)) for name, word in _TEXT_WORDS.items() if name not in ("intern", "new_grad")]
_GRADUATES = r"(?:new[- ]grads?|new graduates?|recent (?:college )?grad(?:uate)?s?)"
_TEXT_PATTERNS.insert(0, ("new_grad", _statements(_TEXT_WORDS["new_grad"]) + [
    re.compile(r"\b(?:ideal|perfect|great)\s+for\s+(?:\w+\s+){0,2}?" + _GRADUATES + r"\b", _I),
    # "New graduates welcome.", "Recent graduates are encouraged to apply."
    re.compile(r"^\s*" + _GRADUATES + r"\s+(?:are\s+)?(?:welcome|encouraged)\b", _I)]))


# Every statement pattern above needs one of these words, so a sentence without any is skipped
# (speed only: the same answers).
_ANY_LEVEL_WORD = re.compile(
    r"junior|senior|staff|principal|lead|manage|director|executive|entry|mid[- ]level|mid level|apprenticeship"
    r"|new[- ]grad|recent", _I)


def text_level(sentence):
    """(name, match) for a level the sentence states about the opening, or (None, None)."""
    if not _ANY_LEVEL_WORD.search(sentence):
        return None, None
    for name, patterns in _TEXT_PATTERNS:
        for pattern in patterns:
            match = pattern.search(sentence)
            if match:
                return name, match
    return None, None


# ---------------------------------------------------------------- whose years

_PERSON = (
    r"engineers?|developers?|analysts?|managers?|mentors?|supervisors?|team|teams|staff|colleagues|clinicians|"
    r"nurses|accountants|testers|technicians|professionals|practitioners|experts|leaders?|leadership|founders?|"
    r"members|employees|people|consultants|instructors|trainers|predecessor|directors?|cfo|ceo|cto|owners?|"
    r"specialists|agents|advisors|researchers|scientists|partners|doctors|physicians|teachers|coaches|"
    # Phase 4D.2.2: more people the applicant works with.
    r"veterans|attorneys|lawyers|pros|tradespeople|craftspeople|coworkers|co-workers|peers|electricians|tutors|editors|"
    r"designers|architects|operators|executives|chefs|pilots|therapists|counselors|counsellors|mechanics"
)
# A group word with "with N years" is the group's (combined) experience, read by its own rule; "join our team with
# 3+ years" is the applicant's.
_PERSON_ONE = "|".join(w for w in _PERSON.split("|") if w not in ("team", "teams", "staff", "members", "employees", "people",
                                                                   "leadership"))
_ORGANISATION = r"company|firm|organi[sz]ation|business|agency|practice|clinic|group|hospital|school|university"
_OWNER_VERB = r"(?:have|has|had|bring|brings|brought|hold|holds|average|averages|spent|spend|boast|boasts|share|combine)"
# "Our engineers have", "a manager who has", "our CFO, who has", "The team brings". The words after the
# verb ("tail") are checked for the applicant: "..., and you need 2+ years" is the applicant's.
_OTHER_SUBJECT = re.compile(
    r"\b(?:our|the|their|its|your|a|an|whose|this|these|his|her)\s+(?:[\w&-]+\s+){0,3}?(?:" + _PERSON + r")"
    r"(?:\s*,)?\s+(?:who\s+|that\s+)?(?:collectively\s+|together\s+)?" + _OWNER_VERB + r"\b(?P<tail>[^.;]*)$", _I)
_ORGANISATION_SUBJECT = re.compile(
    r"\b(?:our|the|this)\s+(?:[\w&-]+\s+){0,2}?(?:" + _ORGANISATION + r")\s+(?:has|have|brings|holds)\b(?P<tail>[^.;]*)$", _I)
# "Learn from professionals with 8+ years", "shadow analysts with 9+ years": people the applicant works
# with. ("Developers with 5+ years of experience are encouraged to apply" has no such verb: the applicant.)
# Phase 4D.2.2: also "work next to", "report to", "collaborate with", "partner with" and "learn from", a
# determiner ("an experienced manager"), and "who bring", "bringing", "averaging".
# Phase 4D.2.3 (rules 4d21.3, R3): any plural noun is a group of people here, never one naming the applicant.
_APPLICANT_NOUNS = r"(?:candidates|applicants|individuals|graduates|hires|newcomers|beginners|students|you|yourselves|those|anyone|ones)"
_ANY_GROUP = r"(?!" + _APPLICANT_NOUNS + r"\b)[a-z][\w-]*[a-rt-z]s"
_PEOPLE_WITH = re.compile(
    r"\b(?:from|shadow|alongside|beside|by|among|join|under|next to|report(?:ing|s)? to|(?:work|working|collaborate|"
    r"partner|paired|team up)\s+with)\s+(?:our\s+|the\s+|an?\s+|its\s+)?(?:[\w-]+\s+){0,2}?(?:" + _PERSON_ONE + r"|"
    + _ANY_GROUP + r")"
    r"\s+(?:(?:who|that)\s+(?:have|has|bring|brings|average|(?:came|come|arrived|joined)\s+with)\s+|with\s+|bringing\s+|averaging\s+)"
    r"(?:over\s+|more than\s+|nearly\s+|almost\s+|a combined\s+|an average of\s+)?$", _I)
# Phase 4D.2.1: "Mentors with 8 years of experience will guide you": people
# with years who do something for the applicant.
_PEOPLE_WITH_FIRST = re.compile(
    r"^\s*(?:our\s+|the\s+)?(?:[\w-]+\s+){0,2}?(?:" + _PERSON + r")\s+with\s+(?:over\s+|more than\s+|nearly\s+)?$", _I)
_DOES_FOR_YOU = re.compile(
    r"^[^.;]*?\b(?:will|who will|can|to)\s+(?:guide|mentor|support|train|coach|help|teach|review|onboard|show|supervise)\b", _I)
_FOUNDED = re.compile(r"\b(?:founded|established)\b", _I)
_HISTORY_AFTER = re.compile(
    r"^\s*'?\s*(?:of\s+)?(?:[\w-]+\s+)?(?:history|heritage|anniversary)\b"
    # Phase 4D.2.2: "With 50 years in business", "40 years of service".
    r"|^\s*'?\s*(?:in business|of (?:service|operation)|in operation|of serving)\b", _I)
_COMBINED_AFTER = re.compile(r"^\s*(?:of\s+)?combined\b", _I)
# Phase 4D.2.3 (R3): a group subject with any plural noun ("Our drivers average 11 years", "Several of our engineers
# have spent 20 years"), a bare plural subject that cannot be the applicant ("Supervisors here average nine years",
# "Members of the team each have"), one person before the applicant ("Our last coordinator came to us with six
# years"), tenure with the organisation ("nine years of tenure", "11 years with the company") and the
# organisation's service ("Trusted by local farmers for 80 years").
_GROUP_VERB = r"(?:have|has|had|bring|brings|brought|hold|holds|average|averages|averaged|spent|spend|boast|boasts|share|combine)"
_GROUP_SUBJECT = re.compile(
    r"\b(?:our|the|their|its|these|(?:several|many|most|some|all|each|both) of (?:our|the|its|their))\s+(?:[\w&-]+\s+){0,2}?"
    + _ANY_GROUP + r"\b(?:\s+(?:here|today|currently|typically|usually|already|now|each|all|both|collectively|together))*"
    r"(?:\s*,)?\s+(?:who\s+|that\s+)?" + _GROUP_VERB + r"\b(?P<tail>[^.;]*)$", _I)
_BARE_GROUP_SUBJECT = re.compile(
    r"^\W*" + _ANY_GROUP + r"\b(?:\s+of\s+(?:the|our)\s+[\w-]+)?"
    r"(?:(?:\s+(?:here|today|currently|typically|usually|each|all|both|collectively|on (?:our|the) team|at \w+))+\s+" + _GROUP_VERB +
    r"|\s+of\s+(?:the|our)\s+[\w-]+\s+" + _GROUP_VERB + r"|\s+(?:average|averages|averaged|boast|boasts))\b(?P<tail>[^.;]*)$", _I)
_ONE_BEFORE = re.compile(
    r"\b(?:our|the|their|his|her|a)\s+(?:[\w-]+\s+){0,2}?[a-z][\w-]*\s+(?:came|joined|arrived|started)"
    r"(?:\s+(?:to|with)\s+us|\s+here)?\s+with\s+(?:over\s+|more than\s+|nearly\s+|almost\s+)?$", _I)
_TENURE_AFTER = re.compile(
    r"^\s*'?\s*(?:of\s+)?tenure\b|^\s*(?:with|at)\s+(?:the|our)\s+(?:company|firm|organi[sz]ation|business|practice)\b", _I)
_SERVICE_BEFORE = re.compile(
    r"\b(?:trusted|relied on|serving|served|supplying|supplied|operating|operated|helping|helped)\b[^.;]{0,60}?"
    r"\bfor\s+(?:over\s+|more than\s+|nearly\s+|almost\s+|the (?:past|last)\s+)?$", _I)
_AGO = re.compile(r"^\s*ago\b", _I)
_APPLICANT = re.compile(r"\b(?:you|applicants?|candidates?|requires?|required|must|minimum|at least|needs?)\b", _I)


def years_owner(clause, start, end):
    """
    None when the years at clause[start:end] are asked of the applicant;
    otherwise the reason they are not: "other_people" or "organisation".
    """
    while start < end and clause[start].isspace():  # a match that starts with the space before the number
        start += 1
    before, after = clause[:start], clause[end:]
    if _AGO.match(after) or _FOUNDED.search(clause) or _HISTORY_AFTER.match(after):
        return "organisation"
    if _COMBINED_AFTER.match(after):
        return "other_people"
    if _SERVICE_BEFORE.search(before):
        return "organisation"
    if _ONE_BEFORE.search(before) or (_TENURE_AFTER.match(after) and not _APPLICANT.search(before)):
        return "other_people"
    for pattern in (_GROUP_SUBJECT, _BARE_GROUP_SUBJECT):
        match = pattern.search(before)
        if match and not _APPLICANT.search(match.group("tail")):
            return "other_people"
    for pattern, reason in ((_ORGANISATION_SUBJECT, "organisation"), (_OTHER_SUBJECT, "other_people")):
        match = pattern.search(before)
        if match and not _APPLICANT.search(match.group("tail")):
            return reason
    if _PEOPLE_WITH.search(before):
        return "other_people"
    if _PEOPLE_WITH_FIRST.search(before) and _DOES_FOR_YOU.search(after):
        return "other_people"
    return None
