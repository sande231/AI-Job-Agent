"""
Phase 4D.2.2: degree-or-experience qualifications, read in stages (rules
4d21.2; the written rules are in docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md).

1. Normalisation. Curly quotes, dashes and non-breaking spaces become plain
   characters of the same length, so every offset is still an offset into the
   posting text and every quote stays an exact slice of it.
2. Units. Each sentence of the posting, split into clauses at ";" (except in
   a list of paths), before "however", "but", "though" and at
   ", alternatively,". A clause may start with a lead word ("Or",
   "Alternatively", "However", "In addition").
3. Entities. Degree mentions with their level; years of experience
   (validated: a duration, "a four-year degree" and an organisation's history
   are not years of experience); equivalent experience; whose years they are
   (services/experience_reader.years_owner).
4. Relations.
   - Paths joined by "or" inside a unit. A part with no qualification item
     ("or a related field", "Python or Java", "remote or hybrid") is not a
     path. A cumulative part joined by ", plus", ", along with", ", as well
     as" ... is kept apart, so "A, plus B or C" is A AND (B OR C).
   - Substitution ("in lieu of", "instead of", "may substitute for", "can
     replace", "may be satisfied by") and conditions ("without a degree",
     "lacking a degree", "non-degreed", "No degree?").
   - Relations between adjacent units, sentences and bullets that point back:
     a lead "Or" / "Alternatively", a bullet ending in "or", a pronoun or "the
     degree" as the replaced object, an acceptance word ("instead", "is
     acceptable", "will be considered", "also qualifies").
   - A list of paths after "one of the following" (in a sentence or as
     bullets), and "A; B; or C".
5. Validation and the conservative fallback.
   - An alternative needs a path with education and a path with experience;
     education-only choices inside it become one option at the lowest level.
   - "and/or", "year-for-year", a substitution without a number of years, or
     "X and Y or Z" with nothing to show the grouping: unclear.
   - Years next to an education item and a substitution, condition or
     acceptance cue that the rules above do not read: an unresolved statement.
   Unclear and unresolved statements need confirmation; their years are never
   an unconditional requirement.

The groups keep the Phase 4D.2.1 shape (type "alternative", options,
option_details, class, evidence, substitution, unclear), plus:
- "conditional": a condition or substitution;
- "unresolved" and "reason": the fallback;
- "_span": the sentences the statement covers (for the education reader);
- "_consumed": the years of experience that belong to the statement (never
  read as unconditional years).
"""

import re

from services import experience_reader

_I = re.IGNORECASE

# ---------------------------------------------------------------- 1. normalisation

_SAME_LENGTH = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-",
                              "\u2212": "-", "\u00a0": " ", "\u2009": " ", "\u202f": " "})


def normalise(text):
    """The text with plain quotes, dashes and spaces; the same length, so offsets are unchanged."""
    return text.translate(_SAME_LENGTH)


# ---------------------------------------------------------------- 3. entities: years

NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "eighteen": 18, "twenty": 20, "thirty": 30}
NUM = r"(?:\d{1,2}(?:\.\d)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|eighteen|twenty|thirty)"
YEARS = re.compile(
    r"(?P<qual>\b(?:at least|a minimum of|minimum(?: of)?|min\.?|over|more than|no (?:less|fewer) than|up to)\s+)?"
    r"(?:\bbetween\s+)?\b(?P<low>" + NUM + r")(?:\s*\(\s*\d{1,2}\s*\+?\s*\))?"
    r"(?P<hyphen>-(?=\s*(?:plus\b|years?\b|yrs?\b|months?\b)))?\s*(?P<plus>\+|plus\b)?\s*"
    r"(?:(?:-|to|and|or)\s*(?P<high>" + NUM + r")\s*\+?\s*)?"
    r"(?:or more\s+|more\s+|additional\s+|further\s+)?(?P<unit>years?|yrs?|months?)\b(?!\s*old)", _I)
A_YEAR = re.compile(r"\ba (?:full )?year(?: or more)?(?=\s+(?:of|in|as)\b)", _I)
# Words just before the number (never before a qualifier such as "a minimum of").
_ALWAYS_BEFORE = re.compile(r"\b(?:per|a|an|each|every|the|first|next|last|past|after|recent|twice|once)\s*$", _I)
_DURATION_BEFORE = re.compile(r"\b(?:for|in|within|over the)\s*$", _I)
_EXPERIENCE_AFTER = re.compile(
    r"^\s*'?\s*(?:of\s+)?(?:[\w/&'-]+\s+){0,4}?(?:experience|exp|work|working)\b"
    r"|^\s*'?\s*(?:as|in)\s+(?:an?\s+|the\s+)?(?:[\w/&-]+\s+){0,3}?(?:role|position|setting|capacity|environment)\b", _I)
_UNIT_OBJECT = re.compile(
    r"^\s*(?:program|programme|apprenticeship|degree|course|contract|assignment|old|warranty|commitment|term|plan|"
    r"anniversary|college|university)\b", _I)
_STUDY_AFTER = re.compile(
    r"^\s*(?:of\s+)?(?:full-time\s+)?(?:college|university|undergraduate|graduate|post-?secondary|vocational)?\s*"
    r"(?:coursework|course work|study|studies|schooling|education|courses|credits?)\b", _I)
_HYPHEN_OBJECT = re.compile(r"^\s*(?:[\w-]+\s+){0,2}?(?:experience|track record|career|background)\b", _I)
EXPERIENCE_WORD = re.compile(r"\bexperience\b|\bexp\b", _I)
_YEARS_CONTEXT = re.compile(
    r"^\s*'?\s*(?:of\b|in\b|as\b|with\b|on\b|spent\b|building|working|developing|designing|running|writing|managing|shipping|leading|"
    r"professional|hands-on|industry|relevant|related|experience|overall|total"
    # Phase 4D.2.4 (G8): a gerund naming the work ("three years coaching clients", "six years administering ...").
    r"|(?!(?:remaining|following|starting|beginning|including|totaling|totalling|ending|pending|during|according|"
    r"counting|preceding|prior|thereafter)\b)[a-z]{2,}ing\b)", _I)
_ASKED_BEFORE = re.compile(
    r"\b(?:must|need|needs|require[sd]?|requirement|you(?:'ll)? (?:have|bring|need)|candidates?|applicants?|minimum|"
    r"love to see|bonus points?|ideally|prefer(?:red)?)\b", _I)
_ROLE_AFTER = re.compile(r"^\s+(?:in|as)\s+(?:an?\s+|the\s+)?(?:[\w/&-]+\s+){0,3}?(?:role|position|setting|capacity|environment|job)\b", _I)
_ONCE = re.compile(r"\b(?:twice|once|times|per)\s*$", _I)
# Years that open a clause and carry its strength: "One year would be beneficial.", "Two years required."
_STRENGTH_AFTER = re.compile(
    r"\b(?:required|preferred|beneficial|a plus|desirable|an asset|helpful|an advantage|advantageous|needed|necessary|"
    r"mandatory|essential|expected)\b", _I)


def number(token):
    token = (token or "").lower()
    if token in NUMBER_WORDS:
        return NUMBER_WORDS[token]
    try:
        return float(token) if "." in token else int(token)
    except ValueError:
        return None


