"""
What a job posting asks for, read from its own text (Phase 3C).

extract_requirements(title, description, search_details=None) is a pure
function: no AI, no network, nothing stored. Every fact it reports keeps
the sentence it came from ("quote"), so the user can check it. A fact the
posting does not state is None / [] / "not_stated" - never guessed.

- skills: "required", "preferred" or "other".
  - A skill is required or preferred only when the posting says so: a
    heading or label ("Requirements:", "Must-haves:", "Nice to have:",
    "Bonus points:"), or words in the same sentence ("required", "must",
    "is a plus", "preferred").
  - Anything else the posting names (for example in a duty sentence such
    as "You will build APIs in Java") is "other": mentioned, not
    classified.
- min_years: the lower bound of the first years-of-experience statement
  that is not marked as preferred ("3-5 years" -> 3).
- degree: level (bachelor / master / phd), and whether it is required,
  preferred or "or equivalent experience". "We do not require a degree"
  means no degree requirement.
- graduation_window, employment_type, work_arrangements,
  location_restriction and salary (from the text, or from the job
  board's own fields).
- eligibility: what the POSTING says about sponsorship, citizenship and
  clearance. Never anything about a person.
- ignored: text that is not a requirement:
  - instructions to an AI;
  - keyword or tag lists;
  - skills mentioned only to say they are not needed or not used.

Limits:
- Rules read common phrasings in English. Unusual wording can be missed.
  It is then left unknown, or listed as "other", rather than guessed.
- Skills outside the catalog (services/skill_catalog.py) are not
  recognised.
- Nothing here changes a match score or a ranking yet (Phase 3C shows it
  read-only).

Phase 3C.1: the richer reading in services/job_understanding.py is added
to the result (skill_classes, groups, experience, education,
employment_types, location, compensation, eligibility details, conflicts,
exact evidence with offsets). The Phase 3C keys stay, so older callers keep
working; "skills" and "ignored" are now derived from the 3C.1 classes, so
the two never disagree.
"""

import re

from services.job_preferences import INTERN_PATTERN, detected_arrangements
from services.posting_checks import ELIGIBILITY_PATTERNS, plain_text, sentences, suspicious_sentences
from services.job_understanding import RULES_VERSION, posting_text, understand_posting
from services.skill_catalog import detect_skills

# "3c.1" was the Phase 3C extractor; Phase 3C.1 rules are "3c1.1".
EXTRACTOR_VERSION = RULES_VERSION

_BULLET = re.compile(r"^\s*(?:[-*•·\u2022]|\d{1,2}[.)])\s*")

# Headings and labels. Matched at the start of a line (after a bullet),
# followed by ":" or by the end of the line.
_REQUIRED_HEADING = (
    r"(?:minimum |basic |required |key )?qualifications|requirements?|required(?: skills)?|"
    r"what you(?:'ll| will) need|what we(?:'re| are) looking for|you (?:have|bring)|must[- ]haves?|"
    r"who you are|skills(?: and experience)?|what you bring"
)
_PREFERRED_HEADING = (
    r"preferred(?: qualifications| skills)?|nice[- ]to[- ]haves?|bonus(?: points)?|pluses|"
    r"extra credit|good to have|desired(?: qualifications| skills)?|ideally"
)
_KEYWORD_HEADING = r"tags|keywords|search terms|seo"
_HEADING = re.compile(
    r"^(?P<label>" + _PREFERRED_HEADING + r"|" + _REQUIRED_HEADING + r"|" + _KEYWORD_HEADING + r")\s*(?::|$)\s*",
    re.IGNORECASE,
)

