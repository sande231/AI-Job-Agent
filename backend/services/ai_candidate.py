"""
What an external AI service is told about the candidate.

Every AI feature (job matching, discovery, re-analysis, application
materials, interview preparation, form assistance) uses
candidate_text_for_ai(), so they all see the same, current profile:

1. the resume text with the name, contact details, location and
   profile links removed, and
2. a short block of the profile facts the candidate confirmed or
   edited on the Profile page: headline, career objective, education,
   expected graduation, skills, work experience, projects,
   certifications and spoken languages.

Never sent: name, email, phone, location, links and job preferences
(the AI does not need them), and nothing sensitive - work
authorization, sponsorship, demographics, salary and legal answers are
never stored in the profile at all.

ai_profile_fingerprint() is stored with each saved analysis, so an
edit to these facts marks the analysis as possibly outdated. It never
triggers a new (paid) AI call by itself.

Phase 3G.1 - one privacy preparation for every AI feature
(prepare_candidate): a skill left out of matching (or removed from the
profile) and every evidence item marked "Ignore" are taken out of what
any AI feature is told about the candidate - resume text, profile facts,
skill list and a draft summary - before anything is sent:

- Mentions are found with the skill catalogue's own reader (aliases,
  capitals, punctuation, longest name first: excluding Java never touches
  JavaScript), never with a blind text replacement. A skill the catalogue
  does not know is matched as a whole phrase.
- Ignoring one evidence item removes that skill from that sentence only;
  other evidence for the same skill and other skills in the same
  sentence stay.
- The result is checked again; if anything excluded is still there,
  CandidatePreparationError is raised and nothing is sent (there is no
  fallback to the raw resume text).
- The AI is never told which skills were left out or which evidence was
  ignored. The job posting is separate and may still name the skill as
  a requirement.
"""

import hashlib

import json
import re

from services.candidate_profile import SKILL_DISMISSED
from services.contact_extractor import extract_contact_info
from services.job_analysis import fingerprint
from services.privacy import private_values_for, redact_personal_details
from services.profile_extractor import extract_basic_profile


PROFILE_BLOCK_HEADER = (
    "Candidate profile confirmed by the candidate (use these facts; "
    "where they differ from the resume text, these are current):"
)

# (field, label, kind) in the order the AI sees them.
AI_PROFILE_FIELDS = (
    ("headline", "Headline", "text"),
    ("career_goal", "Career objective", "text"),
    ("education", "Education", "text"),
    ("expected_graduation", "Expected graduation (YYYY-MM)", "text"),
    ("skills", "Skills", "inline"),
    ("experience", "Work experience", "list"),
    ("projects", "Projects", "list"),
    ("certifications", "Certifications", "list"),
    ("languages", "Spoken languages", "inline"),
)

LOCATION_PLACEHOLDER = "[location]"


def dismissed_skills(profile):
    """Skills the candidate removed although the resume mentions them."""
    sources = (profile or {}).get("skill_sources") or {}

    return sorted(
        skill for skill, source in sources.items()
        if source == SKILL_DISMISSED
    )


def ai_profile_facts(profile):
    """The profile values the AI is given (and that are fingerprinted)."""
    profile = profile or {}
    facts = {}

    for field, _, kind in AI_PROFILE_FIELDS:
        value = profile.get(field)

        if kind == "text":
            facts[field] = (value or "").strip() if isinstance(value, str) else ""
        else:
            facts[field] = [
                item.strip() for item in (value or [])
                if isinstance(item, str) and item.strip()
            ]

    facts["not_claimed_skills"] = dismissed_skills(profile)

    return facts


def ai_profile_fingerprint(profile):
    """Changes only when a fact the AI sees changes."""
    return fingerprint(
        json.dumps(ai_profile_facts(profile), sort_keys=True)
    )


