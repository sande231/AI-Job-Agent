"""
Resume understanding (Phase 3D): what a resume says the candidate has
studied, built, practised and worked on, with the exact words for each
fact.

One local reading of the resume text (no AI, no network, nothing
stored): sections, education, experience records with their kind and
dates, projects, certifications, languages, and for every known skill
the places it appears and what kind of evidence each one is:

- listed (a skills section) or keyword_list (only a "Keywords" list);
- used in a project, a job, an internship, research, teaching or
  volunteer work;
- coursework (a course, or a completed training course);
- an earned certification;
- only claimed in the summary.

Some mentions are deliberately not credited, with the reason: an
interest, "currently learning", a negation ("no experience with"),
something a team or colleagues used, a plan ("preparing for"), or a
mention whose own use is unclear. Repeating a skill never adds credit:
each kind counts once.

Nothing here rates anyone: no proficiency levels, scores, percentages or
years that the resume does not state. A long skills list is just a long
skills list. Durations follow services/resume_dates.py.

Every evidence item carries the exact quote and its offsets in the text,
so the reader can check it, and anything that is not understood stays
visible (unlabelled text, unknown sections, unrecognised skills).
"""

import hashlib
import re

from services import resume_dates
from services.skill_catalog import CATEGORY, CREDENTIAL_SKILLS, skill_mentions

RULES_VERSION = "3d.4"

# An upper-case letter, accented ones included (field names written in French, Spanish, German ...).
_UPPER = "[A-ZÀ-ÖØ-Þ]"

# ---------------------------------------------------------------------------
# Section headings
# ---------------------------------------------------------------------------

SECTION_LABELS = {
    "summary": "Summary", "objective": "Objective", "education": "Education", "coursework": "Coursework",
    "experience": "Experience", "teaching": "Teaching", "internships": "Internships", "projects": "Projects",
    "research": "Research", "publications": "Publications", "certifications": "Certifications",
    "skills": "Skills", "keywords": "Keywords", "hackathons": "Hackathons", "volunteer": "Volunteer work",
    "leadership": "Leadership and activities", "awards": "Awards", "languages": "Languages",
    "interests": "Interests", "additional": "Additional information", "unknown": "Other section",
}

# Checked in order: the first word found decides the kind.
_HEADING_WORDS = [
    ("keywords", r"keywords?|key terms"),
    # Phase 3G.1: "Training" and "Professional development" were not
    # headings, so a training line was read as part of the job above it.
    ("coursework", r"coursework|courses|relevant courses|(?<!education and )training(?! and education)|"
                   r"professional development|continuing education"),
    ("certifications", r"certifications?|certificates?|licen[cs]es?"),
    ("volunteer", r"volunteer(?:ing)?|community service|community involvement"),
    ("hackathons", r"hackathons?"),
    ("publications", r"publications?|papers"),
    ("teaching", r"teaching"),
    ("internships", r"internships?"),
    ("research", r"research"),
    ("projects", r"projects?|portfolio"),
    ("skills", r"skills?|technologies|technical stack|tech stack|tools|competenc(?:y|ies)|expertise|proficiencies"),
    ("education", r"education|academic(?:s| background| qualifications| history)?|qualifications|training and education"),
    ("experience", r"experience|employment|work history|career history|professional background|positions held"),
    ("summary", r"summary|profile|about me|about|overview|highlights"),
    ("objective", r"objective|career goal"),
    ("languages", r"languages?"),
    ("interests", r"interests|hobbies"),
    ("awards", r"awards?|honou?rs?|achievements|scholarships"),
    ("leadership", r"leadership|activities|extracurricular|involvement|affiliations"),
    ("additional", r"additional(?: information)?|other|miscellaneous"),
]
_HEADING_PATTERNS = [(kind, re.compile(r"\b(?:" + words + r")\b", re.IGNORECASE)) for kind, words in _HEADING_WORDS]

_SPACED = re.compile(r"^(?:[A-Za-z&] ){3,}[A-Za-z&](?:\s{2,}(?:[A-Za-z&] )*[A-Za-z&])*$")
_BULLET = re.compile(r"^\s*(?:[-*•·●▪◦‣–—]|\d{1,2}[.)])\s+")
_PAGE_MARK = re.compile(r"^\s*(?:page\s+\d+(?:\s+of\s+\d+)?|\d+\s*/\s*\d+|-\s*\d+\s*-)\s*$", re.IGNORECASE)


def clean_heading(line):
    """'E X P E R I E N C E' -> 'EXPERIENCE'; trailing colons, dates and brackets removed."""
    text = line.strip()
    if _SPACED.match(text):
        text = re.sub(r"(?<=\S) (?=\S)", "", text)
        text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"\s*\((?:[^)]*\d[^)]*)\)\s*$", "", text)
    found = resume_dates.find_date_range(text)
    if found and found["span"][1] >= len(text.rstrip(" )")):
        text = text[: found["span"][0]]
    return text.strip(" :-–—|\t")


def heading_kind(line):
    """The section kind if this line is a heading, else None."""
    stripped = line.strip()
    if not stripped or _BULLET.match(line) or len(stripped) > 48:
        return None
    text = clean_heading(stripped)
    if not text or len(text.split()) > 5 or re.search(r"[,|;.!?]|\d", text):
        return None
    lower_case = not text[0].isupper()
    for kind, pattern in _HEADING_PATTERNS:
        if pattern.search(text):
            # Any case is accepted, but a lowercase line must be short and
            # nothing but the heading words ("technical skills:").
            if lower_case and (len(text.split()) > 3 or not line.strip().endswith(":") and len(text.split()) > 2):
                return None
            # "Interested in learning..." is a sentence, not a heading.
            if len(text.split()) > 3 and not text.isupper():
                return None
            return kind
    if lower_case:
        return None
    letters = re.sub(r"[^A-Za-z]", "", text)
    if text.isupper() and len(letters) >= 6 and len(text.split()) <= 4 and not _looks_like_skill_list(text):
        return "unknown"
    return None


def _looks_like_skill_list(text):
    return len(skill_mentions(text)) >= 2


# ---------------------------------------------------------------------------
# Lines
# ---------------------------------------------------------------------------

_INLINE_HEADING = re.compile(r"^\s*([A-Za-z][A-Za-z &/]{1,40}?)\s*:\s+(\S.*)$")
_CONTACT = re.compile(r"@|https?://|www\.|linkedin\.com|github\.com|\(\d{3}\)|\b\d{3}[ .-]\d{3}[ .-]\d{4}\b", re.IGNORECASE)


class Line:
    __slots__ = ("index", "start", "end", "raw", "text", "indented", "bullet")

    def __init__(self, index, start, raw):
        self.index = index
        self.start = start
        self.raw = raw
        self.end = start + len(raw)
        self.text = raw.strip()
        self.indented = raw[:1] in (" ", "\t") and not _BULLET.match(raw)
        self.bullet = bool(_BULLET.match(raw))

    def content(self):
        """(text without the bullet, its offset in the document)."""
        match = _BULLET.match(self.raw)
        if match:
            return self.raw[match.end():].rstrip(), self.start + match.end()
        lead = len(self.raw) - len(self.raw.lstrip())
        return self.raw.strip(), self.start + lead


def _lines(text):
    out, offset = [], 0
    for index, raw in enumerate(text.split("\n")):
        out.append(Line(index, offset, raw.rstrip("\r")))
        offset += len(raw) + 1
    return out


# ---------------------------------------------------------------------------
# Record headers: titles, organizations, kinds
# ---------------------------------------------------------------------------

ROLE_WORDS = re.compile(
    r"\b(?:engineer|developer|programmer|analyst|scientist|assistant|associate|intern|internship|co-?op|"
    r"apprentice|trainee|manager|director|lead|head|coordinator|specialist|consultant|administrator|"
    r"technician|architect|designer|researcher|fellow|postdoc|teacher|tutor|instructor|grader|lecturer|"
    r"professor|nurse|cashier|barista|clerk|representative|officer|strategist|writer|editor|volunteer|"
    r"coach|mentor|student|founder|owner|freelancer|contractor|accountant|operator|supervisor|agent|"
    r"advisor|adviser|counselor|president|treasurer|secretary|member|organizer|librarian|server|"
    r"driver|worker|staff|executive|marketer|planner|recruiter|attendant|guard|mechanic|electrician)s?\b",
    re.IGNORECASE,
)

