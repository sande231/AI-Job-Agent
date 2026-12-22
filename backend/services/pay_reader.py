"""
Phase 4D.1: the money a posting's text states, and whose it is (rules 4d1.1).

read_amounts(text, sentences, title) is a pure function: no AI, no network,
nothing stored. For every amount of money in the text it decides one of:

- pay for this opening: "salary", "stipend" or "one_time";
- supplementary compensation for this opening, kept apart and never shown
  as the job's pay: "commission", "bonus", "signing_bonus", "incentive",
  "on_target", "education_assistance", "relocation", "allowance", "premium"
  (a shift or overtime premium);
- not this job's pay (left out, with the reason): "other_role" (another
  job, or other employees), "future_pay" (after conversion, graduation, a
  raise...), "comparison" (averages, medians, a previous income), "tips",
  "unrelated" (revenue, budgets, quotas, billing rates, the value of a
  benefit or of training...).

Only what is written is read: a currency only when the text states one
(a code, an unambiguous sign such as € or A$, or "US dollars"; "$", "¥",
"Rs." and "dollars" alone are no currency); a period only when the text
states it next to the amount or as its label (never from the size of the
amount); "up to X" has no minimum and "at least X" no maximum. Nothing is
converted. When it is unclear whom an amount is for, it is not given to
this job.

Rules read common English phrasings; the policy they follow is written
in docs/PHASE4D1_SALARY_AND_RESILIENCE.md.
"""

import re

# 4d1.1: frozen before the held-out run (see docs/PHASE4D1_SALARY_AND_RESILIENCE.md).
# 4d1.2: after that run, one change found by a review example (not the held-out
#        set): a generic word inside a phrase about a role ("senior engineers
#        on this team") no longer makes that role's pay this job's.
RULES_VERSION = "4d1.2"

PAY_KINDS = ("salary", "stipend", "one_time")
SUPPLEMENTARY_KINDS = ("commission", "bonus", "signing_bonus", "incentive", "on_target", "education_assistance",
                       "relocation", "allowance", "premium")

# ---------------------------------------------------------------- money

_CODES = "USD|CAD|AUD|NZD|SGD|HKD|GBP|EUR|INR|PHP|NGN|KRW|JPY|CNY|CHF|MXN|BRL|ZAR|SEK|NOK|DKK|PLN"
_SIGNS = r"US\$|NZ\$|AU\$|CA\$|HK\$|MX\$|A\$|C\$|S\$|R\$|£|€|₹|₱|₦|₩|¥|\$|Rs\.?"
_NUMBER = r"\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_ATOM = re.compile(
    r"(?<![\w.])"
    r"(?:(?P<code>(?:" + _CODES + r"))\s?(?:\$\s?)?|(?P<sign>" + _SIGNS + r")\s?)?"
    r"(?P<number>" + _NUMBER + r")(?![\d])"
    r"(?:(?P<k>\s?[kK])\b|\s+(?P<word>lakhs?|lacs?|million|billion|mn|bn)\b|(?P<big>[MB])\b)?"
)
_RANGE_JOIN = re.compile(r"^\s*(?:/\s*(?:hr|hour|h|yr|year|mo|month|wk|week|day)\s*)?(?:\([^()]{1,30}\)\s*)?"
                         r"(?:-|–|—|to)\s*$", re.IGNORECASE)
_BETWEEN_JOIN = re.compile(r"^\s+and\s+$")
_SUFFIX = re.compile(
    r"^(?P<plus>\+)?\s*(?P<suffix>(?:US dollars|Canadian dollars|Australian dollars|dollars|euros|pounds|rupees|yen|"
    + _CODES + r")\b|[€£₹₱₦₩$](?!\w))"
)
_PLUS = re.compile(r"^\+")
_CODE_AFTER_PERIOD = re.compile(
    r"^\s*(?:/\s*|per\s+|an?\s+)(?:hour|hr|h|year|yr|month|mo|week|wk|day)\b\s+(?P<code>" + _CODES + r")\b")

_SIGN_CURRENCY = {"US$": "USD", "NZ$": "NZD", "AU$": "AUD", "CA$": "CAD", "HK$": "HKD", "MX$": "MXN",
                  "A$": "AUD", "C$": "CAD", "S$": "SGD", "R$": "BRL", "£": "GBP", "€": "EUR", "₹": "INR",
                  "₱": "PHP", "₦": "NGN", "₩": "KRW"}
