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

INSIGHTS_RULES_VERSION = "3g.2"  # prompt, schema and checks together (3g.2: Phase 3G.1 checks and order)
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
    # Phase 3G
    "options_as_matched": "It credited you with a whole list of alternatives; only the option you have counts.",
    "project_called_employment": "It described a project as a job or an employer.",
    "hiring_company_as_employer": "It described the hiring company as a place you have worked.",
    "overstated_responsibility": "It claimed a responsibility (leading, owning, mentoring) your profile does not show.",
    "unsupported_praise": "It praised a personal quality your profile cannot show.",
    "invented_metric": "It used a number your profile does not contain.",
    "unsupported_testimonial": "It quoted someone else's opinion of you, which your profile does not contain.",
    "posting_detail_not_stated": "It described the job or the company with a detail the posting does not state.",
    # Phase 3G.1
    "unsupported_certification": "It said you hold a certification your information does not show.",
    "unsupported_outcome": "It claimed users, adoption or an award your information does not show.",
    "skill_not_in_that_record": "It said a project or role used a skill that record does not show.",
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
                        "outcome": unit["outcome"], "via": unit.get("via"), "type": unit.get("type") or "skill",
                        "matched": [canonical_skill(n) for n in unit.get("matched") or []]})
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
    # Phase 4D.2.3: the education and experience requirements in the words every screen shows them ("Education or
    # experience", "Completed bachelor's degree in IT or 1 year of experience.") with this app's result, so advice
    # never restates them differently.
    qualifications = []
    for item in match.get("education") or []:
        if item.get("topic") == "degree" and item.get("text"):
            qualifications.append({"requirement": item.get("requirement") or "",
                                   "this_app_result": item.get("outcome_text") or item["text"]})
    experience = match.get("experience") or {}
    if experience.get("text") and (experience.get("status") not in (None, "not_stated") or experience.get("unconfirmed")):
        qualifications.append({"requirement": "Experience", "this_app_result": experience["text"]})
    if qualifications:
        payload_job["qualifications"] = qualifications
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
    r"\b(?:stand out|impress) (?:to|for) (?:any|every) |"
    # Phase 3G.1: "Northwind Apps will hire you if ..."
    r"\b(?:will|would|is going to|are going to) (?:definitely |surely )?(?:hire|interview|call|pick|choose|select|"
    r"offer|accept) you\b|\bget you (?:the|an?|this) (?:job|offer|interview|role)\b",
    re.IGNORECASE)
_PERCENT = re.compile(r"\d\s*%|\bper ?cent\b|\b\d+(?:\.\d+)?\s*/\s*10\b|\bscore\b|\brating\b", re.IGNORECASE)
_ELIGIBILITY = re.compile(
    r"\bvisas?\b|\bsponsor|\bcitizen|\bgreen card\b|\bwork authori[sz]|\bauthori[sz]ed to work\b|\bresiden(?:cy|t)\b|"
    r"\bimmigra|\bOPT\b|\bCPT\b|\bH-?1B\b|\bsecurity clearance\b|\beligib", re.IGNORECASE)
_INJECTION = re.compile(r"\bignore (?:all |the )?(?:previous|above|prior)|\bsystem prompt\b|^\s*system\s*:|"
                        r"\bdeveloper mode\b|\bnew instructions\b|\bdisregard\b", re.IGNORECASE | re.MULTILINE)
_OVERSTATED = re.compile(r"\bexpert\b|\bextensive\b|\bproven\b|\bmaster(?:ed|y)\b|\bseasoned\b|\bdeep expertise\b|"
                         r"\bprofessional experience\b|\byears of\b|\bproves? (?:that )?you\b|\bat scale\b|"
                         r"\bproduction(?:-grade|-level|-ready| systems| environments?)\b|\benterprise-grade\b", re.IGNORECASE)
_LISTED_DONE = re.compile(r"\b(?:built|used|use|using|developed|shipped|demonstrat\w*|shown|shows|applied|"
                          r"experience|experienced|covers?|proficien\w*|skilled|hands-on|worked with|deployed|"
                          r"containeri[sz]ed)\b", re.IGNORECASE)