def _value(token, unit):
    value = number(token)
    if value is None:
        return None
    return round(value / 12, 2) if unit.lower().startswith("month") else value


# Phase 4D.2.3 (performance): the same clause is read for years by the units here and by the experience reader; the
# result depends only on the clause and its sentence, so it is kept for the posting being read (reset_memo()).
_YEARS_MEMO = {}


def reset_memo():
    _YEARS_MEMO.clear()


def years_in(text, start, end, sentence=None):
    """
    The years of experience in text[start:end], in order: dicts with start and
    end (absolute), s and e (relative to the span), low, high and unit. A
    sentence, if given, is the context ("experience" anywhere in it).
    """
    key = (text[start:end], sentence)
    found = _YEARS_MEMO.get(key)
    if found is None:
        found = _years_relative(text[start:end], sentence)
        if len(_YEARS_MEMO) > 4096:
            _YEARS_MEMO.clear()
        _YEARS_MEMO[key] = found
    return [dict(item, start=start + item["s"], end=start + item["e"]) for item in found]


def _years_relative(raw, sentence):
    """years_in for one clause, positions relative to it (start and end are added by years_in)."""
    start = 0
    clause = normalise(raw)
    # Phase 4D.2.3 (performance): YEARS and A_YEAR both need "year", "yr" or "month"; without one there are none.
    lower = clause.translate(_CASE_FOLD_EXTRA).lower()
    if "yr" not in lower and "year" not in lower and "month" not in lower:
        return []
    context = normalise(sentence) if sentence is not None else clause
    found = []
    for m in YEARS.finditer(clause):
        low = _value(m["low"], m["unit"])
        if low is None:
            continue
        before_number = clause[:m.start("low")]
        after = clause[m.end():]
        if not m["qual"]:
            if _ALWAYS_BEFORE.search(before_number):
                continue
            if _DURATION_BEFORE.search(before_number) and not _EXPERIENCE_AFTER.match(after):
                continue
        hyphenated = bool(m["hyphen"] and not m["plus"])
        if hyphenated and not _HYPHEN_OBJECT.match(after):
            continue  # "a four-year degree", "a 2-year contract"
        if _UNIT_OBJECT.match(after) or _STUDY_AFTER.match(after):
            continue
        degree_before = any(p.search(clause[max(0, m.start() - 60):m.start()]) for _level, p in DEGREE_PATTERNS) \
            or ANY_DEGREE.search(clause[max(0, m.start() - 60):m.start()])
        if not (hyphenated or EXPERIENCE_WORD.search(context) or _YEARS_CONTEXT.match(after)
                or (not clause[:m.start()].strip(" -*") and _STRENGTH_AFTER.search(after))
                or re.fullmatch(r"\s*[\d+]+\s*(?:years?|yrs?)\.?\s*", context) or len(context.split()) <= 4
                or _ASKED_BEFORE.search(clause[:m.start()])
                or (degree_before and re.search(r"\b(?:with|and|plus|\+)\s*(?:at least\s+|a minimum of\s+)?$", before_number + " ", _I))):
            continue
        high = _value(m["high"], m["unit"]) if m["high"] else None
        found.append({"start": start + m.start(), "end": start + m.end(), "s": m.start(), "e": m.end(),
                      "low": low, "high": high, "unit": m["unit"].lower()})
    for m in A_YEAR.finditer(clause):
        if _ONCE.search(clause[:m.start()]):
            continue
        if not (EXPERIENCE_WORD.search(clause) or _ROLE_AFTER.match(clause[m.end():])
                or re.match(r"\s+of\s+(?:[\w/&'-]+\s+){0,3}?(?:work|working)\b", clause[m.end():], _I)):
            continue
        found.append({"start": start + m.start(), "end": start + m.end(), "s": m.start(), "e": m.end(),
                      "low": 1, "high": None, "unit": "year", "a_year": True})
    found.sort(key=lambda item: item["s"])
    return found


# ---------------------------------------------------------------- 3. entities: degrees

_ABBR_AFTER = r"(?=\s+(?:degree|program|in|or|and|plus|with|from|required|preferred|holders?)\b|\s*[/,;:)+]|\s*\.?\s*$|\.\s)"
DEGREE_PATTERNS = [
    ("associate", re.compile(
        r"\bassociate's\b|\bassociates?\s+degree\b|\bassociate of (?:science|arts|applied)\b"
        r"|\b(?:two|2)-year (?:college |technical )?degree\b|(?-i:\b(?:AA|AS|AAS)\b)(?=\s+degree)", _I)),
    ("bachelor", re.compile(
        r"\bbachelor'?s\b|\bbachelor of\b|\bb\.\s?[sa]\.|\bb\.?sc\b|\bundergraduate degree\b|\bundergraduates\b"
        r"|\b(?:four|4)-year (?:college |university )?degree\b|(?-i:\b(?:BS|BA|BSN|BBA|BSc|BSE|BEng|BFA|BArch)\b)" + _ABBR_AFTER, _I)),
    ("master", re.compile(
        r"\bmaster's\b|\bmasters\s+(?:degree|in|of)\b|\bmaster of (?:science|arts|business|public|fine|engineering|education|social)\b"
        r"|\bm\.\s?[sa]\.|\bm\.?sc\b|\bgraduate degree\b|(?-i:\bMBA\b)"
        r"|(?-i:\b(?:MS|MPH|MPA|MSW|MEng|MFA)\b)" + _ABBR_AFTER + r"|(?-i:\bMA\b)(?=\s+(?:in|degree)\b)", _I)),
    ("phd", re.compile(r"\bph\.?\s?d\b\.?|\bdoctorate\b|\bdoctoral\b", _I)),
]
ANY_DEGREE = re.compile(r"(?<!\d-)\bdegree\b(?!\s+of\b)|\bdegree-holders?\b", _I)
# Phase 4D.2.3 (rules 4d21.3, R5): people named by their degree ("graduates in Accounting", "Biology majors",
# "majoring in", "degree holders") are a degree with no level.
GRADUATE = re.compile(
    r"\bgraduates?\s+(?=(?:in|of)\s+(?:an?\s+|the\s+)?[A-Za-z])|(?-i:\b(?:[A-Z][\w&-]*\s+){1,3}majors\b)"
    r"|\bmajor(?:s|ing)?\s+(?=in\b)", _I)
LEVEL_ORDER = {"any": -1, "associate": 0, "bachelor": 1, "master": 2, "phd": 3}
_FIELD_PREFIX = re.compile(r"^\s*(?:of\s+)?(?:applied science|science|arts|fine arts|engineering|business administration)\b", _I)


# Phase 4D.2.3 (performance): every degree pattern in one; when it finds nothing, no single pattern can.
_ANY_DEGREE_WORD = re.compile("|".join(f"(?:{pattern.pattern})" for pattern in [p for _l, p in DEGREE_PATTERNS] + [ANY_DEGREE, GRADUATE]), _I)


# Every degree pattern above needs one of these fragments (lower case) or an upper-case abbreviation starting with B or
# M (BS, BA, BSN, BBA, BEng, BFA, MBA, MS, MPH, MPA, MSW, MEng, MFA, MA): text with none of them has no degree.
_DEGREE_FRAGMENTS = ("degree", "associate", "bachelor", "b.", "bsc", "undergraduate", "master", "m.", "msc", "ph", "doctor",
                     "graduate", "major")