def private_values_for_ai(profile):
    """
    Values to remove before anything goes to the AI: the current
    profile's name, contacts and location, and also those found in the
    resume text (they differ when the candidate edited them by hand).
    """
    profile = profile or {}
    values = list(private_values_for(profile))

    resume_text = profile.get("resume_text") or ""

    if resume_text.strip():
        from_resume = {
            "name": extract_basic_profile(resume_text).get("name"),
            **extract_contact_info(resume_text),
        }
        values.extend(private_values_for(from_resume))

    location = profile.get("location")

    if isinstance(location, str) and location.strip():
        values.append((location.strip(), LOCATION_PLACEHOLDER))

    # Phase 2F: preferred name, personal website and the location parts.
    preferred = profile.get("preferred_name")
    if isinstance(preferred, str) and len(preferred.strip()) >= 2:
        values.append((preferred.strip(), "[Candidate Name]"))

    website = profile.get("website_url")
    if isinstance(website, str) and website.strip():
        values.append((website.strip(), "[website]"))
        bare = re.sub(r"^https?://(www\.)?", "", website.strip()).rstrip("/")
        if bare:
            values.append((bare, "[website]"))

    # City and full region/country names only: a two-letter region such
    # as "MD" is too common to remove safely (the full line above already
    # covers "Baltimore, MD").
    for part in ("city", "region", "country"):
        value = profile.get(part)
        if isinstance(value, str) and len(value.strip()) >= 3:
            values.append((value.strip(), LOCATION_PLACEHOLDER))

    return values


def profile_block(profile, facts=None):
    """The confirmed profile facts as plain text ("" when there are none)."""
    facts = facts or ai_profile_facts(profile)
    lines = []

    for field, label, kind in AI_PROFILE_FIELDS:
        value = facts[field]

        if not value:
            continue

        if kind == "text":
            lines.append(f"{label}: {value}")
        elif kind == "inline":
            lines.append(f"{label}: {', '.join(value)}")
        else:
            lines.append(f"{label}:")
            lines.extend(f"- {item}" for item in value)

    # Phase 3G.1: skills the candidate removed are taken out of the text
    # itself (prepare_candidate); naming them to the AI would reveal them.

    if not lines:
        return ""

    return "\n".join([PROFILE_BLOCK_HEADER, *lines])


def candidate_text_for_ai(profile):
    """
    The one text about the candidate that AI features may send: the
    redacted resume text plus the confirmed profile facts, with excluded
    skills and ignored evidence taken out (prepare_candidate). Raises
    CandidatePreparationError when that cannot be guaranteed.
    """
    return prepare_candidate(profile)["text"]


# ---------------------------------------------------------------------------
# Phase 3G.1: the privacy preparation shared by every AI feature
# ---------------------------------------------------------------------------

class CandidatePreparationError(Exception):
    """Excluded skills or ignored evidence could not be removed safely: send nothing."""


_GONE = "\x00"
_SEP_BEFORE = re.compile(r"\s*(?:,\s*(?:and|or)\b|,|/|&|\s(?:and|or))\s*" + _GONE, re.IGNORECASE)
_SEP_AFTER = re.compile(_GONE + r"\s*(?:,|/|&|\band\b|\bor\b)\s*", re.IGNORECASE)
_LABEL_ONLY = re.compile(r"^[\s\-\u2022*\u00b7]*(?:[A-Za-z][A-Za-z /&-]{0,40}:)?[\s\-\u2022*\u00b7,;:.()]*$")


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def privacy_choices(profile):
    """The candidate's privacy choices that apply to AI requests."""
    from services.candidate_profile import matching_exclusions
    from services.skill_catalog import canonical_skill, skill_key

    profile = profile or {}
    blocked = {}
    for name in matching_exclusions(profile):
        blocked[skill_key(canonical_skill(name))] = canonical_skill(name)
    for name in dismissed_skills(profile):
        blocked.setdefault(skill_key(canonical_skill(name)), canonical_skill(name))
    review = profile.get("evidence_review") or {}
    ignored_items = sorted(k for k, v in review.items()
                           if isinstance(v, dict) and v.get("decision") == "ignored" and k.startswith("ev:"))
    ignored_skills = sorted(k[len("skill:"):] for k, v in review.items()
                            if isinstance(v, dict) and v.get("decision") == "ignored" and k.startswith("skill:"))
    return {"blocked": blocked, "ignored_items": ignored_items, "ignored_skills": ignored_skills}