ACTION_WORDS = {
    "built", "build", "builds", "wrote", "write", "writes", "led", "lead", "leads", "ran", "run", "runs", "own",
    "owns", "owned", "design", "designs", "maintain", "maintains", "automate", "automates", "triage", "tune",
    "manage", "manages", "deliver", "delivered", "reduce", "reduced", "mentor", "mentored", "help", "helped",
    "create", "created", "develop", "developed", "implement", "implemented", "configure", "configured",
    "support", "supported", "train", "trained", "deploy", "deployed", "test", "tested", "taught", "teach",
    "clean", "cleaned", "filed", "file", "recruit", "recruits", "tutored", "coordinated", "analyzed",
    "analyse", "analyze", "added", "fixed", "made", "used", "use", "worked", "work", "assisted", "assist",
    "collaborated", "contributed", "participated", "served", "handled", "prepared", "reset", "documented",
    "migrated", "rebuilt", "evaluated", "simulated", "containerized", "co-authored", "published", "won",
    "presented", "organized", "planned", "set", "drove", "grew", "increased", "improved", "launched",
    "shipped", "model", "modeled", "debug", "debugged", "monitor", "monitored", "manual", "responsible",
    "lead", "conducted", "coded", "programmed", "researched", "studied", "completed", "took", "answered",
    "i", "our", "we", "my", "the", "a", "an", "this", "these", "currently", "also",
}

_AT = re.compile(r"^(?P<title>[A-Z][^,|]{1,60}?)\s+at\s+(?P<org>[A-Z][^|]*)$")

# Strong separators between title, organization, place and dates.
_STRONG = re.compile(r"\s+[|·•]\s+|\s+[—–]\s+|\s+-\s+|\s{3,}|\t+")
_STATUS_IN_PARENS = re.compile(
    r"\((?:[^()]*\b(?:part[- ]time|full[- ]time|contract(?:or)?|volunteer|remote|hybrid|on-?site|temporary|seasonal|freelance|"
    r"hours?/week|hrs?/wk)\b[^()]*)\)", re.IGNORECASE)
_PART_TIME = re.compile(r"\bpart[- ]time\b", re.IGNORECASE)

ORG_WORDS = re.compile(
    r"\b(?:inc|llc|ltd|gmbh|ag|corp|corporation|co|company|group|university|college|institute|school|"
    r"academy|lab|laboratory|labs|center|centre|hospital|clinic|bank|district|government|agency|"
    r"partners|associates|foundation|league|museum|startup|studio|technologies|solutions|systems|"
    r"self-employed|pvt|plc|polytechnic)\b\.?", re.IGNORECASE)


def _first_word(text):
    match = re.match(r"[\"'(]*([A-Za-z][\w'-]*)", text)
    return match.group(1).lower() if match else ""


_LEVEL_SUFFIX = re.compile(r"\s+(?:I{1,3}|IV|V|Sr\.?|Jr\.?|\d)$")
_ROLE_NOUN = re.compile(ROLE_WORDS.pattern.replace(")s?\\b", ")\\b"), re.IGNORECASE)


def _title_like(text):
    """'Help Desk Technician', 'SOC Analyst II', 'Software Engineer (contract)': ends with a role noun."""
    part = re.sub(r"\s*\([^)]*\)", "", _STRONG.split(text)[0].split(",")[0]).strip()
    part = _LEVEL_SUFFIX.sub("", part)
    words = part.split()
    if not words or len(words) > 7 or not part[0].isupper():
        return False
    return bool(_ROLE_NOUN.fullmatch(words[-1]) or (len(words) > 1 and _ROLE_NOUN.fullmatch(" ".join(words[-2:]))))


def _is_description(text):
    """A sentence about work done, not a record header."""
    if _title_like(text) and (_STRONG.search(text) or "," in text or len(text.split()) <= 6):
        return False
    word = _first_word(text)
    if word in ACTION_WORDS:
        return True
    return word.endswith("ed") and not ROLE_WORDS.match(text)


def _strip_date(text, found):
    if not found:
        return text
    start, end = found["span"]
    before, after = text[:start], text[end:]
    before = re.sub(r"[(\[]\s*$", "", before)
    after = re.sub(r"^\s*[)\]]", "", after)
    return (before.rstrip() + " " + after.lstrip()).strip()


def _tidy(part):
    part = re.sub(r"\(\s*\)", "", part or "")
    return part.strip(" ,;:|·•—–-\t")


def split_header(text, reference):
    """
    'Data Analyst — Example Grocers, Baltimore, MD — 06/2022 – present'
    -> title, organization, dates, part-time, markers.
    """
    found = resume_dates.find_date_range(text, reference)
    rest = _strip_date(text, found)
    part_time = bool(_PART_TIME.search(text))
    markers = " ".join(m.group(0) for m in _STATUS_IN_PARENS.finditer(rest))
    rest = _STATUS_IN_PARENS.sub("", rest)
    rest = re.sub(r"^part[- ]time\s+", "", rest.strip(), flags=re.IGNORECASE)
    parts = [_tidy(p) for p in _STRONG.split(rest) if _tidy(p)]
    at = _AT.match(parts[0]) if parts else None
    if at and _title_like(at.group("title")):
        parts = [at.group("title"), _tidy(at.group("org"))] + parts[1:]
    if not parts:
        return {"title": None, "organization": None, "dates": found, "part_time": part_time, "markers": markers}
    if len(parts) == 1 or ("," in parts[0] and not ORG_WORDS.search(parts[0].split(",")[0])):
        pieces = [_tidy(p) for p in parts[0].split(",") if _tidy(p)]
        parts = pieces + parts[1:]
    title, organization = parts[0], parts[1] if len(parts) > 1 else None
    # "Example Co — Analyst": organization first.
    if organization and not ROLE_WORDS.search(title) and ROLE_WORDS.search(organization) and ORG_WORDS.search(title):
        title, organization = organization, title
    return {"title": title, "organization": organization, "dates": found, "part_time": part_time,
            "markers": markers, "parts": parts}


EXPERIENCE_KIND_LABELS = {
    "employment": "Job", "internship": "Internship", "contract": "Contract work", "freelance": "Freelance work",
    "research": "Research", "teaching": "Teaching", "volunteer": "Volunteer work",
    "training": "Training (not work)", "unknown": "Not clear",
}

# Which evidence kind work of each kind gives a skill.
EVIDENCE_FOR_WORK = {
    "employment": "employment", "contract": "employment", "freelance": "employment", "unknown": "employment",
    "internship": "internship", "research": "research", "teaching": "teaching", "volunteer": "volunteer",
    "training": "coursework",
}

# Durations: which kinds count in which total.
DURATION_GROUPS = {
    "professional": ("employment", "contract", "freelance"),
    "internship": ("internship",),
    "research": ("research",),
    "teaching": ("teaching",),
}
WORK_KINDS = ("employment", "contract", "freelance", "internship", "research", "teaching", "unknown")


def classify_experience(title, header_text, section_kind):
    """The kind of a work record, from its own words first, then its section."""
    text = f"{title or ''} {header_text}".lower()
    title_text = (title or "").lower()
    if re.search(r"\b(?:intern|internship|co-?op)\b", title_text) or section_kind == "internships":
        return "internship"
    if re.search(r"\bbootcamp\b|\b(?:student|trainee)\b", title_text) and not re.search(r"\b(?:assistant|worker|employee|ambassador)\b", title_text):
        return "training"
    # "Volunteer Tutor": unpaid help, whatever the task (rules 3d.3).
    if re.search(r"\bvolunteer(?:ed|ing)?\b", title_text):
        return "volunteer"
    if re.search(r"\bteaching assistant\b|\btutor\b|\bgrader\b|\binstructor\b|\blecturer\b", title_text) or section_kind == "teaching":
        return "teaching"
    if re.search(r"\bresearch(?:er)?\b|\bpostdoc|\blab (?:member|assistant)\b", title_text) or section_kind == "research":
        return "research"
    if re.search(r"\bvolunteer\b", text) or section_kind == "volunteer":
        return "volunteer"
    if re.search(r"\bcontract(?:or)?\b", text):
        return "contract"
    if re.search(r"\bfreelance(?:r)?\b|\bself[- ]employed\b|\bindependent consultant\b", text):
        return "freelance"
    if section_kind in ("experience", "internships", "teaching", "research", "volunteer", None):
        return "employment"
    return "unknown"


# ---------------------------------------------------------------------------
# Not-credited mentions and clause subjects
# ---------------------------------------------------------------------------

_INTEREST = re.compile(r"\b(?:interested in|interest in|would (?:like|love) to|hoping to|hope to|eager to|keen to|"
                       r"want to (?:learn|work)|aspire to|curious about)\b", re.IGNORECASE)