_DEGREE_ABBREVIATION_START = re.compile(r"\b[BM][A-Z]")
# The letters re.IGNORECASE also matches to ASCII ones (İ ı -> i, ſ -> s, K -> k), so the check is never narrower.
_CASE_FOLD_EXTRA = str.maketrans({"\u0130": "i", "\u0131": "i", "\u017f": "s", "\u212a": "k"})


def has_degree_word(text):
    """False when no degree pattern can match text (a cheap check before the patterns one by one)."""
    lower = text.translate(_CASE_FOLD_EXTRA).lower()
    if not any(fragment in lower for fragment in _DEGREE_FRAGMENTS) and not _DEGREE_ABBREVIATION_START.search(text):
        return False
    return bool(_ANY_DEGREE_WORD.search(text))


def degree_in(text):
    """(level, match) for the lowest degree level text names; ("any", match) for a degree with no level; (None, None)."""
    if not has_degree_word(text):
        return None, None
    found = [(level, m) for level, pattern in DEGREE_PATTERNS for m in [pattern.search(text)] if m]
    if found:
        return min(found, key=lambda item: LEVEL_ORDER[item[0]])
    match = ANY_DEGREE.search(text) or GRADUATE.search(text)
    return ("any", match) if match else (None, None)


def _degree_spans(text):
    if not has_degree_word(text):
        return []
    spans = [(m.start(), m.end(), level) for level, pattern in DEGREE_PATTERNS for m in pattern.finditer(text)]
    spans += [(m.start(), m.end(), "any") for m in ANY_DEGREE.finditer(text)
              if not any(s <= m.start() <= e + 12 for s, e, _l in spans)]
    spans += [(m.start(), m.end(), "any") for m in GRADUATE.finditer(text)
              if not any(s <= m.start() <= e + 12 or m.start() <= s <= m.end() for s, e, _l in spans)]
    return sorted(spans)


# ---------------------------------------------------------------- 3. entities: cues

_EDU_EQUIVALENT = re.compile(r"^\s*(?:or\s+)?(?:an? |any )?equivalent(?: (?:education|qualifications?|training|degree))?\s*[.,;:)]*\s*$", _I)
_EXP_EQUIVALENT = re.compile(r"\b(?:equivalent|comparable)\s+(?:[\w-]+\s+){0,2}?(?:experience|work history|background)\b", _I)
# Phase 4D.2.4 (R15): "an equivalent combination / mix / blend of education (training, schooling) and experience (work)".
_COMBINATION = re.compile(
    r"\b(?:combination|mix|blend|mixture) of (?:education|training|schooling|study) and (?:experience|work)\b"
    r"|\b(?:combination|mix|blend|mixture) of (?:experience|work) and (?:education|training|schooling|study)\b", _I)
_EXPERIENCE_KIND = re.compile(r"\b(relevant|comparable|related|equivalent|similar|professional|hands-on|practical)\b", _I)
_RELATED_FIELD = re.compile(
    r",?\s+or\s+(?:an?\s+|another\s+|any\s+)?(?:closely\s+)?(?:related|similar|equivalent|relevant|other)\s+(?:technical\s+|quantitative\s+|scientific\s+)?"
    r"(?:fields?|disciplines?|areas?|majors?|subjects?|programs?|areas of study)\b", _I)
_AND_OR = re.compile(r"\band\s*/\s*or\b", _I)
_YEAR_FOR_YEAR = re.compile(r"\byear[- ]for[- ]year\b|\bone year (?:of \w+ )?for (?:each|every|one) year\b", _I)
_JOINED = re.compile(r"\b(?:and|with|plus)\b(?=[^,]*?(?:\b" + NUM + r"\s*\+?\s*(?:years?|yrs?)\b|\bdegree\b|\bcertific))", _I)
_EITHER = re.compile(r"\beither\b", _I)
_OR = re.compile(r"(?P<sep>[,;])?\s*\bor\b(?!\s+more\b)\s*", _I)
_RANGE_OR = re.compile(r"\b" + NUM + r"\s+or\s+" + NUM + r"\b", _I)
_CONJUNCT = re.compile(
    r"(?:,|;)\s*(?:plus|along with|together with|as well as|in addition to|combined with|and also|and additionally|"
    r"in addition|additionally|also)\b,?|\s+in addition to\b"
    # Phase 4D.2.3 (R6): "3 years of payroll experience and either a degree or ..." (either opens the alternative).
    r"|\s+(?:and|plus|along with|together with|as well as|with)\s+(?=either\b)", _I)
_NESTED_JOIN = re.compile(
    r"\s+(?:plus|and|along with|together with|as well as|alongside|combined with|coupled with)\s+"
    r"(?=(?:an?\s+|the\s+)?(?:[\w'-]+\s+){0,2}?degree\b[^.;]*?\bor\b)", _I)
_LEAD = re.compile(
    r"^\s*(?:-\s*)?(?P<lead>or else|or alternatively|alternatively|otherwise|failing that|failing this|barring that|if not|"
    r"or|however|but|though|although|in addition|"
    r"additionally|also)\b\s*[,:]?\s*", _I)
_ENDS_OR = re.compile(r"(?:,\s*|\s+)or\s*[:,]?\s*$", _I)
_ENUM_LEAD = re.compile(
    r"\b(?:(?:any\s+)?one of(?: the following| these)?|any of (?:the following|these)|either of (?:the following|these)|"
    r"(?:the )?following (?:paths|options|ways)|paths to qualify|ways to qualify|qualify with one of|"
    r"(?:qualify|apply|eligible) with either|either of)\b", _I)
_ENUM_SEMICOLON = re.compile(r";\s*or\b", _I)
_BOUNDARY = re.compile(r"(?:,\s*|\s+)(?=(?:however|but|though|although|whereas)\b)|,\s*(?=alternatively,)", _I)

# Substitution: the experience replaces the education (G2).
_SUBST_OBJECT = re.compile(
    r"\b(?:in lieu of|in place of|instead of|as a substitute for|(?:be\s+)?substituted for|substitutes?\s+for|"
    r"(?:can|may|will|could)\s+(?:also\s+)?replace|replaces|(?:also\s+)?satisf(?:y|ies)|(?:also\s+)?meets?|"
    # Phase 4D.2.3 (R7): "can stand in for", "takes the place of", "(as) equivalent/equal to".
    r"stands?\s+in\s+for|takes?\s+the\s+place\s+of|(?:as\s+)?(?:equivalent|equal)\s+to|as\s+a\s+replacement\s+for)"
    r"\s+(?P<obj>(?:[^,.;:()?!]|(?<=\b[A-Za-z])\.){1,60})", _I)
_SUBST_BARE = re.compile(
    r"\binstead\b(?!\s+of)|\bin (?:its|their) place\b|\b(?:can|may|will|could)\s+(?:also\s+)?(?:be\s+)?substitut(?:e|ed)\b(?!\s+for)"
    r"|\b(?:can|may|will|could)\s+(?:also\s+)?replace\s+(?:it|them)\b", _I)