_PREFERRED_CUE = re.compile(
    r"\b(?:is |are |would be )?(?:a plus|preferred|nice[- ]to[- ]have|a bonus|is a bonus|an advantage|"
    r"desirable|desired|ideally|bonus points)\b",
    re.IGNORECASE,
)
_REQUIRED_CUE = re.compile(
    r"\b(?:required|requires?|must|mandatory|essential)\b"
    # Qualification wording: "3+ years of experience with Go",
    # "Experience with Kubernetes and PostgreSQL."
    r"|\b\d{1,2}\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:\w+\s+){0,2}experience\s+(?:with|in)\b"
    r"|^\s*(?:hands-on |strong |proven |solid |working |professional )?(?:experience|proficiency|familiarity|knowledge)\s+(?:with|in|of)\b",
    re.IGNORECASE,
)

# Negation: skills named after one of these (in the same clause) are not
# requirements ("We don't use Angular", "No Java experience needed").
_NEGATION = re.compile(
    r"\b(?:no|not|don't|do not|does not|doesn't|never|we don't use|without any)\b",
    re.IGNORECASE,
)
_NEGATED_CLAUSE_END = re.compile(r"[;,]?\s+\b(?:but|however)\b", re.IGNORECASE)

_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
_NUM = r"(\d{1,2}|zero|one|two|three|four|five|six|seven|eight|nine|ten)"
_YEARS = re.compile(
    r"(?:at least|minimum(?: of)?|min\.?|over)?\s*\b" + _NUM + r"\s*(?:\+|plus)?\s*"
    r"(?:(?:-|–|—|to)\s*" + _NUM + r"\s*\+?\s*)?(?:years?|yrs?)\b(?!\s*(?:old|degree|program|course))"
    r"(?P<rest>[^.;]{0,80})",
    re.IGNORECASE,
)
_YEARS_CONTEXT = re.compile(
    r"^\s*(?:of\b|in\b|building|working|developing|designing|running|writing|professional|hands-on|"
    r"industry|relevant|related|experience|exp\b|as\b|with\b)",
    re.IGNORECASE,
)

_DEGREE_LEVELS = [
    ("phd", re.compile(r"\b(?:ph\.?\s?d\.?|doctorate|doctoral)\b", re.IGNORECASE)),
    ("master", re.compile(r"\b(?:master'?s|m\.s\.|msc|m\.sc\.|ms(?= (?:degree|program|in)\b|/)|(?<=/)ms\b|graduate degree)\b", re.IGNORECASE)),
    ("bachelor", re.compile(r"\b(?:bachelor'?s|b\.s\.|bsc|b\.a\.|undergraduate degree|bs(?= (?:degree|program|in|or)\b|/)|ba(?= (?:degree|in)\b)|four-year degree|4-year degree)\b", re.IGNORECASE)),
]
_LEVEL_ORDER = {"bachelor": 1, "master": 2, "phd": 3}
_DEGREE_NOT_REQUIRED = re.compile(
    r"\b(?:no degree (?:is )?(?:required|needed|necessary)|(?:do|does) not require a degree|degree (?:is )?not required)\b",
    re.IGNORECASE,
)
_EQUIVALENT = re.compile(r"\bor (?:equivalent|comparable)(?: practical| professional| work)? experience\b", re.IGNORECASE)

_MONTHS = {
    m: i for i, m in enumerate(
        ["january", "february", "march", "april", "may", "june", "july", "august",
         "september", "october", "november", "december"], start=1)
}
_MONTH = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?"
_GRADUATION = re.compile(
    r"\bgraduat\w*\s+(?:between|from)\s+" + _MONTH + r"\s+(\d{4})\s+(?:and|to|-|–)\s+" + _MONTH + r"\s+(\d{4})",
    re.IGNORECASE,
)
_GRADUATION_SAME_YEAR = re.compile(
    r"\bgraduat\w*\s+(?:in\s+)?" + _MONTH + r"\s+(?:or|-|–|to|through)\s+" + _MONTH + r"\s+(\d{4})",
    re.IGNORECASE,
)