_LEARNING = re.compile(r"\b(?:currently |now |am |i'm |i am )?learning\b(?!\s+(?:center|centre|platform|management|co\b|lab|"
                       r"systems?|fundamentals|specialization))|\bteaching myself\b|\bself-studying\b", re.IGNORECASE)
_NEGATED = re.compile(r"\b(?:no (?:prior |previous |hands-on |professional |real |formal )?(?:experience|exposure|knowledge)|"
                      r"no hands-on|not (?:yet )?(?:familiar|experienced|proficient)|never (?:used|worked)|"
                      r"(?:have|has) not used|haven't used|not yet used|without (?:any )?experience)\b", re.IGNORECASE)
_PLANNED = re.compile(r"\b(?:plan(?:ning)? to|planned|preparing for|prepare for|studying for|will (?:learn|take|start)|"
                      r"intend(?:ing)? to|aim(?:ing)? to|exam scheduled|registered for)\b", re.IGNORECASE)
_OTHERS_START = re.compile(r"^(?:(?:our|the|my|a|an)\s+(?:[\w-]+\s+){0,3}(?:team|teams|lab|group|teammates|maintainers|"
                           r"colleagues|department|squad|company)|teammates|colleagues|the maintainers|other engineers)\b",
                           re.IGNORECASE)
_OTHERS_RELATIVE = re.compile(r"\b(?:with|for|supported|support|assisted|assist|joined|helped|alongside)\s+(?:a|an|the|our|my)?\s*"
                              r"(?:[\w-]+\s+){0,3}(?:team|teams|group|lab|engineers|developers|scientists|analysts|staff)\s+"
                              r"(?:that|who|which)\b", re.IGNORECASE)
_OWN = re.compile(r"^(?:i|i've|i'd|i'm)\b", re.IGNORECASE)
_PRONOUN_OBJECT = re.compile(r"\b(?:it|them|that)\b", re.IGNORECASE)
_FOR_AN = re.compile(r"\bfor (?:a|an|the)\s+$", re.IGNORECASE)
_CLAUSE_SPLIT = re.compile(r"(?<=[;:])\s+|(?<=[a-z0-9)])\.\s+(?=[A-Za-z])|\s+[—–]\s+")
_YEARS = re.compile(r"\b(\d{1,2})\+?\s*(?:years?|yrs?)\b", re.IGNORECASE)

# Words that make a line about a certification a course toward it.
_CREDENTIAL_COURSE = re.compile(
    r"\b(?:course(?:work|s)?|class(?:es)?|training|prep(?:aration)?|studying|studied|study|"
    r"boot ?camp|modules?|lessons?|curriculum|review)\b", re.IGNORECASE)

REASON_LABELS = {
    "interest": "Mentioned as an interest",
    "learning": "Mentioned as currently learning",
    "negated": "Mentioned as not yet used",
    "team_context": "Used by a team or colleagues; your own use is not stated",
    "planned": "Mentioned as a plan",
    "ambiguous": "Your own use is not clear",
    "expired": "Only in an expired certification",
    "credential_course": "A course toward the certification, not the certification itself",
}


def _clauses(text, offset):
    """[(clause text, absolute start)] split at ';', ':', sentence ends and dashes."""
    out, last = [], 0
    for match in _CLAUSE_SPLIT.finditer(text):
        if text[last:match.start()].strip():
            out.append((text[last:match.start()], offset + last))
        last = match.end()
    if text[last:].strip():
        out.append((text[last:], offset + last))
    return out


def _clause_subject(clause):
    stripped = clause.strip()
    if _OTHERS_START.match(stripped):
        return "others"
    if _OWN.match(stripped):
        return "own"
    return "none"


# ---------------------------------------------------------------------------
# The reader
# ---------------------------------------------------------------------------