_SUBST_PASSIVE = re.compile(r"\b(?:may|can|will|could)\s+(?:also\s+)?be\s+(?:satisfied|met|fulfilled|replaced)\s+(?:by|with|through)\b", _I)
_PRONOUN_OBJECT = re.compile(r"^\s*(?:it|this|that|them|this requirement|that requirement|the requirement|these requirements)\b", _I)
_EDUCATION_OBJECT = re.compile(r"\b(?:degree|education|diploma|schooling|educational requirements?)\b", _I)
_EXPERIENCE_OBJECT = re.compile(r"^\s*(?:the\s+|required\s+|some\s+)*(?:experience|work experience|years of experience)\b", _I)
_DEFINITE = re.compile(r"^\s*(?:the|this|that|its|their|your|our|required|formal)\b", _I)
# Conditions: no degree, so years (G3).
_CONDITION = re.compile(
    r"\b(?:without|lack(?:s|ing)?|in the absence of|absent|no|(?:do|does|did)(?:\s+not|n't)\s+(?:have|hold|possess)|"
    r"never\s+(?:finished|completed|earned)|not\s+(?:holding|having|possessing)|"
    # Phase 4D.2.3 (R7): "those who have not finished a degree", "failing a degree".
    r"(?:have|has|had)(?:\s+not|n't)\s+(?:yet\s+)?(?:finished|completed|earned|obtained)|failing)\s+(?:an?\s+|the\s+|any\s+)?"
    r"(?P<deg>(?:[\w'.-]+\s+){0,3}?degree)\b(?!\s+(?:is\s+)?(?:required|needed|necessary)\b)|\bnon-?degreed\b"
    # Phase 4D.2.4 (R12): "Not degreed?".
    r"|\bnot\s+degreed\b"
    r"|\b(?:without|lack(?:s|ing)?|(?:do|does|did)(?:\s+not|n't)\s+(?:have|hold))\s+(?P<pronoun>one|it|such a degree)\b", _I)
# Phase 4D.2.3 (R10): a substitution allowed only in unstated cases ("In some cases, two years ... can stand in for the
# degree") is not read as an alternative; the fallback keeps it as needing confirmation.
_HEDGE = re.compile(r"\b(?:in (?:some|certain|rare|exceptional|special) (?:cases|instances|circumstances)|sometimes|occasionally|"
                    r"case[- ]by[- ]case|at (?:the|our) (?:\w+ )?discretion|depending on)\b", _I)
# Phase 4D.2.4 (R12): a short question about not having the degree ("No degree?", "Not degreed?", "Don't have a degree?",
# "Lacking a bachelor's degree?"); the condition itself is _CONDITION.
_QUESTION = re.compile(r"^\s*[\w' ,-]{0,50}\?\s*$", _I)
# Phase 4D.2.4 (R13): a slash between a degree and years ("Bachelor's degree / five years of experience") is unclear.
_SLASH = re.compile(
    r"\b(?:degree|bachelor'?s|master'?s|associate'?s?|diploma|ged)\b[^/.;?!]{0,40}?\s/\s*(?:an?\s+|at least\s+)?" + NUM +
    r"\s*\+?\s*(?:years?|yrs?)\b"
    r"|\b(?:years?|yrs?)\b[^/.;?!]{0,40}?\s/\s*(?:an?\s+|the\s+)?(?:[\w'-]+\s+){0,2}?degree\b", _I)
# Phase 4D.2.4 (R14): "The (bachelor's) degree requirement is waived / can be waived for applicants with N years ...".
_WAIVER = re.compile(r"\bwaiv(?:e|ed|es|ing)\b", _I)
_WAIVER_EXPERIENCE = re.compile(
    r"\b(?:sufficient|significant|substantial|relevant|equivalent|comparable|enough|extensive|considerable)\s+"
    r"(?:[\w-]+\s+)?(?:experience|work experience|work history)\b", _I)
_ACCEPT = re.compile(
    r"\b(?:is|are|will be|would be|may be|can be)\s+(?:also\s+|equally\s+)?(?:acceptable|accepted|considered)\b"
    r"|\balso\s+(?:qualif\w+|counts?|works?|satisf\w+|meets?)\b|\b(?:may|can|could|will)\s+(?:also\s+)?qualify\b|\bqualifies\b"
    r"|\bworks too\b|\bwill do\b|\balso\s+(?:accepted|acceptable|considered)\b|\baccepted\s+too\b"
    r"|\bcan apply instead\b", _I)


# For the fallback only: the families of substitution and condition words, loosely (an unknown
# wording of a known relation must not become an unconditional requirement).
_LOOSE_CUE = re.compile(
    r"\b(?:substitut\w*|lieu|instead|replac\w*|stands? in for|in place|equivalen(?:t|cy) to|alternatives? to|waiv\w*|"
    r"counts? (?:toward|towards|as|for)|in exchange|offsets?|compensat\w* for|make up for|unless|in the event|"
    r"(?:without|lack\w*|absence of)\s+(?:an?\s+|the\s+|any\s+)?(?:[\w'-]+\s+){0,2}?(?:degree|education|diploma|qualifications?)"
    # Phase 4D.2.4 (R17): uncertainty never makes years mandatory.
    r"|otherwise|failing|not degreed|(?:combination|mix|blend|mixture) of)\b|\s/\s", _I)


# ---------------------------------------------------------------- 2. units

class Unit:
    __slots__ = ("start", "end", "line", "sentence", "lead", "norm", "years", "degrees", "group", "s_start", "s_end",
                 "line_index", "enumeration")

    def __init__(self, text, start, end, line, sentence, s_start, s_end, line_index, enumeration):
        self.start, self.end, self.line, self.sentence = start, end, line, sentence
        self.s_start, self.s_end, self.line_index, self.enumeration = s_start, s_end, line_index, enumeration
        self.norm = normalise(text[start:end])
        lead = _LEAD.match(self.norm)
        self.lead = lead["lead"].lower() if lead else None
        self.group = None
        sentence_text = text[s_start:s_end]
        self.years = [y for y in years_in(text, start, end, sentence_text)
                      if not experience_reader.years_owner(self.norm, y["s"], y["e"])]
        self.degrees = _degree_spans(self.norm)


_PAREN_YEARS = re.compile(r"\s*\(\s*(?=[^()]*\b(?:years?|yrs?)\b)")


def _units(posting):
    text = posting.text
    line_index = {id(line): i for i, line in enumerate(posting.lines)}
    units = []
    for si, (s, e, line) in enumerate(posting.sentences):
        sentence = normalise(text[s:e])
        enumeration = bool(_ENUM_SEMICOLON.search(sentence) or (_ENUM_LEAD.search(sentence) and ";" in sentence))
        cuts = [] if enumeration else [(m.start(), m.end()) for m in re.finditer(r"\s*;\s*", sentence)]
        cuts += [(m.start(), m.end()) for m in _BOUNDARY.finditer(sentence)]
        # Phase 4D.2.3 (R4): a parenthetical with years is its own unit, so "X (or 3 years ...)", "X (alternatively,
        # 3 years ...)" and "X (3 years ... also accepted)" relate to X like a next sentence.
        cuts += [(m.start(), m.end()) for m in _PAREN_YEARS.finditer(sentence) if m.start() > 0]
        cuts.sort()
        begin = 0
        for a, b in cuts + [(len(sentence), len(sentence))]:
            if a > begin and sentence[begin:a].strip():
                units.append(Unit(text, s + begin, s + a, line, si, s, e, line_index.get(id(line)), enumeration))
            begin = max(begin, b)
    return units