_WORD_CURRENCY = {"us dollars": "USD", "canadian dollars": "CAD", "australian dollars": "AUD", "euros": "EUR"}

# ---------------------------------------------------------------- periods

_PERIODS_AFTER = [
    ("hour", re.compile(r"(?:/\s*h(?:ou)?r\b|/\s*h\b|\bper\s+h(?:ou)?r\b|\ban\s+h(?:ou)?r\b|\bhourly\b|"
                        r"\b(?:each|every)\s+hour\b)", re.IGNORECASE)),
    ("day", re.compile(r"(?:/\s*day\b|\bper\s+day\b|\ba\s+day\b|\bdaily\b|\b(?:each|every)\s+day\b)", re.IGNORECASE)),
    ("week", re.compile(r"(?:/\s*w(?:ee)?k\b|\bper\s+week\b|\ba\s+week\b|(?<![-\w])weekly\b|\b(?:each|every)\s+week\b)",
                        re.IGNORECASE)),
    ("month", re.compile(r"(?:/\s*mo(?:nth)?\b|\bper\s+month\b|\ba\s+month\b|(?<![-\w])monthly\b|"
                         r"\b(?:each|every)\s+month\b)", re.IGNORECASE)),
    ("year", re.compile(r"(?:/\s*y(?:ea)?r\b|\bper\s+(?:calendar\s+|fiscal\s+)?year\b|\ba\s+year\b|(?<![-\w])annually\b|"
                        r"(?<![-\w])annual\b|\bper\s+annum\b|\bp\.a\.?(?!\w)|\byearly\b|\b(?:each|every)\s+year\b)", re.IGNORECASE)),
    ("total", re.compile(r"(?:\bone[- ]time\b|\bone[- ]off\b|\blump[- ]sum\b|\bin total\b|"
                         r"\bfor\s+(?:the|a|an|this|your)\s+(?:entire\s+|whole\s+|full\s+)?"
                         r"(?:\d+[- ](?:week|month)\s+)?(?:summer\s+|academic\s+|festival\s+)?"
                         r"(?:summer|season|program|programme|internship|term|semester|academic year|placement|"
                         r"fellowship|residency|session)\b)", re.IGNORECASE)),
]
_PERIODS_BEFORE = [
    ("hour", re.compile(r"\bhourly\b", re.IGNORECASE)),
    ("day", re.compile(r"\b(?:daily|day rate)\b", re.IGNORECASE)),
    ("week", re.compile(r"(?<![-\w])weekly\b", re.IGNORECASE)),
    ("month", re.compile(r"(?<![-\w])monthly\b", re.IGNORECASE)),
    ("year", re.compile(r"(?<![-\w])(?:annual|annually|yearly)\b", re.IGNORECASE)),
    ("total", re.compile(r"\b(?:one[- ]time|one[- ]off|lump[- ]sum)\b", re.IGNORECASE)),
]
# Where the words about one amount stop: another clause, "plus", "and", "with".
_STOP_AFTER = re.compile(r"[;,(+]|\s(?:plus|and|with|instead|or|but)\b|\.(?:\s|$)", re.IGNORECASE)
_STOP_BEFORE = re.compile(r"[;,)+]|\b(?:plus|and|with|instead|or|but)\s", re.IGNORECASE)

# ---------------------------------------------------------------- what an amount is

