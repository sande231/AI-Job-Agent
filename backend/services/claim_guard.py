"""
Keep AI text from inventing personal achievements (Phase 2F.0).

AI suggestions are examples for the candidate to adapt. A sentence about
the candidate ("I ...", "my ...", "we ...", "our ...") may only state
facts that the candidate's own material supports: the resume text and
the confirmed profile facts ("supported text"). Anything else that
looks like a personal claim is replaced with a placeholder in square
brackets, which the candidate fills in themselves:

- results with numbers: percentages, money, multipliers ("3x"), counts
  with a unit ("12 users", "5 teammates") and other numbers of two or
  more digits,
- employers ("my internship at Contoso"),
- degrees ("my Master's degree"),
- certifications ("my AWS Certified Developer certification"),
- length of experience ("three years of experience"),
- awards ("I won first place at ...").

Technical facts are left alone: sentences that are not about the
candidate are never changed ("HAVING COUNT(*) > 1 finds duplicates",
"HTTP 404 means not found"), single digits are not results, years are
dates, and numbers inside code-like text are ignored. A value the
supported text contains is kept as it is.

guard_personal_claims(text, supported_text) returns
(text, replacements) where replacements are
{"kind", "original", "placeholder"}. Nothing here calls the AI.
"""

import re


PLACEHOLDERS = {
    "result": "[your real result]",
    "count": "[your real number]",
    "organization": "[organization]",
    "degree": "[your degree]",
    "certification": "[your certification]",
    "experience_length": "[how long you have done this]",
    "award": "[an award you actually received]",
}

_FIRST_PERSON = re.compile(r"\b(I|I'm|I've|I'd|I'll|me|my|mine|myself|we|we've|we're|our|ours|us)\b", re.IGNORECASE)

_NUMBER_WORDS = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|several|many"

