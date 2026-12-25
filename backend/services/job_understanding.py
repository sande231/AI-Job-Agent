"""
What a job posting says, read from its own text (Phase 3C.1).

understand_posting(title, description, search_details=None, location=None)
is a pure function: no AI, no network, nothing stored. It extends the
Phase 3C reader (services/job_requirements.py), which calls it.

Every fact carries evidence:
    {"quote", "start", "end", "section", "rule"}
- quote is the posting's own words, exactly: posting_text(description)
  ["text"][start:end] == quote. Nothing is reworded, joined or shortened
  inside a quote. The heading a line sits under is given separately
  ("section"), never put inside the quote.
- rule names the rule that produced the fact.

What it reads:
- skill_classes: each catalog skill the posting names, in one class:
  required > preferred > responsibility (a technology used in the duties)
  > company (what the employer uses) > informational (named without
  requirement wording); not_required ("No Kubernetes experience is
  necessary"). The strongest class wins; a skill that is both required
  and explicitly not required is reported as a conflict.
- groups: "any" (Python or Java), "at_least" (two of ...), "all" (Python
  and either React or Angular), "ambiguous" (the logic cannot be read
  safely) and "alternative" qualifications (a degree or equivalent
  experience). Skills inside a group are not separate missing
  requirements.
- experience, education, graduation_window, employment_types, location
  (arrangements, restrictions, office days, relocation, travel),
  compensation (every pay statement as written, never converted),
  eligibility (what the POSTING says - never anything about a person),
  conflicts and ignored text.

Unknown means unknown: a fact the posting does not state is None / [] /
"not_stated". Wording the rules do not recognise stays unknown rather
than guessed. Rules read common English phrasings; they are listed in
docs/PHASE3C1_JOB_UNDERSTANDING.md.
"""

import bisect
import html
import re
import threading

from services import experience_reader, pay_reader, qualification_reader
from services.posting_checks import INSTRUCTION_PATTERNS
from services.skill_catalog import skill_mentions

# Reported with every reading, so a result can be traced to the rules that
# produced it.
#   3c1.1  b97f520  first Phase 3C.1 rules.
#   3c1.2           later fixes (from c6bc58d), ruled-out remote, per-fact
#                   location evidence, group headings.
#   4c.1            Phase 4C: pay as stated only (no USD from "$", no period
#                   from the size of an amount).
#   4d1.1           Phase 4D.1: whose money an amount is (services/pay_reader.py):
#                   pay for this opening, supplementary compensation kept
#                   apart, and amounts that are not this job's pay.
#   4d1.2           Phase 4D.1, after the held-out run: "senior engineers on
#                   this team earn ..." is another role's pay (pay_reader.py).
#   4d2.1           Phase 4D.2: whose level and whose years
#                   (services/experience_reader.py). The level comes from the
#                   title, then from statements about the opening only (never
#                   from other people, reporting lines, future roles or
#                   academic standing). Other people's and the organisation's
#                   years are not the applicant's. Preferred years and "no
#                   experience required" are kept as their own facts.
# - 4d21.1: Phase 4D.2.1 (docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md):
#                   degree-or-experience alternatives with a degree of no
#                   level, substitution ("in lieu of a degree"), combined
#                   paths, cumulative tails and unclear wording; "a year of"
#                   is one year; a student position is said as such.
# - 4d21.2: Phase 4D.2.2: qualification statements read by
#                   services/qualification_reader.py (nested paths,
#                   substitution, conditions, questions, lists, a
#                   conservative fallback); wider preferred and
#                   no-experience cue families; training alone never
#                   waives stated years
#                   (docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md).
#   4d21.5: Phase 4D FINAL (qualification safety containment, safeguards A-E:
#                   an alternative keeps its degree's level and field; a degree
#                   that cannot be read needs confirmation; degree and years
#                   with no clear relation are unresolved; descriptive years
#                   are not required; docs/PHASE4D_FINAL_CONTAINMENT.md).
RULES_VERSION = "4d21.5"

# Longer descriptions are read up to this many characters of text; the
# result says so ("truncated"). Real postings are far shorter.
MAX_TEXT_CHARS = 60_000
MAX_INPUT_CHARS = 400_000

SKILL_CLASSES = ("required", "preferred", "responsibility", "company", "not_required", "informational")
_STRENGTH = {"required": 0, "preferred": 1, "responsibility": 2, "company": 3, "informational": 4}


# ================================================================= text

_LIST_ITEM = re.compile(r"<\s*li\b[^>]{0,200}>", re.IGNORECASE)
_BLOCK = re.compile(
    r"<\s*/?\s*(?:br|p|div|h[1-6]|ul|ol|li|tr|table|section|article|header|footer|hr)\b[^>]{0,200}>",
    re.IGNORECASE,
)
_TAG = re.compile(r"<[^>]{0,200}>")


def posting_text(description):
    """
    {"text", "truncated"}: the description as plain text, one line per
    paragraph, heading or list item (HTML list items become "- " lines).
    Evidence offsets refer to this text.
    """
    raw = description or ""
    truncated = len(raw) > MAX_INPUT_CHARS
    raw = raw[:MAX_INPUT_CHARS]
    if "<" in raw:
        raw = _LIST_ITEM.sub("\n- ", raw)
        raw = _BLOCK.sub("\n", raw)
        raw = _TAG.sub(" ", raw)
    raw = html.unescape(raw)
    lines = [" ".join(line.split()) for line in raw.splitlines()]
    text = "\n".join(line for line in lines if line)
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS]
        truncated = True
    return {"text": text, "truncated": truncated}


# ================================================================= structure

_BULLET = re.compile(r"(?:[-*•·\u2022]|\d{1,2}[.)])\s+")

_HEADINGS = {
    "required": (
        r"(?:minimum |basic |required |key )?qualifications|requirements?|required(?: skills)?|"
        r"what you(?:'ll| will) need|what we(?:'re| are) looking for|you (?:have|bring|need)|must[- ]haves?|"
        r"who you are|skills(?: and experience)?|what you bring|the basics|essentials?|"
        r"you should have|about you|your background"
    ),
    "preferred": (
        r"preferred(?: qualifications| skills)?|nice[- ]to[- ]haves?|bonus(?: points)?|pluses|extra credit|"
        r"good to have|desired(?: qualifications| skills)?|desirable|ideally|even better if(?: you have)?"
    ),
    "responsibility": (
        r"(?:key |your |main )?responsibilities|what you(?:'ll| will) do|what you(?:'ll| will) be doing|"
        r"duties|day[- ]to[- ]day|in this role|about the role|the role|your role|role overview"
    ),
    "company": r"about us|who we are|about the company|our company|company overview|our story|about [A-Z][\w&.' -]{1,40}",
    "benefits": r"benefits|perks|what we offer|why join us|compensation and benefits",
    "keywords": r"tags|keywords|search terms|search tags|seo",
}
_HEADING_RES = [
    (kind, re.compile(r"^(?:" + pattern + r")\s*(?::|$)", 0 if kind == "company" else re.IGNORECASE))
    for kind, pattern in _HEADINGS.items()
]
_COMPANY_ABOUT = re.compile(r"^about (?:us|the company)\b", re.IGNORECASE)


class Line:
    __slots__ = ("start", "end", "body_start", "bullet", "section", "label", "label_start")

    def __init__(self, start, end, body_start, bullet, section, label, label_start=None):
        self.start, self.end, self.body_start = start, end, body_start
        self.bullet, self.section, self.label = bullet, section, label
        # Where a label on the same line starts ("Required: Python"), so a
        # quote can include it: it is the posting's own text.
        self.label_start = label_start


def _heading(body):
    """(kind, label end) if the line starts with a known heading or label."""
    for kind, pattern in _HEADING_RES:
        match = pattern.match(body)
        if match:
            if kind == "company" and body.lower().startswith(("about you", "about the role")):
                continue
            return kind, match.end()
    return None, 0


def _lines(text):
    """
    [Line] with the section each line belongs to. A heading line on its own
    sets the section for the lines under it; a label with text after it
    ("Preferred: Go") applies to that line only. After a bulleted list,
    the first line that is not a bullet ends the section; a section of
    prose lasts at most three lines.
    """
    result = []
    section, label, bullets_seen, prose_left = None, "", False, 0
    offset = 0

    for raw in text.split("\n"):
        start, end = offset, offset + len(raw)
        offset = end + 1
        bullet = _BULLET.match(raw)
        body_start = start + (bullet.end() if bullet else 0)
        body = text[body_start:end]
        kind, label_end = _heading(body)
        rest = body[label_end:].strip() if kind else ""
        short = len(body.split()) <= 8 and not body.rstrip().endswith((".", "!", "?"))

        if kind and not rest and (short or body.rstrip().endswith(":")):
            section, label, bullets_seen, prose_left = kind, body.strip().rstrip(":"), False, 3
            result.append(Line(start, end, end, bool(bullet), "heading", label))
            continue
        if kind and rest:
            # "Requirements: Python" - the label covers this line only.
            rest_start = body_start + label_end + (len(body[label_end:]) - len(body[label_end:].lstrip()))
            result.append(Line(start, end, rest_start, bool(bullet), kind, body[:label_end].strip().rstrip(":"), body_start))
            if not bullet:
                section = None
            continue
        if not kind and short and body.rstrip().endswith(":") and len(body.split()) <= 6:
            # An unknown heading ("Location:") ends the current section.
            section, label = None, ""
            result.append(Line(start, end, end, bool(bullet), "heading", body.strip().rstrip(":")))
            continue

        if section:
            if bullet:
                bullets_seen = True
            elif bullets_seen or prose_left <= 0:
                section, label = None, ""
            else:
                prose_left -= 1
        result.append(Line(start, end, body_start, bool(bullet), section, label if section else ""))

    return result


_SENTENCE_END = re.compile(
    r"(?<=[.!?])(?<![A-Z]\.[A-Z]\.)(?<!\b[A-Za-z]\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bvs\.)\s+(?=[A-Z0-9\"'(•*-])"
)


def _sentences(text, line):
    """[(start, end)] of the sentences in a line's body."""
    spans = []
    begin = line.body_start
    body = text[begin:line.end]
    cut = 0
    for match in _SENTENCE_END.finditer(body):
        spans.append((begin + cut, begin + match.start()))
        cut = match.end()
    spans.append((begin + cut, line.end))
    return [(s, e) for s, e in spans if text[s:e].strip()]


# A clause boundary: ";", "but", "while", "whereas", or "and" followed by a
# new subject with its own verb ("Python is required and Java is
# preferred").
_CLAUSE_BOUNDARY = re.compile(
    r"\s*;\s*"
    r"|,?\s+(?:but|while|whereas|however)\s+"
    r"|,?\s+and\s+(?=(?:[\w.+#/-]+\s+){1,3}(?:is|are|would be|will be)\b(?!\s+(?:a\s+)?(?:required|preferred)\s+(?:skill|qualification)))"
    r"|,\s+and\s+(?=[A-Z])",
)


# Phase 4D.2.3 (performance): the readers split the same sentences of a posting into clauses again and again; the
# spans of the text being read are kept, per thread (requests may be read side by side), and a different text starts
# afresh.
_CLAUSE_MEMO = threading.local()


def _clauses(text, start, end):
    memo = _CLAUSE_MEMO
    if getattr(memo, "text", None) is not text:
        memo.text, memo.spans = text, {}
    found = memo.spans.get((start, end))
    if found is None:
        found = memo.spans[(start, end)] = _split_clauses(text, start, end)
    return list(found)


def _split_clauses(text, start, end):
    spans = []
    cut = start
    for match in _CLAUSE_BOUNDARY.finditer(text, start, end):
        if match.start() > cut:
            spans.append((cut, match.start()))
        cut = match.end()
    if cut < end:
        spans.append((cut, end))
    return spans


