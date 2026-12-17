"""
Server-side checks of an AI match analysis (Phase 3B). No AI calls.

The AI's answer is already structurally valid (ai_service.validate_
analysis). These checks compare its claims with the evidence:

Skill claims ("matching_skills")
    verified        the candidate's evidence mentions the skill AND the
                    posting mentions it                -> kept
    related         the candidate has a related skill only (SQL for a
                    PostgreSQL claim, React Native for React)
                                                        -> moved out
    not_requested   the candidate has it, the posting does not mention it
                                                        -> moved out
    unverified      a known technology with no candidate evidence at all
                                                        -> moved out, and
                    the whole analysis is marked unreliable
    insufficient    a free-text phrase that cannot be checked
                    automatically                       -> moved out

Technical credit without evidence
    At least 20/40 for technical skills while every claimed skill is
    either not asked for by the posting or not in the candidate's
    evidence: the score is not trusted (marked unreliable).

Missing skills
    Kept only when the posting mentions the skill and the candidate's
    evidence does not. "Missing" means "not shown in your profile", not
    proof that the candidate lacks it.

Personal assumptions
    Sentences in the AI's text that talk about visa, sponsorship,
    citizenship, work authorization, nationality, age, gender,
    disability and similar traits are removed. What the posting itself
    says about eligibility is quoted separately (posting_checks).

Prompt injection
    Sentences in the posting that look like instructions to an AI are
    never used as job evidence, and the result is flagged so the job is
    not shown as a top recommendation without a review.

Candidate evidence = the resume text plus the confirmed skills,
experience, projects, certifications and education - never the
headline, career objective, job preferences, or skills the candidate
removed. Job evidence = the title and the description without
suspicious sentences.

Limits: matching is by name and spelling (services/skill_catalog.py),
not by understanding. A resume line such as "learning Kubernetes"
still counts as a mention; section-aware evidence is Phase 3C work.
"""

import re

from services.ai_candidate import dismissed_skills
from services.match_policy import ANALYSIS_VERSION
from services.posting_checks import (
    eligibility_statements,
    sentences,
    suspicious_sentences,
    text_without_suspicious,
)
from services.skill_catalog import SKILLS, canonical_skill, skill_key, text_supports_skill


VERIFIED = "verified"
RELATED = "related"
NOT_REQUESTED = "not_requested"
UNVERIFIED = "unverified"
INSUFFICIENT = "insufficient"

CANDIDATE_HAS_EVIDENCE = "candidate_has_evidence"
NOT_IN_POSTING = "not_in_posting"

PERSONAL_ASSUMPTION = "personal_assumption"

# Half of the technical-skills maximum (40).
TECHNICAL_CREDIT_NEEDS_EVIDENCE = 20

# Technologies that are related but not the same skill. Having one is
# "related evidence" for a claim of another, never a verified match.
RELATED_FAMILIES = (
    {"SQL", "PostgreSQL", "MySQL", "SQLite"},
    {"React", "React Native", "Next.js"},
    {"JavaScript", "TypeScript", "Node.js"},
    {"Java", "Kotlin", "Scala"},
    {"C", "C++", "C#"},
    {"Docker", "Kubernetes"},
    {"AWS", "Google Cloud", "Azure"},
    {"TensorFlow", "PyTorch", "Keras"},
    {"Machine Learning", "Deep Learning"},
    {"Tableau", "Power BI", "Excel"},
    {"Flask", "FastAPI", "Django"},
    {"LLMs", "Generative AI", "RAG", "Prompt Engineering", "LangChain", "OpenAI API"},
    {"Git", "GitHub", "GitHub Actions"},
    {"Pandas", "NumPy", "Data Analysis"},
)

# Profile facts that are evidence of what the candidate has done.
EVIDENCE_FIELDS = ("education", "skills", "experience", "projects", "certifications")

_SENSITIVE = re.compile(
    r"\b(visas?|sponsor\w*|h-?1b|immigra\w*|citizen\w*|green card|permanent resident|"
    r"work authori[sz]ation|authori[sz]ed to work|right to work|work permit|nationality|national origin|"
    r"international (student|candidate|applicant)|foreign national|ethnicity|racial|religio\w*|gender|"
    r"pregnan\w*|disabilit\w*|disabled|veteran|(candidate|applicant)'s age|years old|marital|eligib\w*|ineligib\w*)\b",
    re.IGNORECASE,
)
# Student work-permit programs, only as capitals (not "opt for").
_SENSITIVE_CAPS = re.compile(r"\b(OPT|CPT|F-1|J-1)\b")

_ANALYSIS_TEXT_LIST_FIELDS = ("strengths", "gaps", "improvement_suggestions")
_ANALYSIS_TEXT_FIELDS = ("recommendation", "explanation")