_KIND_WORDS = [
    ("on_target", re.compile(r"\b(?i:on[- ]target earnings)\b|\bOTE\b")),
    ("signing_bonus", re.compile(r"\b(?:sign[- ]?on|signing|joining|hiring) bonus\b|\bsign[- ]?on\b|\bsigning\b", re.IGNORECASE)),
    ("incentive", re.compile(r"\bperformance (?:bonus|incentive)\b|\bincentives?\b", re.IGNORECASE)),
    ("bonus", re.compile(r"\bbonus(?:es)?\b", re.IGNORECASE)),
    ("commission", re.compile(r"\bcommissions?\b", re.IGNORECASE)),
    # Added after the 4d1.1 policy was frozen (no case uses it): a shift or
    # overtime premium is extra pay, never the job's own rate.
    ("premium", re.compile(r"\b(?:shift |night |weekend |overtime )?differentials?\b|\b(?:shift|night|weekend|"
                           r"overtime|holiday) premiums?\b", re.IGNORECASE)),
    ("allowance", re.compile(
        r"\b(?:learning|training|education|wellness|equipment) budget\b|\ballowances?\b|\bmileage\b|\bper diem\b|"
        r"\blaptop\b|\bhome[- ]office\b|\binternet\b|\bphone\b|\bhousing\b|\bmeals?\b|\bgrocer(?:y|ies)\b|"
        r"\btransport(?:ation)?\b|\bcommut\w*\b|\buniforms?\b|\bscrubs\b|\bgym\b", re.IGNORECASE)),
    ("education_assistance", re.compile(
        r"\btuition\b|\bscholarships?\b|\bcertification\b|\blicens(?:ing|e) exam\b|\blicensing\b|\bcourses?\b|"
        r"\bcoursework\b|\bCEUs?\b|\bstudent (?:debt|loans?)\b|\bstudy support\b|"
        r"\beducation(?:al)? (?:assistance|support|reimbursement)\b", re.IGNORECASE)),
    ("relocation", re.compile(r"\breloca\w*\b", re.IGNORECASE)),
    ("one_time", re.compile(r"\bone[- ](?:time|off) payment\b|\blump[- ]sum\b", re.IGNORECASE)),
    ("stipend", re.compile(r"\bstipends?\b", re.IGNORECASE)),
    ("salary", re.compile(r"\bbase(?: pay| salary)?\b", re.IGNORECASE)),
]
_KIND_ORDER = [name for name, _ in _KIND_WORDS]

_PAY_CUE = re.compile(
    r"\b(?:salary|salaries|pay|pays|paid|compensation|wage|wages|rate|range|band|base|stipend|earn|earns|ote|"
    r"hourly|annually|remuneration|package|ctc|per (?:hour|year|month|week|annum|day))\b",
    re.IGNORECASE,
)

_UNRELATED_BEFORE = re.compile(
    r"(?:\braised|\brevenue|\bworth(?: up to)?|\bvalued at|\bbudget of|\bserves|\bfunding of|\binvested|"
    r"\bsell|\bsells|\bselling|\bbill(?:s|ed)?(?: clients)?|\bcharges?(?: clients)?|\bprice of|\bcosts?|"
    r"\bdonat\w*)\s*$",
    re.IGNORECASE,
)
_UNRELATED_AFTER = re.compile(
    r"^\s*(?:[\w-]+\s+){0,3}?(?:in (?:annual |yearly )?(?:revenue|sales|funding|transactions|loans|sponsorships|"
    r"contract value|assets|deposits)|revenue|funding|valuation|seed round|round\b|budget|ad spend|spend\b|"
    r"quota|value\b|worth\b|in loans|in debt)",
    re.IGNORECASE,
)
_TIPS_BEFORE = re.compile(r"\b(?:tips?|gratuit\w*)\b[^\d]*$", re.IGNORECASE)
_TIPS_AFTER = re.compile(r"^\s*(?:(?:per|an|a|/)\s*\w+\s+)?in (?:tips|gratuities)\b", re.IGNORECASE)
_COMPARISON = re.compile(
    r"\b(?:average|median|on average|above (?:the )?(?:market|industry)|more than|less than|compared|previous|"
    r"double their|current (?:salary|pay)|prior (?:salary|pay))\b",
    re.IGNORECASE,
)
_FUTURE_BEFORE = re.compile(
    r"\b(?:return offers?|convert\w*(?: to)?|full-time at|start full-time|raise to|increases? to|increasing to|rising to|rises to|progress\w* to|"
    r"moves? (?:up )?to|once (?:converted|hired full-time)|after (?:graduation|conversion|placement)|"
    r"upon (?:graduation|conversion))\b",
    re.IGNORECASE,
)
_FUTURE_AFTER = re.compile(
    r"\b(?:after graduation|upon graduation|once placed|once hired|after placement|after (?:the )?first year|"
    r"after certification|within (?:\w+|\d+) years?|after conversion|once converted|in year (?:two|three|2|3))\b",
    re.IGNORECASE,
)
_FULL_TIME = re.compile(r"\bfull[- ]time\b", re.IGNORECASE)
_TEMPORARY_TITLE = re.compile(r"\b(?:intern|interns|internship|co-?op|fellow|fellowship|student|trainee|apprentice)\b",
                              re.IGNORECASE)