def _evidence(text, start, end, section, rule, label=""):
    # Trim spaces and a separator left by a clause split: the quote stays
    # an exact slice of the text.
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1] in " \t;,":
        end -= 1
    item = {"quote": text[start:end], "start": start, "end": end, "section": section, "rule": rule}
    if label:
        item["heading"] = label
    return item


def _ev(text, start, end, line, rule):
    """Evidence for part of a line; a label on the same line is kept in the quote."""
    if line.label_start is not None and start == line.body_start:
        return _evidence(text, line.label_start, end, line.section or "", rule)
    return _evidence(text, start, end, line.section or "", rule, line.label)


# ================================================================= skills

_PREFERRED_CUE = re.compile(
    r"\b(?:a plus|is a plus|preferred|nice[- ]to[- ]haves?|a bonus|bonus|extra credit|helpful|ideally|desired|"
    r"desirable|an asset|is an asset|would be great|even better|good to have|optional|appreciated|"
    r"an advantage|advantageous|beneficial|welcome to have|"
    # Phase 4D.2.2 (rules 4d21.2): "Bonus points for", "We'd love to see", "a strong plus".
    r"bonus points|(?:would|we'd|we would) love|love to see|a (?:strong|big|huge|real|definite) plus|strong plus)\b",
    re.IGNORECASE,
)
# Phase 4D.2.3 (rules 4d21.3, R1): soft modality makes years preferred: a hypothetical ("if you have",
# "should you have"), a benefit to the applicant ("will stand out", "sets you apart", "gives you an edge", "a leg up",
# "extra consideration", "an asset") or the employer's wish ("we'd be thrilled if", "we'd value", "would be nice").
_SOFT_CUE = re.compile(
    # Phase 4D.2.4 (F1, re-phrased): "if you brought", "if you offered"; "we'd be overjoyed".
    r"\b(?:if|should)\s+you(?:'ve|\s+have|\s+had|\s+happen to have|\s+bring|\s+brought|\s+possess|\s+come with|\s+came with|"
    r"\s+offer|\s+offered)\b"
    r"(?!\s+(?:no|not|never|any|none)\b)"
    r"|\b(?:stands?|standing)\s+out\b|\bsets? (?:you|candidates|applicants) apart\b"
    r"|\b(?:gives?|giving|get|gets) (?:you )?(?:an? )?(?:edge|head start|leg up)\b|\ba leg up\b|\bputs? you ahead\b"
    r"|\bextra consideration\b|\bprioriti[sz]ed\b|\b(?:a |an )?(?:real |great |big |huge |definite )?asset\b"
    r"|\b(?:a |an )(?:real |great |big |huge |definite |clear )?advantage\b"
    r"|\bwe(?:'d| would)\s+(?:also\s+|really\s+|particularly\s+|especially\s+)?(?:value|welcome|appreciate|like to see|"
    r"be (?:so |really |very )?(?:thrilled|delighted|happy|glad|excited|pleased|overjoyed))\b"
    r"|\b(?:we're|we are)\s+(?:so\s+|really\s+|always\s+)?(?:thrilled|delighted|happy|glad|excited|keen|pleased|overjoyed)\b"
    r"|\bwould be (?:nice|great|wonderful|ideal|lovely|helpful|welcome)\b|\bideal(?:ly)?\b|\bwouldn't hurt\b",
    re.IGNORECASE,
)
_REQUIRED_CUE = re.compile(
    r"\b(?:required|requires?|requirement|must|mandatory|essential|needed|need|necessary|you(?:'ll)? need)\b",
    re.IGNORECASE,
)
# Phase 4D.2.3 (R1): years are required only with positive evidence: a required section, an obligation in the
# clause (or in the sentence, with no soft cue), or the clause is the requirement ("3+ years of ...",
# "Experience: 3 years"). Other years are unconfirmed: shown as needing confirmation, never required, never a gap.
_YEARS_OBLIGATION = re.compile(
    r"\b(?:must|required|requires?|requirements?|mandatory|essential|necessary|needs?|needed|minimum|min\.|at least|"
    r"no (?:fewer|less) than|should (?:have|bring|possess|hold)|(?:are|is) expected to (?:have|bring)|expected to have|"
    r"(?:will|'ll) (?:have|need|bring|possess)|only (?:applicants|candidates|those|people)|"
    r"you(?:'ve| have| bring| possess| hold| come with)|we require|"
    r"(?:look(?:ing)? for|seek(?:ing)?|searching for|hir(?:e|es|ing)|recruit(?:s|ing)?|want)\b[^.;]{0,60}?\b(?:with|and))\b",
    re.IGNORECASE,
)
_YEARS_FIRST = re.compile(
    r"^\W*(?:(?:in addition|additionally|also|plus|and)\s*,?\s*)?(?:(?:an?\s+)?(?:proven|demonstrated|documented|established)\s+)?"
    r"(?:(?:at least|minimum(?: of)?|a minimum(?: of)?|min\.?|over|more than|between)\s+)?"
    r"(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty|eighteen)\s*(?:\(\d{1,2}\)\s*)?\+?\s*"
    r"(?:(?:-|to|or|and)\s*\w+\s*\+?\s*)?(?:full[- ]time\s+)?-?(?:years?|yrs?|months?)\b", re.IGNORECASE)
# Years joined to another requirement item by a list word: "SQL or Python, plus three years", "a BS degree combined
# with 2 years", "Associate degree; also 3 years".
_JOINED_BEFORE = re.compile(
    r"(?:^|[,;]|\b(?:plus|and|as well as|along with|combined with|coupled with|together with|in addition to|alongside|"
    r"on top of)\b)\s*,?\s*(?:also\s*,?\s*)?(?:at least\s+|a minimum of\s+|no fewer than\s+)?$", re.IGNORECASE)
_LABEL_FIRST = re.compile(r"^\W*(?:prior |previous |relevant |work |professional )?experience\s*(?::|-\s)", re.IGNORECASE)


_DEGREE_FIRST = re.compile(r"^\W*(?:(?:an?|the|both|either)\s+)?(?:(?:completed|earned|relevant|accredited|university|college|"
                           r"four-year|two-year|technical|engineering|formal)\s+)*$", re.IGNORECASE)


# Phase 4D FINAL (E): years that are the subject of a predicate of their own ("Two years of survey crew work is welcome",
# "Three years of ... would strengthen your application") describe; with no requirement verb in the clause they are
# not required, whatever the heading or the word order. Not after a comma or a relative word ("3 years of experience in
# a role that is customer-facing", "3+ years of SQL, and you can ...").
_DESCRIPTIVE_AFTER = re.compile(r"^[^,;:.()]*?\b(?:is|are|was|were|would|will|may|might|can|could|shall)\b", re.IGNORECASE)
_NOT_THE_SUBJECT = re.compile(r"\b(?:that|which|who|whom|whose|where|when|while|if|and|or|but)\b", re.IGNORECASE)


def _descriptive_years(clause, at):
    match = _DESCRIPTIVE_AFTER.match(clause[at:])
    return bool(match) and not _NOT_THE_SUBJECT.search(match.group(0)) and not _YEARS_OBLIGATION.search(clause)


def _years_required(clause, sentence, line, at=0):
    """True when the posting asks the applicant for these years (R1); at: where the years start in the clause."""
    if _descriptive_years(clause, at):
        return False
    if line.section == "required" or _YEARS_FIRST.match(clause) or _LABEL_FIRST.match(clause):
        return True
    before = clause[:at]
    if at and _JOINED_BEFORE.search(before) and re.search(r"\b(?:and|plus|with|also|as well as|along|in addition|alongside|"
                                                         r"on top of)\b|[,;]", before[-25:], re.IGNORECASE) \
            and not _SOFT_CUE.search(sentence) and not _PREFERRED_CUE.search(sentence):
        return True
    # A clause that opens with the degree is the requirement itself ("A degree in Finance as well as four years ...",
    # "Bachelor's degree in Accounting combined with six years ...").
    level, match = qualification_reader.degree_in(clause)
    if level and _DEGREE_FIRST.match(clause[:match.start()]):
        return True
    if _YEARS_OBLIGATION.search(clause) and not _NOT_NEEDED_AFTER.search(clause):
        return True
    return bool(_YEARS_OBLIGATION.search(sentence) and not _SOFT_CUE.search(sentence) and not _PREFERRED_CUE.search(sentence)
                and not _NOT_NEEDED_AFTER.search(sentence))


_QUALIFICATION_START = re.compile(
    r"^\s*(?:(?:you have |you bring |a |an )?(?:hands-on |strong |proven |solid |working |professional |advanced |"
    r"expert |deep |excellent |good |demonstrated |prior )?(?:experience|proficiency|proficient|familiarity|familiar|"
    r"knowledge|understanding|expertise|fluency|skills?|background)\b"
    r"|(?:strong|solid|advanced|expert|excellent|proficient|comfortable|fluent)\b"
    r"|\d{1,2}\s*\+?\s*(?:years?|yrs?)\b|(?:at least|minimum(?: of)?)\s+\w+\s+(?:years?|yrs?)\b)",
    re.IGNORECASE,
)
_NEGATION = re.compile(
    r"\b(?:no|not|don't|do not|does not|doesn't|won't|will not|never|without)\b", re.IGNORECASE,
)
_NOT_NEEDED_AFTER = re.compile(
    r"\b(?:is|are)\s+not\s+(?:required|necessary|needed|mandatory|expected)\b|\bnot\s+(?:required|necessary|needed)\b",
    re.IGNORECASE,
)
_LEARNING = re.compile(
    r"\byou(?:'ll| will)?\s+(?:also\s+)?learn\b|\bwe(?:'ll| will)\s+(?:teach|train)\b|\btraining\s+(?:in|on)\b|"
    r"\blearn\b[^.]{0,40}\bon the job\b",
    re.IGNORECASE,
)
_DUTY = re.compile(
    r"^\s*(?:(?:in this role,?\s+)?you(?:'ll| will)(?:\s+also)?\b|(?:responsibilities|duties)\s+(?:include|are)\b|"
    # "Our co-op students work on ...", "Interns will build ..."
    r"(?:our |the )?(?:[\w-]+ ){0,2}(?:students?|interns?|apprentices?|co-?ops?|hires?|trainees?)\s+(?:will\s+)?"
    r"(?:work|build|use|develop|write|support|help)\b|"
    r"(?:build|design|develop|maintain|implement|write|use|help|support|run|create|ship|deploy|serve|tune|harden|"
    r"train|fine-tune|clean|own|document|track|automate|monitor|triage|configure|process|reconcile|resolve|manage|"
    r"analy[sz]e|teach|rotate|gather|log|answer|work|review|model|transform|load|query|test|prepare|plan|lead|"
    r"coordinate|operate|administer|integrate|migrate|optimi[sz]e|collaborate|partner|contribute|assist|perform)\b)",
    re.IGNORECASE,
)
_COMPANY_CUE = re.compile(
    r"\bour\s+(?:[\w-]+\s+){0,2}(?:stack|platform|frontend|backend|infrastructure|codebase|systems?|products?|"
    r"apps?|services?)\b[^.;]{0,40}?\b(?:is|are|includes?|runs?|uses?|built|written)\b"
    r"|\bwe\s+(?:use|run|deploy|rely on|build on|are built on)\b"
    r"|\bstack\s+(?:also\s+)?includes?\b",
    re.IGNORECASE,
)