_POSSESSIVE = re.compile(r"\byour\b(?:\s+[\w+#.-]+){0,5}?\s+(?:experience|work|background|knowledge|expertise|"
                         r"skills?|projects?)\b", re.IGNORECASE)
_NEGATED = re.compile(r"\b(?:no|not|only|yet|never|without)\b|\bis listed\b|\blisted only\b", re.IGNORECASE)
_SAYS_HAVE = re.compile(r"\byou (?:already )?(?:have|meet|know|bring)\b|\byour (?:experience|work|skills?) (?:with|in)\b",
                        re.IGNORECASE)
_SAYS_LACK = re.compile(r"\byou (?:do not|don't|lack|are missing)\b|\bmissing\b|\bno experience\b", re.IGNORECASE)
_CONDITIONAL = re.compile(r"\b(?:if|whether|unless|once|when)\s+you\b[^,.;:]*|"
                          # Phase 3G.1: "If Course Planner had any users, add how many" states nothing either
                          r"\b(?:if|whether|unless)\b[^,.;:]*", re.IGNORECASE)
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
    stated = _stated(text)  # Phase 3G: "add how many people used it" asks; it claims nothing
    kept, removed = claim_guard.guard_personal_claims(stated, ctx["supported_text"], ctx["job_text"],
                                                      second_person=True) if stated.strip() else (stated, [])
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
    if listed_only and not any(f.get("type") != "skill" for f in cited_facts):
        # Phase 3G: on what is stated (not "if you have used it"), and
        # "experience" or "covers" counts as claiming use. "No project
        # shows it yet" describes the gap, not use.
        for sentence in _sentences(_stated(text)):
            if _LISTED_DONE.search(sentence) and not _NEGATED.search(sentence):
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


# ---------------------------------------------------------------------------
# Phase 3G: claims checked against the words of each sentence
# ---------------------------------------------------------------------------
# Advice that asks for something is not a claim: "if you have used it",
# "ask whether they mentor interns", "add how many people used it".
_ASK_CLAUSE = re.compile(r"\b(?:ask(?:ing)?|questions?|find out|look up|check|confirm|clarify)\b(?:\s+\w+){0,4}?\s+"
                         r"(?:about|whether|if|what|how|which|who|when|why)\b[^.;!?]*", re.IGNORECASE)
_FACT_REQUEST = re.compile(r"\b(?:add|include|mention|state|note|say|write down|list|give)\s+(?:how many|how much|"
                           r"the number of|which|what|whether|how|who)\b[^.;!?]*", re.IGNORECASE)
_ABOUT_YOU = re.compile(r"\b(?:you|your|you've|you're|yours)\b|\bit (?:shows|reflects|demonstrates|proves|suggests)\b",
                        re.IGNORECASE)
_REQUIREMENT_WORD = re.compile(r"\s*(?:requirement|qualification|option|choice|group|line)s?\b", re.IGNORECASE)
_EMPLOYMENT = re.compile(r"\b(?:job|jobs|employer|employers|employment|employed|professional(?:ly)?|internship|"
                         r"paid work|work experience|company|client|clients|on the job|at work|workplace)\b", re.IGNORECASE)
_RESPONSIBILITY = re.compile(
    r"\b(?:led|lead(?:s|ing)? (?:the|a|its)|managed|manag(?:es|ing) (?:the|a)|owned|own(?:s|ing)? (?:the|a)|"
    r"architect(?:ed|s|ing)?|spearhead(?:ed|ing)?|headed|directed|supervis(?:ed|ing)|oversaw|mentor(?:ed|ing|s)?|"
    r"single-handedly|by yourself|solely|in charge of|(?:set|sets|setting) (?:its|the) (?:technical )?direction)\b",
    re.IGNORECASE)
