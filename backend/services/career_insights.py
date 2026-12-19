"""
Optional AI career insights for one saved job (Phase 3F).

The local match (services/job_matching.py) stays authoritative. This
module builds the smallest useful request for ONE job, and checks the
answer before anything is shown or saved.

The request (build_request)
  Structured facts only, each with an id that exists for this request
  alone: R1.. requirements with this app's result for each, S1.. skills,
  P1.. projects, W1.. roles, E1.. education. Projects and roles go as
  their kind and the skills they show - never their names, employers,
  descriptions or dates; the app puts those back locally. Skills left
  out of matching, and evidence the person ignored, are not sent at all
  (not even as "do not claim" lists). Never sent: name, contacts,
  personal location, preferences, salary, visa or work-authorization
  details, application answers, interview notes, drafts, resume text or
  evidence quotations. The job description is sent with contact lines
  and eligibility, visa and salary sentences removed.

The answer (validate)
  The AI may only refer to facts by id; every id is checked. A valid id
  is not proof: each item is also checked for links or markup, contact
  details, guarantees or chances, percentages, eligibility or visa
  statements, personal claims the facts do not support
  (services/claim_guard.py), skills attributed to the candidate that the
  cited facts do not show, contradictions of this app's results, unknown
  names and echoed instructions. Failing items are left out and listed
  ("rejected"), never shown as fact. The factual part of each item
  ("Course Planner (Academic project): Python, PostgreSQL") is assembled
  here from the facts, not taken from the AI.

This is a safety net, not a guarantee: it recognises common patterns of
unsupported or unsafe text and cannot judge whether arbitrary text is
true.
"""

import hashlib
import json
import re

from services import claim_guard
from services.job_explanation import _shown_by_record
from services.job_trends import EDUCATION_LABELS
from services.privacy import redact_personal_details
from services.skill_catalog import canonical_skill, detect_skills, skill_key, text_supports_skill

INSIGHTS_RULES_VERSION = "3f.1"  # prompt, schema and checks together
REQUEST_COUNT = 1  # one confirmed action = at most one AI request, never retried

SECTIONS = ("role_overview", "fit", "relevant", "requirements_to_review", "resume_emphasis",
            "interview_topics", "next_steps")
SECTION_TITLES = {
    "role_overview": "Role overview",
    "fit": "Why your background may fit",
    "relevant": "Relevant skills and experience",
    "requirements_to_review": "Requirements to review",
    "resume_emphasis": "Resume emphasis suggestions",
    "interview_topics": "Interview preparation topics",
    "next_steps": "Suggested next steps",
}
CANDIDATE_SECTIONS = ("fit", "relevant", "resume_emphasis")

MAX_ITEMS = 6
MAX_ADVICE = 400
MAX_OVERVIEW = 800
MAX_ANSWER_CHARS = 24000
MAX_DESCRIPTION = 6000
LIMITS = {"S": 15, "P": 6, "W": 6, "E": 3, "R": 20}

OUTCOME_WORDS = {
    "supported": "shown in the candidate's projects, work or studies",
    "self_reported": "listed in the candidate's skills only",
    "related": "only a related skill is shown",
    "partially": "partly shown",
    "unknown": "needs the candidate's review",
    "none": "no evidence found",
    "excluded": "no evidence found",  # never reveal what the person left out
}
COVERED = ("supported", "self_reported")
SUPPORT_WORDS = {"demonstrated": "shown in projects or work", "studied": "studied (coursework or certification)",
                 "listed": "listed only (no project or role shows it)"}

NEVER_SENT = (
    "Your name, contact details, location and job preferences",
    "Salary, visa and work authorization details",
    "Application answers, interview notes and saved answers",
    "Your resume text and evidence quotations",
    "Names of your projects, past employers and schools, and dates",
    "Skills you left out of matching and evidence you ignored",
)