def _clause_class(clause, section, at_line_start):
    """The class this clause gives the skills it names, before negation."""
    if _PREFERRED_CUE.search(clause):
        return "preferred", "preferred_wording"
    if section in ("required", "preferred"):
        return section, f"{section}_section"
    if _REQUIRED_CUE.search(clause) and not _NOT_NEEDED_AFTER.search(clause):
        return "required", "required_wording"
    if _LEARNING.search(clause):
        return "informational", "taught_on_the_job"
    if section in ("responsibility",):
        return "responsibility", "responsibility_section"
    if section == "company" or _COMPANY_CUE.search(clause):
        return "company", "company_wording" if section != "company" else "company_section"
    if section == "benefits":
        return "informational", "benefits_section"
    if _DUTY.search(clause) and at_line_start is not None:
        return "responsibility", "duty_wording"
    if _QUALIFICATION_START.search(clause):
        return "required", "qualification_wording"
    return "informational", "named_without_requirement_wording"


def _negated(text, clause_start, clause_end, mention):
    """True if the clause says the skill is not needed."""
    before = text[clause_start:mention["start"]]
    after = text[mention["end"]:clause_end]
    if _NOT_NEEDED_AFTER.search(after):
        return True
    negation = None
    for negation in _NEGATION.finditer(before):
        pass
    return negation is not None and not re.search(r"\b(?:but|however)\b", before[negation.end():], re.IGNORECASE)


_KEYWORD_SHARE = 0.7


def _keyword_line(text, line, mentions):
    """A bare run of 5 or more skill names with hardly any other words."""
    if len(mentions) < 5:
        return False
    body = text[line.body_start:line.end]
    words = re.findall(r"[A-Za-z][\w.+#-]*", body)
    skill_words = sum(len(m["text"].split()) for m in mentions)
    return skill_words >= _KEYWORD_SHARE * max(1, len(words)) and "," not in body


# ================================================================= groups

_AT_LEAST = re.compile(
    r"\b(?:at least|a minimum of|minimum of)\s+(\w+)\s+of\b|\b(\w+)\s+or more of\b", re.IGNORECASE
)
_ANY_PREFIX = re.compile(r"\b(?:(?:any\s+)?one of|any of|either)\s*:?\s*$", re.IGNORECASE)
_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "eighteen": 18,
}
_CONNECTOR = re.compile(
    r"^\s*(?:(,)\s*(?:(and|or|plus)\s+)?(either\s+)?|(and|or|plus)\s+(either\s+)?|(/))\s*$", re.IGNORECASE
)


def _number(token):
    token = (token or "").lower()
    if token.isdigit():
        return int(token)
    return _NUMBER_WORDS.get(token)


def _connector(between):
    """("," | "and" | "or" | ", and" | ", or" | "and either" ..., either?) or None."""
    match = _CONNECTOR.match(between)
    if not match:
        return None
    comma, word1, either1, word2, either2, slash = match.groups()
    if slash:
        return None
    word = (word1 or word2 or "").lower()
    if word == "plus":
        word = "and"
    either = bool(either1 or either2)
    if comma and word:
        return f", {word}", either
    if comma:
        return ",", either
    return word, either


def _groups_in_clause(text, start, end, mentions, cls, line):
    """Logic between the skills of one requirement clause."""
    if cls not in ("required", "preferred") or len(mentions) < 2:
        return []
    groups = []
    evidence = _ev(text, start, end, line, "skill_logic")

    # "at least two of Python, Java and C++"
    prefix = text[start:mentions[0]["start"]]
    at_least = _AT_LEAST.search(prefix)
    if at_least:
        count = _number(at_least.group(1) or at_least.group(2))
        if count and count < len(mentions):
            return [{"type": "at_least", "min": count, "items": [m["skill"] for m in mentions], "class": cls,
                     "evidence": evidence}]

    # Runs of skills joined by connectors.
    runs, current, joins = [], [mentions[0]], []
    for previous, mention in zip(mentions, mentions[1:]):
        join = _connector(text[previous["end"]:mention["start"]])
        if join is None:
            runs.append((current, joins))
            current, joins = [mention], []
        else:
            current.append(mention)
            joins.append(join)
    runs.append((current, joins))

    for run, joins in runs:
        if len(run) < 2:
            continue
        words = [word for word, _ in joins]
        if "or" not in " ".join(words):
            continue
        # "Python and either React or Angular" / "SQL plus either Python or R"
        either_at = next((i for i, (_, either) in enumerate(joins) if either), None)
        if either_at is not None and all("or" in w or w == "," for w in words[either_at + 1:]):
            head = [m["skill"] for m in run[:either_at + 1]]
            tail = [m["skill"] for m in run[either_at + 1:]]
            if len(tail) >= 2 and all(w in ("and", ", and", ",") for w in words[:either_at + 1]):
                groups.append({"type": "all", "items": head + [{"type": "any", "items": tail, "class": cls}],
                               "class": cls, "evidence": evidence})
                continue
        # Split where an or-list ends: ", and" or a comma after an "or".
        segments, segment, seen_or = [], [run[0]], False
        boundaries = []
        for mention, word in zip(run[1:], words):
            if word == ", and" or (word == "," and seen_or):
                segments.append((segment, boundaries))
                segment, boundaries, seen_or = [mention], [], False
                continue
            segment.append(mention)
            boundaries.append(word)
            seen_or = seen_or or "or" in word
        segments.append((segment, boundaries))
        for segment, boundaries in segments:
            if len(segment) < 2 or not any("or" in w for w in boundaries):
                continue
            names = [m["skill"] for m in segment]
            if any("and" in w for w in boundaries):
                groups.append({"type": "ambiguous", "items": names, "class": cls, "evidence": evidence})
            else:
                groups.append({"type": "any", "items": names, "class": cls, "evidence": evidence})
    return groups


# ================================================================= experience

_NUM = (
    r"(\d{1,2}(?:\.\d)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|eighteen)"
)
# (Phase 4D.2.2: the years themselves are read by services/qualification_reader.years_in.)
_INCLUDING = re.compile(r"\bincluding\s+" + _NUM + r"\s*\+?\s*(years?|yrs?|months?)\s+(?:of\s+|in\s+)?([a-z][a-z ]{2,40}?)(?=[.;,]|$)", re.IGNORECASE)
# (Phase 3C.1-4D.1 read the level from the first of these words in the title or
# in ANY sentence; Phase 4D.2 reads it in services/experience_reader.py.)
# Phase 4D.2.3 (R2): a requirement word negated around the experience noun ("You do not need any prior experience",
# "Experience is not a requirement", "isn't necessary", "No background in sales? No problem.", "Experience: none needed").
_EXP_NOUN = r"(?:experience|background|track record)"
_NEGATED_EXPERIENCE = (
    r"\b(?:do|does|will|would)(?:\s+not|n't)\s+(?:need|require|ask for|expect)\b[^.;?]{0,40}\b" + _EXP_NOUN + r"\b"
    r"|\bwon't need\b[^.;?]{0,30}\b" + _EXP_NOUN + r"\b"
    r"|\b" + _EXP_NOUN + r"\b[^.;?]{0,40}?\b(?:is|are)(?:\s+not|n't)\s+(?:a\s+)?(?:requirement|required|necessary|needed|"
    r"essential|expected|mandatory|a must)\b"
    r"|\b" + _EXP_NOUN + r"\s*:\s*(?:none|not)\s+(?:needed|required|necessary)\b"
    r"|\bno (?:prior |previous |relevant )?background\b[^.;?]{0,40}\b(?:needed|required|necessary)\b"
    r"|\b(?:no|never|without)\b[^.?]{0,60}?\b(?:experience|background|worked)\b[^.?]{0,40}\?\s*(?:no problem|"
    r"that's (?:fine|ok(?:ay)?)|not needed|no worries|not a problem|not required)\b"
    r"|\b(?:prior |previous )?experience\s*\?\s*(?:not needed|not required|none needed|no need)\b"
    r"|\bnice[- ]to[- ]have,?\s+not a (?:must|requirement)\b"
)
_NO_EXPERIENCE = re.compile(
    r"\bno (?:prior |previous |professional |relevant )?(?:[\w-]+ )?experience (?:is )?(?:necessary|needed|required)\b"
    r"|\bno experience necessary\b|\bno prior experience\b"
    r"|\bexperience\b[^.;]{0,40}\bnot (?:required|necessary|needed)\b"
    r"|\bwe (?:will )?provide (?:full )?training\b"
    # Phase 4D.2.2: "Training is provided.", "Previous experience is optional." (never removes stated required years).
    r"|\btraining (?:is )?provided\b|\bexperience (?:is )?optional\b|\bzero (?:prior |previous )?experience\b"
    r"|" + _NEGATED_EXPERIENCE + r"|\b(?:newcomers|beginners|career changers|people new to)\b[^.;]{0,40}\b(?:welcome|encouraged)\b",
    re.IGNORECASE,
)
# "No experience required" as the posting states it (an offer of training alone is not that statement).
_NO_EXPERIENCE_STATED = re.compile(
    r"\bno (?:prior |previous |professional |relevant )?(?:[\w-]+ )?experience (?:is )?(?:necessary|needed|required)\b"
    r"|\bno experience necessary\b|\bno prior experience\b"
    r"|\bexperience\b[^.;]{0,40}\bnot (?:required|necessary|needed)\b|" + _NEGATED_EXPERIENCE + r"",
    re.IGNORECASE,
)
_HELPS = re.compile(r"\b(?:helps|would help|will help)\b(?!\s+(?:you|our|the|us|them|customers|clients|students))", re.IGNORECASE)
_INTERNSHIP_EXPERIENCE = re.compile(r"\binternship(?:s| or co-?op| experience)\b|\bprior internships?\b", re.IGNORECASE)


def _years_value(token, unit):
    number = _number(token)
    if number is None:
        try:
            number = float(token)
        except (TypeError, ValueError):
            return None
    if unit.lower().startswith("month"):
        return round(number / 12, 2)
    return number


# ================================================================= education

# Phase 4D.2.2 (G8): "Bachelor of ...", "MBA", "BS"/"MS" before "and" or "or", "a two-year degree"
# (services/qualification_reader.py).
_DEGREE_PATTERNS = qualification_reader.DEGREE_PATTERNS
_LEVEL_ORDER = {"any": -1, "associate": 0, "bachelor": 1, "master": 2, "phd": 3}
_DEGREE_NOT_REQUIRED = re.compile(
    r"\bno degree (?:is )?(?:required|needed|necessary)\b|\b(?:do|does) not require a degree\b|\bdegree (?:is )?not required\b",
    re.IGNORECASE,
)
_EQUIVALENT = re.compile(r"\bor (?:equivalent|comparable)(?: practical| professional| work| relevant)? experience\b", re.IGNORECASE)
_PURSUING = re.compile(
    r"\bcurrently (?:pursuing|enrolled)\b|\bpursuing\b|\benrolled in\b|\b(?:phd|master'?s|undergraduate) students?\b|"
    r"\bstudents? graduating\b|\bworking toward\b|\bcurrently enrolled\b",
    re.IGNORECASE,
)
_COMPLETED = re.compile(r"\bcompleted\b|\byou hold\b|\bhold(?:s|ing)? an? \b|\bhave (?:earned|completed)\b"
                        # Phase 4D.2.3 (R8)
                        r"|\b(?:finished|earned|conferred)\b(?=[^.;]{0,30}\b(?:degree|bachelor|master|associate|doctorate|ph\.?d|b\.?s|b\.?a|m\.?s)\b)"
                        r"|\b(?:degree|bachelor'?s|master'?s|associate'?s)\b[^.;]{0,40}\b(?:finished|earned|conferred|completed)\b"
                        r"|\bhave graduated\b", re.IGNORECASE)