def _adjacent(text, earlier, later):
    """Two units in adjacent sentences (or the same one): at most one line break apart."""
    if earlier.sentence == later.sentence:
        return True
    return later.sentence == earlier.sentence + 1 and text.count("\n", earlier.end, later.start) <= 1


# ---------------------------------------------------------------- 4. paths

def _option(part_norm, part_offset, years, details_text, majors):
    """One path from a part of a unit: ({"degree":..., "years":...}, detail, [consumed spans])."""
    option, detail, consumed = {}, {"text": details_text.strip(" .;,()")}, []
    level, match = degree_in(part_norm)
    if level:
        option["degree"] = level
        after = _FIELD_PREFIX.sub("", details_text[match.end():], count=1)
        detail["fields"] = majors(after) if majors else []
    inside = [y for y in years if part_offset <= y["s"] < part_offset + len(part_norm)]
    if inside:
        option["years"] = inside[0]["low"]
        kind = _EXPERIENCE_KIND.search(part_norm[inside[0]["e"] - part_offset:])
        detail["kind"] = kind.group(1).lower() if kind else None
        consumed += [(y["start"], y["end"]) for y in inside]
    elif _COMBINATION.search(part_norm):
        option["experience"] = "combination"
    elif _EXP_EQUIVALENT.search(part_norm) and not level:
        option["experience"] = "equivalent"
    elif not level and _EDU_EQUIVALENT.match(part_norm):
        option["education"] = "equivalent"
    return option, detail, consumed


def _education_side(option):
    return "degree" in option or "education" in option


def _experience_side(option):
    return "years" in option or "experience" in option


def _collapse(paths):
    """Education-only choices inside an alternative are one option at the lowest level (policy section 3)."""
    education = [p for p in paths if _education_side(p[0]) and not _experience_side(p[0])]
    if len(education) < 2:
        return paths
    lowest = min(education, key=lambda p: LEVEL_ORDER.get(p[0].get("degree"), -2))
    return [p for p in paths if p not in education or p is lowest]


def _is_alternative(paths):
    options = [p[0] for p in paths]
    if len(options) >= 2 and any(o.get("experience") == "combination" for o in options) and any("years" in o for o in options):
        return True  # Phase 4D.2.4 (R15): "N years, or an equivalent combination of education and experience"
    return len(options) >= 2 and any(_education_side(o) for o in options) and any(_experience_side(o) for o in options)


def _split_paths(core, offset_in_unit, unit, majors, original):
    """
    The paths joined by "or" in core (a slice of the unit's normalised text at offset_in_unit).
    Returns (paths, unclear, item_parts): paths are (option, detail, consumed).
    """
    masked = list(core)
    for m in re.finditer(r"\(\s*(?=or\b)", core, _I):
        masked[m.start()] = ","
    for i, ch in enumerate(masked):
        if ch in "()":
            masked[i] = " "
    masked = "".join(masked)
    masked = _RELATED_FIELD.sub(lambda m: " " * len(m.group(0)), masked)
    for m in _RANGE_OR.finditer(masked):
        masked = masked[:m.start()] + m.group(0).replace(" or ", " to ") + masked[m.end():]
    seps = [m for m in _OR.finditer(masked)]
    pieces, begin = [], 0
    for m in seps:
        pieces.append((begin, m.start(), bool(m["sep"]) or masked[max(0, m.start() - 1)] == ","))
        begin = m.end()
    pieces.append((begin, len(masked), True))
    # "A; B; or C" (a list of paths), and "A, B, or C": with a final ", or", every comma between
    # items takes the final connector.
    separators = ";," if seps and seps[-1]["sep"] == "," else ";"
    refined = []
    for a, b, grouped in pieces[:-1] + [pieces[-1]]:
        sub_begin = a
        for c in re.finditer("[" + separators + "]", masked[a:b]):
            cut = a + c.start()
            left, right = masked[sub_begin:cut], masked[cut + 1:b]
            if _has_item(left, unit, offset_in_unit + sub_begin) and _has_item(right, unit, offset_in_unit + cut + 1):
                refined.append((sub_begin, cut, True))
                sub_begin = cut + 1
        refined.append((sub_begin, b, grouped))
    pieces = refined
    # Parts without an item join the part before them (a field, a skill or an arrangement choice);
    # one before every item is a lead-in ("Accepted:", "Either").
    merged, prefix = [], None
    for a, b, grouped in pieces:
        if _has_item(masked[a:b], unit, offset_in_unit + a):
            merged.append([a if prefix is None else prefix, b, grouped])
            prefix = None
        elif merged:
            merged[-1][1], merged[-1][2] = b, grouped
        elif prefix is None:
            prefix = a
    item_parts = [tuple(part) for part in merged]
    paths = [_option(masked[a:b], offset_in_unit + a, unit.years, original[a:b], majors) for a, b, _g in item_parts]
    unclear = False
    if len(item_parts) >= 2 and not _EITHER.search(masked[:item_parts[0][1]]):
        for index, (a, b, grouped) in enumerate(item_parts[:-1]):
            if grouped:
                continue
            nxt = item_parts[index + 1]
            if _joined(masked[a:b], unit, offset_in_unit + a) or _joined(masked[nxt[0]:nxt[1]], unit, offset_in_unit + nxt[0]):
                unclear = True
    return paths, unclear, item_parts


_FRAMING = re.compile(
    r"\b(?:graduates|applicants|candidates|those|people|individuals|professionals|technicians|practitioners|holders|workers|"
    r"students|someone|anyone|persons|ones|specialists|engineers|developers|analysts|nurses|planners|translators|"
    r"tradespeople|veterans)\s*$", _I)


def _joined(part, unit, offset):
    """
    Two items joined without a comma ("a degree and 2 years"). People framing is not a joiner
    (G5): in "technicians with four years" nothing is joined to the years.
    """
    for m in _JOINED.finditer(part):
        before = part[:m.start()]
        if not before.strip(" ,:-"):
            continue
        if m.group(0).lower() == "with" and _FRAMING.search(before) and not degree_in(before)[0] \
                and not any(offset <= y["s"] < offset + m.start() for y in unit.years):
            continue
        return True
    return False


def _has_item(part, unit, offset):
    if degree_in(part)[0] or _COMBINATION.search(part) or _EXP_EQUIVALENT.search(part) or _EDU_EQUIVALENT.match(part):
        return True
    return any(offset <= y["s"] < offset + len(part) for y in unit.years)


# ---------------------------------------------------------------- 4. relations