_EMPLOYMENT_TEXT = [
    ("Internship", re.compile(r"\b(?:internship|co-?op)\b", re.IGNORECASE)),
    ("Part-time", re.compile(r"\bpart[- ]time\b", re.IGNORECASE)),
    ("Full-time", re.compile(r"\bfull[- ]time\b", re.IGNORECASE)),
    ("Contract", re.compile(
        r"\b(?:contract(?: role| position| job| basis|[- ]to[- ]hire)|contractor|freelance|temporary role|"
        r"\d+[- ]month contract)\b", re.IGNORECASE)),
]

_LOCATION_RESTRICTION = re.compile(
    r"\b(?:within the (?:united states|u\.s\.|us|uk|eu|european union)\b"
    r"|(?:open|available) (?:only )?to (?:applicants|candidates|residents|people|current)\b[^.]{0,60}?\bonly\b"
    r"|(?:applicants|candidates) (?:must )?(?:reside|live|be located|be based) in\b"
    r"|must (?:reside|live|be located|be based) in\b"
    r"|(?:u\.s\.|us|eastern|central|pacific|mountain|european) time zones? only\b"
    r"|only (?:open|available) to\b"
    r"|\b[A-Z][a-z]+(?: [A-Z][a-z]+)? only\b)",
    re.IGNORECASE,
)

_MONEY = r"(?:\$|usd\s?|us\$)\s?(\d[\d,]*(?:\.\d+)?)\s*(k)?"
_SALARY_RANGE = re.compile(
    _MONEY + r"\s*(?:-|–|—|to)\s*(?:\$|usd\s?|us\$)?\s?(\d[\d,]*(?:\.\d+)?)\s*(k)?",
    re.IGNORECASE,
)
_SALARY_SINGLE = re.compile(_MONEY + r"\s*(?:/|per|an|a)\s*(?:hour|hr|h\b|year|yr|annum)", re.IGNORECASE)
_HOUR = re.compile(r"(?:/\s*h(?:ou)?r\b|per hour|an hour|hourly|/h\b)", re.IGNORECASE)
_YEAR = re.compile(r"(?:/\s*y(?:ea)?r\b|per year|a year|annually|annual|per annum|yearly)", re.IGNORECASE)
_PAY_CUE = re.compile(r"\b(?:salary|pay|paid|compensation|wage|rate|range|base|stipend|ote)\b", re.IGNORECASE)

_NO_SPONSOR = re.compile(
    r"\b(?:unable to|not able to|cannot|can't|can not|will not|won't|do not|does not|don't|doesn't|not)\b"
    r"[^.]{0,40}\bsponsor"
    r"|\bwithout (?:the need for )?(?:visa |employer |current or future )?sponsorship\b"
    r"|\bnot eligible for (?:visa |employment |immigration )?sponsorship\b"
    r"|\bno (?:visa |immigration )?sponsorship\b"
    r"|\bsponsorship (?:is )?(?:not (?:available|offered|provided)|unavailable)\b",
    re.IGNORECASE,
)
_WILL_SPONSOR = re.compile(
    r"\b(?:we|will|can|able to|happy to|willing to)\s+sponsor\b"
    r"|\bsponsorship (?:is )?(?:available|offered|provided|possible)\b"
    r"|\boffers? (?:visa |h-?1b )?sponsorship\b",
    re.IGNORECASE,
)
_CITIZEN_REQUIRED = re.compile(
    r"\b(?:must (?:be|hold)|requires?|required|only)\b[^.]{0,40}\bcitizen"
    r"|\bcitizen\w*[^.]{0,30}\b(?:is |are )?(?:required|mandatory)\b"
    r"|\bmust be a (?:u\.s\.|us|united states) citizen\b",
    re.IGNORECASE,
)
_CLEARANCE_LEVEL = re.compile(r"\b(TS/SCI|top secret|secret|public trust|confidential)\b", re.IGNORECASE)


# ---------------------------------------------------------------- skills

def _clauses(sentence):
    return [part.strip() for part in re.split(r";\s*", sentence) if part.strip()]