_GPA = re.compile(
    r"\bGPA(?:\s+of)?\s*:?\s*(\d\.\d{1,2})|(\d\.\d{1,2})\s*\+?\s*(?:cumulative\s+)?GPA\b|"
    r"\bGPA[^.]{0,20}?(\d\.\d{1,2})",
    re.IGNORECASE,
)
_RETURNING = re.compile(
    r"\breturn(?:ing)? to (?:school|the program|campus|their studies|your studies)\b|\breturning students?\b|"
    r"\bat least \w+ (?:semesters?|terms?|quarters?) remaining\b",
    re.IGNORECASE,
)
_MAJOR_END = re.compile(
    r"[.;(]|\s+(?:with|preferred|required|is|are|from|by|plus|who|and return\w*|and a\b|and an\b|"
    # Phase 4D.2.3 (R6): the degree's field ends where the cumulative part starts.
    r"as well as|along with|in addition to|combined with|coupled with|together with|alongside|on top of|and also|also|"
    r"and either|and at least|and \w+ years?|candidates|applicants|people|analysts|professionals)\b"
    r"|,?\s+or (?:equivalent|comparable)\b|,\s*or\b"
    # Phase 4D.2.4 (R11, G1, G8): a field ends at a dash between words, at ", in addition" and at "and,".
    r"|\s+[-\u2013\u2014]{1,2}(?=\s)|[-\u2013\u2014]{2}|\u2014|,?\s+in addition\b|\s+and\s*,",
    re.IGNORECASE,
)
# Phase 4D.2.4 (R11): a lead or linking phrase is never a field.
_NOT_A_FIELD = re.compile(r"^(?:failing|otherwise|also|either|in addition|additionally|alternatively|instead|if not|or)\b",
                          re.IGNORECASE)
# Phase 4D.2.4 (R11): fields named around the degree: "Graduates of a Computer Science (bachelor's) program",
# "Holders of an Economics degree", "a Public Health degree", "Biology majors who have completed their degree".
_LEVEL_WORDS_IN_FIELD = {"associate", "bachelor", "bachelors", "master", "masters", "doctorate", "doctoral", "graduate",
                         "undergraduate", "college", "university", "advanced", "relevant", "related", "accredited",
                         "completed", "four", "two", "technical", "professional", "post", "secondary", "postsecondary",
                         "the", "a", "an", "any", "this", "that", "your", "their", "our", "applicable", "appropriate"}
_PROGRAM_FIELD = re.compile(
    r"\bgraduates?\s+of\s+(?:an?|the)\s+(?-i:(?P<field>[A-Z][\w&-]*(?:\s+(?:and\s+|of\s+|&\s+)?[A-Z][\w&-]*){0,3}))\s+"
    r"(?:(?:bachelor'?s|master'?s|associate(?:'s)?|doctoral|undergraduate|graduate)\s+)?(?:degree\s+)?program(?:me)?s?\b",
    re.IGNORECASE)
_FIELD_BEFORE_DEGREE = re.compile(
    r"(?-i:\b(?:[Aa]n?|[Tt]he)\s+(?P<field>[A-Z][\w&-]*(?:\s+(?:and\s+|of\s+|&\s+)?[A-Z][\w&-]*){0,3})\s+)(?:degree|major)\b",
    re.IGNORECASE)
_MAJORS_IN_CLAUSE = re.compile(r"(?-i:(?P<field>(?:[A-Z][\w&-]*\s+){1,3}))majors\b", re.IGNORECASE)
# Phase 4D.2.4 (M8): a degree clause that names a discipline this reader may not read (a capitalised field after "in",
# or a program or majors named): when no field is read from it, the field needs confirmation.
_MONTHS_SEASONS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Spring|" \
                  r"Summer|Fall|Autumn|Winter|English-speaking|Bachelor|Master|Associate|Doctor|Graduate|Undergraduate|" \
                  r"High|College|University|Ph\.?D|Degree|Program|United|America|Canada|Europe|Good)"
_FIELD_SIGNAL = re.compile(r"(?-i:\bin\s+(?:an?\s+|the\s+)?(?!" + _MONTHS_SEASONS + r")[A-Z][a-z])|(?-i:\b[A-Z][a-z]+\s+majors?\b)|"
                           r"(?-i:\b[A-Z][a-z]+\s+(?:bachelor's\s+|master's\s+|associate\s+)?program(?:me)?\b)|"
                           r"\b(?:concentration|speciali[sz]ation|emphasis)\s+in\b")


def _named_field(match):
    words = match.group("field").strip()
    first = words.split()[0].lower().rstrip("'s")
    if first in _LEVEL_WORDS_IN_FIELD or words.lower() in _NO_FIELD:
        return None
    return words.lower()


def _field_around(clause):
    """Phase 4D.2.4 (R11): the field named around a degree rather than after "in" (None if none)."""
    for pattern in (_PROGRAM_FIELD, _MAJORS_IN_CLAUSE, _FIELD_BEFORE_DEGREE):
        for match in pattern.finditer(clause):
            field = _named_field(match)
            if field:
                return field
    return None


_GENERIC_DEGREE_NOT_ASKED = re.compile(
    r"\b(?:than|instead of|regardless of|rather than|in place of|in lieu of|no|not|without|n't|never|optional|unnecessary)\b",
    re.IGNORECASE)
_INVITATION = re.compile(r"\b(?:encouraged|welcome(?:d)?|invited|are urged)\b", re.IGNORECASE)
_CAPITAL_MAJORS = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s+majors\b")
_STUDYING_FOR = re.compile(r"\b(?:pursuing|working toward|working towards|enrolled in|currently studying|studying for)\b", re.IGNORECASE)
_NO_FIELD = {"field", "fields", "discipline", "disciplines", "major", "majors", "area", "areas", "subject", "subjects",
             "area of study", "field of study", "program", "programs", "study", "studies", "one"}


def _majors(text):
    """["computer science", ...] from the text after "in"."""
    # Phase 4D.2.3 (R5): "degree holders in", "graduates in", "with a major in", "majoring in", "concentration in".
    match = re.match(r"\s*(?:degree|program|holders?|graduates?|majors?|majoring|concentration|specialization|emphasis)?\s*"
                     r"(?:with an? (?:major|concentration|specialization|emphasis)\s+)?in\s+(.*)", text, re.IGNORECASE)
    if not match:
        return []
    rest = match.group(1)
    end = _MAJOR_END.search(rest)
    rest = rest[:end.start()] if end else rest
    majors = []
    for part in re.split(r",\s*|\s+or\s+|\s+and\s+", rest):
        part = part.strip().lower()
        # Phase 4D.2.3 (R5): "in any field", "any discipline" names no field; nor does a bare "field" or "major".
        if re.match(r"any\b", part) or part in _NO_FIELD:
            continue
        part = re.sub(r"^(?:a |an )", "", part)
        part = re.sub(r"\s+fields?$", "", part)
        part = re.sub(r"[\s\-\u2013\u2014,:;]+$", "", part)  # Phase 4D.2.4 (R11): never ends in a dash or punctuation
        if _NOT_A_FIELD.match(part):
            continue
        if not part or part in _NO_FIELD or "related" in part or "similar" in part or "equivalent" in part or len(part.split()) > 4:
            continue
        if re.fullmatch(r"[a-z][a-z &-]*", part):
            majors.append(part)
    return majors


# ================================================================= employment and location

_EMPLOYMENT = [
    ("Contract-to-hire", re.compile(r"\bcontract[- ]to[- ](?:hire|perm(?:anent)?)\b|\btemp[- ]to[- ]perm\b", re.IGNORECASE)),
    ("Internship", re.compile(r"\binternship\b(?!\s+(?:or co-?op\s+)?experience)", re.IGNORECASE)),
    ("Co-op", re.compile(r"\bco-?op\b(?!\s+experience)", re.IGNORECASE)),
    ("Apprenticeship", re.compile(r"\bapprentice(?:ship)?s?\b", re.IGNORECASE)),
    ("Research assistantship", re.compile(r"\bresearch assistant(?:ship)?s?\b", re.IGNORECASE)),
    ("Seasonal", re.compile(r"\bseasonal\b", re.IGNORECASE)),
    ("Temporary", re.compile(r"\btemporary\b(?! (?:housing|accommodation))", re.IGNORECASE)),
    ("Contract", re.compile(
        r"(?<!federal )(?<!government )\bcontract\b(?![- ]to[- ])(?! (?:value|award|with))|\bcontractor\b|\bfreelance\b",
        re.IGNORECASE)),
    ("Part-time", re.compile(r"\bpart[- ]time\b", re.IGNORECASE)),
    ("Full-time", re.compile(r"\bfull[- ]time\b", re.IGNORECASE)),
]
_TITLE_INTERN = re.compile(r"\bintern(?:ship)?s?\b", re.IGNORECASE)
_TITLE_COOP = re.compile(r"\bco-?op\b", re.IGNORECASE)

_REMOTE = re.compile(r"\b(?:fully remote|remote(?![- ]sensing)|work from home|wfh|telecommute)\b", re.IGNORECASE)
_HYBRID = re.compile(r"\bhybrid\b", re.IGNORECASE)
# "Remote work is not available", "This is not a remote role".
_NOT_REMOTE = re.compile(
    r"\bremote\b[^.;]{0,25}\b(?:not (?:available|an option|possible|offered)|unavailable)\b"
    r"|\b(?:no|not a|not)\s+remote\b",
    re.IGNORECASE,
)
_ONSITE = re.compile(
    r"\b(?:on[- ]?site|in[- ]office|in[- ]person|office[- ]based)\b"
    r"|\b(?:in|from|at) (?:our|the) [\w ,.]{0,40}?\b(?:office|lab|facility|warehouse|store)\b"
    r"|\bemployees must work from\b",
    re.IGNORECASE,
)
_DAYS = re.compile(
    r"\b(one|two|three|four|five|\d)\s+days?\s+(?:a|per|each)\s+week\b|\b(one|two|three|four|five|\d)\s+days?\s+in\b",
    re.IGNORECASE,
)
_WEEKDAYS = re.compile(r"\b(Mondays|Tuesdays|Wednesdays|Thursdays|Fridays)\b")
_RELOCATION_REQUIRED = re.compile(
    r"\brelocation\b[^.;]{0,40}\b(?:is )?required\b|\bmust (?:be willing to )?relocate\b|\brelocation required\b",
    re.IGNORECASE,
)
_RELOCATION_OFFERED = re.compile(
    r"\brelocation (?:assistance|package|support|bonus|help)\b|\bhelp (?:you )?relocate\b", re.IGNORECASE,
)
_TRAVEL = re.compile(
    r"\b(?:some|occasional|frequent|quarterly|monthly|regular|limited|minimal|domestic|international|overnight)\s+travel\b"
    r"|\btravel(?:ing)?\s+(?:to|between|up to|required|is required|of)\b|\btravel\s*\(\s*\d+%"
    r"|\btravel\b[^.]{0,20}\d+%|\d+%\s+travel\b",
    re.IGNORECASE,
)
_NO_TRAVEL = re.compile(r"\bno travel\b|\btravel (?:is )?not required\b", re.IGNORECASE)

_US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia",
}
_STATE_NAME = "|".join(sorted((re.escape(name) for name in _US_STATES.values()), key=len, reverse=True))
_STATE_LIST = re.compile(r"((?:" + _STATE_NAME + r")(?:(?:,\s*|\s+or\s+|,\s+or\s+)(?:" + _STATE_NAME + r"))*)")
_COUNTRY = (
    r"(?:the\s+)?(United States|U\.S\.A?\.?|USA|US|Canada|United Kingdom|UK|European Union|EU)"
)
_COUNTRY_RESTRICTION = re.compile(
    r"\b(?:within|anywhere in|live in|reside in|be located in|be based in|based in|located in|residents of)\s+"
    + _COUNTRY + r"(?!\w)",
)
_PAREN_REMOTE = re.compile(r"\bremote\s*\(([^)]{2,60})\)", re.IGNORECASE)
_TIMEZONE = re.compile(
    r"((?:US|U\.S\.)?\s*(?:Eastern|Central|Pacific|Mountain|EST|CST|PST|MST|US|U\.S\.|European|CET|GMT)"
    r"(?:\s+(?:Eastern|Central|Pacific|Mountain))?\s+time\s*zones?)",
)
_STATE_RESTRICTION = re.compile(
    r"\b(?:remote\s+)?(?:within|in|reside in|live in|located in|based in|residents of)\s+", re.IGNORECASE,
)
_CITY_RADIUS = re.compile(r"\bwithin\s+\d+\s+miles\s+of\s+([A-Z][\w .'-]+?,\s*[A-Z]{2})\b")
_STUDENTS_ONLY = re.compile(
    r"\bopen (?:only )?to ((?:current(?:ly enrolled)?\s+)(?:[a-z]+\s+){0,2}(?:students|undergraduates|graduates))\b",
    re.IGNORECASE,
)
_ELIGIBILITY_WORDS = re.compile(
    r"\b(?:authori[sz]ed|entitled|eligible|right) to work\b|\bsponsor|\bcitizen", re.IGNORECASE,
)
_US_CONTEXT = re.compile(
    r"\b(?:United States|U\.S\.A?\.?|USA)(?![\w])|\bUS\b|\b(?:" + _STATE_NAME + r")\b|,\s*(?:"
    + "|".join(_US_STATES) + r")\b"
)