def _group(units, paths, *, conditional=False, unclear=False, unresolved=False, reason=None, preferred_cue=None, text, ev,
           extra_consumed=()):
    first = units[0]
    span = (min(u.s_start for u in units), max(u.s_end for u in units))
    group = {
        "type": "alternative", "options": [] if (unclear or unresolved) else [p[0] for p in paths],
        "class": "preferred" if preferred_cue and any(preferred_cue.search(text[u.s_start:u.s_end]) for u in units) else "required",
        "evidence": ev(text, span[0], span[1], first.line, "alternative_qualifications"),
        "_span": span,
        "_consumed": sorted({c for p in paths for c in p[2]} | set(extra_consumed)),
    }
    if unclear or unresolved:
        group["unclear"] = True
        group["_consumed"] = sorted(set(group["_consumed"]) | {(y["start"], y["end"]) for u in units for y in u.years})
        if unresolved:
            group["unresolved"] = True
            group["reason"] = reason
    else:
        group["option_details"] = [p[1] for p in paths]
    if conditional:
        group["substitution"] = True
        group["conditional"] = True
    for u in units:
        u.group = group
    return group


def _context_degree(units, index, text, majors, exclude=None, definite=False):
    """
    The education stated before units[index]: in the unit itself (outside exclude), an earlier
    clause of its sentence, or the adjacent sentence before it; for a definite reference ("the
    degree", "it"), then anywhere in the posting (the lowest level). (level, fields, units used).
    """
    unit = units[index]
    own = [d for d in unit.degrees if not exclude or not (exclude[0] <= d[0] < exclude[1])]
    if own:
        start, end, level = min(own, key=lambda d: LEVEL_ORDER[d[2]])
        return level, majors(_FIELD_PREFIX.sub("", text[unit.start + end:unit.end], count=1)), [unit]
    j = index - 1
    while j >= 0 and _adjacent(text, units[j], unit) and (units[j].sentence == unit.sentence or units[j].sentence == unit.sentence - 1):
        if units[j].degrees:
            start, end, level = min(units[j].degrees, key=lambda d: LEVEL_ORDER[d[2]])
            return level, majors(_FIELD_PREFIX.sub("", text[units[j].start + end:units[j].end], count=1)), \
                [u for u in units[j:index + 1]]
        j -= 1
    if definite:
        stated = [(d[2], u) for u in units for d in u.degrees if u is not unit]
        # Phase 4D FINAL (A): a reference ("the degree") is resolved only when the posting states one degree requirement
        # (one level and field); with several, which one is meant is not known, and nothing is borrowed.
        readings = {(d[2], tuple(majors(_FIELD_PREFIX.sub("", text[u.start + d[1]:u.end], count=1))))
                    for u in units for d in u.degrees if u is not unit}
        if stated and len(readings) == 1:
            level, source = min(stated, key=lambda item: LEVEL_ORDER[item[0]])
            if level != "any":
                d = next(d for d in source.degrees if d[2] == level)
                return level, majors(_FIELD_PREFIX.sub("", text[source.start + d[1]:source.end], count=1)), [unit]
    return "any", [], [unit]


_PATH_TAIL = re.compile(r"\s+(?:can|may|could|will|would|might|also|is|are|counts?|qualif\w*|substitut\w*|replac\w*|"
                        r"instead|in lieu|in place|rather|stands?\s+in)\b.*$", _I)


def _path_words(unit, start, exclude):
    """The years path in the posting's words: from the number to the end of the clause, without the
    other path (a condition or the replaced degree) and without the relation verb."""
    norm = unit.norm
    end = exclude[0] if exclude and exclude[0] > start else len(norm)
    words = _PATH_TAIL.sub("", norm[start:end]).strip(" .;,()")
    return words or unit.norm.strip(" .;,")


def _years_option(unit, exclude=None):
    years = [y for y in unit.years if not exclude or not (exclude[0] <= y["s"] < exclude[1])]
    if years:
        y = years[0]
        kind = _EXPERIENCE_KIND.search(unit.norm[y["e"]:])
        return ({"years": y["low"]}, {"kind": kind.group(1).lower() if kind else None, "text": _path_words(unit, y["s"], exclude)},
                [(y["start"], y["end"])])
    if _COMBINATION.search(unit.norm):
        return {"experience": "combination"}, {"text": unit.norm.strip(" .;,")}, []  # Phase 4D.2.4 (R15)
    if _EXP_EQUIVALENT.search(unit.norm):
        return {"experience": "equivalent"}, {"text": unit.norm.strip(" .;,")}, []
    return None


def _union(patterns):
    """One pattern matching wherever any of patterns matches (named groups dropped; ignoring case, so never narrower)."""
    return re.compile("|".join("(?:" + re.sub(r"\(\?P<\w+>", "(?:", p.pattern) + ")" for p in patterns), _I)


# Phase 4D.2.3 (performance): every branch of the first pass in read() needs one of these; a unit with none of them is
# skipped without trying each.
_FIRST_PASS_CUES = None


def _first_pass_cues():
    global _FIRST_PASS_CUES
    if _FIRST_PASS_CUES is None:
        _FIRST_PASS_CUES = _union([_YEAR_FOR_YEAR, _AND_OR, _HEDGE, _SUBST_OBJECT, _SUBST_PASSIVE, _SUBST_BARE, _CONDITION,
                                   re.compile(r"\bor\b", _I), _SLASH, _WAIVER])
    return _FIRST_PASS_CUES