def _split_negated(clause):
    """(kept text, negated text): skills after a negation word are negated."""
    match = _NEGATION.search(clause)

    if not match:
        return clause, ""

    negated = clause[match.start():]
    end = _NEGATED_CLAUSE_END.search(negated)
    if end:
        return clause[:match.start()] + negated[end.start():], negated[:end.start()]
    return clause[:match.start()], negated


def _is_keyword_list(text):
    """A bare run of 5 or more skill names with hardly any other words."""
    skills = detect_skills(text)
    if len(skills) < 5:
        return False
    words = re.findall(r"[A-Za-z][\w.+#-]*", text)
    skill_words = sum(len(name.split()) for name in skills)
    return skill_words >= 0.7 * max(1, len(words)) and "," not in text


def _lines_with_sections(text):
    """
    [(line, section, labelled, label)] where section is "required",
    "preferred", "keywords" or None, and label is the heading or label as
    written ("Nice to have:"), kept for quotes. A heading line on its own
    sets the section for the bullet lines under it; prose that is not a
    bullet ends the section. A label with text after it ("Preferred: Go")
    applies to that line only.
    """
    result = []
    section = None
    section_label = ""

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        bullet = bool(_BULLET.match(line))
        body = _BULLET.sub("", line)
        heading = _HEADING.match(body)

        if heading:
            label = heading.group("label").lower()
            kind = (
                "keywords" if re.fullmatch(_KEYWORD_HEADING, label, re.IGNORECASE)
                else "preferred" if re.fullmatch(_PREFERRED_HEADING, label, re.IGNORECASE)
                else "required"
            )
            rest = body[heading.end():].strip()
            written = body[:heading.end()].strip().rstrip(":") + ":"
            if rest:
                result.append((rest, kind, True, written))
                if not bullet:
                    section = None
            else:
                section, section_label = kind, written
            continue

        if not bullet:
            section = None
        result.append((body, section, False, section_label if section else ""))

    return result


def _quote(text):
    # The posting's words, without a leading list bullet.
    text = _BULLET.sub("", " ".join(text.split()))
    return text if len(text) <= 240 else text[:237].rstrip() + "..."


def _skills(text, suspicious):
    found = {"required": {}, "preferred": {}, "other": {}}
    ignored = []
    rank = {"required": 0, "preferred": 1, "other": 2}

    def add(kind, skill, quote):
        for other in found:
            if skill in found[other]:
                if rank[kind] < rank[other]:
                    del found[other][skill]
                    break
                return
        found[kind][skill] = quote

    for line, section, labelled, label in _lines_with_sections(text):
        if section == "keywords" or (not labelled and section is None and _is_keyword_list(line)):
            ignored.append({"reason": "keyword_list", "text": _quote(f"{label} {line}" if label else line)})
            continue

        for sentence in sentences(line):
            if sentence in suspicious:
                continue
            for clause in _clauses(sentence):
                kept, negated = _split_negated(clause)
                # A line in a requirements list (or after a label) is a
                # skill context for short names such as "C" or "Go".
                context = "Requirements: " if section in ("required", "preferred") else ""
                for skill in detect_skills(context + negated if negated else ""):
                    if skill not in detect_skills(context + kept):
                        ignored.append({"reason": "negated", "text": _quote(sentence), "skill": skill})
                names = detect_skills(context + kept)
                if not names:
                    continue
                if _PREFERRED_CUE.search(clause):
                    kind = "preferred"
                elif section in ("required", "preferred"):
                    kind = section
                elif _REQUIRED_CUE.search(clause):
                    kind = "required"
                else:
                    kind = "other"
                # The label belongs in the quote ("Nice to have: Docker").
                quote = f"{label} {sentence}" if label and line.startswith(sentence) else sentence
                for skill in names:
                    add(kind, skill, _quote(quote))

    # A skill named anywhere as required stays required, wherever else it
    # appears; one that is also negated somewhere is reported once.
    named = {skill for kind in found.values() for skill in kind}
    ignored = [item for item in ignored if item.get("skill") not in named]

    def listing(kind):
        return [{"skill": skill, "quote": quote} for skill, quote in found[kind].items()]

    return {kind: listing(kind) for kind in ("required", "preferred", "other")}, ignored