# ================================================================= compensation

# Phase 4D.1: amounts of money are read in services/pay_reader.py (rules 4d1.1).


# ================================================================= eligibility

_WORK_AUTH = re.compile(
    r"\b(?:authori[sz]ed|entitled|eligible|legal right|right|legally (?:able|eligible|authori[sz]ed)) to work\b",
    re.IGNORECASE,
)
_WORK_AUTH_CUE = re.compile(r"\b(?:must|required|requires?|need to|should|applicants|candidates|only)\b", re.IGNORECASE)
_NO_SPONSOR = re.compile(
    r"\b(?:unable to|not able to|cannot|can't|can not|will not|won't|do not|does not|don't|doesn't|not)\b"
    r"[^.;]{0,40}\bsponsor"
    r"|\bwithout (?:the need for )?(?:any )?(?:visa |employer |current or future |company )?sponsorship\b"
    r"|\bnot eligible for (?:visa |employment |immigration )?sponsorship\b"
    r"|\bno (?:visa |immigration )?sponsorship\b"
    r"|\bsponsorship (?:is )?(?:not (?:available|offered|provided)|unavailable)\b",
    re.IGNORECASE,
)
_MAY_SPONSOR = re.compile(
    r"\bsponsorship (?:may|might|could) be\b|\bmay (?:be able to )?(?:offer |provide )?(?:visa )?sponsor"
    r"|\bsponsorship (?:will be |is |may be )?considered\b|\bcase[- ]by[- ]case\b|\bwhen possible\b"
    r"|\bfor exceptional candidates\b|\bpossible sponsorship\b|\bsponsorship (?:is )?possible\b",
    re.IGNORECASE,
)
_WILL_SPONSOR = re.compile(
    r"\b(?:we|will|can|able to|happy to|willing to)\s+sponsor\b"
    r"|\bsponsorship (?:is )?(?:available|offered|provided)\b"
    r"|\boffers? (?:visa |h-?1b )?sponsorship\b",
    re.IGNORECASE,
)
_SPONSOR_WORD = re.compile(r"\bsponsor", re.IGNORECASE)
_FUTURE = re.compile(r"\bnow or in the future\b|\bcurrent or future\b|\bfuture sponsorship\b|\bin the future\b", re.IGNORECASE)
_CITIZEN_REQUIRED = re.compile(
    # "[^;]" not "[^.]": "U.S. citizen" has full stops.
    r"\b(?:must (?:be|hold)|requires?|required|only)\b[^;!?]{0,40}\bcitizen"
    r"|\bcitizen\w*[^;!?]{0,40}\b(?:is |are )?(?:required|mandatory)\b",
    re.IGNORECASE,
)
_PERMANENT_RESIDENT = re.compile(r"\bpermanent residents?\b|\bgreen card\b", re.IGNORECASE)
_CLEARANCE = re.compile(r"\bclearance\b|\bts/sci\b", re.IGNORECASE)
_CLEARANCE_LEVEL = re.compile(r"\b(TS/SCI|top secret|secret|public trust|confidential)\b", re.IGNORECASE)
_EXPORT = re.compile(
    r"\bexport control|\bITAR\b|\bEAR\b(?= export| regulations|\)|;|,)|\bexport administration regulations\b|"
    r"\bU\.?S\.? persons?\b",
)
_CPT_OPT = re.compile(r"\b(?:CPT|OPT)\b")
_CPT_NO = re.compile(r"\bnot (?:eligible|accepted|considered)\b|\bcannot\b|\bunable\b|\bineligible\b|\bno\b", re.IGNORECASE)
_CPT_YES = re.compile(r"\bmay apply\b|\bwelcome\b|\beligible\b|\baccepted\b|\bcan apply\b|\bencouraged\b", re.IGNORECASE)
_ENROLLMENT = re.compile(
    r"\bcurrently (?:pursuing|enrolled)\b|\bopen (?:only )?to current\b|\bcurrent (?:graduate |undergraduate )?students\b"
    r"|\benrolled in (?:a|an|their|your|college|an accredited)\b|\bmust be (?:a )?(?:currently )?(?:enrolled )?students?\b"
    r"|\bstudents graduating\b|\bbe pursuing\b|\bmust be enrolled\b|\benrolled students\b",
    re.IGNORECASE,
)


def _clearance_value(sentence):
    level = _CLEARANCE_LEVEL.search(sentence)
    if not level:
        return "clearance (level not stated)"
    value = level.group(1)
    value = "TS/SCI" if value.lower() == "ts/sci" else value.title()
    notes = []
    if re.search(r"\bpolygraph\b", sentence, re.IGNORECASE):
        value += " with polygraph"
    if re.search(r"\bactive\b", sentence, re.IGNORECASE):
        notes.append("active")
    if re.search(r"\b(?:able to obtain|ability to obtain|eligible to obtain|obtain)\b", sentence, re.IGNORECASE):
        notes.append("must be able to obtain")
    return value + (f" ({', '.join(notes)})" if notes else "")


# ================================================================= graduation

_MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
                "november", "december"]
_MONTH = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?"
_GRADUATION = re.compile(
    r"\bgraduat\w*\s+(?:between|from)\s+" + _MONTH + r"\s+(\d{4})\s+(?:and|to|-|–)\s+" + _MONTH + r"\s+(\d{4})",
    re.IGNORECASE,
)
_GRADUATION_SAME_YEAR = re.compile(
    r"\bgraduat\w*\s+(?:in\s+|between\s+)?" + _MONTH + r"\s+(?:or|-|–|to|through|and)\s+" + _MONTH + r"\s+(\d{4})",
    re.IGNORECASE,
)


def _month(token):
    token = token.lower().rstrip(".")
    for number, name in enumerate(_MONTH_NAMES, start=1):
        if name.startswith(token[:3]):
            return number
    return None


# ================================================================= the reader

class _Posting:
    """The posting split into lines, sentences and clauses, read once."""

    def __init__(self, title, description, location, prepared=None):
        read = prepared or posting_text(description)
        self.text = read["text"]
        self.truncated = read["truncated"]
        self.title = title or ""
        self.location = location or ""
        self.lines = _lines(self.text)
        mentions = skill_mentions(self.text)
        # In a requirements list or after a label, a short name such as "C"
        # or "Go" is a skill (the list is its context).
        listed = [
            (line.body_start, line.end) for line in self.lines
            if line.section in ("required", "preferred") and (line.bullet or line.label_start is not None)
        ]
        for mention in mentions:
            if mention["ambiguous"] and any(a <= mention["start"] < b for a, b in listed):
                mention["ambiguous"] = False
        self.mentions = [m for m in mentions if not m["ambiguous"]]
        self._starts = [m["start"] for m in self.mentions]
        self.ambiguous = [m for m in mentions if m["ambiguous"]]
        self.ignored = []
        self.suspicious = []
        self.keyword_lines = set()
        self.sentences = []   # (start, end, line)
        seen_lines = set()

        for index, line in enumerate(self.lines):
            if line.section == "heading":
                continue
            body = self.text[line.body_start:line.end]
            # The same paragraph repeated is read once.
            if body in seen_lines:
                continue
            seen_lines.add(body)
            in_line = self.mentions_in(line.body_start, line.end)
            if line.section == "keywords" or (not line.label and line.section is None and _keyword_line(self.text, line, in_line)):
                self.keyword_lines.add(index)
                self.ignored.append({"reason": "keyword_list", "evidence": _evidence(
                    self.text, line.start, line.end, line.section or "", "keyword_list")})
                continue
            for start, end in _sentences(self.text, line):
                sentence = self.text[start:end]
                if any(pattern.search(sentence) for pattern in INSTRUCTION_PATTERNS):
                    self.suspicious.append((start, end))
                    self.ignored.append({"reason": "instructions_to_ai", "evidence": _evidence(
                        self.text, start, end, line.section or "", "instructions_to_ai")})
                    continue
                self.sentences.append((start, end, line))

    def mentions_in(self, start, end):
        # Mentions are in reading order: find the first one by bisection.
        index = bisect.bisect_left(self._starts, start)
        found = []
        while index < len(self.mentions) and self.mentions[index]["start"] < end:
            if self.mentions[index]["end"] <= end:
                found.append(self.mentions[index])
            index += 1
        return found


def _read_skills(posting):
    best = {}           # skill -> (class, evidence, match, version)
    not_required = {}
    groups = []
    conflicts = []

    for start, end, line in posting.sentences:
        for clause_start, clause_end in _clauses(posting.text, start, end):
            clause = posting.text[clause_start:clause_end]
            mentions = posting.mentions_in(clause_start, clause_end)
            if not mentions:
                continue
            cls, rule = _clause_class(clause, line.section, clause_start == line.body_start or True)
            evidence = _ev(posting.text, clause_start, clause_end, line, rule)
            kept = []
            for mention in mentions:
                if _negated(posting.text, clause_start, clause_end, mention):
                    not_required.setdefault(mention["skill"], _ev(
                        posting.text, clause_start, clause_end, line, "not_needed_wording"))
                    continue
                kept.append(mention)
                current = best.get(mention["skill"])
                if current is None or _STRENGTH[cls] < _STRENGTH[current[0]]:
                    best[mention["skill"]] = (cls, evidence, mention["match"], mention["version"])
                elif current[3] is None and mention["version"]:
                    best[mention["skill"]] = current[:3] + (mention["version"],)
            groups.extend(_groups_in_clause(posting.text, clause_start, clause_end, kept, cls, line))

    classes = {name: [] for name in SKILL_CLASSES}
    for skill, (cls, evidence, match, version) in best.items():
        classes[cls].append({"skill": skill, "match": match, "version": version, "evidence": evidence})
    for skill, evidence in not_required.items():
        if skill in best and best[skill][0] in ("required", "preferred"):
            conflicts.append({
                "kind": "skill_classification",
                "detail": f"{skill} is listed as {best[skill][0]} and also as not needed.",
                "evidence": [best[skill][1], evidence],
            })
            continue
        classes["not_required"].append({"skill": skill, "match": "exact", "version": None, "evidence": evidence})
        for cls in ("responsibility", "company", "informational"):
            classes[cls] = [item for item in classes[cls] if item["skill"] != skill]

    # A group only names skills that are in its class: a skill required
    # elsewhere is required whatever an "or" list says.
    return classes, groups, conflicts