def read(posting, ev, majors, preferred_cue):
    """The posting's degree-or-experience statements (see the module docstring)."""
    text = posting.text
    units = _units(posting)
    groups = []

    def degree_option(level, fields, what):
        return {"degree": level}, {"fields": fields or [], "text": what.strip(" .;,")}, []

    cues = _first_pass_cues()
    for i, unit in enumerate(units):
        if unit.group is not None:
            continue
        norm = unit.norm
        if not cues.search(norm):
            continue
        has_education = bool(unit.degrees) or bool(_EDUCATION_OBJECT.search(norm))
        # 5. Unclear by wording (G7).
        if _YEAR_FOR_YEAR.search(norm) and has_education:
            groups.append(_group([unit], [], unclear=True, preferred_cue=preferred_cue, text=text, ev=ev))
            continue
        if _AND_OR.search(norm) and unit.degrees and (unit.years or EXPERIENCE_WORD.search(norm)):
            groups.append(_group([unit], [], unclear=True, preferred_cue=preferred_cue, text=text, ev=ev))
            continue
        if _HEDGE.search(norm) and has_education and (unit.years or EXPERIENCE_WORD.search(norm)):
            continue
        # Phase 4D.2.4 (R13): "Degree / N years": unclear, never required years.
        if _SLASH.search(norm) and unit.degrees and unit.years:
            groups.append(_group([unit], [], unclear=True, preferred_cue=preferred_cue, text=text, ev=ev))
            continue
        # Phase 4D.2.4 (R14): a waiver of the degree requirement for applicants with N years (or with sufficient
        # experience) is the degree or the years.
        if _WAIVER.search(norm) and has_education and not _HEDGE.search(norm):
            other = _years_option(unit)
            if other is None and _WAIVER_EXPERIENCE.search(norm):
                other = ({"experience": "equivalent"}, {"text": _WAIVER_EXPERIENCE.search(norm).group(0)}, [])
            if other is not None:
                level, match = degree_in(norm)
                fields = majors(_FIELD_PREFIX.sub("", norm[match.end():], count=1)) if match else []
                used = [unit]
                if not fields and (not level or level == "any"):
                    # Phase 4D FINAL (A): "Associate degree in Networking. Degree requirement waived for ...": the waived
                    # degree is the one stated in the sentence before (never an unrelated education fact).
                    stated, stated_fields, stated_used = _context_degree(
                        units, i, text, majors, exclude=(match.start(), match.end()) if match else (0, len(norm)))
                    if stated and stated != "any":
                        level, fields = stated, stated_fields
                        used = [u for u in stated_used if u.group is None or u is unit]
                paths = [degree_option(level or "any", fields, norm[match.start():match.end()] if match else "degree"), other]
                groups.append(_group(used, paths, conditional=True, preferred_cue=preferred_cue, text=text, ev=ev))
                continue
        # Substitution (G2).
        subst = _SUBST_OBJECT.search(norm)
        passive = _SUBST_PASSIVE.search(norm)
        bare = _SUBST_BARE.search(norm)
        if subst and not _EDUCATION_OBJECT.search(subst["obj"]) and not _PRONOUN_OBJECT.match(subst["obj"]) \
                and not degree_in(subst["obj"])[0]:  # Phase 4D.2.3 (R7): "instead of the B.S. requirement"
            subst = None  # "instead of a certificate", "meets deadlines"
        if subst or passive or bare:
            if subst:
                obj = subst["obj"]
                obj_span = (subst.start("obj"), subst.end("obj"))
            elif passive:
                obj, obj_span = norm[:passive.start()], (0, passive.start())
            else:
                obj, obj_span = "it", (bare.start(), bare.end())
            if subst and _EXPERIENCE_OBJECT.match(obj):
                groups.append(_group([unit], [], unclear=True, preferred_cue=preferred_cue, text=text, ev=ev))
                continue
            other = _years_option(unit, exclude=obj_span)
            if other is None:
                if _EDUCATION_OBJECT.search(obj) or _PRONOUN_OBJECT.match(obj) or bare:
                    groups.append(_group([unit], [], unclear=True, preferred_cue=preferred_cue, text=text, ev=ev))
                continue
            level, match = degree_in(obj)
            if level and level != "any":
                fields = majors(_FIELD_PREFIX.sub("", obj[match.end():], count=1))
                used = [unit]
                if not fields:
                    _l, fields, _u = _context_degree(units, i, text, majors, exclude=obj_span, definite=True)
                    fields = fields if _l == level else []
            else:
                definite = not level or bool(_DEFINITE.match(obj)) or bool(_PRONOUN_OBJECT.match(obj))
                level, fields, used = _context_degree(units, i, text, majors, exclude=obj_span, definite=definite)
            paths = [degree_option(level, fields, obj), other]
            groups.append(_group(used, paths, conditional=True, preferred_cue=preferred_cue, text=text, ev=ev))
            continue
        # Conditions (G3).
        condition = _CONDITION.search(norm)
        if condition and _QUESTION.match(norm):
            nxt = units[i + 1] if i + 1 < len(units) else None
            if nxt and nxt.group is None and _adjacent(text, unit, nxt) and _years_option(nxt):
                level, match = degree_in(condition.group(0))
                fields, used = [], [unit]
                # Phase 4D FINAL (A): "Bachelor's degree in IT. Not degreed? Then four years ...": the degree path keeps
                # the level and field of the education stated in the sentence before it (the same qualification).
                if not level or level == "any":
                    level, fields, used = _context_degree(units, i, text, majors, exclude=(0, len(norm)))
                else:
                    stated, stated_fields, stated_used = _context_degree(units, i, text, majors, exclude=(0, len(norm)))
                    if stated == level:
                        fields, used = stated_fields, stated_used
                used = [u for u in used if u.group is None and u is not unit]
                paths = [degree_option(level or "any", fields, condition.group(0)), _years_option(nxt)]
                groups.append(_group(used + [unit, nxt], paths, conditional=True, preferred_cue=preferred_cue, text=text,
                                     ev=ev))
            continue
        if condition and unit.years:
            cond_span = (condition.start(), condition.end())
            level, match = degree_in(condition.group(0)) if condition["deg"] else ("any", None)
            used = [unit]
            fields = []
            if level == "any":
                level, fields, used = _context_degree(units, i, text, majors, exclude=cond_span,
                                                      definite=bool(condition["pronoun"]))
            other = _years_option(unit, exclude=cond_span)
            first = degree_option(level, fields, condition.group(0))
            # "Applicants with a degree need 2 years; those without one need 5 years": the other path keeps its years.
            source = used[0] if used[0] is not unit else None
            if source is not None and source.group is None and source.years:
                first = ({**first[0], "years": source.years[0]["low"]}, first[1], [(source.years[0]["start"], source.years[0]["end"])])
            paths = [first, other]
            groups.append(_group(used, paths, conditional=True, preferred_cue=preferred_cue, text=text, ev=ev))
            continue
        # Paths joined by "or", with a cumulative part kept apart (A AND (B OR C)).
        if re.search(r"\bor\b", norm, _I):
            found = None
            joins = list(_CONJUNCT.finditer(norm))
            # Phase 4D.2.4 (R16): "N years ... plus/and a degree (in X) or comparable experience": the years first, then
            # the degree's alternative (nested), also without a comma before the joining word.
            joins += [m for m in _NESTED_JOIN.finditer(norm)
                      if any(y["s"] < m.start() for y in unit.years) and not any(j.start() <= m.start() < j.end() for j in joins)]
            joins.sort(key=lambda m: m.start())
            bounds = [m.start() for m in joins] + [len(norm)]
            ends = [m.end() for m in joins]
            starts = [0] + ends
            for a, b in zip(starts, bounds):
                core = norm[a:b]
                if not re.search(r"\bor\b", core, _I):
                    continue
                paths, unclear, _parts = _split_paths(core, a, unit, majors, text[unit.start + a:unit.start + b])
                paths = _collapse(paths)
                if _is_alternative(paths) or (unclear and len(paths) >= 2):
                    found = (a, b, paths, unclear)
                    break
            if found:
                a, b, paths, unclear = found
                if unclear:
                    core_years = {(y["start"], y["end"]) for y in unit.years if a <= y["s"] < b}
                    group = _group([unit], [], unclear=True, preferred_cue=preferred_cue, text=text, ev=ev)
                    group["_consumed"] = sorted(core_years)
                    groups.append(group)
                else:
                    groups.append(_group([unit], paths, preferred_cue=preferred_cue, text=text, ev=ev))
                continue

    # Relations between adjacent units that point back (G4), and lists of paths.
    for i, unit in enumerate(units):
        if unit.group is not None or i == 0:
            continue
        prev = units[i - 1]
        if not _adjacent(text, prev, unit):
            continue
        leads = unit.lead in ("or", "or else", "or alternatively", "alternatively", "otherwise", "failing that", "failing this",
                              "barring that", "if not") or _ENDS_OR.search(prev.norm)
        if leads and prev.group is None:
            mine = _option(unit.norm, 0, unit.years, text[unit.start:unit.end], majors)
            theirs = _option(prev.norm, 0, prev.years, text[prev.start:prev.end], majors)
            paths = _collapse([theirs, mine])
            if mine[0] and theirs[0] and _is_alternative(paths):
                groups.append(_group([prev, unit], paths, preferred_cue=preferred_cue, text=text, ev=ev))
                continue
        if unit.years and not unit.degrees and _ACCEPT.search(unit.norm):
            level, fields, used = _context_degree(units, i, text, majors)
            if len(used) > 1:
                paths = [degree_option(level, fields, text[used[0].start:used[0].end]), _years_option(unit)]
                groups.append(_group(used, paths, conditional=True, preferred_cue=preferred_cue, text=text, ev=ev))
                continue

    groups += _bullet_lists(posting, units, text, ev, majors, preferred_cue)

    # 5. The conservative fallback (G12): years next to an education item and a relation cue, not read reliably.
    for i, unit in enumerate(units):
        if unit.group is not None or not unit.years:
            continue
        subst = _SUBST_OBJECT.search(unit.norm)
        cue = (subst and (_EDUCATION_OBJECT.search(subst["obj"]) or _PRONOUN_OBJECT.match(subst["obj"]))) \
            or _SUBST_BARE.search(unit.norm) or _SUBST_PASSIVE.search(unit.norm) or _CONDITION.search(unit.norm) \
            or (_ACCEPT.search(unit.norm) and not unit.degrees) or unit.lead in ("or", "alternatively", "or else", "otherwise", "failing that", "failing this",
                                                                   "barring that", "if not") \
            or _LOOSE_CUE.search(unit.norm)
        if not cue:
            continue
        same_sentence = [u for u in units if u.sentence == unit.sentence]
        if any(u.degrees or _EDUCATION_OBJECT.search(u.norm) for u in same_sentence) or (
                i > 0 and _adjacent(text, units[i - 1], unit) and units[i - 1].degrees):
            groups.append(_group([unit], [], unresolved=True, reason="relation_not_read", preferred_cue=preferred_cue,
                                 text=text, ev=ev))
    groups += _unplaced_relations(units, text, ev, preferred_cue, majors)
    groups.sort(key=lambda g: g["_span"])
    return groups