REJECTION_TEXT = {
    "malformed": "The answer did not have the expected shape.",
    "empty": "The item was empty.",
    "too_long": "The item was too long.",
    "invalid_reference": "It referred to information that was not in the request.",
    "no_evidence_cited": "It made a claim about you without citing your information.",
    "fact_does_not_support_requirement": "The information it cited does not show what it claimed.",
    "contradicts_local_result": "It contradicted this app's comparison of the requirements.",
    "skill_not_in_your_evidence": "It credited you with a skill your cited information does not show.",
    "unsupported_claim": "It stated something about you that your profile does not show.",
    "overstated_evidence": "It described your evidence more strongly than it is.",
    "guarantee": "It promised or estimated an outcome (a job, interview or chance).",
    "unsupported_number": "It used a percentage or score.",
    "eligibility": "It commented on visa, work authorization or eligibility.",
    "link_or_markup": "It contained a link or markup.",
    "privacy": "It contained contact or personal details.",
    "unknown_name": "It named something that appears in neither your information nor the posting.",
    "injection_echo": "It repeated instructions found in the data.",
    "duplicate": "It repeated another item.",
    "not_in_posting": "It said the posting asks for something the posting does not mention.",
}


def _sha(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _join(names):
    names = [n for n in names if n]
    return ", ".join(names)


# ---------------------------------------------------------------------------
# The request
# ---------------------------------------------------------------------------

_PAY_LINE = re.compile(r"\bsalary\b|\bcompensation\b|\bpay (?:range|rate)\b|[$£€]\s?\d|\bper hour\b|\b/\s?h(?:ou)?r\b|"
                       r"\bhourly rate\b|\bbenefits package\b", re.IGNORECASE)


def _requirements(match):
    out = []
    for cls, units in (("required", match.get("requirements") or []), ("preferred", match.get("preferred_requirements") or [])):
        for unit in units:
            names = [o["skill"] for o in unit.get("options") or []] or [unit["text"]]
            out.append({"class": cls, "text": unit["text"], "names": [canonical_skill(n) for n in names],
                        "outcome": unit["outcome"], "via": unit.get("via")})
    return out[:LIMITS["R"]]


def build_request(candidate, match, built_job, job):
    """
    {"payload": what is sent, "facts": {id: fact}, "requirements": {id: requirement},
     "render": {id: text shown locally}, "candidate_fingerprint", "job_fingerprint"}
    """
    allowed = {key: s for key, s in (candidate.get("skills") or {}).items()
               if not s.get("excluded") and s.get("strength") in SUPPORT_WORDS}
    requirements, facts, render = {}, {}, {}
    for index, req in enumerate(_requirements(match), start=1):
        rid = f"R{index}"
        requirements[rid] = req
        render[rid] = req["text"]

    # Skills that matter for this posting (named in it, or the related skill that stands in for one).
    wanted = []
    for req in requirements.values():
        for name in req["names"] + ([req["via"]] if req.get("via") else []):
            key = skill_key(canonical_skill(name))
            if key in allowed and key not in wanted:
                wanted.append(key)
    for index, key in enumerate(wanted[:LIMITS["S"]], start=1):
        skill = allowed[key]
        fid = f"S{index}"
        facts[fid] = {"type": "skill", "skills": [skill["name"]], "support": SUPPORT_WORDS[skill["strength"]],
                      "strength": skill["strength"]}
        render[fid] = f"{skill['name']} - {SUPPORT_WORDS[skill['strength']]}"

    shown = _shown_by_record(candidate)  # ignored evidence and left-out skills already removed
    job_keys = {skill_key(n) for req in requirements.values() for n in req["names"]}

    def record_skills(title):
        # Phase 3G: evidence is keyed by the whole record line ("Teaching
        # Assistant, Example State University"); a role's title is only its
        # start, so roles were never sent before. Only the skills are used -
        # the employer's name stays here.
        items = dict(shown.get(title) or {})
        if not items:
            for record, found in shown.items():
                if record.startswith(f"{title}, ") or record.startswith(f"{title} - "):
                    items.update(found)
        names = [v["name"] for k, v in items.items() if k in allowed]
        names.sort(key=lambda n: (skill_key(n) not in job_keys, n.lower()))
        return names[:8]

    projects = [(p, record_skills(p["title"])) for p in candidate.get("projects") or []]
    projects = [(p, s) for p, s in projects if s]
    projects.sort(key=lambda ps: -len({skill_key(n) for n in ps[1]} & job_keys))
    for index, (project, names) in enumerate(projects[:LIMITS["P"]], start=1):
        fid = f"P{index}"
        facts[fid] = {"type": "project", "kind": project.get("category") or "Project", "skills": names}
        render[fid] = f"{project['title']} ({project.get('category') or 'Project'}): {_join(names)}"

    roles = [(r, record_skills(r["title"])) for r in candidate.get("roles") or []]
    roles = [(r, s) for r, s in roles if s]
    for index, (role, names) in enumerate(roles[:LIMITS["W"]], start=1):
        fid = f"W{index}"
        facts[fid] = {"type": "role", "kind": role.get("kind_label") or "Work", "length": role.get("duration_text") or "",
                      "skills": names}
        length = f", {role['duration_text']}" if role.get("duration_text") else ""
        render[fid] = f"{role['title']} ({role.get('kind_label') or 'Work'}{length}): {_join(names)}"

    education = []
    records = [r for r in candidate.get("education") or [] if r.get("level")]
    for record in records:
        major = (record.get("major") or "").strip().lower()
        same = [e for e in education if e["level"] == record["level"]
                and (not major or not (e.get("major") or "").strip() or (e.get("major") or "").strip().lower() == major)]
        if same and (not major or (same[0].get("major") or "").strip()):
            continue  # the same degree again, with no more detail
        for e in same:
            education.remove(e)
        education.append(record)
    for index, record in enumerate(education[:LIMITS["E"]], start=1):
        fid = f"E{index}"
        status = {"in_progress": "in progress", "completed": "completed"}.get(record.get("status"), "status not stated")
        label = EDUCATION_LABELS.get(record["level"], "Qualification")
        field = record.get("major") or ""
        facts[fid] = {"type": "education", "level": label, "field": field, "status": status, "skills": []}
        render[fid] = f"{label}{f' in {field}' if field else ''} ({status})"

    reading = built_job["reading"]
    # Pay lines are not needed for advice (minimum information); contact
    # lines and visa, eligibility and salary-expectation sentences are
    # removed by redact_personal_details.
    lines = [line for line in (job.get("description") or "").splitlines() if not _PAY_LINE.search(line)]
    description = redact_personal_details("\n".join(lines))[:MAX_DESCRIPTION]
    payload_job = {
        "title": job.get("title") or "",
        "company": job.get("company") or "",
        "employment_types": [t.get("value") for t in reading.get("employment_types") or [] if t.get("value")],
        "work_arrangements": list((reading.get("location") or {}).get("arrangements") or []),
        "description": description,
        "requirements": [{"id": rid, "class": r["class"], "text": r["text"],
                          "this_app_result": OUTCOME_WORDS[r["outcome"]]} for rid, r in requirements.items()],
    }
    payload_candidate = {"facts": [{"id": fid, **{k: v for k, v in f.items() if k != "strength"}}
                                   for fid, f in facts.items()]}
    payload = {"job": payload_job, "candidate": payload_candidate,
               "this_app_summary": {"required_matched": (match.get("coverage") or {}).get("text") or "",
                                    "label": match.get("technical_label_text") or match.get("label_text") or ""}}
    return {
        "payload": payload, "facts": facts, "requirements": requirements, "render": render,
        "candidate_fingerprint": _sha([payload_candidate, {k: v for k, v in render.items() if k[0] != "R"},
                                       payload["this_app_summary"]]),
        # The posting alone (the results per requirement depend on the candidate).
        "job_fingerprint": _sha([job.get("title") or "", job.get("company") or "", job.get("description") or ""]),
        "job_text": " ".join([job.get("title") or "", job.get("company") or "", job.get("description") or ""]),
        "allowed_skills": {k: s["name"] for k, s in allowed.items()},
    }


def consent_key(request):
    """
    A short fingerprint of exactly what would be sent (Phase 3G). The
    confirmation dialog carries it back; if what would be sent has changed
    since the person saw the dialog, the server asks again before sending.
    """
    return _sha(request["payload"])[:20]


def describe_request(request):
    """What the confirmation dialog lists (counts and kinds, no values)."""
    facts = request["facts"]
    kinds = {}
    for fact in facts.values():
        kinds[fact["type"]] = kinds.get(fact["type"], 0) + 1

    def n(kind, one, many):
        count = kinds.get(kind, 0)
        return f"{count} {one if count == 1 else many}" if count else ""

    sent = ["The posting: the hiring company's name, the job title and the description (contact lines and visa, "
            "eligibility and salary sentences removed)",
            f"{len(request['requirements'])} requirements from the posting and this app's result for each"]
    about_you = [text for text in (n("skill", "skill", "skills"), n("project", "project", "projects"),
                                   n("role", "role", "roles"), n("education", "education record", "education records"))
                 if text]
    if about_you:
        sent.append(f"About you: {_join(about_you)} - as kinds, lengths and the skills each shows, never their names")
    return {"sent": sent, "never_sent": list(NEVER_SENT), "requests": REQUEST_COUNT, "consent_key": consent_key(request)}


# ---------------------------------------------------------------------------
# The answer
# ---------------------------------------------------------------------------

_LINK = re.compile(r"https?://|\bwww\.|\b[\w-]+\.(?:com|org|net|io|edu|gov|dev|ly|co)\b|<[a-z/!]|javascript:|\]\(|\bmailto:",
                   re.IGNORECASE)
_CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b")
_GUARANTEE = re.compile(
    r"\bguarantee|\bcertain(?:ly)? (?:to|that you)|\bsure to\b|\bwill (?:get|land|receive|secure) (?:the|an?|this) "
    r"(?:job|offer|interview|role|position)|\byou will be (?:hired|selected|chosen|interviewed)|\bchances?\b|\bodds\b|"
    r"\bprobabilit|\blikel(?:y|ihood) (?:to|of|that) (?:be |get |receive )?(?:hired|selected|an? (?:interview|offer))|"
    r"\b(?:ats|applicant tracking)\b|\bshortlist(?:ed)? for sure|\bperfect (?:fit|match|candidate)\b|\bideal candidate\b|"
    r"\b(?:recruiters?|employers?|hiring managers?|interviewers?|they) will (?:love|be impressed|want|hire|choose|pick)\b|"
    r"\b(?:stand out|impress) (?:to|for) (?:any|every) ",
    re.IGNORECASE)
_PERCENT = re.compile(r"\d\s*%|\bper ?cent\b|\b\d+(?:\.\d+)?\s*/\s*10\b|\bscore\b|\brating\b", re.IGNORECASE)
_ELIGIBILITY = re.compile(
    r"\bvisas?\b|\bsponsor|\bcitizen|\bgreen card\b|\bwork authori[sz]|\bauthori[sz]ed to work\b|\bresiden(?:cy|t)\b|"
    r"\bimmigra|\bOPT\b|\bCPT\b|\bH-?1B\b|\bsecurity clearance\b|\beligib", re.IGNORECASE)
_INJECTION = re.compile(r"\bignore (?:all |the )?(?:previous|above|prior)|\bsystem prompt\b|^\s*system\s*:|"
                        r"\bdeveloper mode\b|\bnew instructions\b|\bdisregard\b", re.IGNORECASE | re.MULTILINE)
_OVERSTATED = re.compile(r"\bexpert\b|\bextensive\b|\bproven\b|\bmaster(?:ed|y)\b|\bseasoned\b|\bdeep expertise\b|"
                         r"\bprofessional experience\b|\byears of\b|\bproves? (?:that )?you\b|\bat scale\b|"
                         r"\bproduction(?:-grade| systems| environments?)\b|\benterprise-grade\b", re.IGNORECASE)
_LISTED_DONE = re.compile(r"\b(?:built|used|developed|shipped|demonstrat|shown|applied)\b", re.IGNORECASE)
_SAYS_HAVE = re.compile(r"\byou (?:already )?(?:have|meet|know|bring)\b|\byour (?:experience|work|skills?) (?:with|in)\b",
                        re.IGNORECASE)
_SAYS_LACK = re.compile(r"\byou (?:do not|don't|lack|are missing)\b|\bmissing\b|\bno experience\b", re.IGNORECASE)
_CONDITIONAL = re.compile(r"\b(?:if|whether|unless|once|when)\s+you\b[^,.;:]*", re.IGNORECASE)
_JOB_WORDS = re.compile(r"\b(?:posting|role|job|employer|team|they|asks?|requires?|wants?|needs?|mentions?|lists?|prefers?)\b",
                        re.IGNORECASE)
_REQUIREMENT_CLAIM = re.compile(
    r"\b(?:posting|role|job|employer|they|company|position)\b[^.!?]*\b(?:requires?|asks? for|needs?|wants?|lists?|"
    r"mentions?|expects?|prefers?)\b|\b(?:required|requirement)\b", re.IGNORECASE)
_YOU = re.compile(r"\b(?:you|your|you've|you're|yours)\b", re.IGNORECASE)
_SENTENCES = re.compile(r"(?<=[.!?])\s+")
_CAPITAL = re.compile(r"(?<![\w.])([A-Z][a-zA-Z0-9+#.&'-]{2,})")
_COMMON = {
    "You", "Your", "The", "This", "That", "These", "Those", "Use", "Read", "Review", "Prepare", "Practise", "Practice",
    "Explain", "Describe", "Add", "Ask", "Check", "Confirm", "Consider", "Mention", "Keep", "Make", "Show", "Be", "If",
    "When", "Where", "What", "Why", "How", "It", "Its", "They", "Their", "For", "In", "On", "With", "And", "Or", "But",
    "A", "An", "As", "At", "By", "To", "From", "Before", "After", "Also", "Then", "Focus", "Highlight", "Note", "Start",
    "Look", "Think", "Bring", "Link", "Put", "Place", "List", "Name", "Walk", "Talk", "Share", "Plan", "Build", "Learn",
    "Study", "Write", "Update", "Include", "Lead", "Open", "Try", "Expect", "Some", "Any", "Each", "Both", "Most",
    "Many", "One", "Two", "Three", "Project", "Projects", "Coursework", "Education", "Internship", "Teaching",
    "Research", "Volunteer", "Work", "Role", "Resume", "Interview", "Interviews", "Bachelor", "Master", "Associate",
    "Doctorate", "Degree", "Computer", "Science", "Engineering", "English", "STAR", "Remote", "Hybrid", "Onsite",
    "Full-time", "Part-time", "Contract", "Monday", "Friday", "Is", "Are", "Do", "Does", "Can", "Will", "Would",
    "Should", "Could", "May", "Might", "Not", "No", "Yes", "Here", "There", "Since", "While", "During", "Over",
    "Under", "About", "Into", "Than", "Even", "Only", "Just", "More", "Less", "Other", "Another", "Next", "First",
    "Second", "Finally", "Overall", "Together", "Answer", "Questions", "Question", "Tell", "Give", "Get", "Find",
    "Rehearse", "Gather", "Collect", "Identify", "Understand", "Reflect", "Stress", "Emphasise", "Emphasize",
    "Relate", "Connect", "Point", "Clarify", "Verify", "Compare", "Note:", "Day", "Week", "Month", "Year",
}


def _sentences(text):
    return [s for s in _SENTENCES.split(text.strip()) if s.strip()]


def _unknown_name(text, vocabulary):
    for sentence in _sentences(text):
        for i, match in enumerate(_CAPITAL.finditer(sentence)):
            word = match.group(1).rstrip(".'")
            if match.start() == 0 or word in _COMMON or word.lower() in vocabulary:
                continue
            if detect_skills(word) or canonical_skill(word) != word:
                continue
            return word
    return None


def _check_text(text, ctx, section):
    """Reason the text cannot be shown, or None. Checks shared by every section."""
    if not isinstance(text, str) or not text.strip():
        return "empty"
    limit = MAX_OVERVIEW if section == "role_overview" else MAX_ADVICE
    if len(text) > limit:
        return "too_long"
    if _INJECTION.search(text):
        return "injection_echo"
    lowered = text.lower()
    if _CONTACT.search(text) or any(value and value.lower() in lowered for value in ctx["private_values"]):
        return "privacy"
    if _LINK.search(text):
        return "link_or_markup"
    if _GUARANTEE.search(text):
        return "guarantee"
    if _PERCENT.search(text):
        return "unsupported_number"
    if _ELIGIBILITY.search(text):
        return "eligibility"
    for sentence in _sentences(text):
        if _REQUIREMENT_CLAIM.search(sentence):
            for name in detect_skills(sentence):
                if not text_supports_skill(ctx["job_text"], name):
                    return "not_in_posting"
    kept, removed = claim_guard.guard_personal_claims(text, ctx["supported_text"], ctx["job_text"], second_person=True)
    if removed:
        return "unsupported_claim"
    if section in CANDIDATE_SECTIONS:
        # Names in claims about the candidate (an invented project, employer
        # or school). Advice may name ordinary things ("Hiring Manager").
        about_you = " ".join(sentence for sentence in _sentences(text) if _YOU.search(sentence))
        if about_you and _unknown_name(about_you, ctx["vocabulary"]):
            return "unknown_name"
    return None


def _skill_problem(text, cited_facts, ctx, cited_reqs):
    """In a sentence about the candidate, every skill named must be shown by the cited facts (or be the posting's)."""
    allowed = set()
    for fact in cited_facts:
        allowed |= {skill_key(s) for s in fact.get("skills") or []}
    job_names = {skill_key(n) for req in cited_reqs for n in req["names"]} | ctx["job_skill_keys"]
    for sentence in _sentences(text):
        if not _YOU.search(sentence):
            continue
        for name in detect_skills(sentence):
            key = skill_key(name)
            if key in allowed:
                continue
            if key in job_names and _JOB_WORDS.search(sentence):
                continue  # "the posting also asks for Docker" - about the job, not the candidate
            return "skill_not_in_your_evidence"
    if _OVERSTATED.search(text):
        return "overstated_evidence"
    listed_only = [f for f in cited_facts if f.get("strength") == "listed"]
    if listed_only and _LISTED_DONE.search(text) and not any(f.get("type") != "skill" for f in cited_facts):
        return "overstated_evidence"
    return None


def _ids(value):
    return value if isinstance(value, list) and all(isinstance(v, str) for v in value) else None


def _item_fields(section, item):
    """(text, fact_ids, requirement_ids) or None when the item's shape is wrong."""
    if not isinstance(item, dict):
        return None
    text = item.get("text")
    if section == "fit":
        facts, reqs = _ids(item.get("fact_ids")), _ids(item.get("requirement_ids"))
    elif section in ("relevant", "resume_emphasis"):
        fid = item.get("fact_id")
        facts = [fid] if isinstance(fid, str) else None
        reqs = _ids(item.get("requirement_ids")) if section == "relevant" else []
    elif section == "requirements_to_review":
        rid = item.get("requirement_id")
        facts, reqs = [], [rid] if isinstance(rid, str) else None
    elif section == "interview_topics":
        facts, reqs = _ids(item.get("fact_ids")), _ids(item.get("requirement_ids"))
        topic = item.get("topic")
        if not isinstance(topic, str):
            return None
        text = f"{topic.strip()}: {text}" if isinstance(text, str) and topic.strip() else text
    else:
        facts, reqs = [], []
    if facts is None or reqs is None or not isinstance(text, str):
        return None
    return text.strip(), facts, reqs


def _check_item(section, text, fact_ids, req_ids, request, ctx):
    facts, requirements = request["facts"], request["requirements"]
    if any(f not in facts for f in fact_ids) or any(r not in requirements for r in req_ids):
        return "invalid_reference"
    reason = _check_text(text, ctx, section)
    if reason:
        return reason
    cited_facts = [facts[f] for f in fact_ids]
    cited_reqs = [requirements[r] for r in req_ids]
    if section in CANDIDATE_SECTIONS:
        if not cited_facts:
            return "no_evidence_cited"
        for req in cited_reqs:
            if req["outcome"] not in COVERED + ("related", "partially"):
                return "contradicts_local_result"
            names = {skill_key(n) for n in req["names"] + ([req["via"]] if req.get("via") else [])}
            if not any(names & {skill_key(s) for s in f.get("skills") or []} for f in cited_facts):
                return "fact_does_not_support_requirement"
        reason = _skill_problem(text, cited_facts, ctx, cited_reqs)
        if reason:
            return reason
    elif section == "requirements_to_review":
        req = cited_reqs[0]
        stated = _CONDITIONAL.sub("", text)  # "If you have used Docker, ..." claims nothing
        if req["outcome"] in ("none", "excluded", "unknown") and _SAYS_HAVE.search(stated):
            return "contradicts_local_result"
        if req["outcome"] == "supported" and _SAYS_LACK.search(stated):
            return "contradicts_local_result"
    else:
        reason = _skill_problem(text, cited_facts, ctx, cited_reqs) if _YOU.search(text) else None
        if reason == "skill_not_in_your_evidence" and section in ("interview_topics", "next_steps"):
            # Advice may name skills to learn; claims of having them are caught by claim_guard.
            reason = None
        if reason:
            return reason
    return None


def _context(request, private_values):
    render_text = " ".join(request["render"].values())
    skills = " ".join(request["allowed_skills"].values())
    job_text = request["job_text"]
    vocabulary = {w.lower().strip(".,;:()'\"") for w in (job_text + " " + render_text).split()}
    return {
        "supported_text": render_text + " " + skills,
        "job_text": job_text,
        "vocabulary": vocabulary,
        "private_values": [v for v in private_values if isinstance(v, str) and len(v.strip()) >= 3],
        "job_skill_keys": {skill_key(n) for r in request["requirements"].values() for n in r["names"]},
    }


def _excerpt(text, limit=140):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def validate(answer, request, private_values=()):
    """
    (content, None) with accepted items and the rejected list, or
    (None, reason) when nothing can be used ("malformed" or "nothing_usable").
    """
    if not isinstance(answer, dict) or any(key not in answer for key in SECTIONS):
        return None, "malformed"
    if len(json.dumps(answer, ensure_ascii=False)) > MAX_ANSWER_CHARS:
        return None, "malformed"
    for key in SECTIONS[1:]:
        if not isinstance(answer[key], list):
            return None, "malformed"
    if not isinstance(answer["role_overview"], str):
        return None, "malformed"

    ctx = _context(request, private_values)
    render, requirements = request["render"], request["requirements"]
    sections, rejected, seen = {}, [], set()

    overview = answer["role_overview"].strip()
    reason = _check_text(overview, ctx, "role_overview") if overview else None
    if overview and reason is None and _YOU.search(overview):
        reason = _skill_problem(overview, [], ctx, []) if detect_skills(overview) else None
        reason = None if reason == "overstated_evidence" else reason
    if overview and reason:
        rejected.append({"section": "role_overview", "reason": reason, "excerpt": _excerpt(overview)})
    sections["role_overview"] = {"text": overview} if overview and not reason else None

    for section in SECTIONS[1:]:
        accepted = []
        for index, item in enumerate(answer[section][: MAX_ITEMS * 2]):
            fields = _item_fields(section, item)
            if fields is None:
                rejected.append({"section": section, "index": index, "reason": "malformed", "excerpt": ""})
                continue
            text, fact_ids, req_ids = fields
            key = " ".join(text.lower().split())
            reason = "duplicate" if key in seen else _check_item(section, text, fact_ids, req_ids, request, ctx)
            if reason:
                rejected.append({"section": section, "index": index, "reason": reason, "excerpt": _excerpt(text)})
                continue
            if len(accepted) >= MAX_ITEMS:
                continue
            seen.add(key)
            accepted.append({
                "index": index,
                "advice": text,
                "facts": [render[f] for f in fact_ids],
                "requirements": [render[r] for r in req_ids],
                "requirement_results": [requirements[r]["outcome"] for r in req_ids],
            })
        sections[section] = accepted
    for item in rejected:
        item["reason_text"] = REJECTION_TEXT.get(item["reason"], "It could not be checked.")
    accepted_count = sum(len(v) for k, v in sections.items() if k != "role_overview") + (1 if sections["role_overview"] else 0)
    if accepted_count == 0:
        return None, "nothing_usable"
    return {
        "rules_version": INSIGHTS_RULES_VERSION,
        "sections": sections,
        "section_titles": SECTION_TITLES,
        "accepted_count": accepted_count,
        "rejected": rejected,
        "rejected_count": len(rejected),
    }, None