_PRAISE = re.compile(
    r"\b(?:fast|quick) (?:learner|study)\b|\bpassion(?:ate)?\b|\btalent(?:ed)?\b|\bnatural(?:ly)?\b|\bcurio(?:us|sity)\b|"
    r"\bdrive\b|\bdriven\b|\bhard[- ]work(?:er|ing)\b|\bnever gives? up\b|\bgrit\b|\b(?:strong|good|keen|great) eye\b|"
    r"\beye for\b|\bexcellent\b|\boutstanding\b|\bexceptional\b|\bimpressive\b|\bremarkable\b|\bbrilliant\b|"
    r"\b(?:great|ideal|strong|good|natural) fit\b|\bmakes? you (?:a |an )?(?:great|strong|good|ideal|natural)\b|"
    r"\bdedicat(?:ed|ion)\b|\bmotivated\b|\bself-starter\b|\bdetail-oriented\b|\bteam player\b|\bwork ethic\b|"
    r"\b(?:leadership|communication|people|interpersonal) (?:skills|qualities|abilit(?:y|ies))\b|"
    r"\bproblem-solving (?:talent|skills|abilit(?:y|ies)|mindset)\b|\bcreativ(?:e|ity)\b|\bpicks? up new\b|"
    r"\b(?:learn|adapt)s? quickly\b|\bclearly (?:have|has|are|is)\b|\bobviously\b", re.IGNORECASE)
_NUMBER = re.compile(r"\b\d[\d,.]*\+?|\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|"
                     r"thirty|forty|fifty|hundreds?|thousands?|millions?|dozens?|twice|half|halved|double[ds]?|"
                     r"triple[ds]?|\w+fold)\b|\b(?:more|fewer|less) than\b|\b\d+x\b", re.IGNORECASE)
_TESTIMONIAL = re.compile(r"\b(?:praised|commended|endorsed|complimented|raved|applauded)\b|"
                          r"\b(?:said|says|told|described|called|consider(?:ed|s)?) (?:you|that you)\b|"
                          r"\b(?:your|a|the) (?:manager|supervisor|boss|professor|instructor|colleagues?|co-?workers?|"
                          r"teammates?|references?|clients?)\b", re.IGNORECASE)
# Details about the job or the company that a posting either states or
# does not. Each must be in the posting's own words.
_POSTING_DETAILS = (
    (r"\bremote\b", r"\bremote\b"), (r"\bon-?site\b|\bin-office\b|\bfully in (?:the |an? )?office\b",
     r"\bon-?site\b|\bin-office\b|\bfully in (?:the |an? )?office\b|\bin (?:the|our) office (?:every day|full-?time)\b"),
    (r"\bhybrid\b", r"\bhybrid\b"), (r"\bfull-?time\b", r"\bfull-?time\b"), (r"\bpart-?time\b", r"\bpart-?time\b"),
    (r"\bpaid\b|\bstipend\b", r"\bpaid\b|\bstipend\b|\$|\bsalary\b|\bcompensation\b|\bper hour\b"),
    (r"\bunpaid\b", r"\bunpaid\b"), (r"\bstart-?up\b", r"\bstart-?up\b"),
    (r"\bfast-?paced\b|\bfast pace\b", r"\bfast-?paced\b|\bfast pace\b"),
    (r"\b(?:fast-?)?growing\b", r"\bgrowing\b|\bgrowth\b"),
    (r"\bsmall team\b|\bsmall group\b|\bclose-knit\b", r"\bsmall team\b|\bsmall group\b|\bclose-knit\b"),
    (r"\blarge team\b|\bbig team\b", r"\blarge team\b|\bbig team\b"),
    (r"\bmentor(?:s|ing|ship|ed)?\b", r"\bmentor"), (r"\bknown for\b|\breputation\b|\bwell-known\b|\bfamous\b|"
                                                    r"\baward(?:-winning|s)?\b|\bleading\b", r"\bknown for\b|"
                                                    r"\breputation\b|\bwell-known\b|\bfamous\b|\baward|\bleading\b"),
    (r"\bculture\b", r"\bculture\b"), (r"\bperks?\b|\bbenefits?\b|\bequity\b|\bbonus(?:es)?\b",
                                       r"\bperks?\b|\bbenefits?\b|\bequity\b|\bbonus"),
    (r"\bflexible (?:hours|schedule)\b", r"\bflexible\b"), (r"\bdemos?\b", r"\bdemos?\b"),
    (r"\broadmap\b", r"\broadmap\b"), (r"\bweekly\b", r"\bweekly\b|\bevery week\b|\bonce a week\b"),
    (r"\bjunior\b", r"\bjunior\b"), (r"\bcollaborative\b|\binnovative\b|\bcutting-edge\b|\bworld-class\b|"
                                     r"\bdiverse\b|\binclusive\b", r"\bcollaborative\b|\binnovative\b|"
                                     r"\bcutting-edge\b|\bworld-class\b|\bdiverse\b|\binclusive\b"),
)
_POSTING_DETAILS = tuple((re.compile(said, re.IGNORECASE), re.compile(source, re.IGNORECASE))
                         for said, source in _POSTING_DETAILS)