class _Reader:
    def __init__(self, text, reference_date):
        self.text = text or ""
        self.reference = resume_dates.reference_month(reference_date)
        self.reference_text = resume_dates.month_text(self.reference)
        self.evidence = []        # credited and not-credited mentions
        self.education = []
        self.experience = []
        self.projects = []
        self.certifications = []
        self.languages = []
        self.unrecognized = []
        self.sections = []
        self.unlabelled = []
        self.unknown_sections = []
        self.stated_years = {}
        self.stuffing = {"repeated_skills": {}, "repeated_lines": [], "duplicate_sections": [],
                         "keyword_section": False, "copied_requirements": False}
        self.notes = []

    # -- evidence -----------------------------------------------------------

    def _add(self, mention, kind, section, record, quote, start, reason=None, credited=True):
        # Phase 3G.1: a course toward a certification is not the
        # certification (an earned certification, or the skill listed by
        # the person, still counts) - in Education and Training, and also
        # in a job or project line ("Completed CompTIA A+ coursework").
        if (credited and mention["skill"] in CREDENTIAL_SKILLS and kind not in ("certification", "listed")
                and (kind == "coursework" or _CREDENTIAL_COURSE.search(quote))):
            credited, reason = False, "credential_course"
        self.evidence.append({
            "skill": mention["skill"], "kind": kind, "credited": credited, "reason": reason,
            "section": section, "record": record, "quote": quote, "start": start, "end": start + len(quote),
            "wording": mention["text"],
        })

    def mentions_in(self, text, offset, kind, section, record, *, others_context=True, own_part_rule=False,
                    copied=False):
        """
        Credit (or not) every catalog skill in text. Each clause is read on
        its own: what the team used is not the candidate's use, and a plan or
        an interest is not use.
        """
        clauses = _clauses(text, offset)
        subjects = [_clause_subject(c) for c, _ in clauses]
        own_names_skill = own_part_rule and any(
            subject == "own" and skill_mentions(clause) for (clause, _), subject in zip(clauses, subjects))
        previous_team = []
        for position, ((clause, start), subject) in enumerate(zip(clauses, subjects)):
            found = skill_mentions(clause)
            relative = _OTHERS_RELATIVE.search(clause) if others_context else None
            years = _YEARS.search(clause)
            team_here = []
            for mention in found:
                before = clause[: mention["start"]]
                quote = clause.strip()
                quote_start = start + (len(clause) - len(clause.lstrip()))
                reason = None
                if _INTEREST.search(before):
                    reason = "interest"
                elif _NEGATED.search(before):
                    reason = "negated"
                elif _PLANNED.search(before):
                    reason = "planned"
                elif _LEARNING.search(before[-60:]):
                    reason = "learning"
                elif others_context and (subject == "others" or (relative and relative.end() <= mention["start"])):
                    reason = "team_context"
                elif kind not in ("listed", "keyword_list", "coursework", "certification") and _FOR_AN.search(before):
                    reason = "ambiguous"
                elif own_names_skill and subject == "none":
                    reason = "ambiguous"
                if copied and reason is None:
                    continue  # requirements copied from a posting are not the candidate's claim
                if reason:
                    self._add(mention, kind, section, record, quote, quote_start, reason=reason, credited=False)
                    if reason == "team_context":
                        team_here.append(mention)
                else:
                    self._add(mention, kind, section, record, quote, quote_start)
                    if years and kind == "summary":
                        self.stated_years.setdefault(mention["skill"], {"basis": "stated", "text": years.group(0),
                                                                         "quote": quote, "start": quote_start})
            # "Our lab maintains a cluster; I submitted jobs to it": the
            # candidate's own clause refers back to what the team used.
            if subject == "own" and not found and previous_team and _PRONOUN_OBJECT.search(clause):
                quote = clause.strip()
                quote_start = start + (len(clause) - len(clause.lstrip()))
                for mention in previous_team:
                    self._add(mention, kind, section, record, quote, quote_start)
            previous_team = team_here

    # -- sections -----------------------------------------------------------

    def split(self):
        lines = _lines(self.text)
        content = [line for line in lines if line.text and not _PAGE_MARK.match(line.text)]
        if not content:
            return
        self.header = content[0]
        current = None
        for line in content[1:]:
            kind = heading_kind(line.raw)
            # "Skills: Python, SQL" starts a section only in a resume written
            # that way (no standalone heading open); inside a section,
            # "Languages:" or "Minor:" is just a label.
            inline_style = current is None or current.get("inline")
            inline = None if kind or not inline_style else _INLINE_HEADING.match(line.raw)
            if inline and heading_kind(inline.group(1)) not in (None, "unknown") and inline.group(2).strip():
                kind = heading_kind(inline.group(1))
                current = {"heading": clean_heading(inline.group(1)), "kind": kind, "line": line, "lines": [],
                           "inline": True}
                self.sections.append(current)
                current["lines"].append(Line(line.index, line.start + inline.start(2), line.raw[inline.start(2):]))
                continue
            if kind:
                current = {"heading": clean_heading(line.text), "kind": kind, "line": line, "lines": []}
                self.sections.append(current)
            elif current is None:
                self.unlabelled.append(line)
            else:
                current["lines"].append(line)

    # -- parsing by kind ------------------------------------------------------

    def read(self):
        self.split()
        if not self.sections and self.unlabelled:
            self._infer_sections()
        seen = {}
        for section in self.sections:
            key = (section["kind"], section["heading"].lower())
            seen[key] = seen.get(key, 0) + 1
            if seen[key] == 2 and section["kind"] != "unknown" and not section.get("inferred"):
                self.stuffing["duplicate_sections"].append(section["kind"])
            handler = getattr(self, f"_read_{section['kind']}", None)
            if handler:
                handler(section)
            elif section["kind"] == "unknown":
                self.unknown_sections.append(section)
        self._repeated_lines()
        listed = {e["skill"] for e in self.evidence if e["credited"] and e["kind"] == "listed"}
        for item in self.evidence:
            if item["kind"] == "keyword_list" and item["skill"] in listed:
                item["credited"], item["reason"] = False, "also_listed"
        return self

    def _infer_sections(self):
        """
        No headings at all: each line is read by what it looks like (degree
        line, skills list, job line with dates, 'Name — description'
        project line); other lines belong to the block above them. The
        sections are marked as inferred.
        """
        self.notes.append("no_headings")
        current = None
        lines, self.unlabelled = self.unlabelled, []
        for line in lines:
            kind = self._line_kind(line)
            if kind is None:
                if current is None:
                    self.unlabelled.append(line)
                else:
                    current["lines"].append(line)
                continue
            if current is None or current["kind"] != kind:
                current = {"heading": "", "kind": kind, "inferred": True, "lines": []}
                self.sections.append(current)
            current["lines"].append(line)

    def _line_kind(self, line):
        text = line.text
        if line.bullet or line.indented or _CONTACT.search(text):
            return None
        dates = resume_dates.find_date_range(text, self.reference)
        if dates and _title_like(text) and not _DEGREE.search(text):
            return "experience"
        if _DEGREE.search(text) or (_HIGH_SCHOOL.search(text) and dates):
            return "education"
        if len(skill_mentions(text)) >= 3 and len(re.findall(r"[,|]", text)) >= 2 and not _is_description(text):
            return "skills"
        if ROLE_WORDS.search(text) and dates and not _is_description(text):
            return "experience"
        separator = _TITLE_SEPARATOR.search(text)
        if separator:
            title = text[: separator.start()]
            if len(title.split()) <= 5 and not ROLE_WORDS.search(title) and not resume_dates.find_date_range(title, self.reference):
                return "projects"
        return None

    # Work records -------------------------------------------------------------

    def _read_experience(self, section):
        self._read_work(section)

    _read_teaching = _read_internships = _read_research = _read_volunteer = _read_experience

    def _is_record_header(self, line, next_line):
        if line.bullet:
            return False
        text = line.text
        if _is_description(text):
            return False
        found = resume_dates.find_date_range(text, self.reference)
        date_only = found and not _strip_date(text, found).strip(" ,;:|()-–—")
        if date_only:
            return False
        if found and (ROLE_WORDS.search(text) or _STRONG.search(text) or "," in text):
            return True
        at = _AT.match(text)
        if at and _title_like(at.group("title")):
            return True
        has_separator = bool(_STRONG.search(text) or "," in text)
        first = _STRONG.split(text)[0].split(",")[0]
        if has_separator and ROLE_WORDS.search(first) and len(first.split()) <= 7:
            return True
        if next_line is not None and not next_line.bullet:
            following = resume_dates.find_date_range(next_line.text, self.reference)
            if following and not _strip_date(next_line.text, following).strip(" ,;:|()-–—"):
                return ROLE_WORDS.search(text) is not None or has_separator
        return False

    def _read_work(self, section):
        records = []
        current = None
        lines = section["lines"]
        for position, line in enumerate(lines):
            next_line = lines[position + 1] if position + 1 < len(lines) else None
            if self._is_record_header(line, next_line):
                header = split_header(line.text, self.reference)
                current = {"header": line, "info": header, "lines": [], "date_line": None}
                records.append(current)
                continue
            if current is not None and current["info"]["dates"] is None and current["date_line"] is None and not line.bullet:
                found = resume_dates.find_date_range(line.text, self.reference)
                if found and not _strip_date(line.text, found).strip(" ,;:|()-–—"):
                    current["date_line"] = line
                    current["info"]["dates"] = found
                    continue
            if current is None:
                self.unlabelled.append(line)
            else:
                current["lines"].append(line)
        for record in records:
            self._finish_work(section, record)

    def _finish_work(self, section, record):
        info = record["info"]
        header = record["header"]
        kind = classify_experience(info["title"], header.text, section["kind"])
        found = info["dates"]
        entry = {
            "id": None, "title": info["title"], "organization": info["organization"], "kind": kind,
            "kind_label": EXPERIENCE_KIND_LABELS[kind], "part_time": info["part_time"],
            "start": found["start"] if found else None, "end": found["end"] if found else None,
            "dates_text": found["original"] if found else None,
            "start_precision": found["start_precision"] if found else "unknown",
            "end_precision": found["end_precision"] if found else "unknown",
            "section": section["heading"], "section_kind": section["kind"],
            "quote": header.text, "start_offset": header.start + (len(header.raw) - len(header.raw.lstrip())),
            "flags": [], "skills": [], "_found": found, "details": [],
        }
        entry["id"] = record_id("experience", entry["title"], entry["organization"], entry["dates_text"])
        if found is None:
            entry["flags"].append("missing_dates")
        elif found["invalid"]:
            entry["flags"].append("invalid_range")
        elif found["future"]:
            entry["flags"].append("future_completed")
        entry["duration"] = resume_dates.record_duration(found, self.reference) if found else None
        evidence_kind = EVIDENCE_FOR_WORK[kind]
        record_name = _record_name(entry["title"], entry["organization"])
        if kind == "teaching" and info["organization"]:
            # The course taught is named in the header.
            position = header.text.find(info["organization"])
            if position >= 0:
                self.mentions_in(info["organization"], header.start + (len(header.raw) - len(header.raw.lstrip())) + position,
                                 "teaching", section["heading"], record_name, others_context=False)
        before = len(self.evidence)
        for line in record["lines"]:
            text, offset = line.content()
            entry["details"].append(text)
            self.mentions_in(text, offset, evidence_kind, section["heading"], record_name)
        entry["skills"] = sorted({e["skill"] for e in self.evidence[before:] if e["credited"]})
        self.experience.append(entry)

    # Projects -------------------------------------------------------------

    def _read_projects(self, section):
        self._read_project_section(section, hackathon=False)

    def _read_hackathons(self, section):
        self._read_project_section(section, hackathon=True)

    def _read_project_section(self, section, hackathon):
        projects = []
        current = None
        for line in section["lines"]:
            text, offset = line.content()
            starts_new = current is None or not (line.indented or _is_continuation(text) or project_title(text)[0] is None)
            if starts_new:
                current = {"line": line, "text": text, "offset": offset, "more": []}
                projects.append(current)
            else:
                current["more"].append((text, offset))
        for project in projects:
            self._finish_project(section, project, hackathon)

    def _finish_project(self, section, project, hackathon):
        text, offset = project["text"], project["offset"]
        title, rest, rest_offset, qualifiers, title_source = project_title(text)
        everything = " ".join([text] + [t for t, _ in project["more"]])
        category = project_category(qualifiers + " " + everything, hackathon)
        team = project_team(everything)
        found = resume_dates.find_date_range(qualifiers + " " + text, self.reference)
        record_name = title
        before = len(self.evidence)
        # The title is a name, not evidence ("Lab Data Pipeline" is not a data pipeline skill).
        if rest:
            self.mentions_in(rest, offset + rest_offset, "project", section["heading"], record_name, own_part_rule=True)
        for more, more_offset in project["more"]:
            self.mentions_in(more, more_offset, "project", section["heading"], record_name, own_part_rule=True)
        technologies = []
        for item in self.evidence[before:]:
            if item["credited"] and item["skill"] not in technologies:
                technologies.append(item["skill"])
        self.projects.append({
            "id": record_id("project", title, None, None), "title": title, "title_source": title_source,
            "category": category,
            "category_label": PROJECT_CATEGORY_LABELS[category], "team": team, "technologies": technologies,
            "dates_text": found["original"] if found else None, "description": rest.strip() if rest else "",
            "details": [t for t, _ in project["more"]], "section": section["heading"],
            "quote": project["line"].text, "start_offset": offset,
            "individual_contribution": _own_part(everything),
        })

    # Education ------------------------------------------------------------

    def _read_education(self, section):
        current = None
        pieces = []
        for line in section["lines"]:
            text, offset = line.content()
            inside = re.search(r"\s(?=(?:relevant\s+)?(?:coursework|courses)\s*:)", text, re.IGNORECASE)
            if inside and inside.start() > 0 and (_DEGREE.search(text[:inside.start()]) or _INSTITUTION_NAME.search(text[:inside.start()])):
                pieces.append((text[:inside.start()], offset))
                pieces.append((text[inside.end():], offset + inside.end()))
            else:
                pieces.append((text, offset))
        for text, offset in pieces:
            if re.match(r"^(?:relevant\s+)?(?:coursework|courses|modules)\b\s*:?", text, re.IGNORECASE) or (
                    re.search(r"\b(?:coursework|courses)\s*:", text, re.IGNORECASE) and not _DEGREE.search(text)):
                self.mentions_in(text, offset, "coursework", section["heading"], current["institution"] if current else None,
                                 others_context=False)
                if current is not None:
                    current["coursework"].append(text.split(":", 1)[-1].strip())
                continue
            for piece, piece_offset in _education_pieces(text, offset):
                if _DEGREE.search(piece) or _HIGH_SCHOOL.search(piece) or (
                        _INSTITUTION.search(piece) and (current is None or current.get("institution"))):
                    current = self._education_record(piece, piece_offset, section)
                    if current is None:
                        continue
                    self.education.append(current)
                elif current is not None:
                    self._education_detail(current, piece)
        for entry in self.education:
            entry.pop("_found", None)

    def _education_record(self, text, offset, section):
        if re.search(r"\bcoursework\b", text, re.IGNORECASE) and not re.search(r"\btoward[s]?\b", text, re.IGNORECASE):
            return None  # "Computer Science coursework" is not a degree
        level, degree_match = education_level(text)
        if level is None and not _INSTITUTION.search(text):
            return None
        institution = _institution(text)
        major = _major(text, degree_match) if level not in ("high_school",) else None
        degree_text = None
        if degree_match is not None:
            named = _DEGREE_NAMES.match(text[degree_match.start():])
            degree_text = (named.group(0) if named else degree_match.group(0)).strip(" ,")
        entry = {
            "id": None, "institution": institution, "level": level or "other", "level_label": None, "major": major,
            "degree_text": degree_text,
            "status": "unknown", "end": None, "gpa": None, "minor": None, "dates_text": None,
            "section": section["heading"], "quote": text.strip(), "start_offset": offset, "coursework": [],
            "_found": None, "_text": text,
        }
        self._education_detail(entry, text)
        entry["id"] = record_id("education", institution, entry["level"], major)
        return entry

    def _education_detail(self, entry, text):
        entry["_text"] = entry.get("_text", "") + " " + text if entry.get("quote") != text.strip() else entry["_text"]
        gpa = re.search(r"\bGPA\b\s*:?\s*(\d\.\d{1,2})", text, re.IGNORECASE)
        if gpa:
            entry["gpa"] = float(gpa.group(1))
        minor = re.search(r"\bMinor\b\s*(?:in)?\s*:?\s*([A-Z][A-Za-z &]+?)(?:[.,;|]|$)", text)
        if minor:
            entry["minor"] = minor.group(1).strip()
        found = resume_dates.find_date_range(text, self.reference)
        if found and found["end"]:
            entry["dates_text"] = found["original"]
            end = found["end"]
            entry["end"] = None if end == "present" else end
            entry["_found"] = found
        whole = entry["_text"].lower()
        if re.search(r"\btoward[s]?\b|\bdid not (?:graduate|complete|finish)\b|\bincomplete\b|\bsome college\b|\bwithdrew\b|\bnot completed\b", whole):
            entry["status"] = "incomplete"
        elif re.search(r"\bexpected\b|\bin progress\b|\bcurrent(?:ly)?\b|\bpresent\b|\bongoing\b|\bcandidate\b|\babd\b|\bpursuing\b", whole):
            entry["status"] = "in_progress"
        elif entry["end"]:
            last = resume_dates.bounds(entry["end"], self.reference)
            entry["status"] = "in_progress" if last and last[0] > self.reference else "completed"

    # Coursework -----------------------------------------------------------

    def _read_coursework(self, section):
        training = bool(re.search(r"\btraining\b|\bcertif", section["heading"], re.IGNORECASE))
        for line in section["lines"]:
            text, offset = line.content()
            if training:
                self._certification(text, offset, section, training=True)
            else:
                self.mentions_in(text, offset, "coursework", section["heading"], None, others_context=False)

    # Certifications ---------------------------------------------------------

    def _read_certifications(self, section):
        for line in section["lines"]:
            text, offset = line.content()
            self._certification(text, offset, section)

    def _certification(self, text, offset, section, training=False):
        status = certification_status(text, self.reference)
        if training and status == "earned" and not re.search(r"\bcertif", text, re.IGNORECASE):
            status = "course"
        name = certification_name(text)
        entry = {"id": record_id("certification", name, None, None), "name": name, "status": status,
                 "status_label": CERTIFICATION_STATUS_LABELS[status], "section": section["heading"],
                 "quote": text.strip(), "start_offset": offset}
        found = resume_dates.find_date_range(text, self.reference)
        entry["dates_text"] = found["original"] if found else None
        self.certifications.append(entry)
        kind = {"earned": "certification", "course": "coursework"}.get(status)
        for mention in skill_mentions(text):
            quote = text.strip()
            if kind:
                self._add(mention, kind, section["heading"], name, quote, offset)
            else:
                reason = {"expired": "expired", "in_progress": "learning"}.get(status, "planned")
                self._add(mention, "certification", section["heading"], name, quote, offset, reason=reason, credited=False)

    # Skills and keywords ------------------------------------------------------

    def _read_skills(self, section):
        counts = {}
        for line in section["lines"]:
            text, offset = line.content()
            label = re.match(r"^([A-Za-z][\w &/+-]{1,30}):\s*", text)
            body_start = label.end() if label else 0
            body = text[body_start:]
            items = list(_list_items(body, offset + body_start))
            for item, item_offset in items:
                found = skill_mentions(item)
                if not found:
                    words = item.split()
                    if 0 < len(words) <= 4 and re.search(r"[A-Za-z]", item) and not _INTEREST.search(item):
                        if item.lower() not in {u.lower() for u in self.unrecognized}:
                            self.unrecognized.append(item)
                    continue
                for mention in found:
                    counts[mention["skill"]] = counts.get(mention["skill"], 0) + 1
                    reason = None
                    before = item[: mention["start"]]
                    if _INTEREST.search(before):
                        reason = "interest"
                    elif _LEARNING.search(before):
                        reason = "learning"
                    elif _PLANNED.search(before):
                        reason = "planned"
                    self._add(mention, "listed", section["heading"], None, item, item_offset,
                              reason=reason, credited=reason is None)
        for skill, count in counts.items():
            if count > 1:
                self.stuffing["repeated_skills"][skill] = max(count, self.stuffing["repeated_skills"].get(skill, 0))

    def _read_keywords(self, section):
        self.stuffing["keyword_section"] = True
        for line in section["lines"]:
            text, offset = line.content()
            for mention in skill_mentions(text):
                self._add(mention, "keyword_list", section["heading"], None, text, offset)

    # Summary, interests, languages -----------------------------------------------

    def _read_summary(self, section):
        body = " ".join(line.text for line in section["lines"])
        copied = bool(_COPIED.search(body))
        if copied:
            self.stuffing["copied_requirements"] = True
        for line in section["lines"]:
            text, offset = line.content()
            self.mentions_in(text, offset, "summary", section["heading"], None, others_context=False, copied=copied)

    _read_objective = _read_summary

    def _read_interests(self, section):
        for line in section["lines"]:
            text, offset = line.content()
            for mention in skill_mentions(text):
                self._add(mention, "listed", section["heading"], None, text.strip(), offset, reason="interest", credited=False)

    def _read_languages(self, section):
        for line in section["lines"]:
            text, _ = line.content()
            for item, _ in _list_items(text, 0):
                name = re.sub(r"\s*[(\-–—:].*$", "", item).strip()
                if name and len(name.split()) <= 3:
                    self.languages.append(name)

    # Stuffing --------------------------------------------------------------

    def _repeated_lines(self):
        seen = {}
        for section in self.sections:
            if section["kind"] in ("skills", "keywords"):
                continue
            for line in section["lines"]:
                text, _ = line.content()
                key = re.sub(r"\s+", " ", text.lower()).strip()
                if len(key) >= 15:
                    seen[key] = seen.get(key, 0) + 1
        self.stuffing["repeated_lines"] = sorted(key for key, count in seen.items() if count > 1)