_SCHOLARSHIP_TO_OTHERS = re.compile(
    r"\b(?:funds?|awards?|gives?|donates?|sponsors?)\b.*$", re.IGNORECASE)
_TO_OTHERS = re.compile(
    r"^\s*\w*\s*(?:scholarships?)?.*?\b(?:to|for)\s+(?:local|graduating|high[- ]school|students|seniors|"
    r"community|members of)\b", re.IGNORECASE)

# Who an amount is for: role nouns. Generic words for whoever holds this job
# ("participants", "employees", "you") never make it another role's pay.
_ROLE_NOUNS = (
    "engineer|scientist|analyst|manager|director|producer|principal|pharmacist|chef|cook|lead|supervisor|nurse|rn|"
    "teacher|tester|technician|teller|hygienist|assistant|apprentice|laborer|labourer|driver|intern|student|fellow|"
    "graduate|representative|rep|coordinator|accountant|designer|developer|translator|writer|editor|associate|"
    "specialist|consultant|executive|officer|clerk|cashier|barista|electrician|mechanic|programmer|architect|"
    "administrator|agent|advisor|instructor|professor|researcher|physician|doctor|dentist|attorney|lawyer|"
    "paralegal|partner|president|founder|owner|role|position|opening|job"
)
_GENERIC = re.compile(
    r"\b(?:you|employees?|staff|workers?|contractors?|participants?|candidates?|applicants?|hires?|members?|"
    r"people|everyone|team)\b", re.IGNORECASE)
_GENERIC_PLACE = re.compile(
    r"\b(?:on|of|in|at|from|with|across|within|among|for|to|join|joining|like)\s+"
    r"(?:(?:the|this|our|a|an|your|its|their|my|that|every|each|other|all)\s+)?(?:\w+\s+)?$", re.IGNORECASE)
_ROLE = re.compile(r"\b(?P<noun>" + _ROLE_NOUNS + r")(?:s|es)?\b", re.IGNORECASE)
_DETERMINERS = {"our", "the", "a", "an", "this", "these", "those", "that", "all", "other", "each", "every", "any",
                "its", "their", "your", "two", "three", "some", "both", "here", "of", "for", "in", "at", "who",
                "openings", "opening"}
_DISTINGUISHING = {"senior", "junior", "lead", "principal", "chief", "head", "executive", "branch", "full-time",
                   "part-time", "permanent", "staff", "sr", "jr"}
_APPLICANT_BACKGROUND = re.compile(r"\b(?:former|ex-)\s*$|^\s*(?:\w+\s+)?(?:moving into|changing careers|"
                                   r"transitioning|switching)\b", re.IGNORECASE)
# Participants of a program (interns, fellows, trainees) are one another.
_ALIASES = {"rn": {"nurse"}, "nurse": {"rn"},
            "intern": {"internship", "co-op", "coop", "student", "trainee", "fellow"},
            "fellow": {"fellowship", "intern", "trainee"}, "trainee": {"intern", "fellow"},
            "student": {"intern", "co-op", "coop"}, "rep": {"representative"}, "representative": {"rep"},
            "graduate": {"grad"}, "labourer": {"laborer"}, "laborer": {"labourer"}}

_UNPAID = re.compile(
    r"\bunpaid\b(?!\s+(?:leave|time off|holidays?|overtime))|\bvolunteer (?:position|role|internship|opportunity)\b|"
    r"\bno (?:pay|compensation)\b",
    re.IGNORECASE,
)
_COMMISSION_ONLY = re.compile(
    r"\bcommission[- ]only\b|\bcommission only\b|\b100\s?% commission\b|\bstraight commission\b|"
    r"\bno base (?:salary|pay|wage)\b|\bonly (?:by|on) commission\b",
    re.IGNORECASE,
)