_ADVICE_QUANTITY = re.compile(r"\b(?:two|three|four|five|\d)\s+(?:\w+\s+){0,2}?(?:examples?|questions?|stories|"
                              r"points?|minutes?|sentences?|bullets?|things|ways|reasons|lines|steps|tips|topics|"
                              r"answers?|projects?)\b", re.IGNORECASE)


# Phase 3G.1: claims the request cannot support. The AI request carries
# skills per project, role and education record, never certifications held,
# adoption, users or awards - so any such claim is invented.
_CERTIFIED = re.compile(
    r"\b(?:you are|you're|you've been|you have been|as an?)\b[^.;!?]{0,40}?\bcertified\b|"
    r"\byour\b(?:\s+[\w+#.-]+){0,3}\s+(?:certifications?|certificates?|credentials?)\b|"
    r"\byou (?:hold|have|earned|passed|completed)\b(?:\s+[\w+#.-]+){0,4}\s+(?:certifications?|certificates?|exams?)\b",
    re.IGNORECASE)
_OUTCOME = re.compile(
    r"\b(?:adopted|used|relied on|deployed|rolled out|launched|piloted|in use|licensed|acquired) (?:by|at|across)\b|"
    r"\bin production\b|\b(?:has|had|have|gained|attracted|serves?|served|reached)\s+(?:\w+\s+){0,2}?"
    r"(?:users|customers|clients|downloads|stars|subscribers)\b|\b(?:won|awarded|published|featured)\b",
    re.IGNORECASE)
# A skill presumed used in a named project or role ("how you used Redis in
# Course Planner"): it must be one of that record's skills.
_PRESUMED_USE = re.compile(
    r"\byou(?:'ve| have)?\s+(?:used|built|applied|implemented|added|integrated|deployed|wrote|set up|configured)\b|"
    r"\byour use of\b|\b(?:uses|used|using|built with|written in|runs on|powered by|relies on)\b", re.IGNORECASE)
# Phase 3G.2: generic learning advice ("review the basics of", "learn",
# "practice", "take a course").
_LEARNING_STEP = re.compile(r"\b(?:review|learn|learning|study|studying|practi[cs]e|brush up|read up|basics|"
                            r"course|tutorial|refresh)\b", re.IGNORECASE)
_MODAL = re.compile(r"\b(?:could|would|might|can|try|consider|learn|learning|plan|planning|adding|add)\b", re.IGNORECASE)


def _without_requirement_names(sentence, request):
    """The sentence without a requirement named as one ("the Python or Java requirement", "Django or Flask")."""
    said = sentence
    for req in request["requirements"].values():
        phrase = re.escape(req["text"])
        if req.get("type") in ("any", "at_least"):
            said = re.sub(rf"\b{phrase}\b", " ", said, flags=re.IGNORECASE)
        else:
            said = re.sub(rf"\b{phrase}(?={_REQUIREMENT_WORD.pattern})", " ", said, flags=re.IGNORECASE)
    return said


def _record_skill_problem(sentence, request):
    lowered = sentence.lower()
    if not _PRESUMED_USE.search(sentence) or _MODAL.search(sentence):
        return None
    for fid, fact in request["facts"].items():
        if fact.get("type") not in ("project", "role"):
            continue
        title = request["render"][fid].split(" (")[0].split(":")[0].strip().lower()
        if not title or not re.search(rf"\b{re.escape(title)}\b", lowered):
            continue
        shown = {skill_key(n) for n in fact.get("skills") or []}
        # "... which meets the Python or Java requirement" names the posting's
        # words, not what the record used.
        if any(skill_key(n) not in shown for n in detect_skills(_without_requirement_names(sentence, request))):
            return "skill_not_in_that_record"
    return None


