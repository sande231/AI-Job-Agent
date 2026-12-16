"""
Keep AI text from inventing personal claims (Phase 2F.0, reworked in
Phase 2G).

AI suggestions are drafts for the candidate to adapt. A sentence about
the candidate ("I ...", "my ...", "we ...", "our ...", or a sentence that
continues one: "That cut query time by 40%.") may only state facts the
candidate's own material supports: the resume text, the confirmed
profile facts and anything the candidate wrote themselves ("supported
text"). When such a sentence makes a claim the supported text does not
contain, the WHOLE sentence is removed - replacing only the number would
still imply an achievement ("That cut query time by [your result]").
The removed sentences are returned, so the UI can show exactly what was
taken out. Claims checked:

- results with numbers: percentages, money, multipliers ("3x"), counts
  with a unit ("12 users") and other numbers of two or more digits,
- employers and organizations ("my internship at Contoso", "at Northwind"),
- job titles ("as a Senior Data Engineer"),
- degrees, certifications, awards,
- length of experience ("three years of experience"),
- leadership ("led a team of", "managed five interns"),
- technologies used ("built it with Kubernetes"),
- dates ("since 2019"),
- sole ownership ("single-handedly", "on my own").

Technical facts are left alone: sentences that are not about the
candidate are never changed ("HAVING COUNT(*) > 1 finds duplicates"),
and neither are general or hypothetical examples ("For example, an index
can make a query 10x faster."). Single digits are not results, and
numbers inside code are ignored.

context_text (the job title, company and description) may be MENTIONED
("I am applying for the Data Analyst role at Northwind"), but is never
evidence of the candidate's own past ("I worked at Northwind").

This is a safety net, not a guarantee: it recognises common patterns of
invented claims and cannot judge whether arbitrary text is true. Every
AI suggestion still needs the candidate's own review. Nothing here
calls the AI.

guard_personal_claims(text, supported_text, context_text="") returns
(text, removed) where removed are {"kind", "original", "sentence"}.
"""

import re


# What each kind of claim is called in the warning shown to the user.
CLAIM_LABELS = {
    "result": "a result",
    "count": "a number",
    "organization": "an organization",
    "title": "a job title",
    "degree": "a degree",
    "certification": "a certification",
    "experience_length": "years of experience",
    "award": "an award",
    "leadership": "leadership",
    "technology": "a technology",
    "date": "a date",
    "ownership": "sole ownership",
}

_FIRST_PERSON = re.compile(r"\b(I|I'm|I've|I'd|I'll|me|my|mine|myself|we|we've|we're|our|ours|us)\b", re.IGNORECASE)
# A sentence that continues the previous (personal) one.
_CONTINUES = re.compile(
    r"^\s*(?:that|this|it|these|those|which|as a result|the result|together|this change|the change|in the end|overall)\b",
    re.IGNORECASE,
)

_NUMBER_WORDS = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|several|many"

_UNITS = (
    r"users?|customers?|clients?|people|students?|members?|teammates?|engineers?|developers?|"
    r"volunteers?|attendees?|participants?|downloads?|visitors?|subscribers?|followers?|"
    r"requests?|transactions?|records?|rows?|tickets?|bugs?|issues?|commits?|pull requests?|"
    r"lines of code|hours?|minutes?|seconds?|ms|milliseconds?|days?|weeks?|projects?|apps?|"
    r"stars?|points?|places?|schools?|teams?|countries|languages|endpoints?|tests?|"
    r"times|percent|percentage points?|interns?"
)

_RESULT = re.compile(
    r"(?<![\w.])\d[\d,]*(?:\.\d+)?\s?%"  # 40%, 12.5 %
    r"|[$€£]\s?\d[\d,]*(?:\.\d+)?\s?(?:k|K|m|M|million|billion)?\b"  # $2,000, $3k
    r"|(?<![\w.])\d+(?:\.\d+)?\s?[xX×](?![\w])"  # 3x
    r"|(?<![\w.])\d[\d,]*(?:\.\d+)?\s?(?:percent)\b"
)
_COUNT = re.compile(
    rf"(?<![\w.(<>=*/+-])(?:\d[\d,]*(?:\.\d+)?\+?|{_NUMBER_WORDS})\s+(?:new\s+|active\s+|daily\s+|monthly\s+)?(?:{_UNITS})\b",
    re.IGNORECASE,
)
_BARE_NUMBER = re.compile(r"(?<![\w.(<>=*/+-])\d{2,}[\d,]*(?:\.\d+)?(?![\w.%)])")
_YEAR = re.compile(r"^(19|20)\d\d$")
_YEAR_IN_TEXT = re.compile(r"(?<![\w.])(?:19|20)\d\d(?![\w.%])")