def _lemma(word):
    word = word.lower().strip(".'’")
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("es") and word[:-2].endswith(("sh", "ch", "x")):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def _title_words(title):
    words = set()
    for raw in re.findall(r"[A-Za-z][A-Za-z-]*", title or ""):
        for part in [raw] + raw.split("-"):
            lemma = _lemma(part)
            words.add(lemma)
            words |= _ALIASES.get(lemma, set())
    return words


def _in_title(noun, title_words):
    # "apprentice" is in "IT Apprenticeship Program", "intern" in "Internship".
    return noun in title_words or (len(noun) >= 5 and any(word.startswith(noun) for word in title_words))


def _number(text):
    value = float(text.replace(",", ""))
    return value


def _value(number, atom):
    value = _number(number)
    if atom.group("k"):
        value *= 1000
    word = (atom.group("word") or "").lower()
    if word.startswith(("lakh", "lac")):
        value *= 100000
    return int(value) if value == int(value) else round(value, 2)


def _money(sentence):
    """Amounts of money in one sentence: [{start, end, atoms, currency, symbol, suffix, plus, big}]."""
    atoms = list(_ATOM.finditer(sentence))
    out = []
    index = 0
    while index < len(atoms):
        first = atoms[index]
        group = [first]
        if index + 1 < len(atoms):
            between = sentence[first.end():atoms[index + 1].start()]
            if _RANGE_JOIN.match(between) or (
                    _BETWEEN_JOIN.match(between) and re.search(r"\bbetween\s*$", sentence[:first.start()], re.I)):
                group.append(atoms[index + 1])
                index += 1
        index += 1
        end = group[-1].end()
        plus = _PLUS.match(sentence[end:])
        if plus:
            end += 1
        suffix = _SUFFIX.match(sentence[end:])
        suffix_text = None
        if suffix:
            suffix_text = suffix.group("suffix")
            end += suffix.end()
            plus = plus or suffix.group("plus")
        code_late = None if suffix else _CODE_AFTER_PERIOD.match(sentence[end:])
        sign = next((a.group("sign") for a in group if a.group("sign")), None)
        code = next((a.group("code") for a in group if a.group("code")), None)
        big = any(a.group("big") or (a.group("word") or "").lower() in ("million", "billion", "mn", "bn")
                  for a in group)
        currency = None
        if code:
            currency = code
        elif sign and sign.strip() in _SIGN_CURRENCY:
            currency = _SIGN_CURRENCY[sign.strip()]
        trailing_sign = suffix_text if suffix_text and not suffix_text[0].isalpha() else None
        if trailing_sign:
            currency = currency or _SIGN_CURRENCY.get(trailing_sign)
            sign = sign or trailing_sign
        elif suffix_text:
            word = suffix_text.lower()
            if word.upper() == suffix_text and len(word) == 3:
                currency = currency or suffix_text
            elif word in _WORD_CURRENCY:
                currency = currency or _WORD_CURRENCY[word]
        if code_late and not currency:
            currency = code_late.group("code")
        has_k = any(a.group("k") or a.group("word") for a in group)
        if not (code or sign or suffix_text or code_late) and not any(a.group("k") for a in group):
            continue   # a plain number ("12-week", "401(k)"), not money
        if any(re.fullmatch(r"\d{1,3}(?:\.\d{3})+", a.group("number")) for a in group):
            continue   # "60.000": a thousands or a decimal point? Not guessed.
        out.append({"start": group[0].start(), "end": end, "atoms": group, "currency": currency,
                    "symbol": sign.strip() if sign and not sign.strip().isalpha() else None,
                    "money": bool(code or sign or suffix_text or code_late), "k": has_k, "plus": bool(plus), "big": big})
    return out


def _amounts(item):
    atoms = item["atoms"]
    low = _value(atoms[0].group("number"), atoms[0])
    if len(atoms) == 2:
        high = _value(atoms[1].group("number"), atoms[1])
        if not (atoms[0].group("k") or atoms[0].group("word")) and atoms[1].group("k") and low < 1000 <= high:
            low = _value(atoms[0].group("number"), atoms[1])   # "$50-60k"
        return low, high
    return low, low


def _period(after, before):
    cut = _STOP_AFTER.search(after)
    window = after[:cut.start()] if cut else after
    found = []
    for name, pattern in _PERIODS_AFTER:
        match = pattern.search(window)
        if match and match.start() <= 40:
            found.append((match.start(), name, match.end()))
    if found:
        start, name, end = min(found)
        return name, end
    for name, pattern in _PERIODS_BEFORE:
        if pattern.search(before):
            return name, 0
    return None, 0