def _alternatives(posting):
    """
    Degree-or-experience statements: alternatives, conditions, substitution,
    unclear and unresolved statements (Phase 4D.2.2, services/qualification_reader.py;
    Phase 4D.2.1 read them here with one pattern per sentence).
    """
    groups = qualification_reader.read(posting, _ev, _majors, _PREFERRED_CUE)
    for group in groups:
        if group.get("unclear"):
            continue
        for option, detail in zip(group.get("options") or (), group.get("option_details") or ()):
            if "degree" not in option or detail is None or detail.get("fields"):
                continue
            # Phase 4D.2.4 (R11): "Graduates of a Library Science master's program, or ...": the field named around the
            # degree path; (M8) a discipline named but not read needs confirmation.
            words = detail.get("text") or ""
            around = _field_around(words)
            if around:
                detail["fields"] = [around]
            elif _FIELD_SIGNAL.search(words):
                detail["field_unread"] = True
    return groups


def _read_experience(posting, alternatives, conflicts, employment=()):
    result = {
        "min_years": None, "max_years": None, "level": None, "specific": {}, "optional": None,
        "internship_experience": None, "evidence": [],
        # Phase 4D.2
        "level_source": None, "level_status": "not_stated", "level_kind": None, "preferred_min_years": None, "preferred_max_years": None,
        "no_experience_required": False, "not_applicant": [],
        # Phase 4D.2.3 (R1): years stated without requirement or preference evidence (needs confirmation).
        "unconfirmed_min_years": None,
    }
    # Phase 4D.2.2: the years that belong to a qualification statement (a path of an
    # alternative, or the years of an unclear or unresolved statement) are never
    # unconditional years; every other clause of the sentence is read as before.
    consumed = [span for group in alternatives for span in group.get("_consumed", ())]
    best = None  # (min, max, evidence)
    preferred_best = None
    unconfirmed_best = None
    question = ""

    for start, end, line in posting.sentences:
        sentence = posting.text[start:end]
        for clause_start, clause_end in _clauses(posting.text, start, end):
            clause = qualification_reader.normalise(posting.text[clause_start:clause_end])
            # Phase 4D.2.3 (performance): the clause's years first; the strength cues are read only when needed.
            internship = _INTERNSHIP_EXPERIENCE.search(clause)
            matches = [item for item in qualification_reader.years_in(posting.text, clause_start, clause_end, sentence)
                       if not any(a < item["end"] and item["start"] < b for a, b in consumed)]
            if not internship and not matches:
                if "year" in clause.lower() or "yr" in clause.lower() or "month" in clause.lower():
                    for match in _INCLUDING.finditer(clause):
                        value = _years_value(match.group(1), match.group(2))
                        area = match.group(3).strip().lower()
                        if value is not None and not posting.mentions_in(clause_start + match.start(3), clause_start + match.end(3)):
                            result["specific"][area] = value
                continue
            # Phase 4D.2.1: "A year of coordination experience helps" is a preference too (years only).
            # Phase 4D.2.3 (R1): soft modality too ("We'd be thrilled if you had", "will stand out").
            preferred = bool(_PREFERRED_CUE.search(clause) or _HELPS.search(clause) or _SOFT_CUE.search(clause)) \
                or line.section == "preferred"
            if internship:
                result["internship_experience"] = "preferred" if preferred else "required"
                result["evidence"].append(_ev(posting.text, clause_start, clause_end, line, "internship_experience"))
                if preferred:
                    result["optional"] = True if result["min_years"] is None else result["optional"]
                    continue
            # Phase 4D.2.2: one reading of the numbers (services/qualification_reader.years_in):
            # the words before the number decide a duration, never those before "a minimum of";
            # "years'", "five-year track record", "two (2) years", "a year in a ... role".
            for index, item in enumerate(matches):
                low, high = item["low"], item["high"]
                # Phase 4D.2: other people's experience and the organisation's history are not the applicant's.
                owner = experience_reader.years_owner(clause, item["s"], item["e"])
                if not owner and line.section in ("company", "benefits"):
                    owner = "organisation"  # Phase 4D.2.3 (R3): years in "About us" are the organisation's
                if owner:
                    result["not_applicant"].append({"years": low, "reason": owner,
                                                    "evidence": _ev(posting.text, clause_start, clause_end, line, "not_applicant_years")})
                    continue
                if preferred:
                    if result["optional"] is None and result["min_years"] is None:
                        result["optional"] = True
                    if preferred_best is None or low > preferred_best[0]:
                        preferred_best = (low, high, _ev(posting.text, clause_start, clause_end, line, "preferred_years"))
                    continue
                if not _years_required(clause, qualification_reader.normalise(sentence), line, item["s"]):
                    # Phase 4D.2.3 (R1): no requirement evidence; the posting's words are kept and need confirmation.
                    if unconfirmed_best is None or low > unconfirmed_best[0]:
                        unconfirmed_best = (low, high, _ev(posting.text, clause_start, clause_end, line, "unconfirmed_years"))
                    continue
                evidence = _ev(posting.text, clause_start, clause_end, line, "years_of_experience")
                result["evidence"].append(evidence)
                # The skills right after the years ("3 years of Python and
                # one year of SQL"): up to the next years, a comma or ";".
                stop = matches[index + 1]["s"] if index + 1 < len(matches) else len(clause)
                tail = clause[item["e"]:stop]
                cut = re.search(r"[,;]|\.(?!\w)", tail)
                tail = tail[:cut.start()] if cut else tail
                tail_start = clause_start + item["e"]
                for mention in posting.mentions_in(tail_start, tail_start + len(tail)):
                    if len(posting.text[tail_start:mention["start"]].split()) <= 7:
                        result["specific"][mention["skill"]] = low
                if best is None or low > best[0]:
                    best = (low, high, evidence)
            for match in _INCLUDING.finditer(clause):
                value = _years_value(match.group(1), match.group(2))
                area = match.group(3).strip().lower()
                if value is not None and not posting.mentions_in(clause_start + match.start(3), clause_start + match.end(3)):
                    result["specific"][area] = value
        # Phase 4D.2.3 (R2): a question answered in the next sentence ("Prior experience? Not needed.").
        asked = question + " " + sentence if question else sentence
        question = sentence if sentence.rstrip().endswith("?") else ""
        if _NO_EXPERIENCE.search(sentence) or (asked is not sentence and _NO_EXPERIENCE.search(asked)):
            if not (posting.mentions_in(start, end) and "experience" in sentence.lower() and not re.search(r"\bno\b", sentence, re.IGNORECASE)):
                result["optional"] = True
                result["evidence"].append(_ev(posting.text, start, end, line, "no_experience_needed"))
                if _NO_EXPERIENCE_STATED.search(sentence):
                    result["no_experience_required"] = True

    if best is not None:
        result["min_years"], result["max_years"] = best[0], best[1]
        if result["optional"] and not _NO_EXPERIENCE.search(best[2]["quote"]):
            result["optional"] = None
        if not _NO_EXPERIENCE_STATED.search(best[2]["quote"]):
            result["no_experience_required"] = False
    if preferred_best is not None:
        result["preferred_min_years"], result["preferred_max_years"] = preferred_best[0], preferred_best[1]
        result["evidence"].append(preferred_best[2])
    if unconfirmed_best is not None and best is None and not result["optional"]:
        result["unconfirmed_min_years"] = unconfirmed_best[0]
        result["evidence"].append(unconfirmed_best[2])

    _read_level(posting, result, conflicts, employment)

    low = result["min_years"] or 0
    level = result["level"]
    if (level in ("intern", "apprentice", "new_grad", "entry") and low >= 3) or (level == "junior" and low >= 5):
        kind = {"intern": "an internship", "apprentice": "an apprenticeship", "new_grad": "for new graduates",
                "entry": "entry-level", "junior": "a junior role"}[level]
        conflicts.append({
            "kind": "experience_level",
            "detail": f"The posting is {kind} but asks for {result['min_years']:g}+ years of experience.",
            "evidence": [best[2]],
        })
    return result


_LEVEL_WORDS = {"intern": "an internship", "apprentice": "an apprenticeship", "new_grad": "a new-graduate role",
                "entry": "entry level", "junior": "junior", "mid": "mid level", "senior": "senior",
                "staff": "staff or principal", "lead": "lead", "manager": "a management role",
                "director": "a director or executive role"}


def _read_level(posting, result, conflicts, employment):
    """
    Phase 4D.2: the opening's level (services/experience_reader.py). The job
    title first; then a statement about the opening ("This is an entry-level
    role", "We are hiring a senior ..."); then an internship, co-op or
    apprenticeship the posting describes. Words about other people never
    count. A title that names a range ("Junior to Senior") leaves the level
    unknown. A title and a statement that disagree by two steps or more are
    kept as a conflict; the title's level stays.
    """
    title_name, title_number = experience_reader.title_level(posting.title)
    if title_number is None and title_name not in (None, "ambiguous"):
        title_number = experience_reader.LEVEL_NUMBER[title_name]
    stated = None
    for s, e, line in posting.sentences:
        name, _ = experience_reader.text_level(posting.text[s:e])
        if name:
            stated = (name, _ev(posting.text, s, e, line, "experience_level"))
            break
    if title_name == "ambiguous":
        result["level_status"] = "ambiguous"
        return
    if title_name:
        result.update(level=title_name, level_source="title", level_status="stated")
        if title_name == "intern" and experience_reader.student_position(posting.title):
            result["level_kind"] = "student"
        if stated and abs(experience_reader.LEVEL_NUMBER[stated[0]] - title_number) >= 2:
            conflicts.append({
                "kind": "experience_level",
                "detail": f"The job title says {_LEVEL_WORDS[title_name]}, but the posting says {_LEVEL_WORDS[stated[0]]}.",
                "evidence": [stated[1]],
            })
        return
    if stated:
        result.update(level=stated[0], level_source="posting", level_status="stated")
        result["evidence"].append(stated[1])
        return
    for item in employment:
        # (A research assistantship is a student's position only when the title says so: "Graduate Research Assistant".)
        name = {"Internship": "intern", "Co-op": "intern", "Apprenticeship": "apprentice"}.get(item["value"])
        if name:
            result.update(level=name, level_source="posting" if item["source"] == "description" else "title",
                          level_status="stated")
            if item.get("evidence"):
                result["evidence"].append(dict(item["evidence"], rule="experience_level"))
            return


def _asks_for(clause, sentence, line, mention):
    """Phase 4D FINAL (B): a statement that asks for the degree it names: under a requirements heading, with requirement
    wording, or a list item that starts with it; never soft or preferred wording or an invitation."""
    if _PREFERRED_CUE.search(clause) or _SOFT_CUE.search(clause) or _INVITATION.search(clause) or line.section == "preferred":
        return False
    starts = not re.sub(r"(?-i:[A-Z][\w&'-]*\s+){0,4}", "", clause[:mention.start()]).strip(" -*\u2022:")
    return line.section == "required" or bool(_REQUIRED_CUE.search(sentence)) or (bool(line.bullet) and starts)