_UNITS = (
    r"users?|customers?|clients?|people|students?|members?|teammates?|engineers?|developers?|"
    r"volunteers?|attendees?|participants?|downloads?|visitors?|subscribers?|followers?|"
    r"requests?|transactions?|records?|rows?|tickets?|bugs?|issues?|commits?|pull requests?|"
    r"lines of code|hours?|minutes?|seconds?|ms|milliseconds?|days?|weeks?|projects?|apps?|"
    r"stars?|points?|places?|schools?|teams?|countries|languages|endpoints?|tests?|"
    r"times|percent|percentage points?"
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

_EXPERIENCE_LENGTH = re.compile(
    rf"\b(?:\d+\+?|{_NUMBER_WORDS}|a few)\s+(?:years?|months?)\s+(?:of\s+)?(?:professional\s+|hands-on\s+|industry\s+|work\s+)?experience\b",
    re.IGNORECASE,
)
_EMPLOYER = re.compile(
    r"\b(?:internship|interned|intern|worked|working|work|job|role|position|employed|employment|joined|co-op)"
    r"\s+(?:as\s+an?\s+[A-Za-z ]{1,30}?\s+)?(?:at|for|with)\s+"
    r"(?P<org>(?!I\b)(?:[A-Z][\w&.'-]*)(?:\s+(?:(?!I\b)[A-Z][\w&.'-]*|of|and|&))*)"
)
# "... at Northwind" after any verb: a named place of work or study.
_AT_ORG = re.compile(
    r"(?<![A-Za-z])at\s+(?:the\s+)?"
    r"(?P<org>(?!I\b)[A-Z][\w&.'-]*(?:\s+(?:(?!I\b)[A-Z][\w&.'-]*|of|and|&))*)"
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

_SENTENCE_BREAK = re.compile(r"(?<=[!?\n])|(?<=\.)(?=\s|$)")
_CODE = re.compile(r"`[^`]*`|\b[A-Z_]{2,}\s*\([^)]*\)\s*(?:[<>=!]=?|=)\s*\d+")


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").replace(",", "")).strip().lower()


def _supported(value, supported):
    value = _norm(value)
    return bool(value) and value in supported


def _digits_supported(token, supported):
    digits = re.sub(r"[^\d.]", "", token).strip(".")
    return bool(digits) and digits in supported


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


def _replace_sentence(sentence, supported, replaced):
    code = _code_spans(sentence)
    edits = []  # (start, end, placeholder, kind, original)

    def add(match, kind, group=0):
        start, end = match.span(group)
        if _inside((start, end), code):
            return
        if any(not (end <= s or start >= e) for s, e, *_ in edits):
            return
        edits.append((start, end, PLACEHOLDERS[kind], kind, match.group(group)))

    for match in _EXPERIENCE_LENGTH.finditer(sentence):
        if not _supported(match.group(0), supported):
            add(match, "experience_length")

    def add_org(matches):
        for match in matches:
            org = match.group("org").rstrip(".'-")
            if org and not _supported(org, supported):
                start = match.start("org")
                span_end = start + len(org)
                if not any(not (span_end <= s or start >= e) for s, e, *_ in edits):
                    edits.append((start, span_end, PLACEHOLDERS["organization"], "organization", org))

    for match in _EMPLOYER.finditer(sentence):
        org = match.group("org").rstrip(".'-")
        if org and not _supported(org, supported):
            start = match.start("org")
            edits_match = re.match(re.escape(org), sentence[start:])
            if edits_match:
                span_end = start + len(org)
                if not any(not (span_end <= s or start >= e) for s, e, *_ in edits):
                    edits.append((start, span_end, PLACEHOLDERS["organization"], "organization", org))

    for match in _DEGREE.finditer(sentence):
        phrase = match.group("degree") + (f" in {match.group('field')}" if match.group("field") else "")
        core = match.group("field") or match.group("degree")
        if not (_supported(phrase, supported) or (match.group("field") and _supported(core, supported))):
            start = match.start("degree")
            end = match.end("field") if match.group("field") else match.end("degree")
            if not any(not (end <= s or start >= e) for s, e, *_ in edits):
                edits.append((start, end, PLACEHOLDERS["degree"], "degree", sentence[start:end]))

    for match in _CERTIFICATION.finditer(sentence):
        name = match.group("name").strip()
        if not _supported(name, supported):
            start = match.start("name")
            end = start + len(name)
            if not any(not (end <= s or start >= e) for s, e, *_ in edits):
                edits.append((start, end, PLACEHOLDERS["certification"], "certification", name))

    for match in _AWARD.finditer(sentence):
        award = match.group("award").strip()
        if award and not _supported(award, supported):
            start = match.start("award") + (len(match.group("award")) - len(match.group("award").lstrip()))
            end = start + len(award)
            if not any(not (end <= s or start >= e) for s, e, *_ in edits):
                edits.append((start, end, PLACEHOLDERS["award"], "award", award))

    for match in _RESULT.finditer(sentence):
        if not _digits_supported(match.group(0), supported):
            add(match, "result")

    for match in _COUNT.finditer(sentence):
        token = match.group(0)
        number = token.split()[0]
        if number.lower() in _NUMBER_WORDS.split("|"):
            if not _supported(token, supported):
                add(match, "count")
        elif not _YEAR.match(number) and not _digits_supported(number, supported):
            # "1 user" is not a result worth flagging; a unit after a
            # single digit still is ("5 teammates").
            add(match, "count")

    for match in _BARE_NUMBER.finditer(sentence):
        token = match.group(0)
        if _YEAR.match(token.replace(",", "")) or _digits_supported(token, supported):
            continue
        add(match, "count")

    # Last, so a more specific claim (an award "at the State Hackathon")
    # keeps its own placeholder.
    add_org(_AT_ORG.finditer(sentence))

    if not edits:
        return sentence

    result = sentence
    for start, end, placeholder, kind, original in sorted(edits, reverse=True):
        result = result[:start] + placeholder + result[end:]

    for start, end, placeholder, kind, original in sorted(edits):
        replaced.append({"kind": kind, "original": original.strip(), "placeholder": placeholder})

    return result


def guard_personal_claims(text, supported_text):
    """(text with unsupported personal claims replaced, replacements)."""
    if not isinstance(text, str) or not text.strip():
        return text, []

    supported = _norm(supported_text)
    replaced = []
    parts = []

    # Split after ! ? newline, and after a full stop that ends a sentence
    # (not inside 3.5 or Node.js). Joining the parts gives the text back.
    for sentence in _SENTENCE_BREAK.split(text):
        if sentence and _is_personal(sentence):
            sentence = _replace_sentence(sentence, supported, replaced)
        parts.append(sentence)

    return "".join(parts), _dedupe(replaced)


def _dedupe(items):
    seen = set()
    result = []
    for item in items:
        key = (item["kind"], item["original"].lower())
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def replacement_warning(replacements):
    """One plain-language warning for the UI, or None."""
    if not replacements:
        return None

    originals = ", ".join(f'"{item["original"]}"' for item in replacements[:4])
    more = "" if len(replacements) <= 4 else f" and {len(replacements) - 4} more"

    return {
        "kind": "claim_replaced",
        "message": (
            f"The AI wrote {originals}{more}, which your resume and profile do not support, "
            "so it was replaced with a placeholder in square brackets. Fill in your real "
            "details or remove that part."
        ),
    }