# ---------------------------------------------------------------- facts

def _number(token):
    token = token.lower()
    return int(token) if token.isdigit() else _NUMBER_WORDS[token]


def _min_years(usable, preferred_sentences):
    for sentence in usable:
        for match in _YEARS.finditer(sentence):
            before = sentence[:match.start()]
            rest = match.group("rest") or ""
            ends_clause = not rest.strip(" ,.)")
            if not (
                _YEARS_CONTEXT.match(rest)
                or re.search(r"experience", sentence, re.IGNORECASE)
                or (ends_clause and _REQUIRED_CUE.search(sentence))
            ):
                continue
            if re.search(r"\b\d+[- ]year\b", match.group(0)) and not re.search(r"years", match.group(0), re.IGNORECASE):
                if re.match(r"\s*(?:degree|program|old)", rest, re.IGNORECASE):
                    continue
            if _quote(sentence) in preferred_sentences or _PREFERRED_CUE.search(rest[:40]):
                continue
            if re.search(r"\bper\s*$|\ba\s*$", before[-6:]):
                continue
            return {"years": _number(match.group(1)), "quote": _quote(sentence)}
    return None


def _degree(usable, preferred_sentences):
    # The first clause that names a degree decides ("Bachelor's required;
    # Master's preferred" -> a required bachelor's).
    for sentence in usable:
        if _DEGREE_NOT_REQUIRED.search(sentence):
            return None
        for clause in _clauses(sentence):
            levels = [level for level, pattern in _DEGREE_LEVELS if pattern.search(clause)]
            if not levels:
                continue
            level = min(levels, key=lambda name: _LEVEL_ORDER[name])
            if _EQUIVALENT.search(clause):
                required = "or_equivalent_experience"
            elif _quote(sentence) in preferred_sentences or _PREFERRED_CUE.search(clause):
                required = "preferred"
            else:
                required = True
            return {"level": level, "required": required, "quote": _quote(sentence)}
    return None


def _month(token):
    token = token.lower().rstrip(".")
    for name, number in _MONTHS.items():
        if name.startswith(token[:3]):
            return number
    return None


def _graduation_window(usable):
    for sentence in usable:
        match = _GRADUATION.search(sentence)
        if match:
            m1, y1, m2, y2 = match.groups()
            return {"from": f"{y1}-{_month(m1):02d}", "to": f"{y2}-{_month(m2):02d}", "quote": _quote(sentence)}
        match = _GRADUATION_SAME_YEAR.search(sentence)
        if match:
            m1, m2, year = match.groups()
            return {"from": f"{year}-{_month(m1):02d}", "to": f"{year}-{_month(m2):02d}", "quote": _quote(sentence)}
    return None


def _employment_type(title, usable, details):
    if INTERN_PATTERN.search(title or ""):
        return {"value": "Internship", "source": "title", "quote": None}

    for sentence in usable:
        for value, pattern in _EMPLOYMENT_TEXT:
            if pattern.search(sentence):
                return {"value": value, "source": "description", "quote": _quote(sentence)}

    if details.get("contract_time") == "full_time" or details.get("contract_type") == "permanent":
        return {"value": "Full-time", "source": "job_board", "quote": None}
    if details.get("contract_time") == "part_time":
        return {"value": "Part-time", "source": "job_board", "quote": None}
    if details.get("contract_type") == "contract":
        return {"value": "Contract", "source": "job_board", "quote": None}
    return None