def privacy_fingerprint(profile):
    """Changes when an exclusion or an "Ignore" choice changes (stored with generated documents)."""
    choices = privacy_choices(profile)
    return _sha([sorted(choices["blocked"]), choices["ignored_items"], choices["ignored_skills"]])[:16]


def _literal(name):
    return re.compile(r"(?<![\w+#])" + re.escape(name) + r"(?![\w+#])", re.IGNORECASE)


def _mark(text, wanted, include_ambiguous=False, literal_names=()):
    """Replace each mention of a wanted skill key with a marker; returns (text, count)."""
    from services.skill_catalog import skill_key, skill_mentions

    spans = [(m["start"], m["end"]) for m in skill_mentions(text)
             if skill_key(m["skill"]) in wanted and (include_ambiguous or not m["ambiguous"])]
    for name in literal_names:
        spans += [(m.start(), m.end()) for m in _literal(name).finditer(text)]
    if not spans:
        return text, 0
    spans.sort()
    merged = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    out, last = [], 0
    for start, end in merged:
        out.append(text[last:start])
        out.append(_GONE)
        last = end
    out.append(text[last:])
    return "".join(out), len(merged)


def _tidy_line(line):
    """A line with removed mentions, written as a list without them (no empty labels)."""
    indent = re.match(r"[ \t]*", line).group(0)
    line = re.sub(r"\(\s*" + _GONE + r"\s*\)", _GONE, line)
    previous = None
    while previous != line:
        previous = line
        line = _SEP_BEFORE.sub("", line, count=1) if _SEP_BEFORE.search(line) else _SEP_AFTER.sub("", line, count=1)
    line = line.replace(_GONE, "")
    line = re.sub(r"\(\s*\)", "", line)
    line = re.sub(r"\s+([,.;:)])", r"\1", line)
    line = re.sub(r"\(\s+", "(", line)
    line = re.sub(r"(?:,|\band\b|\bor\b)\s*([.;:)])", r"\1", line)
    line = indent + re.sub(r"[ \t]{2,}", " ", line).strip()
    line = re.sub(r"\s+\b(?:in|with|using|via|and|or|on)\s*([.;]?)$", r"\1", line)
    if _LABEL_ONLY.match(line):
        return None
    return line


def _tidy(text):
    if _GONE not in text:
        return text
    lines = []
    for line in text.split("\n"):
        if _GONE in line:
            line = _tidy_line(line)
            if line is None:
                continue
        lines.append(line)
    return "\n".join(lines)


def _words(text):
    return " ".join(re.findall(r"[a-z0-9+#]+", (text or "").lower()))


def _not_claimed(profile, choices):
    """Skills whose every evidence item was ignored (as job matching treats them): not claimed."""
    if not (choices["ignored_items"] or choices["ignored_skills"]):
        return set()
    from services import job_matching

    built, _ = job_matching.candidate_for(profile)
    return {key for key, skill in built["skills"].items()
            if skill.get("strength") is None and (skill.get("ignored_items") or key in choices["ignored_skills"])}


def _ignored_items(profile, choices):
    """Every ignored evidence item in the current resume reading: {key, quote, start, end}."""
    if not (choices["ignored_items"] or choices["ignored_skills"]):
        return []
    from services.candidate_evidence import candidate_evidence
    from services.skill_catalog import skill_key

    wanted = set(choices["ignored_items"])
    skills = set(choices["ignored_skills"])
    items = []
    for entry in candidate_evidence(profile)["skills"]:
        key = skill_key(entry["name"])
        for item in entry["evidence"]:
            if item["id"] in wanted or key in skills:
                items.append({"key": key, "quote": item["quote"], "start": item.get("start"), "end": item.get("end")})
    return items