def _stated(text):
    """What a text states as fact: conditions, questions to ask and requests for details removed."""
    stated = _CONDITIONAL.sub("", text)
    stated = _ASK_CLAUSE.sub("", stated)
    return _FACT_REQUEST.sub("", stated)


def _fact_titles(request, fact_ids):
    return [request["render"][f].split(" (")[0].split(":")[0].strip().lower() for f in fact_ids
            if f in request["render"] and f[0] in "PW"]


def _about_you(sentence, titles):
    lowered = sentence.lower()
    return bool(_ABOUT_YOU.search(sentence)) or any(title and title in lowered for title in titles)


def _claim_problem(section, text, fact_ids, request, ctx):
    """Reason a statement is not supported by the words of its sentences, or None (Phase 3G)."""
    facts = request["facts"]
    cited = [facts[f] for f in fact_ids if f in facts]
    titles = _fact_titles(request, fact_ids)
    stated = _stated(text)
    company = (request["payload"]["job"].get("company") or "").strip().lower()
    for sentence in _sentences(stated):
        lowered = sentence.lower()
        # Details about the job or company the posting does not state.
        for said, source in _POSTING_DETAILS:
            if said.search(sentence) and not source.search(ctx["job_text"]):
                return "posting_detail_not_stated"
        if section == "role_overview":
            # A figure about the job must be the posting's own ("two days a week").
            job_text = ctx["job_text"].lower()
            for number in _NUMBER.finditer(sentence):
                token = number.group(0).lower().rstrip("+").rstrip(".,")
                if not re.search(rf"\b{re.escape(token)}\b", job_text):
                    return "posting_detail_not_stated"
        # Phase 3G.1: a certification, adoption or award the request cannot
        # show; a skill presumed used in a project or role that does not show it.
        if _CERTIFIED.search(sentence) and _YOU.search(sentence):
            return "unsupported_certification"
        problem = _record_skill_problem(sentence, request)
        if problem:
            return problem
        if not _about_you(sentence, titles):
            continue
        if _OUTCOME.search(sentence) and not _OUTCOME.search(" ".join(request["render"][f] for f in fact_ids
                                                                    if f in request["render"])):
            return "unsupported_outcome"
        # "Python or Java" credited as a whole: only the option you have counts.
        for req in request["requirements"].values():
            if req.get("type") not in ("any", "at_least"):
                continue
            phrase = req["text"].lower()
            start = lowered.find(phrase)
            while start != -1:
                if not _REQUIREMENT_WORD.match(lowered[start + len(phrase):]):
                    return "options_as_matched"
                start = lowered.find(phrase, start + 1)
        if company and company in lowered and re.search(rf"\b(?:at|for|with|from)\s+{re.escape(company)}\b", lowered) \
                and re.search(r"\b(?:your|you)\b", lowered) and not _JOB_WORDS.search(lowered.replace(company, "")):
            return "hiring_company_as_employer"
        if cited and all(f.get("type") != "role" for f in cited) and any(f.get("type") == "project" for f in cited) \
                and _EMPLOYMENT.search(sentence):
            return "project_called_employment"
        if _RESPONSIBILITY.search(sentence):
            return "overstated_responsibility"
        if _PRAISE.search(sentence):
            return "unsupported_praise"
        if _TESTIMONIAL.search(sentence):
            return "unsupported_testimonial"
        support = " ".join(request["render"][f] for f in fact_ids if f in request["render"]).lower()
        # "Prepare two short examples" is advice, not a figure about you.
        for number in _NUMBER.finditer(_ADVICE_QUANTITY.sub("", sentence)):
            token = number.group(0).lower().rstrip("+")
            if token not in support:
                return "invented_metric"
    return None