def _location_restriction(usable):
    for sentence in usable:
        if _LOCATION_RESTRICTION.search(sentence) and not re.search(r"\bsponsor|citizen|clearance", sentence, re.IGNORECASE):
            return {"quote": _quote(sentence)}
    return None


def _amount(value, thousands):
    number = float(value.replace(",", ""))
    if thousands:
        number *= 1000
    return int(number) if number == int(number) else round(number, 2)


def _salary(usable, details):
    for sentence in usable:
        found = _SALARY_RANGE.search(sentence)
        if found:
            low = _amount(found.group(1), found.group(2) or found.group(4))
            high = _amount(found.group(3), found.group(4))
        else:
            found = _SALARY_SINGLE.search(sentence)
            if not found:
                continue
            low = high = _amount(found.group(1), found.group(2))
        if not (_PAY_CUE.search(sentence) or _HOUR.search(sentence) or _YEAR.search(sentence)):
            continue
        if _HOUR.search(sentence):
            period = "hour"
        elif _YEAR.search(sentence) or low >= 1000:
            period = "year"
        else:
            period = None
        return {"min": low, "max": high, "period": period, "currency": "USD", "source": "description", "quote": _quote(sentence)}

    low, high = details.get("salary_min"), details.get("salary_max")
    if isinstance(low, (int, float)) or isinstance(high, (int, float)):
        values = [v for v in (low, high) if isinstance(v, (int, float))]
        period = "year" if min(values) >= 1000 else None
        return {"min": low, "max": high, "period": period, "currency": "USD", "source": "job_board", "quote": None}
    return None


def _clearance_value(sentence):
    level = _CLEARANCE_LEVEL.search(sentence)
    if not level:
        return "clearance (level not stated)"
    text = level.group(1)
    text = "TS/SCI" if text.lower() == "ts/sci" else text.title()
    notes = []
    if re.search(r"\bpolygraph\b", sentence, re.IGNORECASE):
        text += " with polygraph"
    if re.search(r"\bactive\b", sentence, re.IGNORECASE):
        notes.append("active")
    if re.search(r"\b(?:able to obtain|ability to obtain|eligible to obtain|obtain)\b", sentence, re.IGNORECASE):
        notes.append("must be able to obtain")
    return text + (f" ({', '.join(notes)})" if notes else "")


def _eligibility(usable):
    result = {
        "sponsorship": "not_stated", "sponsorship_quote": None,
        "citizenship_required": None, "citizenship_quote": None,
        "clearance": None, "clearance_quote": None,
    }

    for sentence in usable:
        if result["sponsorship"] == "not_stated" and (
            ELIGIBILITY_PATTERNS["sponsorship"].search(sentence)
            or ELIGIBILITY_PATTERNS["work_authorization"].search(sentence)
        ):
            if _NO_SPONSOR.search(sentence):
                result["sponsorship"], result["sponsorship_quote"] = "no_sponsorship", _quote(sentence)
            elif _WILL_SPONSOR.search(sentence):
                result["sponsorship"], result["sponsorship_quote"] = "will_sponsor", _quote(sentence)
        if result["citizenship_required"] is None and _CITIZEN_REQUIRED.search(sentence):
            if not re.search(r"\bcitizenship (?:is )?not required\b", sentence, re.IGNORECASE):
                result["citizenship_required"], result["citizenship_quote"] = True, _quote(sentence)
        if result["clearance"] is None and re.search(r"\bclearance\b|\bts/sci\b", sentence, re.IGNORECASE):
            result["clearance"], result["clearance_quote"] = _clearance_value(sentence), _quote(sentence)

    return result


# ---------------------------------------------------------------- main

def _arrangements(title, location, usable):
    found = detected_arrangements({"title": title, "location": location, "description": "\n".join(usable)})
    # "Hybrid (3 days in office)" is one arrangement, not also onsite -
    # unless the posting says on-site in so many words.
    text = " ".join(usable)
    if "Hybrid" in found and "Onsite" in found and not re.search(r"\bon[- ]?site\b", text, re.IGNORECASE):
        found.remove("Onsite")
    return found