# A copy of a resume sentence in the profile (or a draft) is matched only by
# a sentence of at least this many words - a bare skill name is never
# removed everywhere because one listing of it was ignored.
_MIN_QUOTE_WORDS = 4


def _mark_ignored(segment, keys, counts):
    cleaned, n = _mark(segment, keys)
    if not n:
        cleaned, n = _mark(segment, keys, include_ambiguous=True)
    counts["ignored"] += n
    return cleaned


def _clean_resume(text, items, choices, literal_names, counts):
    """The resume text: each ignored skill removed at the place of its ignored sentence, then blocked skills everywhere."""
    spans = {}
    for item in items:
        start, end = item.get("start"), item.get("end")
        if start is None or end is None or text[start:end] != item["quote"]:
            continue
        spans.setdefault((start, end), set()).add(item["key"])
    merged = []
    for (start, end), keys in sorted(spans.items()):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]), merged[-1][2] | keys)
        else:
            merged.append((start, end, set(keys)))
    for start, end, keys in reversed(merged):
        text = text[:start] + _mark_ignored(text[start:end], keys, counts) + text[end:]
    text, n = _mark(text, set(choices["blocked"]), literal_names=literal_names)
    counts["excluded"] += n
    return _tidy(text)


def _quote_pattern(quote):
    """The quote's words in order, any case, any punctuation or spacing between them (None when too short)."""
    words = re.findall(r"[A-Za-z0-9+#]+", quote or "")
    if len(words) < _MIN_QUOTE_WORDS:
        return None
    return re.compile(r"(?<![A-Za-z0-9])" + r"[\W_]+".join(re.escape(word) for word in words) + r"(?![A-Za-z0-9])",
                      re.IGNORECASE)


def _clean(text, choices, items, literal_names, counts):
    """
    A profile fact, headline or draft: blocked skills removed, and the
    ignored skill removed wherever an ignored sentence was copied (in any
    case or punctuation: "I built ..." in a draft is the same sentence).
    """
    if not text:
        return text
    for item in items:
        pattern = _quote_pattern(item["quote"])
        if pattern is None:
            continue
        for found in reversed(list(pattern.finditer(text))):
            start, end = found.span()
            text = text[:start] + _mark_ignored(text[start:end], {item["key"]}, counts) + text[end:]
    text, n = _mark(text, set(choices["blocked"]), literal_names=literal_names)
    counts["excluded"] += n
    return _tidy(text)


def _verify(parts, choices, items, literal_names):
    """True when no blocked skill and no long ignored sentence with its skill is left in what would be sent."""
    from services.skill_catalog import skill_key, skill_mentions

    blocked = set(choices["blocked"])
    for text in parts:
        if not text:
            continue
        if any(skill_key(m["skill"]) in blocked and not m["ambiguous"] for m in skill_mentions(text)):
            return False
        if any(_literal(name).search(text) for name in literal_names):
            return False
        for item in items:
            pattern = _quote_pattern(item["quote"])
            if pattern is None:
                continue
            for found in pattern.finditer(text):
                if any(skill_key(m["skill"]) == item["key"] for m in skill_mentions(found.group(0))):
                    return False
    return True


def _verify_resume(cleaned, profile, choices):
    """Read the cleaned resume again: no ignored evidence item may still count."""
    if not (choices["ignored_items"] or choices["ignored_skills"]):
        return True
    from services.candidate_evidence import candidate_evidence
    from services.skill_catalog import skill_key

    ignored, skills = set(choices["ignored_items"]), set(choices["ignored_skills"])
    for entry in candidate_evidence({**profile, "resume_text": cleaned})["skills"]:
        for item in entry["evidence"]:
            if item["id"] in ignored or skill_key(entry["name"]) in skills:
                return False
    return True