_EXPERIENCE_LENGTH = re.compile(
    rf"\b(?:\d+\+?|{_NUMBER_WORDS}|a few)\s+(?:years?|months?)\s+(?:of\s+)?(?:professional\s+|hands-on\s+|industry\s+|work\s+)?experience\b",
    re.IGNORECASE,
)
_ORG_NAME = r"(?P<org>(?!I\b)[A-Z][\w&.'-]*(?:\s+(?:(?!I\b)[A-Z][\w&.'-]*|of|and|&))*)"
_EMPLOYER = re.compile(
    r"\b(?:internship|interned|intern|worked|working|work|job|role|position|employed|employment|joined|co-op)"
    r"\s+(?:as\s+an?\s+[A-Za-z ]{1,30}?\s+)?(?:at|for|with)\s+" + _ORG_NAME
)
# "... at Northwind" after any verb: a named place of work or study.
_AT_ORG = re.compile(r"(?<![A-Za-z])at\s+(?:the\s+)?" + _ORG_NAME)
# Words that make a mention of the target company a claim about the past.
_PAST_EMPLOYMENT = re.compile(
    r"\b(?:worked|interned|was employed|employed|joined|served|my (?:internship|role|job|position|time)|I was an?\b)",
    re.IGNORECASE,
)
_TITLE = re.compile(
    r"\b(?:as|became|promoted to)\s+(?:a|an|the)\s+"
    r"(?P<title>(?:[A-Za-z][\w-]*\s+){0,3}"
    r"(?:Engineer|Developer|Intern|Analyst|Manager|Scientist|Assistant|Consultant|Designer|Architect|Director|"
    r"Lead|Researcher|Specialist|Administrator|Technician|Officer|Coordinator)s?)\b",
    re.IGNORECASE,
)
_DEGREE = re.compile(
    r"\b(?:(?:my|our|a|an|the)\s+)?"
    r"(?P<degree>(?:Bachelor|Master|Associate)(?:'s|’s|s)?(?:\s+degree)?|Ph\.?D\.?|Doctorate|M\.B\.A\.?|MBA|B\.S\.|M\.S\.|B\.A\.|M\.A\.|B\.Sc\.?|M\.Sc\.?|BSc|MSc)"
    r"(?:\s+(?:degree\s+)?in\s+(?P<field>[A-Z][\w&]*(?:\s+(?:[A-Z][\w&]*|and|of))*))?"
)
_CERTIFICATION = re.compile(
    r"(?P<name>(?:[A-Z][\w+#.-]*\s+){0,4}Certified(?:\s+(?!I\b)[A-Z][\w+#.-]*){0,5}"
    r"|(?:[A-Z][\w+#.-]*\s+){1,5}(?:certification|certificate))"
)
_AWARD = re.compile(
    r"\b(?:won|awarded|received|earned)\s+(?P<award>(?:the\s+|a\s+|an\s+)?(?:first|second|third|1st|2nd|3rd|top|best|grand)?\s*"
    r"(?:place|prize|award|scholarship|medal|honou?rs?|fellowship)[^.,;:!?]*)",
    re.IGNORECASE,
)
_LEADERSHIP = re.compile(
    r"\b(?P<verb>led|lead|leading|managed|manage|supervised|supervise|headed|directed|mentored|oversaw|coordinated)\s+"
    r"(?:(?:a|an|the|my|our)\s+)?(?:[\w-]+\s+){0,4}?"
    r"(?P<noun>team|group|engineers|developers|people|students|interns|members|volunteers|staff|squad|department|class)\b",
    re.IGNORECASE,
)
# Verbs that claim hands-on use, followed by "with / using / in" and a list.
_TECH_CLAIM = re.compile(
    r"\b(?:used|using|built|developed|deployed|wrote|written|implemented|designed|created|maintained|worked|"
    r"programmed|experience|proficient|skilled|expertise)\b[^.;:!?]*?\b(?:with|using|in|on)\s+(?P<list>[^.;:!?]+)",
    re.IGNORECASE,
)
_TECH_TOKEN = re.compile(r"(?<![\w.])(?:[A-Z][\w+#.-]*|[a-z]+\.js|[a-z]+\+\+)(?![\w])")
# Capitalised words after "with/in" that are not technologies.
_NOT_TECH = {
    "a", "an", "the", "my", "our", "i", "we", "this", "that", "these", "those", "it", "and", "or",
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday",
    "spring", "summer", "fall", "autumn", "winter", "english", "class", "school", "university",
    "college", "team", "teams", "for", "to", "of", "at", "by", "from",
}
_OWNERSHIP = re.compile(
    r"\b(?:single-handedly|singlehandedly|by myself|on my own|all by myself|"
    r"(?:the\s+)?(?:sole|only)\s+(?:developer|engineer|author|owner|contributor|creator|person))\b",
    re.IGNORECASE,
)