# ---------------------------------------------------------------------------
# Projects helpers
# ---------------------------------------------------------------------------

PROJECT_CATEGORY_LABELS = {
    "academic": "Academic project", "personal": "Personal project", "hackathon": "Hackathon project",
    "research": "Research software", "open_source": "Open-source contribution", "unknown": "Project",
}

_PROJECT_PREFIX = re.compile(
    r"^(?:(?:senior design|course|class|personal|independent|individual|team|academic|research|hackathon|side)\s+project\b|"
    r"senior design\b|capstone\b|open[- ]source\b|contributed to\b|contribution to\b)\s*[:—–-]?\s*", re.IGNORECASE)
_TITLE_SEPARATOR = re.compile(r"\s+[—–|]\s+|\s+-\s+|:\s+")


def _is_continuation(text):
    word = _first_word(text)
    return word in ACTION_WORDS or (word.endswith("ed") and len(word) > 3)


def project_title(text):
    """'Study Planner — Built a ...' -> ('Study Planner', 'Built a ...', offset, qualifiers)."""
    qualifiers = ""
    working = text
    offset_shift = 0
    prefix = _PROJECT_PREFIX.match(working)
    if prefix:
        qualifiers += prefix.group(0)
        offset_shift = prefix.end()
        working = working[prefix.end():]
    match = _TITLE_SEPARATOR.search(working)
    if match and len(re.sub(r"\([^)]*\)", "", working[: match.start()]).split()) <= 8:
        title, rest, rest_offset = working[: match.start()], working[match.end():], offset_shift + match.end()
        title_source = "separator"
    else:
        title_source = "connector"
        connector = re.search(r"\s+(?:in|for|with|using|built with|written in)\s+", working)
        if connector and len(working[: connector.start()].split()) <= 6:
            title, rest, rest_offset = working[: connector.start()], working[connector.start():], offset_shift + connector.start()
        elif len(re.sub(r"\([^)]*\)", "", working).split()) > 6 or _is_continuation(working) or _clause_subject(working) != "none":
            title, rest, rest_offset = None, working, offset_shift
        else:
            title, rest, rest_offset = working, "", len(text)
    # Qualifiers in brackets: "(course project, CS 4410)", "(team of 4)".
    for bracket in re.findall(r"\(([^)]*)\)", title or ""):
        qualifiers += " " + bracket
    title = re.sub(r"\s*\([^)]*\)", "", title or "").strip(" :—–-|")
    # "Senior Design Project — Smart Irrigation Controller (team of 4)": the
    # name follows a generic label.
    if prefix and not title and rest:
        return project_title(rest)
    if not title:
        title_source = None
    return title or None, rest, rest_offset, qualifiers, title_source