def _read_education(posting, alternatives):
    chosen = None  # (level, required, start, end, line, mention_end)
    not_required = None
    gpa = None
    returning = None
    status_hint = None
    unread = None  # Phase 4D FINAL (B): a required statement naming a degree that yields no reading

    for start, end, line in posting.sentences:
        sentence = posting.text[start:end]
        if _DEGREE_NOT_REQUIRED.search(sentence):
            not_required = _ev(posting.text, start, end, line, "degree_not_required")
            continue
        gpa_match = _GPA.search(sentence)
        if gpa_match and gpa is None:
            gpa = (float(next(g for g in gpa_match.groups() if g)), _ev(posting.text, start, end, line, "minimum_gpa"))
        if _RETURNING.search(sentence) and returning is None:
            returning = _ev(posting.text, start, end, line, "returning_student")
        for clause_start, clause_end in _clauses(posting.text, start, end):
            clause = posting.text[clause_start:clause_end]
            # Phase 4D.2.3 (performance): a clause with no degree word at all has nothing to read here.
            if not qualification_reader.has_degree_word(clause):
                continue
            found = [(level, m) for level, pattern in _DEGREE_PATTERNS for m in [pattern.search(clause)] if m]
            if not found and line.section not in ("benefits", "company", "responsibility"):
                # Phase 4D.2.3 (rules 4d21.3, R5/R6): a degree with no level ("A degree in Finance as well as four
                # years", "graduates in Mechanical Engineering", "Biology majors") is a requirement for any degree.
                # Only a degree the posting asks for: one that names a field or that the applicant must be studying
                # for, never a comparison or a negation ("matters more to us than a degree", "no degree needed").
                level_any, match_any = qualification_reader.degree_in(clause)
                if level_any == "any" and not _GENERIC_DEGREE_NOT_ASKED.search(clause):
                    rest = re.sub(r"^(?:an?|the|any)\s+", "", clause[match_any.start():], flags=re.IGNORECASE)
                    if _majors(rest) or _CAPITAL_MAJORS.search(clause) or _STUDYING_FOR.search(clause) \
                            or _field_around(clause):  # Phase 4D.2.4 (R11)
                        found = [("any", match_any)]
                    elif unread is None and _asks_for(clause, sentence, line, match_any) \
                            and not any(g["_span"][0] <= start and end <= g["_span"][1] for g in alternatives):
                        unread = _ev(posting.text, start, end, line, "degree_unresolved")
            if not found:
                continue
            level, match = min(found, key=lambda item: _LEVEL_ORDER[item[0]])
            if _EQUIVALENT.search(sentence):
                required = "or_equivalent_experience"
            elif _PREFERRED_CUE.search(clause) or line.section == "preferred" or _SOFT_CUE.search(clause) \
                    or (level == "any" and _INVITATION.search(clause)):
                # Phase 4D.2.3 (R1): soft wording, and an invitation to graduates of a field, is a preference.
                required = "preferred"
            else:
                required = True
            in_alternative = next((g for g in alternatives if g["_span"][0] <= start and end <= g["_span"][1]), None)
            if in_alternative and required is True and in_alternative.get("unclear"):
                # Phase 4D.2.1: the posting's degree-or-experience wording is unclear; the degree needs confirmation.
                required = "unclear"
            elif in_alternative and required is True:
                levels = [option.get("degree") for option in in_alternative["options"]]
                if None in levels:
                    required = "alternative"
                known = [lv for lv in levels if lv and lv != "any"]
                if known:
                    level = min(known, key=_LEVEL_ORDER.get)
                    match = next((m for lv, m in found if lv == level), match)
            elif required is True and any(g.get("substitution") for g in alternatives):
                # "Bachelor's degree required. Two years of experience may substitute for the education requirement."
                required = "alternative"
            candidate = (level, required, clause_start, clause_end, line, clause_start + match.end(), sentence)
            if chosen is None or (chosen[1] == "preferred" and required != "preferred"):
                chosen = candidate
            if status_hint is None and _PURSUING.search(sentence):
                status_hint = "pursuing"
            break

    if chosen is None:
        if unread is not None and not_required is None:
            # Phase 4D FINAL (B): the posting asks for a degree this app could not read ("Instructional Technology
            # degree, and four years ..."): the posting's words, needing confirmation; never met, never a gap.
            return {"level": None, "required": "unresolved", "status": None, "majors": [],
                    "min_gpa": gpa[0] if gpa else None, "returning_student": bool(returning),
                    "evidence": [unread] + ([gpa[1]] if gpa else [])}
        if gpa is None:
            return None
        return {"level": None, "required": True, "status": None, "majors": [], "min_gpa": gpa[0],
                "returning_student": bool(returning), "evidence": [gpa[1]]}
    if not_required is not None and chosen[1] is True and not chosen[4].section:
        return None

    level, required, clause_start, clause_end, line, mention_end, sentence = chosen
    if _PURSUING.search(sentence):
        status = "pursuing"
    elif _COMPLETED.search(sentence):
        status = "completed"
    else:
        status = None
    majors = _majors(posting.text[mention_end:clause_end])
    mention = posting.text[clause_start:mention_end]
    if not majors and re.search(r"\bmajors$", mention, re.IGNORECASE):
        # Phase 4D.2.3 (R5): "Biology majors" names the field before the word.
        words = re.search(r"((?:[A-Z][\w&-]*\s+){1,3})majors$", mention)
        majors = [words.group(1).strip().lower()] if words else []
    if not majors and re.search(r"(?-i:\b(?:B|M)[A-Z]?[a-z]{0,2}[A-Z]?\.?)$", mention.rstrip()):
        # "BSc Chemistry", "MS Finance": a capitalised field right after the abbreviation.
        words = re.match(r"\s+((?:[A-Z][a-z]+)(?:\s+(?:and\s+)?[A-Z][a-z]+){0,2})\b", posting.text[mention_end:clause_end])
        if words and words.group(1).split()[0].lower() not in ("degree", "required", "preferred", "in", "from", "or", "and",
                                                                "with", "plus", "program", "holders", "essential"):
            majors = [words.group(1).lower()]
    if not majors:
        # "Master's degree or PhD in computer science": the field named
        # with the other level in the same clause.
        rest = posting.text[mention_end:clause_end]
        inner = re.search(r"\bin\s+", rest)
        if inner and not re.search(r"[,;]", rest[:inner.start()]):
            majors = _majors(rest[inner.start():])
    clause_text = posting.text[clause_start:clause_end]
    if not majors:
        # Phase 4D.2.4 (R11): "Graduates of a Computer Science program", "Holders of an Economics degree", "Biology majors
        # who have completed their degree".
        around = _field_around(clause_text)
        majors = [around] if around else []
    evidence = [_ev(posting.text, clause_start, clause_end, line, "degree")]
    if gpa:
        evidence.append(gpa[1])
    if returning:
        evidence.append(returning)
    result = {
        "level": level, "required": required, "status": status, "majors": majors,
        "min_gpa": gpa[0] if gpa else None, "returning_student": bool(returning), "evidence": evidence,
    }
    if not majors and _FIELD_SIGNAL.search(clause_text):
        result["field_unread"] = True  # Phase 4D.2.4 (M8): a discipline is named but not read; it needs confirmation
    return result


def _read_graduation(posting):
    for start, end, line in posting.sentences:
        sentence = posting.text[start:end]
        match = _GRADUATION.search(sentence)
        if match:
            m1, y1, m2, y2 = match.groups()
            return {"from": f"{y1}-{_month(m1):02d}", "to": f"{y2}-{_month(m2):02d}",
                    "evidence": _ev(posting.text, start, end, line, "graduation_window")}
        match = _GRADUATION_SAME_YEAR.search(sentence)
        if match:
            m1, m2, year = match.groups()
            return {"from": f"{year}-{_month(m1):02d}", "to": f"{year}-{_month(m2):02d}",
                    "evidence": _ev(posting.text, start, end, line, "graduation_window")}
    return None


def _read_employment(posting, details, conflicts):
    found = {}
    if _TITLE_INTERN.search(posting.title):
        found["Internship"] = {"value": "Internship", "source": "title", "evidence": None}
    if _TITLE_COOP.search(posting.title):
        found.pop("Internship", None)
        found["Co-op"] = {"value": "Co-op", "source": "title", "evidence": None}
    if re.search(r"\bapprentice", posting.title, re.IGNORECASE):
        found["Apprenticeship"] = {"value": "Apprenticeship", "source": "title", "evidence": None}
    if re.search(r"\bresearch assistant", posting.title, re.IGNORECASE):
        found["Research assistantship"] = {"value": "Research assistantship", "source": "title", "evidence": None}

    for start, end, line in posting.sentences:
        sentence = posting.text[start:end]
        for value, pattern in _EMPLOYMENT:
            if value not in found and pattern.search(sentence):
                if value == "Internship" and "Co-op" in found:
                    continue
                found[value] = {"value": value, "source": "description",
                                "evidence": _ev(posting.text, start, end, line, "employment_type")}
    if "Contract-to-hire" in found:
        found.pop("Contract", None)
        found.pop("Full-time", None)

    described = list(found.values())
    board = []
    if details.get("contract_time") == "full_time":
        board.append("Full-time")
    if details.get("contract_time") == "part_time":
        board.append("Part-time")
    if details.get("contract_type") == "contract":
        board.append("Contract")
    if details.get("contract_type") == "permanent":
        board.append("Permanent")

    values = {item["value"] for item in described}
    if described:
        if "Full-time" in board and "Part-time" in values and "Full-time" not in values:
            conflicts.append({"kind": "employment_type", "detail": "The job board lists it as full-time; the description says part-time.",
                              "evidence": [found["Part-time"]["evidence"]]})
        if "Part-time" in board and "Full-time" in values and "Part-time" not in values:
            conflicts.append({"kind": "employment_type", "detail": "The job board lists it as part-time; the description says full-time.",
                              "evidence": [found["Full-time"]["evidence"]]})
        if "Permanent" in board and values & {"Contract", "Temporary", "Seasonal"}:
            value = next(v for v in ("Contract", "Temporary", "Seasonal") if v in values)
            conflicts.append({"kind": "employment_type", "detail": f"The job board lists it as permanent; the description says {value.lower()}.",
                              "evidence": [found[value]["evidence"]]})
        return described
    return [{"value": value, "source": "job_board", "evidence": None} for value in board if value != "Permanent"]


def _read_location(posting, conflicts):
    arrangements, restrictions = [], []
    office_days = relocation = travel = None
    evidence = []
    remote_evidence = onsite_evidence = None

    for start, end, line in posting.sentences:
        sentence = posting.text[start:end]
        noted = []

        def note(rule):
            # Evidence for one fact, named by its own rule (a sentence that
            # states several facts is listed once per fact).
            found = _ev(posting.text, start, end, line, rule)
            if all(item["rule"] != rule for item in noted):
                noted.append(found)
            return found

        if (_REMOTE.search(sentence) and not _NOT_REMOTE.search(sentence)
                and not re.search(r"\bremote\s+(?:sensing|monitoring|patient)", sentence, re.IGNORECASE)):
            if "Remote" not in arrangements:
                arrangements.append("Remote")
            remote_evidence = remote_evidence or note("remote")
        if _HYBRID.search(sentence) and "Hybrid" not in arrangements:
            arrangements.append("Hybrid")
            note("hybrid")
        if _ONSITE.search(sentence) and not _ELIGIBILITY_WORDS.search(sentence):
            if "Onsite" not in arrangements:
                arrangements.append("Onsite")
            onsite_evidence = onsite_evidence or note("onsite")
        days = _DAYS.search(sentence)
        if days and (re.search(r"\boffice|onsite|on-site|in person|hybrid\b", sentence, re.IGNORECASE)) and office_days is None:
            office_days = _number(days.group(1) or days.group(2))
            note("office_days")
        elif office_days is None and _HYBRID.search(sentence) and len(set(_WEEKDAYS.findall(sentence))) >= 1:
            office_days = len(set(_WEEKDAYS.findall(sentence)))
            note("office_days")
        if _RELOCATION_REQUIRED.search(sentence):
            relocation = "required"
            note("relocation")
        elif _RELOCATION_OFFERED.search(sentence) and relocation is None:
            relocation = "offered"
            note("relocation")
        if _TRAVEL.search(sentence) and not _NO_TRAVEL.search(sentence):
            travel = True
            note("travel")
        if not _ELIGIBILITY_WORDS.search(sentence):
            for match in _PAREN_REMOTE.finditer(sentence):
                inner = match.group(1)
                zone = _TIMEZONE.search(inner)
                if zone:
                    restrictions.append({"kind": "timezone", "value": zone.group(1).strip(), "evidence": note("timezone_restriction")})
                elif re.search(_COUNTRY, inner):
                    restrictions.append({"kind": "country", "value": inner.strip(), "evidence": note("country_restriction")})
            if not any(r["kind"] == "timezone" for r in restrictions):
                zone = _TIMEZONE.search(sentence)
                if zone and _REMOTE.search(sentence):
                    restrictions.append({"kind": "timezone", "value": zone.group(1).strip(), "evidence": note("timezone_restriction")})
            country = _COUNTRY_RESTRICTION.search(sentence)
            if country and not any(r["kind"] == "country" for r in restrictions):
                restrictions.append({"kind": "country", "value": country.group(1), "evidence": note("country_restriction")})
            for prefix in _STATE_RESTRICTION.finditer(sentence):
                states = _STATE_LIST.match(sentence, prefix.end())
                if states and (_REMOTE.search(sentence) or re.search(r"\breside|live|located|based|residents\b", prefix.group(0), re.IGNORECASE)):
                    restrictions.append({"kind": "state", "value": states.group(1), "evidence": note("state_restriction")})
                    break
            city = _CITY_RADIUS.search(sentence)
            if city:
                restrictions.append({"kind": "city", "value": city.group(1), "evidence": note("city_restriction")})
            students = _STUDENTS_ONLY.search(sentence)
            if students:
                restrictions.append({"kind": "students", "value": students.group(1), "evidence": note("student_restriction")})
        evidence.extend(noted)

    # "Hybrid (3 days in office)" is one arrangement; Onsite stays only when
    # the posting says on-site in so many words (as in Phase 3C).
    if "Hybrid" in arrangements and "Onsite" in arrangements and not re.search(
            r"\bon[- ]?site\b", posting.text, re.IGNORECASE):
        arrangements.remove("Onsite")
    if "Remote" in arrangements and "Onsite" in arrangements and "Hybrid" not in arrangements:
        conflicts.append({"kind": "location", "detail": "The posting says the role is remote and also that it is in an office.",
                          "evidence": [remote_evidence, onsite_evidence]})
    board_remote = bool(_REMOTE.search(posting.location))
    if board_remote and arrangements and "Onsite" in arrangements and "Remote" not in arrangements and "Hybrid" not in arrangements:
        conflicts.append({"kind": "location", "detail": "The job board lists it as remote; the description says it is onsite.",
                          "evidence": [onsite_evidence]})
    if not arrangements:
        for name, pattern in (("Remote", _REMOTE), ("Hybrid", _HYBRID), ("Onsite", _ONSITE)):
            if pattern.search(posting.location) or pattern.search(posting.title):
                arrangements.append(name)
        arrangement_source = "job_board" if arrangements else None
    else:
        arrangement_source = "description"

    return {
        "arrangements": arrangements, "arrangement_source": arrangement_source,
        "restrictions": restrictions, "office_days": office_days, "relocation": relocation, "travel": travel,
        "evidence": evidence,
    }