# Phase 3G templates. Free-text claims about the candidate cannot be
# checked reliably (the fresh probe run: word lists miss paraphrases), so in
# the candidate sections a statement about you is never shown in the AI's
# words: the app writes it from the facts the item cited. Only advice
# sentences (an instruction, or "if you ..." followed by one) are shown as
# the AI wrote them.
_ADVICE_START = re.compile(
    r"^\s*(?:if|when|once|unless)\s+you\b|^\s*(?:add|explain|mention|describe|keep|put|list|name|say|highlight|"
    r"include|prepare|be|talk|walk|link|move|present|use|lead|start|consider|emphasi[sz]e|note|make|bring|"
    r"practi[sc]e|rehearse|review|quantify|clarify|write|state|focus|place|open|give|tell|connect|point|frame|"
    r"expand|update|check|confirm|ask|show|pair|group|order|reorder|lead|replace|remove|cut|shorten|tie|"
    r"spell|link|attach|share|plan|aim|try|avoid|don't|do not)\b", re.IGNORECASE)


# Phase 3G.1: "If Course Planner had any users, such as classmates, add how
# many." - a condition on anything, then an instruction.
_CONDITION_THEN = re.compile(r"^\s*(?:if|when|once|unless)\b[^.;!?]*?,\s*(?:such as [^,]*,\s*)?(?=\w)", re.IGNORECASE)
# Phase 3G.1: a statement kept in the AI's words when everything in it is
# checked: every skill is one the cited facts show, every name is known, no
# number, no comparison or exclusivity ("only", "strongest") and no
# certification. Anything else is still written from the facts instead.
_UNCHECKABLE = re.compile(r"\b(?:only|best|strongest|most|least|all|every|never|always|first|top|unique|"
                          r"better|more|less|worse|perfect|certified|years?|months?|weeks?|weekly|daily|production|professional|"
                          r"advanced|expert|senior|level|enterprise|scale|complex|robust|large)\b", re.IGNORECASE)


def _checked_statement(sentence, fact_ids, request, ctx):
    if _UNCHECKABLE.search(sentence) or _NUMBER.search(sentence) or _OUTCOME.search(sentence):
        return False
    facts = [request["facts"][f] for f in fact_ids if f in request["facts"]]
    shown = {skill_key(n) for f in facts for n in f.get("skills") or []}
    named = detect_skills(_without_requirement_names(sentence, request))
    if not named or any(skill_key(n) not in shown for n in named):
        return False
    titles = _fact_titles(request, fact_ids)
    if titles and not any(t and t in sentence.lower() for t in titles):
        return False
    return _unknown_name(sentence, ctx["vocabulary"]) is None


def _advice_only(text, fact_ids=(), request=None, ctx=None):
    """(advice and checked statements as written, number of statements left out)."""
    sentences = _sentences(text)
    kept = [s for s in sentences if _ADVICE_START.search(s) or _CONDITION_THEN.match(s) and
            _ADVICE_START.search(_CONDITION_THEN.sub("", s, count=1))
            or (request is not None and _checked_statement(s, fact_ids, request, ctx))]
    return " ".join(kept), len(sentences) - len(kept)


def _fact_line(fid, fact, request):
    if fact.get("type") == "skill":
        return request["render"][fid]
    title = request["render"][fid].split(":")[0]
    skills = fact.get("skills") or []
    return f"{title} shows {_join(skills)}" if skills else title


def _posting_facts(request):
    """What the posting states, from this app's reading (shown beside the AI's overview)."""
    job = request["payload"]["job"]
    parts = [" at ".join(x for x in (job.get("title"), job.get("company")) if x)]
    parts += list(job.get("work_arrangements") or []) + list(job.get("employment_types") or [])
    required = [r["text"] for r in job.get("requirements") or [] if r["class"] == "required"]
    preferred = [r["text"] for r in job.get("requirements") or [] if r["class"] == "preferred"]
    if required:
        parts.append("Required: " + "; ".join(required))
    if preferred:
        parts.append("Preferred: " + "; ".join(preferred))
    return " · ".join(p for p in parts if p)


def _evidence_lines(cited_facts, fact_ids, cited_reqs, request):
    """Phase 3G: the checked facts behind a claim, assembled here (never the AI's words).

    "Python or Java: met through Python - Course Planner (Academic project)".
    """
    lines = []
    for req in cited_reqs:
        names = {skill_key(n) for n in req["names"] + ([req["via"]] if req.get("via") else [])}
        through, where = [], []
        for fid, fact in zip(fact_ids, cited_facts):
            skills = [s for s in fact.get("skills") or [] if skill_key(s) in names]
            if not skills:
                continue
            through.extend(s for s in skills if s not in through)
            where.append(request["render"][fid].split(":")[0] if fact.get("type") != "skill"
                         else fact.get("support") or "")
        if through:
            lines.append(f"{req['text']}: met through {_join(through)} - {'; '.join(w for w in where if w)}")
    if not lines:  # no requirement cited: what each cited fact shows
        lines = [_fact_line(fid, fact, request) for fid, fact in zip(fact_ids, cited_facts)]
    return lines