def _near(before, after):
    """(kind, distance) of the nearest kind word around an amount, within its own words."""
    stops = list(_STOP_BEFORE.finditer(before))
    before_window = before[stops[-1].end():] if stops else before
    cut = _STOP_AFTER.search(after)
    after_window = after[:cut.start()] if cut else after
    best = None
    for name, pattern in _KIND_WORDS:
        for match in pattern.finditer(before_window):
            distance = len(before_window) - match.end()
            if best is None or distance < best[1]:
                best = (name, distance, match)
        match = pattern.search(after_window)
        if match and (best is None or match.start() < best[1]):
            best = (name, match.start(), match)
    return best


def _stipend_purpose(before, after):
    # "a $1,500 housing stipend", "a monthly internet stipend": an allowance.
    window = (before[-30:] + " # " + after[:40])
    match = re.search(r"(?:\b(\w+)\s+)?(?:\b(\w+)\s+)?stipends?\b", window, re.IGNORECASE)
    if not match:
        return None
    words = " ".join(w for w in match.groups() if w)
    if re.search(r"\breloca", words, re.IGNORECASE):
        return "relocation"
    if _KIND_WORDS[_KIND_ORDER.index("allowance")][1].search(words) or re.search(
            r"\b(?:travel|learning|education|wellness|equipment|commuting)\b", words, re.IGNORECASE):
        return "allowance"
    return None


def _owner(before, title_words):
    """None when the amount is for this job (or nobody is named), else "other_role"."""
    roles = list(_ROLE.finditer(before))
    generic = list(_GENERIC.finditer(before))
    if not roles:
        return None
    role = roles[-1]
    # Rules 4d1.2: a generic word counts only as the one paid ("staff earn"),
    # not inside a phrase about the role ("senior engineers on this team").
    generic = [g for g in generic if not _GENERIC_PLACE.search(before[:g.start()])]
    if generic and generic[-1].start() > role.start():
        return None
    noun = _lemma(role.group("noun"))
    if _APPLICANT_BACKGROUND.search(before[:role.start()][-12:]) or _APPLICANT_BACKGROUND.search(before[role.end():]):
        return None
    # The words just before the noun: its qualifiers ("senior", "QA", "Spanish").
    lead = before[:role.start()]
    words = re.findall(r"[A-Za-z][A-Za-z-]*|[:;.!?]", lead)[-3:]
    qualifiers = []
    for position, word in enumerate(reversed(words)):
        if word in ":;.!?" or word.lower() in _DETERMINERS:
            break
        at_clause_start = position == len(words) - 1 and (
            not lead.strip() or re.search(r"(?:^|[:;.!?(]\s*)" + re.escape(word) + r"\s*$",
                                          lead[:lead.rfind(word) + len(word)]))
        if word.lower() in _DISTINGUISHING or (word[0].isupper() and not at_clause_start):
            qualifiers.append(word)
    if noun not in {"role", "position", "opening", "job"} and not _in_title(noun, title_words):
        return "other_role"
    for word in qualifiers:
        parts = [_lemma(p) for p in word.split("-")] if "-" in word else [_lemma(word)]
        if not all(p in title_words for p in parts) and _lemma(word) not in title_words:
            return "other_role"
    return None


def _joined(text, sentences):
    # "Rs. 15,000" is one amount, though a sentence splitter ends a sentence at "Rs.".
    out = []
    for start, end, line in sentences:
        if out and out[-1][2] is line and re.search(r"\bRs\.\s*$", text[out[-1][0]:out[-1][1]]):
            out[-1] = (out[-1][0], end, line)
        else:
            out.append((start, end, line))
    return out