def _read_compensation(posting, details, title=""):
    """
    (pay, supplementary, not_pay). Phase 4D.1 (rules 4d1.1, services/pay_reader.py):
    - pay: this opening's own pay only ("salary", "stipend", "one_time"), plus
      the "unpaid" and "commission_only" markers; the job board's amounts
      when the text states none.
    - supplementary: commission, bonuses, incentives, on-target earnings,
      education assistance, relocation and allowances, kept apart and never
      shown as the job's pay (before 4D.1 a commission, another job's salary
      or a reimbursement could be read as pay, or bonuses were dropped).
    - not_pay: amounts that look like pay but are not this job's (another
      role's, future, comparisons, tips), each with its reason.
    Phase 4C still holds: "$" alone is no currency and no period is
    inferred from the size of an amount.
    """
    pay, supplementary, not_pay = [], [], []
    readings = pay_reader.read_amounts(posting.text, posting.sentences, title)
    by_sentence = {}
    for reading in readings:
        by_sentence.setdefault(reading["sentence"][0], []).append(reading)

    for start, end, line in posting.sentences:
        sentence = posting.text[start:end]
        here = by_sentence.get(start, [])
        if pay_reader.commission_only(sentence):
            pay.append({"kind": "commission_only", "min": None, "max": None, "period": None, "currency": None,
                        "location": None, "source": "description",
                        "evidence": _ev(posting.text, start, end, line, "commission_only")})
        if pay_reader.unpaid(sentence) and not here:
            pay.append({"kind": "unpaid", "min": None, "max": None, "period": None, "currency": None, "location": None,
                        "source": "description", "evidence": _ev(posting.text, start, end, line, "unpaid")})
            continue
        for reading in here:
            evidence = _ev(posting.text, reading["start"], reading["end"], line, "pay_amount")
            context = _ev(posting.text, start, end, line, "pay_sentence")
            if reading["reason"]:
                if reading["reason"] != "unrelated":
                    not_pay.append({"reason": reading["reason"], "source": "description", "evidence": evidence,
                                    "context": context})
                continue
            item = {
                "kind": reading["kind"], "min": reading["min"], "max": reading["max"], "period": reading["period"],
                "currency": reading["currency"], "symbol": reading["symbol"], "location": reading["place"],
                "source": "description", "assumed": [], "span": [reading["start"], reading["end"]],
                "evidence": evidence, "context": context,
            }
            (pay if reading["kind"] in pay_reader.PAY_KINDS else supplementary).append(item)

    if not any(item["kind"] in pay_reader.PAY_KINDS for item in pay):
        low, high = details.get("salary_min"), details.get("salary_max")
        if isinstance(low, (int, float)) or isinstance(high, (int, float)):
            pay.append({
                "kind": "salary", "min": low if low is not None else high, "max": high if high is not None else low,
                # Phase 4C: the job board states neither currency nor period,
                # so neither is given (before: US dollars, and per year above
                # 1,000 - the Phase 3C convention, marked "assumed").
                "period": None, "currency": None, "symbol": None, "location": None, "source": "job_board",
                "evidence": None, "assumed": [],
            })
    return pay, supplementary, not_pay


def _read_eligibility(posting, conflicts):
    result = {
        "work_authorization_required": None, "sponsorship": "not_stated", "no_future_sponsorship": None,
        "citizenship_required": None, "permanent_residents_accepted": None, "clearance": None,
        "export_control": None, "cpt_opt": None, "enrollment_required": None, "statements": [],
    }
    sponsorship = {}

    for start, end, line in posting.sentences:
        sentence = posting.text[start:end]
        topics = []
        for clause_start, clause_end in _clauses(posting.text, start, end):
            clause = posting.text[clause_start:clause_end]
            if _WORK_AUTH.search(clause) and _WORK_AUTH_CUE.search(clause):
                result["work_authorization_required"] = True
                topics.append("work_authorization")
            if _SPONSOR_WORD.search(clause) or re.search(r"\bvisa", clause, re.IGNORECASE):
                kind = None
                if _NO_SPONSOR.search(clause):
                    kind = "no_sponsorship"
                    if _FUTURE.search(clause):
                        result["no_future_sponsorship"] = True
                elif _MAY_SPONSOR.search(clause):
                    kind = "may_sponsor"
                elif _WILL_SPONSOR.search(clause):
                    kind = "will_sponsor"
                if kind:
                    sponsorship.setdefault(kind, _ev(posting.text, start, end, line, kind))
                    topics.append("sponsorship")
            if _CPT_OPT.search(clause):
                if _CPT_NO.search(clause):
                    result["cpt_opt"] = "not_accepted"
                elif _CPT_YES.search(clause):
                    result["cpt_opt"] = "accepted"
                elif result["cpt_opt"] is None:
                    result["cpt_opt"] = "mentioned"
                topics.append("cpt_opt")
        if _CITIZEN_REQUIRED.search(sentence) and not re.search(r"\bcitizenship (?:is )?not required\b", sentence, re.IGNORECASE):
            result["citizenship_required"] = True
            topics.append("citizenship")
            if _PERMANENT_RESIDENT.search(sentence):
                result["permanent_residents_accepted"] = True
        if _CLEARANCE.search(sentence) and result["clearance"] is None:
            result["clearance"] = _clearance_value(sentence)
            topics.append("clearance")
        if _EXPORT.search(sentence):
            result["export_control"] = True
            topics.append("export_control")
        if _ENROLLMENT.search(sentence):
            result["enrollment_required"] = True
            topics.append("enrollment")
        for topic in dict.fromkeys(topics):
            result["statements"].append({"topic": topic, "evidence": _ev(posting.text, start, end, line, topic)})

    if "no_sponsorship" in sponsorship and ({"will_sponsor", "may_sponsor"} & set(sponsorship)):
        result["sponsorship"] = "conflicting"
        other = sponsorship.get("will_sponsor") or sponsorship.get("may_sponsor")
        conflicts.append({"kind": "sponsorship", "detail": "The posting says both that it does and does not sponsor visas.",
                          "evidence": [sponsorship["no_sponsorship"], other]})
    elif sponsorship:
        result["sponsorship"] = next(k for k in ("no_sponsorship", "may_sponsor", "will_sponsor") if k in sponsorship)
    result["sponsorship_evidence"] = list(sponsorship.values())
    return result


def understand_posting(title, description, search_details=None, location=None, prepared=None):
    """What the posting says. See the module docstring. prepared: posting_text(description), if already made."""
    qualification_reader.reset_memo()  # Phase 4D.2.3 (performance): years read once per clause of this posting
    posting = _Posting(title, description, location, prepared)
    details = search_details or {}
    conflicts = []

    classes, groups, skill_conflicts = _read_skills(posting)
    conflicts.extend(skill_conflicts)
    alternatives = _alternatives(posting)
    # Phase 4D.2: the employment types are read first (an internship the posting describes is its level);
    # their conflicts keep their place in the list.
    employment_conflicts = []
    employment = _read_employment(posting, details, employment_conflicts)
    experience = _read_experience(posting, alternatives, conflicts, employment)
    education = _read_education(posting, alternatives)
    for group in alternatives:
        del group["_span"]
        del group["_consumed"]
        # Phase 4D.2.3 (R8): the posting asks for a completed degree; shown with the requirement everywhere.
        if group.get("options") and any("degree" in option for option in group["options"]):
            completed = bool((education or {}).get("status") == "completed"
                             or _COMPLETED.search((group.get("evidence") or {}).get("quote") or ""))
            if completed:
                group["completed_required"] = True

    compensation, supplementary, not_pay = _read_compensation(posting, details, title)

    # A skill inside an "or" group that is required elsewhere on its own is
    # simply required; the group stays as the posting wrote it.
    return {
        "rules_version": RULES_VERSION,
        "truncated": posting.truncated,
        "skill_classes": classes,
        "ambiguous_mentions": [
            {"skill": m["skill"], "text": m["text"], "start": m["start"], "end": m["end"]} for m in posting.ambiguous
        ],
        "groups": groups + alternatives,
        "experience": experience,
        "education": education,
        "graduation_window": _read_graduation(posting),
        "employment_types": conflicts.extend(employment_conflicts) or employment,
        "location": _read_location(posting, conflicts),
        "compensation": compensation,
        "supplementary_compensation": supplementary,
        "compensation_not_pay": not_pay,
        "eligibility": _read_eligibility(posting, conflicts),
        "conflicts": conflicts,
        "ignored": posting.ignored,
    }


def _group_skills(group):
    names = set()
    for item in group.get("items", []):
        names |= _group_skills(item) if isinstance(item, dict) else {item}
    return names


def requirement_units(result):
    """
    The posting's required and preferred skills as units to satisfy: a
    group ("Python or Java", "two of ...") is one unit, so its options are
    never counted as separate missing requirements. Alternative
    qualifications (degree or experience) are not skill units. No scoring
    here (Phase 3C.1 does not compare a person with the posting).
    """
    units, grouped = [], set()

    for group in result["groups"]:
        if group["type"] == "alternative":
            continue
        grouped |= _group_skills(group)
        units.append({key: value for key, value in group.items() if key != "evidence"})
    for cls in ("required", "preferred"):
        for item in result["skill_classes"][cls]:
            if item["skill"] not in grouped:
                units.append({"type": "skill", "skill": item["skill"], "class": cls})
    return units