def project_category(text, hackathon):
    lowered = text.lower()
    if hackathon or re.search(r"\bhack(?:athon|s)?\b", lowered):
        return "hackathon"
    if re.search(r"\bopen[- ]source\b|\bopen source\b|\bgithub\b|\bpull requests?\b", lowered):
        return "open_source"
    if re.search(r"\bresearch software\b|\bresearch project\b|\bfor (?:the|my|our) lab\b", lowered):
        return "research"
    if re.search(r"\bcourse\b|\bcapstone\b|\bclass\b|\bsenior design\b|\bthesis\b|\bcoursework\b|\buniversity course\b|"
                 r"\b[A-Z]{2,4}\s?\d{3,4}\b", text) or re.search(r"\bcourse\b|\bcapstone\b|\bclass\b|\bsenior design\b", lowered):
        return "academic"
    if re.search(r"\bpersonal\b|\bindependent project\b|\bside project\b|^independent\b", lowered):
        return "personal"
    return "unknown"


def project_team(text):
    lowered = text.lower()
    if re.search(r"\bteam of \d+\b|\bteam project\b|\(team\)|\bour team\b|\bteammates?\b|\bwith \d+ (?:other )?(?:students|classmates)\b|\bgroup project\b", lowered):
        return "team"
    if re.search(r"\bindividual project\b|\bbuilt it alone\b|\bsolo\b|\bon my own\b|\bindependent project\b|^independent\b|\bby myself\b", lowered):
        return "individual"
    return "unknown"


def _own_part(text):
    """The candidate's own part when the text separates it ('I built ...')."""
    parts = [c.strip() for c, _ in _clauses(text, 0) if _OWN.match(c.strip())]
    return parts


# ---------------------------------------------------------------------------
# Education helpers
# ---------------------------------------------------------------------------

EDUCATION_LEVEL_LABELS = {
    "high_school": "High school", "associate": "Associate degree", "bachelor": "Bachelor's degree",
    "master": "Master's degree", "doctorate": "Doctorate", "diploma": "Diploma", "certificate": "Certificate",
    "other": "Other qualification",
}
EDUCATION_STATUS_LABELS = {"completed": "Completed", "in_progress": "In progress", "incomplete": "Not completed",
                           "unknown": "Status not stated"}

_LEVELS = [
    ("high_school", r"\bhigh school diploma\b|\bGED\b|\bhigher secondary\b|\bsecondary school (?:certificate|diploma)\b|\bhigh school\b"),
    ("doctorate", r"\bPh\.?\s?D\.?|\bDoctor of\b|\bDoctorate\b|\bEd\.?D\.?\b|\bD\.Phil\b"),
    ("master", r"\bMaster(?:'s)?\b|\bM\.?S\.?c?\.?(?=\s|,|$)|\bM\.Eng\.?|\bMEng\b|\bM\.?A\.?(?=\s|,)|\bMBA\b|\bM\.Tech\b|\bMPH\b"),
    ("bachelor", r"\bBachelor(?:'s)?\b|\bB\.?S\.?c?\.?(?=\s|,|$)|\bB\.?S\.?N\.?(?=\s|,|$)|\bB\.?A\.?(?=\s|,|$)|\bB\.?Eng\.?|\bB\.?Tech\.?|\bB\.E\.|\bBBA\b"),
    ("associate", r"\bAssociate(?:'s)? (?:of|in|degree)\b|\bA\.?A\.?S\.?(?=\s|,|$)|\bA\.?S\.?(?=\s|,|$)|\bA\.?A\.?(?=\s|,|$)"),
    ("diploma", r"\bDiplom\b|\bDiploma\b|\bDiplom-"),
    ("certificate", r"\bCertificate\b"),
]
_LEVEL_PATTERNS = [(level, re.compile(pattern)) for level, pattern in _LEVELS]
_DEGREE = re.compile("|".join(f"(?:{pattern})" for level, pattern in _LEVELS if level != "high_school")
                     + r"|\bAbitur\b|\bLicence\b|\bBaccalaur")
_HIGH_SCHOOL = re.compile(_LEVELS[0][1], re.IGNORECASE)
_INSTITUTION = re.compile(r"\b(?:university|universit[äé]t?|universidad|college|institute|school|academy|polytechnic|gymnasium|"
                          r"conservatory|seminary)\b|\bTech\b|\bTechnische\b", re.IGNORECASE)
_INSTITUTION_NAME = re.compile(r"\b(?:University|Universit[äé]t?|Universidad|College|Institute|School|Academy|Polytechnic|"
                               r"Gymnasium|Conservatory|Seminary|Tech|Technische)\b")
_OTHER_QUALIFICATION = re.compile(r"\bAbitur\b|\bLicence\b|\bBaccalaur\w*|\bMatura\b|\bstudied\b", re.IGNORECASE)
_DEGREE_NAMES = re.compile(
    r"^(?:Bachelor|Master|Associate|Doctor)(?:'s)?\s+of\s+(?:Science|Arts|Technology|Engineering|Applied Science|Fine Arts|Philosophy)"
    r"|^(?:Bachelor|Master|Associate)(?:'s)?\s+of\s+(?=Business)|^Doctor of Philosophy", re.IGNORECASE)