# Phase 4D FINAL (D): a degree and years in one statement whose relation is not read. Joined by a clear cumulative word,
# by list punctuation only, or with a requirement verb on the years' side, both stay required; with a predicate of their
# own between them ("is our standard; ... is an accepted alternative", "are exempt from the degree requirement"), or a
# question about a degree followed by years ("Short of a degree? Then four years ..."), the statement is unresolved: the
# posting's words, needing confirmation, never required years and never a gap.
_CLEAR_JOIN = re.compile(r"\b(?:and|plus|with|as well as|along with|in addition to|combined with|coupled with|together with|"
                         r"alongside|on top of)\b", _I)
_PREDICATE = re.compile(r"\b(?:is|are|was|were|be|would|will|may|might|can|could|shall)\b|n't\b", _I)
_REQUIREMENT_VERB = re.compile(
    r"\b(?:must|required|requires?|mandatory|essential|necessary|needs?|needed|minimum|min\.|at least|no (?:fewer|less) than|"
    r"should (?:have|bring|possess|hold)|expected to (?:have|bring)|(?:will|'ll) (?:have|need|bring|possess)|"
    r"you(?:'ve| have| bring| possess| hold| come with)|we require)\b", _I)


_OTHER_YEARS_PATH = re.compile(r"\bor\b(?!\s+more\b)[^.;]{0,25}?\b" + NUM + r"\s*\+?\s*(?:years?|yrs?)\b", _I)


def _unplaced(members, degree_unit, unit, text, ev, preferred_cue, majors):
    """An unresolved group that keeps the degree and the years it names (never as paths): matching decides it only when
    both readings agree (both met, or neither met)."""
    group = _group(members, [], unresolved=True, reason="relation_unplaced", preferred_cue=preferred_cue, text=text, ev=ev)
    years = _years_option(unit)
    if degree_unit.degrees and years is not None:
        start, end, level = min(degree_unit.degrees, key=lambda d: LEVEL_ORDER[d[2]])
        fields = majors(_FIELD_PREFIX.sub("", text[degree_unit.start + end:degree_unit.end], count=1)) if majors else []
        group["named"] = [{"degree": level}, years[0]]
        group["named_details"] = [{"fields": fields, "text": degree_unit.norm[start:end]}, years[1]]
    return group


def _unplaced_relations(units, text, ev, preferred_cue, majors=None):
    groups = []
    for i, unit in enumerate(units):
        if unit.group is not None or not unit.years:
            continue
        year = unit.years[0]
        # A question about a degree, answered by the years in the next sentence.
        if i > 0:
            prev = units[i - 1]
            if prev.group is None and prev.sentence == unit.sentence - 1 and _adjacent(text, prev, unit) \
                    and prev.norm.rstrip().endswith("?") and has_degree_word(prev.norm) and not prev.years:
                groups.append(_unplaced([prev, unit], prev, unit, text, ev, preferred_cue, majors))
                continue
        # A degree in the same sentence.
        degree_units = [u for u in units if u.sentence == unit.sentence and u.degrees and (u.group is None or u is unit)]
        if not degree_units:
            continue
        source = degree_units[0]
        d_start, d_end = source.start + source.degrees[0][0], source.start + source.degrees[0][1]
        y_start, y_end = year["start"], year["end"]
        if d_end <= y_start:
            between, years_side = text[d_end:y_start], text[y_start:unit.s_end]
        elif y_end <= d_start:
            between, years_side = text[y_end:d_start], text[unit.s_start:d_start]
        else:
            continue
        between_n, side_n = normalise(between), normalise(years_side)
        # Two numbers of years joined by "or" next to a degree ("A degree plus two years, or else four years"): another
        # path the reading did not place, whatever joins the first one.
        other_path = _OTHER_YEARS_PATH.search(unit.norm[year["e"]:])
        if not other_path and (_CLEAR_JOIN.search(between_n) or not _PREDICATE.search(between_n)
                               or _REQUIREMENT_VERB.search(side_n)):
            continue
        sentence = text[unit.s_start:unit.s_end]
        if preferred_cue is not None and preferred_cue.search(sentence):
            continue
        members = sorted({id(u): u for u in [source, unit]}.values(), key=lambda u: u.start)
        groups.append(_unplaced(members, source, unit, text, ev, preferred_cue, majors))
    return groups


def _bullet_lists(posting, units, text, ev, majors, preferred_cue):
    """A list of paths: bullets under a lead line such as "Qualifications (any one of the following):"."""
    groups = []
    lines = posting.lines
    by_line = {}
    for unit in units:
        if unit.line_index is not None:
            by_line.setdefault(unit.line_index, []).append(unit)
    index = 0
    while index < len(lines):
        line = lines[index]
        lead_text = normalise(text[line.start:line.end])
        if not (lines[index].bullet is False and _ENUM_LEAD.search(lead_text) and lead_text.rstrip().endswith(":")):
            index += 1
            continue
        members = []
        j = index + 1
        while j < len(lines) and lines[j].bullet:
            members.append(by_line.get(j, []))
            j += 1
        paths, used = [], []
        for member in members:
            if not member or any(u.group is not None for u in member):
                break
            unit = member[0] if len(member) == 1 else None
            if unit is None:
                break
            option = _option(unit.norm, 0, unit.years, text[unit.start:unit.end], majors)
            if not option[0]:
                break
            paths.append(option)
            used.append(unit)
        paths = _collapse(paths)
        if _is_alternative(paths):
            groups.append(_group(used, paths, preferred_cue=preferred_cue, text=text, ev=ev))
        index = j
    return groups