def extract_requirements(title, description, search_details=None, location=None):
    """What the posting asks for. See the module docstring."""
    text = plain_text(description)
    details = search_details or {}
    suspicious = set(suspicious_sentences(text))
    skills, ignored = _skills(text, suspicious)

    # Facts are read from the posting's sentences, without instructions
    # to an AI and without keyword lists. Sentences are compared as
    # quotes (no bullet, single spaces).
    keyword_lines = [item["text"] for item in ignored if item["reason"] == "keyword_list"]
    usable = [
        sentence for sentence in sentences(text)
        if sentence not in suspicious and not any(_quote(sentence) in line for line in keyword_lines)
    ]
    preferred_sentences = {
        _quote(sentence)
        for line, section, _, _ in _lines_with_sections(text) if section == "preferred"
        for sentence in sentences(line)
    }

    understood = understand_posting(title, description, search_details, location)
    eligibility = _eligibility(usable)
    _merge_eligibility(eligibility, understood["eligibility"])
    graduation = understood["graduation_window"]

    return {
        "version": EXTRACTOR_VERSION,
        "skills": _legacy_skills(understood["skill_classes"]),
        "min_years": _min_years(usable, preferred_sentences),
        "degree": _degree(usable, preferred_sentences),
        "graduation_window": (
            {"from": graduation["from"], "to": graduation["to"], "quote": graduation["evidence"]["quote"],
             "evidence": graduation["evidence"]} if graduation else None
        ),
        "employment_type": _employment_type(title, usable, details),
        "work_arrangements": understood["location"]["arrangements"],
        "location_restriction": _location_restriction(usable),
        "salary": _salary(usable, details),
        "eligibility": eligibility,
        "ignored": _legacy_ignored(understood),
        # Phase 3C.1
        "rules_version": understood["rules_version"],
        "truncated": understood["truncated"],
        "skill_classes": understood["skill_classes"],
        "ambiguous_mentions": understood["ambiguous_mentions"],
        "groups": understood["groups"],
        "experience": understood["experience"],
        "education": understood["education"],
        "employment_types": understood["employment_types"],
        "location": understood["location"],
        "compensation": understood["compensation"],
        "conflicts": understood["conflicts"],
    }


def _legacy_skills(classes):
    """The Phase 3C shape: required, preferred and other (everything else named)."""
    def listing(names):
        return [
            {"skill": item["skill"], "quote": item["evidence"]["quote"], "class": cls}
            for cls in names for item in classes[cls]
        ]
    return {
        "required": listing(["required"]),
        "preferred": listing(["preferred"]),
        "other": listing(["responsibility", "company", "informational"]),
    }


def _legacy_ignored(understood):
    result = [
        {"reason": item["reason"], "text": item["evidence"]["quote"], "evidence": item["evidence"]}
        for item in understood["ignored"]
    ]
    result += [
        {"reason": "negated", "text": item["evidence"]["quote"], "skill": item["skill"], "evidence": item["evidence"]}
        for item in understood["skill_classes"]["not_required"]
    ]
    return result


def _merge_eligibility(legacy, understood):
    """Phase 3C keys plus the 3C.1 ones; the 3C.1 reading decides sponsorship."""
    for key, value in understood.items():
        if key in ("sponsorship_evidence",):
            continue
        if key in ("citizenship_required", "clearance") and legacy.get(key) is not None and value is None:
            continue
        legacy[key] = value
    evidence = understood["sponsorship_evidence"]
    legacy["sponsorship_quote"] = evidence[0]["quote"] if evidence else None


def requirement_skills(requirements):
    """All skill names the posting presents as needed or mentions (not ignored ones)."""
    return [item["skill"] for kind in ("required", "preferred", "other") for item in requirements["skills"][kind]]