def prepare_candidate(profile, draft="", headline=None):
    """
    What AI features may be told about the candidate, with the privacy
    choices applied (see the module docstring):

    {"text": redacted resume + profile facts, "draft": the draft summary,
     "headline", "removed": {"excluded_mentions", "ignored_mentions",
     "skills_left_out", "items_ignored"}, "privacy_fingerprint",
     "fingerprint": of exactly the candidate data that would be sent}

    Raises CandidatePreparationError when the result still holds an
    excluded skill or an ignored sentence with its skill.
    """
    from services.skill_catalog import SKILLS

    profile = profile or {}
    try:
        choices = privacy_choices(profile)
        items = _ignored_items(profile, choices)
        not_claimed = _not_claimed(profile, choices)
    except Exception as error:  # the resume reading failed: never send unprepared text
        raise CandidatePreparationError("privacy preparation failed") from error
    literal_names = [name for name in choices["blocked"].values() if name not in SKILLS]
    counts = {"excluded": 0, "ignored": 0}
    private_values = private_values_for_ai(profile)

    from services.skill_catalog import canonical_skill, skill_key

    facts = ai_profile_facts(profile)
    for field, _, kind in AI_PROFILE_FIELDS:
        value = facts[field]
        if field == "skills":
            facts[field] = [s for s in value if skill_key(canonical_skill(s)) not in set(choices["blocked"]) | not_claimed
                            and not any(_literal(n).search(s) for n in literal_names)]
        elif kind == "text":
            facts[field] = (_clean(value, choices, items, literal_names, counts) or "").strip()
        else:
            facts[field] = [line for line in ((_clean(v, choices, items, literal_names, counts) or "").strip() for v in value)
                            if line]
    cleaned_resume = _clean_resume(profile.get("resume_text") or "", items, choices, literal_names, counts)
    try:
        resume_ok = _verify_resume(cleaned_resume, profile, choices)
    except Exception as error:
        raise CandidatePreparationError("privacy check failed") from error
    if not resume_ok:
        raise CandidatePreparationError("an ignored evidence item still counts in the prepared resume text")
    resume = redact_personal_details(cleaned_resume, private_values).strip()
    parts = []
    if resume:
        parts.append("Resume:\n" + resume)
    block = profile_block(profile, facts)
    if block:
        parts.append(redact_personal_details(block, private_values))
    text = "\n\n".join(parts)
    draft_text = redact_personal_details(_clean(draft or "", choices, items, literal_names, counts), private_values)
    headline_text = _clean(headline if headline is not None else (profile.get("headline") or ""), choices, items,
                           literal_names, counts)
    if not _verify([text, draft_text, headline_text], choices, items, literal_names):
        raise CandidatePreparationError("an excluded skill or an ignored evidence item is still present")
    removed = {"excluded_mentions": counts["excluded"], "ignored_mentions": counts["ignored"],
               "skills_left_out": len(choices["blocked"]), "items_ignored": len(choices["ignored_items"]) + len(choices["ignored_skills"])}
    return {"text": text, "draft": draft_text, "headline": (headline_text or "").strip(), "removed": removed,
            "privacy_fingerprint": privacy_fingerprint(profile),
            "fingerprint": _sha([text, draft_text, headline_text])[:20]}


def mentions_left_out_skills(text, profile):
    """
    The skills the candidate has since left out that a saved AI text still
    names (shown to the candidate only, so they can review or remove it).
    """
    from services.skill_catalog import SKILLS, skill_key, skill_mentions

    blocked = privacy_choices(profile)["blocked"]
    if not text or not blocked:
        return []
    found = {skill_key(m["skill"]) for m in skill_mentions(text) if not m["ambiguous"]}
    named = [name for key, name in blocked.items() if key in found]
    named += [name for name in blocked.values() if name not in SKILLS and _literal(name).search(text) and name not in named]
    return sorted(named, key=str.lower)