_SENTENCE_BREAK = re.compile(r"(?<=[!?\n])|(?<=\.)(?=\s|$)")
_CODE = re.compile(r"`[^`]*`|\b[A-Z_]{2,}\s*\([^)]*\)\s*(?:[<>=!]=?|=)\s*\d+")


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").replace(",", "")).strip().lower()


def _supported(value, supported):
    value = _norm(value)
    return bool(value) and value in supported


def _word_in(value, text):
    value = _norm(value)
    return bool(value) and re.search(rf"(?<![\w]){re.escape(value)}(?![\w])", text) is not None


def _digits_supported(token, supported):
    # The whole number, not part of another one ("20" is not in "2027").
    digits = re.sub(r"[^\d.]", "", token).strip(".")
    return bool(digits) and re.search(rf"(?<![\d.]){re.escape(digits)}(?![\d]|\.\d)", supported) is not None


def _is_personal(sentence):
    if re.search(r"\b(I'm|I've|I'd|I'll)\b", sentence):
        return True
    words = _FIRST_PERSON.findall(sentence)
    for word in words:
        if word == "I" or word.lower() != "i":
            return True
    return False


def _code_spans(sentence):
    return [match.span() for match in _CODE.finditer(sentence)]


def _inside(span, spans):
    return any(start <= span[0] and span[1] <= end for start, end in spans)


def _unsupported_claims(sentence, supported, context):
    """[(kind, original)] for every claim the supported text does not back."""
    code = _code_spans(sentence)
    claims = []
    taken = []

    def add(kind, start, end, original):
        if _inside((start, end), code):
            return
        if any(not (end <= s or start >= e) for s, e in taken):
            return
        taken.append((start, end))
        claims.append((kind, original.strip()))

    past = _PAST_EMPLOYMENT.search(sentence) is not None

    for match in _EXPERIENCE_LENGTH.finditer(sentence):
        if not _supported(match.group(0), supported):
            add("experience_length", *match.span(), match.group(0))

    for match in _AWARD.finditer(sentence):
        award = match.group("award").strip()
        if award and not _supported(award, supported):
            add("award", *match.span("award"), award)

    for match in _EMPLOYER.finditer(sentence):
        org = match.group("org").rstrip(".'-")
        # The target company may be named ("the role at Northwind"), but
        # not as a past employer ("my internship at Northwind").
        if org and not _supported(org, supported) and (past or not _supported(org, context)):
            add("organization", match.start("org"), match.start("org") + len(org), org)

    for match in _DEGREE.finditer(sentence):
        phrase = match.group("degree") + (f" in {match.group('field')}" if match.group("field") else "")
        core = match.group("field") or match.group("degree")
        if not (_supported(phrase, supported) or (match.group("field") and _supported(core, supported))):
            end = match.end("field") if match.group("field") else match.end("degree")
            add("degree", match.start("degree"), end, phrase)

    for match in _CERTIFICATION.finditer(sentence):
        name = match.group("name").strip()
        if not _supported(name, supported):
            add("certification", match.start("name"), match.start("name") + len(name), name)

    for match in _TITLE.finditer(sentence):
        title = match.group("title")
        if not _supported(title, supported) and (past or not _supported(title, context)):
            add("title", *match.span("title"), title)

    for match in _LEADERSHIP.finditer(sentence):
        verb_root = match.group("verb").lower()[:4]  # led/lead, mana(ge), supe(rvise)...
        if not (re.search(rf"\b{re.escape(verb_root)}", supported) and _word_in(match.group("noun"), supported)):
            add("leadership", *match.span(), match.group(0))

    for match in _OWNERSHIP.finditer(sentence):
        if not _supported(match.group(0), supported):
            add("ownership", *match.span(), match.group(0))

    for match in _RESULT.finditer(sentence):
        if not _digits_supported(match.group(0), supported):
            add("result", *match.span(), match.group(0))

    for match in _COUNT.finditer(sentence):
        token = match.group(0)
        number = token.split()[0]
        if number.lower() in _NUMBER_WORDS.split("|"):
            if not _supported(token, supported):
                add("count", *match.span(), token)
        elif not _YEAR.match(number) and not _digits_supported(number, supported):
            # "1 user" is not a result worth flagging; a unit after a
            # single digit still is ("5 teammates").
            add("count", *match.span(), token)

    for match in _BARE_NUMBER.finditer(sentence):
        token = match.group(0)
        if _YEAR.match(token.replace(",", "")) or _digits_supported(token, supported):
            continue
        add("count", *match.span(), token)

    for match in _YEAR_IN_TEXT.finditer(sentence):
        if not (_word_in(match.group(0), supported) or _word_in(match.group(0), context)):
            add("date", *match.span(), match.group(0))

    for match in _TECH_CLAIM.finditer(sentence):
        start = match.start("list")
        for token in _TECH_TOKEN.finditer(match.group("list")):
            word = token.group(0).rstrip(".")
            if word.lower() in _NOT_TECH or len(word) < 2:
                continue
            if not _word_in(word, supported):
                add("technology", start + token.start(), start + token.start() + len(word), word)

    # Last, so a more specific claim (an award "at the State Hackathon")
    # is reported as itself.
    for match in _AT_ORG.finditer(sentence):
        org = match.group("org").rstrip(".'-")
        if org and not _supported(org, supported) and (past or not _supported(org, context)):
            add("organization", match.start("org"), match.start("org") + len(org), org)

    return claims