def read_amounts(text, sentences, title):
    """
    Every amount of money in the text, read as described above:
    [{"kind", "min", "max", "period", "currency", "symbol", "start", "end",
      "sentence": (start, end), "line", "place", "reason"}] where "reason"
    is set (and kind is None) for an amount that is not this job's pay.
    """
    title_words = _title_words(title)
    temporary = bool(_TEMPORARY_TITLE.search(title or ""))
    results = []
    for start, end, line in _joined(text, sentences):
        sentence = text[start:end]
        items = _money(sentence)
        clauses = [0] + [m.end() for m in re.finditer(r";", sentence)] + [len(sentence) + 1]
        found = []
        for position, item in enumerate(items):
            clause_start = max(c for c in clauses if c <= item["start"])
            clause_end = min(c for c in clauses if c > item["start"])
            previous_end = items[position - 1]["end"] if position and items[position - 1]["end"] > clause_start \
                else clause_start
            next_start = items[position + 1]["start"] if position + 1 < len(items) and \
                items[position + 1]["start"] < clause_end else min(clause_end, len(sentence))
            before = sentence[previous_end:item["start"]]
            after = sentence[item["end"]:next_start]
            whole_before = sentence[clause_start:item["start"]]
            reading = {"start": start + item["start"], "end": start + item["end"], "sentence": (start, end),
                       "line": line, "currency": item["currency"], "symbol": item["symbol"], "kind": None,
                       "reason": None, "place": None}

            near = _near(before, after)
            kind = near[0] if near else None
            period, tail = _period(after, before)
            reading["end"] += tail if tail and tail <= 25 else 0
            if not item["money"]:
                # A number with no currency is money only as "48K per year" next to pay words.
                if not (item["k"] and period and _PAY_CUE.search(sentence)):
                    continue
            if kind == "stipend":
                kind = _stipend_purpose(before, after) or "stipend"

            reason = None
            if item["big"]:
                reason = "unrelated"
            elif _UNRELATED_BEFORE.search(before) or (
                    _UNRELATED_AFTER.match(after) and not (kind == "allowance" and re.search(r"budget", after, re.I))):
                reason = "unrelated"
            elif _TIPS_BEFORE.search(before) or _TIPS_AFTER.match(after):
                reason = "tips"
            elif kind == "education_assistance" and re.search(r"scholarship", before + after, re.I) and (
                    _SCHOLARSHIP_TO_OTHERS.search(whole_before) and _TO_OTHERS.match(after)):
                reason = "unrelated"
            elif _COMPARISON.search(before) or _COMPARISON.search(after):
                reason = "comparison"
            elif _FUTURE_BEFORE.search(before) or _FUTURE_AFTER.search(after) or (
                    temporary and _FULL_TIME.search(whole_before)):
                reason = "future_pay"
            elif _owner(whole_before, title_words):
                reason = "other_role"
            if reason:
                reading["reason"] = reason
                results.append(reading)
                continue

            if kind is None:
                kind = "salary"
            if kind in PAY_KINDS:
                in_benefits = line.section == "benefits" if line is not None else False
                if in_benefits and not _PAY_CUE.search(sentence):
                    continue
                if not (_PAY_CUE.search(sentence) or period or item["currency"] or len(sentence.split()) <= 6
                        or (item["money"] and not item["symbol"] and not item["currency"])):
                    continue
                if not (_PAY_CUE.search(sentence) or period or len(sentence.split()) <= 6
                        or re.search(r"\b(?:receive|receives|get|gets|offer|offers|earn)\b", sentence, re.I)):
                    continue
            low, high = _amounts(item)
            if len(item["atoms"]) == 1:
                lead = before.rstrip().lower()
                if re.search(r"\b(?:up to|max(?:imum)?(?: of)?|no more than)$", lead):
                    low = None
                elif item["plus"] or re.search(r"(?:\bat least|\bminimum(?: of)?|\bno less than|\bfrom|"
                                               r"^\s*from)$", lead):
                    high = None
            if kind == "one_time" and period is None:
                period = "total"
            reading.update({"kind": kind, "min": low, "max": high, "period": period})
            found.append(reading)
        if len([r for r in found if r["kind"] in PAY_KINDS]) >= 2:
            for reading in found:
                local = reading["start"] - start
                label = re.search(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\s*:?\s*$", sentence[:local])
                reading["place"] = label.group(1) if label else None
        results.extend(found)
    results.sort(key=lambda r: r["start"])
    return results


def unpaid(sentence):
    return bool(_UNPAID.search(sentence))


def commission_only(sentence):
    return bool(_COMMISSION_ONLY.search(sentence))