def education_level(text):
    for level, pattern in _LEVEL_PATTERNS:
        flags_pattern = re.compile(pattern.pattern, re.IGNORECASE) if level in ("high_school", "diploma", "certificate") else pattern
        match = flags_pattern.search(text)
        if match:
            if level == "certificate" and re.search(r"\bhigher secondary|secondary school", text, re.IGNORECASE):
                return "high_school", match
            return level, match
    if _OTHER_QUALIFICATION.search(text):
        return "other", _OTHER_QUALIFICATION.search(text)
    return None, None


def _institution(text):
    pieces = [p for p in re.split(r"\s*[,;|]\s*|\s+[—–]\s+|\s+-\s+|\s+at\s+", text) if p.strip()]
    for piece in pieces:
        if _INSTITUTION_NAME.search(piece) and not _DEGREE_ONLY.match(piece.strip()) and not (
                _DEGREE.search(piece) and len(pieces) > 1 and any(_INSTITUTION_NAME.search(o) for o in pieces if o is not piece)):
            name = re.sub(r"\s*\([^)]*\)", "", piece).strip()
            name = re.sub(r"^(?:Studied\s+.+?\s+at\s+)", "", name, flags=re.IGNORECASE)
            # "Example High School — High School Diploma": the name, not the level.
            if re.fullmatch(r"(?i)high school(?: diploma)?|diploma", name):
                continue
            return name or None
    return None


_DEGREE_ONLY = re.compile(r"(?i)^(?:high school diploma|ged|diploma)$")


def _major(text, degree_match):
    if degree_match is not None and degree_match.group(0).lower() in ("certificate", "diploma"):
        before = re.split(r"[,;|—–]", text[: degree_match.start()])[-1].strip()
        if before and not _INSTITUTION.search(before) and not re.search(r"(?i)secondary|high school", before):
            return before
    if degree_match is None:
        studied = re.search(r"\bstudied\s+(.+?)\s+at\b", text, re.IGNORECASE)
        if studied:
            return studied.group(1).strip()
        other = re.search(r"\b(?:Licence|Abitur|Baccalaureate)\s+(?:en|in|de)\s+(" + _UPPER + r"[\w ]+?)(?:,|$)", text)
        return other.group(1).strip() if other else None
    after = text[degree_match.start():]
    named = _DEGREE_NAMES.match(after)
    if named:
        after = after[named.end():]
    else:
        after = after[degree_match.end() - degree_match.start():]
    after = re.sub(r"^\s*\([^)]*\)", "", after)  # "Diplom-Informatiker (Diplom in Computer Science)"
    after = re.sub(r"^\s*(?:candidate|student)\b\s*,?", "", after, flags=re.IGNORECASE)
    bracket = re.search(r"\((?:\w+\s+)?in\s+([^)]+)\)", text[degree_match.start():])
    if bracket and not after.strip(" ,:-–—").strip():
        return bracket.group(1).strip()
    if re.match(r"^[\w-]*\s*\((?:\w+\s+)?in\s+", text[degree_match.start():]):
        return bracket.group(1).strip() if bracket else None
    # Letters include accented ones ("Mathématiques", "Ingeniería"): rules 3d.4.
    match = re.match(r"^\s*(?:,\s*|\s+(?:in|of|en|de|im|in der)\s+|:\s*|\s+)?(?:in\s+)?(" + _UPPER + r"(?:[^\W\d_]|[&' ])*?[^\W\d_])\s*(?=$|[,;(|—–]|\s+-\s+|\s+at\s+|\s+\d)", after)
    if not match:
        return None
    major = match.group(1).strip()
    if _INSTITUTION.search(major) or re.fullmatch(r"(?i)candidate|student|degree|program|diploma", major):
        return None
    major = re.sub(r"(?i)\s+candidate$", "", major)
    return major or None


def _education_pieces(text, offset):
    """'A.S. Nursing, Example College, 2012; B.S.N., Example State University, 2015' -> two records."""
    pieces, last = [], 0
    for match in re.finditer(r";\s+", text):
        piece = text[last:match.start()]
        rest = text[match.end():]
        if _DEGREE.search(rest) or _HIGH_SCHOOL.search(rest):
            pieces.append((piece, offset + last))
            last = match.end()
    pieces.append((text[last:], offset + last))
    return pieces


# ---------------------------------------------------------------------------
# Certification helpers
# ---------------------------------------------------------------------------

CERTIFICATION_STATUS_LABELS = {
    "earned": "Earned", "expired": "Expired", "in_progress": "In progress", "course": "Training course",
    "exam_prep": "Preparing for the exam", "planned": "Planned",
}


def certification_status(text, reference):
    lowered = text.lower()
    if re.search(r"\bexpired\b", lowered):
        return "expired"
    expires = re.search(r"\b(?:expires?|valid (?:through|until|till)|exp\.)\s*:?\s*(.{0,20})", text, re.IGNORECASE)
    if expires:
        found = resume_dates.find_date_range(expires.group(1), reference)
        if found and found["end"] and resume_dates.bounds(found["end"], reference)[1] < reference:
            return "expired"
    if re.search(r"\bpreparing for\b|\bstudying for\b|\bexam scheduled\b|\bexam prep|\bregistered for\b|\bprepare for\b", lowered):
        return "exam_prep"
    if re.search(r"\bplan(?:ned|ning)?\b|\bwill take\b|\bpursue\b|\bintend", lowered):
        return "planned"
    if re.search(r"\bin progress\b|\bexpected\b|\bongoing\b|\bcurrently (?:pursuing|completing|enrolled)\b|\bin training\b", lowered):
        return "in_progress"
    certified = re.search(r"\bcertified\b|\bcertificate\b|\bcertification\b|\blicen[cs]e[d]?\b|\(c[a-z]{2,5}\)|\bcissp\b|\bccna\b|\bccnp\b|security\+|\bpmp\b",
                          lowered)
    course_words = re.search(r"\bcourse\b|\btraining\b|\bworkshop\b|\bbootcamp\b|\bspecialization\b|\budemy\b|\bmooc\b|\btutorial\b",
                             lowered)
    if course_words and (not certified or re.search(r"\bcourse\b|\btraining course\b|\bworkshop\b", lowered)):
        return "course"
    return "earned"


def certification_name(text):
    quoted = re.search(r"[\"“]([^\"”]+)[\"”]", text)
    if quoted:
        return quoted.group(1).strip()
    name = text.strip()
    name = re.sub(r"^(?:completed|finished|attended|took|currently studying for|studying for|preparing for|planning to pursue|"
                  r"plan to take|plan to pursue|earned)\s+(?:the\s+|an?\s+)?", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s+exam\b.*$", "", name, flags=re.IGNORECASE) if re.search(r"\bexam\b", name, re.IGNORECASE) and not re.search(
        r"\s[—–]\s", name) else name
    # Drop trailing parts: "(2021)", "(in progress)", "— Cisco — Jun 2022", ", Coursera, 2022".
    if " — " in name and len(name.split(" — ")[0].split()) >= 2:
        name = name.split(" — ")[0]
    name = re.split(r"\s+[—–]\s+(?=[A-Za-z]*\s*(?:\d|in progress|planned|exam|expired|issued|earned|cisco|microsoft|amazon|google|"
                    r"comptia|valid|renewed|expected))", name)[0]
    name = re.split(r"\s+[—–]\s+", name)[0] if re.search(r"\s+[—–]\s+\S+\s+[—–]\s+", name) else name
    name = re.sub(r"\s*\((?=[^)]*(?:\d|progress|expired|earned|planned|renewed|valid|active|platform))[^)]*\)\s*$", "", name)
    name = re.split(r",\s+(?=(?:[A-Z][\w.]*\s*){1,4}(?:,|$)|issued|\d|expired|expires|in progress)", name)[0]
    name = re.sub(r"\s*\((?=[^)]*\d)[^)]*\)", "", name)
    name = re.sub(r"(?i)\s+(?:[–—-]\s+)?(?:in progress|planned(?: for \d{4})?|expected.*)$", "", name)
    name = re.sub(r"(?i),?\s+\d{4}$", "", name)
    return name.strip(" ,;:-–—") or text.strip()


# ---------------------------------------------------------------------------
# Misc helpers
# ---------------------------------------------------------------------------