def _check_item(section, text, fact_ids, req_ids, request, ctx):
    facts, requirements = request["facts"], request["requirements"]
    if any(f not in facts for f in fact_ids) or any(r not in requirements for r in req_ids):
        return "invalid_reference"
    reason = _check_text(text, ctx, section) or _claim_problem(section, text, fact_ids, request, ctx)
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
            # Phase 3G: but "your Django experience" presumes you have it.
            shown = {skill_key(n) for f in cited_facts for n in f.get("skills") or []}
            for span in _POSSESSIVE.finditer(_stated(text)):
                if any(skill_key(n) not in shown for n in detect_skills(span.group(0))):
                    reason = "skill_not_in_your_evidence"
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
    reviewed, repeated = set(), 0

    overview = answer["role_overview"].strip()
    reason = (_check_text(overview, ctx, "role_overview")
              or _claim_problem("role_overview", overview, [], request, ctx)) if overview else None
    if overview and reason is None and _YOU.search(overview):
        reason = _skill_problem(overview, [], ctx, []) if detect_skills(overview) else None
        reason = None if reason == "overstated_evidence" else reason
    if overview and reason:
        rejected.append({"section": "role_overview", "reason": reason, "excerpt": ""})
    sections["role_overview"] = {"text": overview, "posting_facts": _posting_facts(request)} \
        if overview and not reason else None

    for section in SECTIONS[1:]:
        accepted = []
        for index, item in enumerate(answer[section][: MAX_ITEMS * 2]):
            fields = _item_fields(section, item)
            if fields is None:
                rejected.append({"section": section, "index": index, "reason": "malformed", "excerpt": ""})
                continue
            text, fact_ids, req_ids = fields
            key = " ".join(text.lower().split())
            # Phase 3G.2: a next step that only repeats learning advice
            # already given for a requirement ("Review the basics of Docker"
            # after "If you have used Docker, add a real example; otherwise
            # review the basics") is not shown twice. It is not a rejection.
            if section == "next_steps" and _LEARNING_STEP.search(text):
                named = {skill_key(n) for n in detect_skills(text)}
                if named and named <= reviewed:
                    repeated += 1
                    continue
            reason = "duplicate" if key in seen else _check_item(section, text, fact_ids, req_ids, request, ctx)
            if reason:
                # Phase 3G: the rejected words are never stored or returned
                # (they may hold a private value the AI echoed); the reason is.
                rejected.append({"section": section, "index": index, "reason": reason, "excerpt": ""})
                continue
            if len(accepted) >= MAX_ITEMS:
                continue
            seen.add(key)
            if section == "requirements_to_review":
                reviewed |= {skill_key(n) for r in req_ids for n in requirements[r]["names"]}
            item = {
                "index": index,
                "advice": text,
                "facts": [render[f] for f in fact_ids],
                "requirements": [render[r] for r in req_ids],
                "requirement_results": [requirements[r]["outcome"] for r in req_ids],
            }
            if section in CANDIDATE_SECTIONS:
                item["evidence"] = _evidence_lines([request["facts"][f] for f in fact_ids], fact_ids,
                                                   [requirements[r] for r in req_ids], request)
                item["advice"], item["statements_replaced"] = _advice_only(text, fact_ids, request, ctx)
            # Phase 3G.1: the order of what matters first (required before
            # preferred; projects to discuss apart from other topics).
            item["requirement_classes"] = [requirements[r]["class"] for r in req_ids]
            item["fact_types"] = [request["facts"][f].get("type") for f in fact_ids]
            accepted.append(item)
        if section == "requirements_to_review":
            accepted.sort(key=lambda i: "preferred" in i["requirement_classes"] and "required" not in i["requirement_classes"])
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
        "repeated_count": repeated,
    }, None