def candidate_evidence(profile):
    """
    The text a skill claim is checked against, and the removed skills.
    Stays on the server; never sent anywhere.
    """
    profile = profile or {}
    parts = [profile.get("resume_text") or ""]

    for field in EVIDENCE_FIELDS:
        value = profile.get(field)

        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, list):
            parts.extend(item for item in value if isinstance(item, str))

    # One item per line, so list-only names ("C", "R", "Go") are found.
    return "\n".join(part for part in parts if part.strip()), dismissed_skills(profile)


def _related(skill):
    for family in RELATED_FAMILIES:
        if skill in family:
            return family - {skill}

    return set()


def _has(text, skill, dismissed_keys):
    return skill_key(skill) not in dismissed_keys and text_supports_skill(text, skill)


def classify_claim(skill, evidence, dismissed_keys, job_text):
    """(status, related_to) for one matching-skill claim."""
    name = canonical_skill(skill)
    known = name in SKILLS
    candidate_has = _has(evidence, name, dismissed_keys)
    job_has = text_supports_skill(job_text, name)

    if candidate_has and job_has:
        return VERIFIED, None

    if candidate_has:
        return NOT_REQUESTED, None

    related = sorted(other for other in _related(name) if _has(evidence, other, dismissed_keys))

    if related:
        return RELATED, related

    if known:
        return UNVERIFIED, None

    return INSUFFICIENT, None


def without_personal_assumptions(text):
    """(text without sentences about sensitive personal traits, removed count)."""
    removed = []
    kept = _without_personal_assumptions("text", text, removed)
    return kept, len(removed)


def _without_personal_assumptions(field, text, removed):
    kept = []

    for sentence in sentences(text):
        if _SENSITIVE.search(sentence) or _SENSITIVE_CAPS.search(sentence):
            removed.append({"field": field, "reason": PERSONAL_ASSUMPTION})
        else:
            kept.append(sentence)

    return " ".join(kept).strip()


def verify_analysis(analysis, profile, job_title, job_description):
    """
    (checked_analysis, checks). checked_analysis is a copy of the valid
    analysis with unsupported claims moved out; checks records what was
    found and is stored with the analysis:

        version, reliable, needs_review, injection_suspected,
        claims [{skill, status, related_to?}], removed_missing
        [{skill, reason}], removed_sentences [{field, reason}]

    reliable is False when the AI claimed a known technology that the
    candidate's evidence does not mention at all - the score is then
    not trusted either (the caller decides what to do).
    """
    evidence, dismissed = candidate_evidence(profile)
    dismissed_keys = {skill_key(skill) for skill in dismissed}
    suspicious = suspicious_sentences(job_description)
    job_text = "\n".join([job_title or "", text_without_suspicious(job_description)])

    checked = dict(analysis)
    claims = []
    matching = []
    seen = set()

    for skill in analysis.get("matching_skills", []):
        key = skill_key(canonical_skill(skill))

        if key in seen:
            continue

        seen.add(key)
        status, related = classify_claim(skill, evidence, dismissed_keys, job_text)
        claim = {"skill": skill, "status": status}

        if related:
            claim["related_to"] = related

        claims.append(claim)

        if status == VERIFIED:
            matching.append(skill)

    missing = []
    removed_missing = []

    for skill in analysis.get("missing_skills", []):
        name = canonical_skill(skill)

        if _has(evidence, name, dismissed_keys):
            removed_missing.append({"skill": skill, "reason": CANDIDATE_HAS_EVIDENCE})
        elif not text_supports_skill(job_text, name):
            removed_missing.append({"skill": skill, "reason": NOT_IN_POSTING})
        else:
            missing.append(skill)

    removed_sentences = []

    for field in _ANALYSIS_TEXT_LIST_FIELDS:
        items = []

        for item in analysis.get(field, []):
            text = _without_personal_assumptions(field, item, removed_sentences)

            if text:
                items.append(text)

        checked[field] = items

    for field in _ANALYSIS_TEXT_FIELDS:
        checked[field] = _without_personal_assumptions(field, analysis.get(field, ""), removed_sentences)

    checked["matching_skills"] = matching
    checked["missing_skills"] = missing

    invented = any(claim["status"] == UNVERIFIED for claim in claims)
    # Technical credit that rests only on skills the posting never asks
    # for (or the candidate does not have), e.g. 30/40 for a barista job
    # because the candidate knows Java.
    technical = (analysis.get("score_breakdown") or {}).get("technical_skills", 0)
    score_unsupported = (
        bool(claims)
        and technical >= TECHNICAL_CREDIT_NEEDS_EVIDENCE
        and all(claim["status"] in (NOT_REQUESTED, UNVERIFIED) for claim in claims)
    )
    reliable = not invented and not score_unsupported
    injection = bool(suspicious)

    checks = {
        "version": ANALYSIS_VERSION,
        "reliable": reliable,
        "score_unsupported": score_unsupported,
        "needs_review": injection or not reliable,
        "injection_suspected": injection,
        "claims": claims,
        "removed_missing": removed_missing,
        "removed_sentences": removed_sentences,
    }

    return checked, checks


def posting_eligibility(job_description):
    """What the posting itself states about eligibility (quoted)."""
    return eligibility_statements(job_description)