_COPIED = re.compile(r"\b(?:requirements?|qualifications?|responsibilities)\s*:|\b\d+\+?\s+years of experience (?:with|in)\b.*\b"
                     r"(?:is a plus|preferred|required|or equivalent)\b|\bis a plus\b.*\bor equivalent\b", re.IGNORECASE)


def _list_items(text, offset):
    """Items of a comma/pipe/bullet separated list with their offsets."""
    position = 0
    for piece in re.split(r"(\s*[,|;•·]\s*|\s+/\s+)", text):
        if piece and not re.fullmatch(r"\s*[,|;•·]\s*|\s+/\s+", piece):
            stripped = piece.strip()
            if stripped:
                yield stripped, offset + position + (len(piece) - len(piece.lstrip()))
        position += len(piece)


def _record_name(title, organization):
    if title and organization:
        return f"{title}, {organization}"
    return title or organization


def record_id(kind, *parts):
    key = "|".join(re.sub(r"\s+", " ", (p or "").lower()).strip() for p in parts)
    return f"{kind}:{hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

EVIDENCE_KIND_LABELS = {
    "listed": "Listed in your skills",
    "keyword_list": "Only in a keyword list",
    "project": "Used in a project",
    "employment": "Supported by work experience",
    "internship": "Used in an internship",
    "research": "Used in research",
    "teaching": "Used in teaching",
    "volunteer": "Used in volunteer work",
    "coursework": "Studied in a course",
    "certification": "Named in an earned certification",
    "summary": "Mentioned in your summary",
}
DEMONSTRATED = ("project", "employment", "internship", "research", "teaching", "volunteer")


def understand_resume(text, reference_date=None):
    """The full reading of one resume text (see the module docstring)."""
    reader = _Reader(text, reference_date).read()
    reference = reader.reference

    work = [e for e in reader.experience if e["kind"] in WORK_KINDS]
    flags = set()
    for entry in work:
        flags.update(entry["flags"])
    overlaps = []
    for i, a in enumerate(work):
        for b in work[i + 1:]:
            if resume_dates.definitely_overlap(a["_found"], b["_found"], reference):
                overlaps.append((a["id"], b["id"]))
                a["flags"].append("overlap")
                b["flags"].append("overlap")
    if overlaps:
        flags.add("overlap")

    durations = {}
    for group, kinds in list(DURATION_GROUPS.items()) + [("total_work", WORK_KINDS)]:
        members = [e for e in work if e["kind"] in kinds]
        exact = [e for e in members if e["duration"] and "months" in e["duration"]]
        combined = resume_dates.combined_months([e["_found"] for e in exact], reference)
        durations[group] = {
            "exact_months": combined["union_months"],
            "sum_months": combined["sum_months"],
            "uncertain_records": len(members) - len(exact),
            "records": len(members),
            "first": combined["first"], "last": combined["last"],
        }

    skills = {}
    for item in reader.evidence:
        entry = skills.setdefault(item["skill"], {"name": item["skill"], "category": CATEGORY.get(item["skill"]),
                                                   "kinds": [], "evidence": [], "not_credited": []})
        if item["credited"]:
            if item["kind"] not in entry["kinds"]:
                entry["kinds"].append(item["kind"])
            entry["evidence"].append(item)
        elif item["reason"] != "also_listed":
            entry["not_credited"].append(item)
        else:
            entry["evidence"].append(item)
    for name, entry in skills.items():
        entry["mentions"] = len(entry["evidence"]) + len(entry["not_credited"])
        entry["demonstrated"] = [k for k in entry["kinds"] if k in DEMONSTRATED]
        entry["records"] = sorted({e["record"] for e in entry["evidence"] if e["credited"] and e["kind"] in DEMONSTRATED and e["record"]})
        entry["duration"] = _skill_duration(name, reader, work, reference)

    for entry in reader.experience:
        entry.pop("_found", None)
        entry["duration_text"] = resume_dates.duration_text(entry["duration"]) if entry["dates_text"] else "No dates"
    for entry in reader.education:
        entry["level_label"] = EDUCATION_LEVEL_LABELS.get(entry["level"], entry["level"])
        entry["status_label"] = EDUCATION_STATUS_LABELS[entry["status"]]
        entry.pop("_text", None)

    stuffing = dict(reader.stuffing)
    stuffing["repeated_skills"] = dict(sorted(reader.stuffing["repeated_skills"].items()))

    reading_order = "ok"
    if _scrambled(reader):
        reading_order = "uncertain"

    return {
        "rules_version": RULES_VERSION,
        "reference_month": reader.reference_text,
        "has_text": bool(reader.text.strip()),
        "word_count": len(reader.text.split()),
        "header": reader.header.text if getattr(reader, "header", None) else None,
        "sections": [{"heading": s["heading"], "kind": s["kind"], "label": SECTION_LABELS[s["kind"]],
                      "inferred": bool(s.get("inferred")), "lines": len(s["lines"])} for s in reader.sections],
        "unlabelled": [line.text for line in reader.unlabelled],
        "unknown_sections": [{"heading": s["heading"], "lines": [line.text for line in s["lines"]]} for s in reader.unknown_sections],
        "education": reader.education,
        "experience": reader.experience,
        "projects": reader.projects,
        "certifications": reader.certifications,
        "languages": reader.languages,
        "skills": skills,
        "unrecognized_listed": reader.unrecognized,
        "durations": durations,
        "overlaps": overlaps,
        "flags": sorted(flags),
        "stuffing": stuffing,
        "reading_order": reading_order,
        "notes": reader.notes,
        "text": reader.text,
    }


def _skill_duration(name, reader, work, reference):
    """
    How long a skill was in use, only as far as the resume says: a stated
    figure ("5 years of Python", self-reported), or the months of the roles
    that mention it (not proof of continuous use), else unknown. Never
    'verified' here: only the user can confirm a figure.
    """
    if name in reader.stated_years:
        return dict(reader.stated_years[name])
    roles = [e for e in work if name in e["skills"]]
    exact = [e for e in roles if e["duration"] and "months" in e["duration"]]
    if exact:
        found = [resume_dates.find_date_range(e["dates_text"], reference) for e in exact]
        combined = resume_dates.combined_months(found, reference)
        return {"basis": "role", "months": combined["union_months"], "roles": len(roles),
                "uncertain_roles": len(roles) - len(exact)}
    if roles:
        return {"basis": "role", "months": None, "roles": len(roles), "uncertain_roles": len(roles)}
    return {"basis": "unknown"}


def _scrambled(reader):
    """Signs that the text came out of a PDF in the wrong order (columns read across)."""
    headings = [pattern for _, pattern in _HEADING_PATTERNS[:12]]
    suspicious = 0
    for line in _lines(reader.text):
        words = line.text.split()
        if len(words) < 3:
            continue
        first = words[0]
        if first.isupper() and len(first) >= 5 and any(p.fullmatch(first) for p in headings) and not heading_kind(line.raw):
            suspicious += 1
    return suspicious >= 1


def reading_summary(understanding):
    """The compact structure the offline checks compare with the labels."""
    skills, not_credited = {}, {}
    for name, entry in understanding["skills"].items():
        if entry["kinds"]:
            skills[name] = sorted(entry["kinds"])
        if entry["not_credited"]:
            not_credited[name] = sorted({item["reason"] for item in entry["not_credited"]})
    text = understanding["text"]
    checked = exact = 0
    for entry in understanding["skills"].values():
        for item in entry["evidence"] + entry["not_credited"]:
            checked += 1
            exact += text[item["start"]:item["end"]] == item["quote"]
    stuffing = understanding["stuffing"]
    return {
        "sections": [{"heading": s["heading"], "kind": s["kind"]} for s in understanding["sections"] if not s["inferred"]],
        "unlabelled_text": bool(understanding["unlabelled"]),
        "education": understanding["education"],
        "experience": understanding["experience"],
        "projects": understanding["projects"],
        "certifications": understanding["certifications"],
        "skills": skills,
        "not_credited": not_credited,
        "unrecognized_listed": understanding["unrecognized_listed"],
        "durations": understanding["durations"],
        "flags": understanding["flags"],
        "stuffing": {"repeated_skills": sorted(stuffing["repeated_skills"]), "repeated_lines": bool(stuffing["repeated_lines"]),
                     "duplicate_sections": stuffing["duplicate_sections"], "keyword_section": stuffing["keyword_section"],
                     "copied_requirements": stuffing["copied_requirements"]},
        "languages": understanding["languages"],
        "quotes": {"checked": checked, "exact": exact},
        "proficiency": None,
        "skill_durations": {name: entry["duration"] for name, entry in understanding["skills"].items()},
    }