_SECOND_PERSON = re.compile(r"\b(?:you|your|you've|you're|yours)\b", re.IGNORECASE)


def guard_personal_claims(text, supported_text, context_text="", second_person=False):
    """
    (text without unsupported personal claims, removed sentences).
    second_person: the text speaks TO the candidate ("Say you increased
    revenue by 20%"), as resume suggestions do.
    """
    if not isinstance(text, str) or not text.strip():
        return text, []

    supported = _norm(supported_text)
    context = _norm(context_text)
    removed = []
    parts = []
    previous_personal = False

    # Split after ! ? newline, and after a full stop that ends a sentence
    # (not inside 3.5 or Node.js). Joining the parts gives the text back.
    for sentence in _SENTENCE_BREAK.split(text):
        if not sentence:
            continue
        if not sentence.strip():
            parts.append(sentence)
            continue
        personal = (
            _is_personal(sentence)
            or (second_person and _SECOND_PERSON.search(sentence) is not None)
            or (previous_personal and _CONTINUES.search(sentence) is not None)
        )
        previous_personal = personal
        if personal:
            claims = _unsupported_claims(sentence, supported, context)
            if claims:
                kinds = []
                for kind, original in claims:
                    if kind not in kinds:
                        kinds.append(kind)
                removed.append({
                    "kind": kinds[0],
                    "kinds": kinds,
                    "original": claims[0][1],
                    "sentence": sentence.strip(),
                })
                # Keep a line break the removed sentence carried.
                if sentence.endswith("\n"):
                    parts.append("\n")
                continue
        parts.append(sentence)

    return _tidy("".join(parts)), removed


def _tidy(text):
    """No doubled spaces or blank-line runs left where sentences went."""
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def guard_lines(lines, supported_text, context_text="", second_person=False):
    """The guard for a list of short items (resume suggestions, answers)."""
    kept, removed = [], []
    for line in lines:
        text, gone = guard_personal_claims(line, supported_text, context_text, second_person)
        removed.extend(gone)
        if isinstance(text, str) and text.strip():
            kept.append(text)
    return kept, removed


def replacement_warning(removed):
    """One plain-language warning for the UI, or None."""
    if not removed:
        return None

    kinds = []
    for item in removed:
        for kind in item.get("kinds") or [item["kind"]]:
            label = CLAIM_LABELS.get(kind, "a claim")
            if label not in kinds:
                kinds.append(label)

    count = len(removed)
    sentences = [item["sentence"] for item in removed[:3]]
    shown = " ".join(f'"{_short(sentence)}"' for sentence in sentences)
    more = "" if count <= 3 else f" (and {count - 3} more)"
    what = ", ".join(kinds[:-1]) + (" or " if len(kinds) > 1 else "") + kinds[-1]

    return {
        "kind": "claim_removed",
        "removed": count,
        "sentences": [item["sentence"] for item in removed],
        "message": (
            f"{'This sentence was' if count == 1 else f'{count} sentences were'} removed because "
            f"{'it' if count == 1 else 'they'} claimed {what} that your resume and profile do not show: "
            f"{shown}{more}. If it is true, add it yourself in your own words."
        ),
    }


def _short(sentence, limit=140):
    sentence = sentence.strip()
    return sentence if len(sentence) <= limit else sentence[: limit - 1].rstrip() + "…"


# Bracketed placeholders an AI draft may contain ("[your real result]",
# "[Company Name]"). Finished documents must not keep them by accident.
_PLACEHOLDER = re.compile(r"\[(?=[^\]\n]*[A-Za-z])[^\[\]\n]{2,80}\]")


def unresolved_placeholders(text):
    """Bracketed placeholders still in a text, in order, without repeats."""
    if not isinstance(text, str):
        return []
    found = []
    for match in _PLACEHOLDER.finditer(text):
        # Markdown links "[text](url)" are not placeholders.
        if text[match.end(): match.end() + 1] == "(":
            continue
        if match.group(0) not in found:
            found.append(match.group(0))
    return found
