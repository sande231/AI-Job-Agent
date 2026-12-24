"""
Free local explanations and guidance for one job (Phase 3F).

Everything here is built from the local match (services/job_matching.py)
and the candidate's own evidence, by fixed templates. No AI, nothing
sent anywhere, no scores or percentages, and nothing is changed.

explain(match)                      why the job is where it is: a short,
                                    job-specific summary, what is supported,
                                    what needs review, preference results
                                    and what the posting does not say.
guidance(candidate, match, job)     skill gaps with practical next steps,
                                    existing projects worth highlighting or
                                    expanding, suggested practice (never
                                    presented as done), what to emphasise
                                    in the resume, interview topics and
                                    questions to ask.

Rules the wording follows:
  - absence of evidence is never "you lack it";
  - a suggested project or topic is never presented as completed work;
  - only projects, roles and courses the candidate's own information
    shows are named; ignored evidence and skills left out of matching are
    not used;
  - nothing about eligibility, residence or immigration is concluded.
"""

import re

from services.skill_catalog import canonical_skill, skill_key

EXPLANATION_VERSION = "3f.1"

PREFERENCE_NAMES = {
    "preferred_job_titles": "job titles", "career_areas": "career areas", "experience_level": "experience level",
    "preferred_technologies": "technologies", "employment_types": "employment type",
    "preferred_locations": "location", "work_arrangements": "work arrangement",
    "preferred_industries": "industries", "excluded_keywords": "excluded keywords",
}
# Preferences whose "unknown" is worth showing (the posting does not say).
IMPORTANT_UNKNOWNS = ("work_arrangements", "employment_types", "preferred_locations", "experience_level")

KIND_WORDS = {"Used in a project": "project", "Work experience": "work", "Internship": "internship",
              "Research": "research", "Teaching": "teaching", "Volunteer work": "volunteer work",
              "Coursework": "coursework", "Certification": "certification"}

_WORK_KINDS = ("work", "internship", "research", "teaching", "volunteer")


def _join(names, word="and"):
    names = [n for n in names if n]
    if len(names) <= 1:
        return "".join(names)
    return f"{', '.join(names[:-1])} {word} {names[-1]}"


def _plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def _records(unit):
    """Where a requirement is shown ("Course Planner (project)"), from its evidence, once each."""
    seen, out = set(), []
    for item in unit.get("your_evidence") or []:
        record = item.get("record")
        kind = item.get("kind") or ""
        if not record or kind.lower().startswith("listed"):
            continue
        label = f"{record} ({KIND_WORDS.get(kind, kind.lower())})"
        if label not in seen:
            seen.add(label)
            out.append(label)
    return out


def _shown_name(unit):
    """"Python" for "Python or Java" when Python is what matched it; otherwise the requirement as written."""
    chosen = unit.get("satisfied_by") or []
    if unit.get("type") == "any" and len(chosen) == 1 and unit["outcome"] in ("supported", "self_reported"):
        return f"{chosen[0]} (for {unit['text']})"
    return unit["text"]


def _units(match, cls):
    return list(match.get("requirements" if cls == "required" else "preferred_requirements") or [])


def requirement_counts(match):
    """Groups count once ("Python or Java" is one); individual technologies are counted separately."""
    out = {}
    for cls in ("required", "preferred"):
        units = _units(match, cls)
        names = set()
        for unit in units:
            for option in unit.get("options") or [{"skill": unit.get("text")}]:
                if option.get("skill"):
                    names.add(skill_key(canonical_skill(option["skill"])))
        out[f"{cls}_groups"] = len(units)
        out[f"{cls}_technologies"] = len(names)
    out["basis"] = (match.get("coverage") or {}).get("basis")
    return out


def _skill_sentences(match):
    units = _units(match, "required")
    basis = (match.get("coverage") or {}).get("basis")
    if not units:
        return ["The posting names no skills this app can compare, so the match rests on the other checks."]
    noun = "required qualifications" if basis == "required" else "skills the posting names"
    by = {}
    for unit in units:
        by.setdefault(unit["outcome"], []).append(unit)
    covered = by.get("supported", []) + by.get("self_reported", [])
    n = len(units)
    if len(covered) == n:
        head = f"All {n} {noun} are matched" if n > 1 else ("The one required qualification is matched"
                                                           if basis == "required" else "The one skill named is matched")
    elif covered:
        head = f"{len(covered)} of {n} {noun} are matched"
    else:
        head = f"None of the {n} {noun} are matched yet"
    parts = []
    if by.get("supported"):
        parts.append(f"{_join([_shown_name(u) for u in by['supported']])} shown in your work, projects or studies")
    if by.get("self_reported"):
        parts.append(f"{_join([_shown_name(u) for u in by['self_reported']])} only listed in your skills")
    sentences = [head + (": " + "; ".join(parts) if parts else "") + "."]
    if by.get("none"):
        names = [u["text"] for u in by["none"]]
        sentences.append(f"{_join(names)} {'has' if len(names) == 1 else 'have'} no evidence in your profile "
                         "- that does not mean you lack it.")
    if by.get("partially"):
        for unit in by["partially"]:
            sentences.append(f"{unit['text']} is only partly matched"
                             + (f" ({unit['note']})" if unit.get("note") else "") + ".")
    if by.get("related"):
        for unit in by["related"]:
            via = unit.get("via") or _join(unit.get("satisfied_by") or [])
            sentences.append(f"For {unit['text']} you have a related skill{f' ({via})' if via else ''}; it is not counted "
                             "as a match.")
    if by.get("unknown"):
        sentences.append(f"{_join([u['text'] for u in by['unknown']])} only appear{'s' if len(by['unknown']) == 1 else ''} "
                         "in a keyword list and need your review.")
    if by.get("excluded"):
        sentences.append(f"You left {_join([u['text'] for u in by['excluded']])} out of matching.")
    return sentences


def _qualification_sentence(match):
    gaps = list(match.get("gap_list") or [])
    if gaps:
        return ("Gap: " if len(gaps) == 1 else "Gaps: ") + " ".join(gaps)
    experience = match.get("experience") or {}
    education = match.get("education") or []
    # Phase 3G: only what was compared. "Experience meets" needs a number
    # of years the posting asked for (and was checked against your dated
    # roles); with none asked, experience is not claimed as verified.
    years = experience.get("status") in ("meets", "above_range") and bool(experience.get("min_years"))
    # Phase 4D.2.1: a degree-or-experience requirement is said with the path
    # that met it ("Met through your comparable experience"), never as
    # education when the experience met it.
    alternative = next((e for e in education if e.get("kind") in ("alternative", "unclear")), None)
    if alternative and alternative.get("status") in ("meets", "alternative"):
        said = f"{alternative.get('requirement')} {alternative.get('outcome_text')}"
        if years:
            return "Your dated roles meet the years of experience the posting asks for. " + said
        return said
    degree = any(e.get("status") == "meets" for e in education)
    if years and degree:
        return "Your dated roles and your education meet what the posting states."
    if years:
        return "Your dated roles meet the years of experience the posting asks for."
    if degree:
        # Phase 4D.2.2: never when the years are part of a degree-or-experience requirement.
        tail = " It asks for no number of years." if experience.get("status") == "not_stated" \
            and not experience.get("covered_by_alternative") else ""
        return "Your education meets what the posting states." + tail
    if experience.get("status") in ("uncertain", "transferable"):
        return experience.get("text")
    return ""


def _career_sentence(match):
    career = match.get("career_detail") or match.get("career") or {}
    areas = _join(career.get("job_areas") or [])
    status = career.get("status")
    if status == "aligned":
        return f"It is in one of your career areas{f' ({areas})' if areas else ''}."
    if status == "related":
        return f"It is in an area related to your career areas{f' ({areas})' if areas else ''}."
    if status == "background":
        return f"It matches your earlier work{f' ({areas})' if areas else ''} more than the career areas you chose."
    if status == "different":
        return f"It is in a different career area{f' ({areas})' if areas else ''} from the ones you chose."
    return career.get("text") or "Its career area is not clear from the posting."


def _preference_sentences(match):
    detail = match.get("preference_detail") or {}
    out = []
    filtered = match.get("filtered_by") or []
    flexible = [f for f in match.get("flexible_conflicts") or [] if f != "excluded_keywords"]
    if match.get("excluded"):
        words = _join([f"“{w['word']}”" for w in match.get("excluded_by") or []])
        out.append(f"It contains {words}, a keyword you excluded, so it is under Filtered out (kept, not deleted).")
    if filtered:
        names = _join([PREFERENCE_NAMES[f] for f in filtered])
        out.append(f"It is filtered out of your main list because it breaks your strict {names} preference "
                   "(kept, not deleted).")
    if flexible:
        reasons = "; ".join((detail.get(f) or {}).get("text", "").rstrip(".") for f in flexible if detail.get(f))
        steps = "one step lower" if len(flexible) == 1 else f"{len(flexible)} steps lower"
        out.append(f"It conflicts with your {_join([PREFERENCE_NAMES[f] for f in flexible])} "
                   f"preference{'s' if len(flexible) > 1 else ''}{f' ({reasons})' if reasons else ''}, so it is ranked "
                   f"{steps} than its qualifications alone would place it.")
    if match.get("warned_by"):
        words = _join([f"“{w['word']}”" for w in match["warned_by"]])
        out.append(f"It contains {words}, a keyword you asked to be warned about.")
    return out


def preference_summary(match):
    detail = match.get("preference_detail") or {}
    counts = {"aligned": 0, "partial": 0, "conflict": 0, "unknown": 0, "not_set": 0}
    for value in detail.values():
        counts[value.get("status", "not_set")] = counts.get(value.get("status", "not_set"), 0) + 1
    parts = []
    if counts["aligned"]:
        parts.append(f"{counts['aligned']} aligned")
    if counts["partial"]:
        parts.append(f"{counts['partial']} partly aligned")
    if counts["conflict"]:
        parts.append(_plural(counts["conflict"], "conflict", "conflicts"))
    if counts["unknown"]:
        parts.append(f"{counts['unknown']} unknown")
    strict = set(match.get("filtered_by") or [])
    conflicts = [{"field": f, "name": PREFERENCE_NAMES[f], "text": v.get("text", ""), "strict": f in strict}
                 for f, v in detail.items() if v.get("status") == "conflict"]
    unknowns = [{"field": f, "name": PREFERENCE_NAMES[f], "text": v.get("text", "")}
                for f, v in detail.items() if v.get("status") == "unknown" and f in IMPORTANT_UNKNOWNS]
    return {"counts": counts, "text": ", ".join(parts) if parts else "No preferences set",
            "configured": sum(v for k, v in counts.items() if k != "not_set"),
            "conflicts": conflicts, "important_unknowns": unknowns,
            "not_configured": [PREFERENCE_NAMES[f] for f, v in detail.items() if v.get("status") == "not_set"]}


# Phase 3G: what the default order (job_ranking "flexible_steps") does
# with flexible conflicts - one label step per conflict, never below the
# step just after Worth reviewing - said as a step, not a list position.
_STEP_NAMES = {"strong": "Strong alignment", "good": "Good alignment", "review": "Worth reviewing"}
_STEPS = ("strong", "good", "review")


def _step_text(technical, conflicts):
    if technical not in _STEPS:
        return ": it is already sorted after the jobs you match better, so this only decides ties."
    moved = min(_STEPS.index(technical) + conflicts, len(_STEPS))
    to = (f"with {_STEP_NAMES[_STEPS[moved]]} jobs" if moved < len(_STEPS)
          else "just after Worth reviewing jobs")
    return f": in Best match order it is sorted {to} instead of with {_STEP_NAMES[technical]} jobs."


def explain(match):
    """The free local explanation of one job (from a detail match)."""
    if match.get("insufficient_reason"):
        summary = [match["insufficient_reason"], "Nothing is guessed: add to your profile, or read the posting yourself."]
    else:
        summary = _skill_sentences(match)
        for sentence in (_qualification_sentence(match), _career_sentence(match)):
            if sentence:
                summary.append(sentence)
        summary.extend(_preference_sentences(match))
    supported, to_review = [], []
    for cls in ("required", "preferred"):
        for unit in _units(match, cls):
            outcome = unit["outcome"]
            row = {"text": unit["text"], "class": cls, "outcome": outcome, "label": unit.get("label")}
            if outcome in ("supported", "self_reported"):
                supported.append({**row, "shown_in": _records(unit)})
            elif cls == "required" or outcome in ("unknown", "related", "partially"):
                to_review.append({**row, "note": unit.get("note") or ""})
    recommended = match.get("label") in ("strong", "good", "review") and not match.get("excluded") \
        and not match.get("filtered")
    unknown_details = [line for line in match.get("unknowns") or [] if line]
    flexible = match.get("flexible_conflicts") or []
    if match.get("filtered") or match.get("excluded"):
        ranking_note = "Out of your main list (under Filtered out). It stays saved and can be opened."
    elif flexible:
        ranking_note = (f"Ranked lower because of {_plural(len(flexible), 'preference conflict', 'preference conflicts')}"
                        f"{_step_text(match.get('technical_label'), len(flexible))} Its exact place depends on your other "
                        "jobs; its qualifications are shown on their own above.")
    else:
        ranking_note = ""
    return {
        "version": EXPLANATION_VERSION,
        "summary": summary,
        "recommended": recommended,
        "ranking_note": ranking_note,
        "supported": supported,
        "to_review": to_review,
        "preferences": preference_summary(match),
        "unknown_details": unknown_details,
        "counts": requirement_counts(match),
        "has_eligibility_statements": bool(match.get("eligibility")),
    }


# ---------------------------------------------------------------------------
# Guidance: skill gaps, projects, resume emphasis, interview preparation
# ---------------------------------------------------------------------------

GAP_KINDS = {
    "supported": ("evidence", "Required qualification with evidence"),
    "self_reported": ("self_reported", "Listed skill (no project or role shows it)"),
    "related": ("related", "Related technology"),
    "partially": ("insufficient", "Partly supported"),
    "unknown": ("insufficient", "Needs your review (keyword list only)"),
    "none": ("insufficient", "No supporting evidence found"),
    "excluded": ("excluded", "You left this out of matching"),
}


def _gap_step(unit, cls, records):
    outcome = unit["outcome"]
    name = unit["text"]
    if outcome in ("supported", "self_reported") and unit.get("type") == "any" and unit.get("satisfied_by"):
        name = unit["satisfied_by"][0]
    if outcome == "supported":
        where = f" from {records[0]}" if records else ""
        return f"Be ready to explain how you used {name}{where}."
    if outcome == "self_reported":
        return (f"{name} is only in your skills list. If a project or job used it, add that real example to "
                "your resume or profile.")
    if outcome == "related":
        via = unit.get("via") or "a related skill"
        return f"You show {via}. Review how {name} differs, and be ready to explain the overlap honestly."
    if outcome == "unknown":
        return f"Confirm {name} in Resume understanding if you have used it; otherwise leave it out."
    if outcome == "excluded":
        return f"You left {name} out of matching. Bring it back in Resume understanding if it applies."
    if outcome == "partially":
        return f"Part of this is shown. If you have more of {name}, add a real example; otherwise review the rest."
    if cls == "preferred":
        return f"Optional: the posting prefers {name}. Reviewing the basics could help, but it is not required."
    return (f"If you have used {name}, add a real example to your profile. If not, review the basics or practise "
            "with a small project before applying - do not claim experience you do not have.")


_METHOD_WORDS = {
    "api": r"\bapis?\b|\brest\b", "dashboards": r"\bdashboards?\b", "models": r"\bmodels?\b|\bmodel(?:l)?ing\b",
    "testing": r"\btest(?:s|ing)?\b|\btest cases\b", "automation": r"\bautomat", "data analysis": r"\banaly[sz]",
    "databases": r"\bdatabases?\b|\bsql\b", "pipelines": r"\bpipelines?\b", "research": r"\bresearch\b|\binterviews?\b",
    "design": r"\bdesign|\bprototyp|\bwirefram", "reports": r"\breports?\b|\breporting\b", "security": r"\bsecurity\b|\bforensic",
    "networks": r"\bnetwork", "deployment": r"\bdeploy|\bcontainer", "web apps": r"\bweb\b|\bfront end\b|\bfrontend\b",
    "scheduling": r"\bschedul", "campaigns": r"\bcampaigns?\b|\bsocial media\b",
}
_METHODS = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in _METHOD_WORDS.items()}


def _shown_by_record(candidate):
    """{record title: set of skill keys} from evidence the candidate did not ignore, skills not excluded."""
    out = {}
    for key, skill in (candidate.get("skills") or {}).items():
        if skill.get("excluded"):
            continue
        for item in skill.get("items") or []:
            if item.get("record"):
                out.setdefault(item["record"], {})[key] = {"name": skill["name"], "kind": item["kind"]}
    return out


def _job_names(match, cls):
    names = []
    for unit in _units(match, cls):
        for option in unit.get("options") or [{"skill": unit["text"]}]:
            if option.get("skill"):
                names.append(canonical_skill(option["skill"]))
    return names


def project_suggestions(candidate, match, job):
    shown = _shown_by_record(candidate)
    required, preferred = _job_names(match, "required"), _job_names(match, "preferred")
    job_text = (job or {}).get("text_lower") or ""
    job_methods = {name for name, pattern in _METHODS.items() if pattern.search(job_text)}
    missing = [u["text"] for u in _units(match, "required") if u["outcome"] in ("none", "related")]
    highlight, expand = [], []
    for project in candidate.get("projects") or []:
        title = project["title"]
        skills = shown.get(title) or {}
        keys = set(skills)
        req_hit = [n for n in dict.fromkeys(required) if skill_key(n) in keys]
        pref_hit = [n for n in dict.fromkeys(preferred) if skill_key(n) in keys]
        methods = sorted(m for m in job_methods if _METHODS[m].search(project.get("description") or ""))
        if req_hit:
            why = f"It shows {_join(req_hit)}, which the posting asks for"
            if pref_hit:
                why += f", and {_join(pref_hit)}, which it prefers"
            highlight.append({"kind": "highlight", "project": title, "category": project.get("category"),
                              "skills": req_hit + pref_hit, "text": why + "."})
            if missing:
                expand.append({"kind": "expand", "project": title, "category": project.get("category"),
                               "skills": missing[:2],
                               "text": f"If you want to practise {_join(missing[:2])}, extending {title} is one way - "
                                       "only describe it once you have done it."})
        elif pref_hit or methods:
            what = _join(pref_hit) if pref_hit else _join(methods)
            expand.append({"kind": "expand", "project": title, "category": project.get("category"),
                           "skills": pref_hit,
                           "text": f"It relates to {what} in this posting; worth describing more fully if it fits."})
    suggestions = []
    if missing and not highlight:
        suggestions.append({"kind": "new_project", "skills": missing[:3],
                            "text": f"Suggested practice (not completed work): a small project using {_join(missing[:3])} "
                                    "would give you something real to show."})
    learning = [{"kind": "learning", "skill": u["text"],
                 "text": "Preferred in this posting, not required - optional to learn."}
                for u in _units(match, "preferred") if u["outcome"] == "none"][:3]
    return {"highlight": highlight[:3], "expand": expand[:3], "new_project": suggestions, "learning": learning}


def resume_emphasis(candidate, match, projects):
    out = []
    for item in projects["highlight"]:
        out.append({"kind": "highlight", "text": f"Keep {item['project']} easy to find, and name {_join(item['skills'])} "
                                                 "in it - the posting asks for them."})
    shown = _shown_by_record(candidate)
    required_keys = {skill_key(n) for n in _job_names(match, "required")}
    for role in candidate.get("roles") or []:
        hits = [v["name"] for k, v in (shown.get(role.get("title")) or {}).items()
                if k in required_keys and v["kind"] in _WORK_KINDS]
        if hits:
            out.append({"kind": "experience", "text": f"Your {role.get('kind_label') or 'role'} as {role['title']} shows "
                                                      f"{_join(hits)}; describe that work clearly."})
    for unit in _units(match, "required"):
        if unit["outcome"] == "self_reported":
            out.append({"kind": "clarify", "text": f"{unit['text']} is only in your skills list. If a project or job used "
                                                   "it, say so in that entry."})
        elif unit["outcome"] == "unknown":
            out.append({"kind": "review", "text": f"{unit['text']} only appears in a keyword list; confirm or remove it in "
                                                  "Resume understanding."})
    names = {skill_key(n) for n in _job_names(match, "required") + _job_names(match, "preferred")}
    for course in candidate.get("coursework") or []:
        words = {skill_key(canonical_skill(w.strip())) for w in re.split(r",|;| and ", course)}
        if names & words:
            out.append({"kind": "coursework", "text": f"Your coursework ({course}) relates to this posting; keep it visible."})
            break
    return out[:6]


_BEHAVIOURAL = {
    "Working in a team": r"\bteam|\bcollaborat",
    "Communication": r"\bcommunicat|\bpresent",
    "Working with customers or patients": r"\bcustomers?\b|\bclients?\b|\bpatients?\b|\bstudents\b",
    "Handling deadlines and priorities": r"\bdeadlines?\b|\bfast-paced\b|\bpriorit",
    "Leading or mentoring": r"\blead\b|\bleading\b|\bmentor",
}


def interview_topics(match, job, projects):
    topics = []
    for unit in _units(match, "required"):
        records = _records(unit)
        if unit["outcome"] in ("supported", "self_reported"):
            used = (unit.get("satisfied_by") or [unit["text"]])[0] if unit.get("type") == "any" else unit["text"]
            topics.append({"kind": "technical", "topic": unit["text"],
                           "text": f"How you used {used}" + (f" in {records[0]}" if records else "") + "."})
        elif unit["outcome"] in ("none", "related", "partially", "unknown"):
            topics.append({"kind": "technical", "topic": unit["text"],
                           "text": f"The basics of {unit['text']} - the posting asks for it and your profile does not show it yet."})
    for item in projects["highlight"][:2]:
        topics.append({"kind": "project_story", "topic": item["project"],
                       "text": f"Walk through {item['project']}: what you built, your part and what you learned."})
    text = (job or {}).get("text_lower") or ""
    for topic, pattern in _BEHAVIOURAL.items():
        if re.search(pattern, text, re.IGNORECASE):
            topics.append({"kind": "behavioral", "topic": topic, "text": f"The posting mentions it: {topic.lower()}."})
    questions = []
    detail = match.get("preference_detail") or {}
    if (detail.get("work_arrangements") or {}).get("status") == "unknown":
        questions.append("Is the role remote, hybrid or onsite?")
    if (detail.get("employment_types") or {}).get("status") == "unknown":
        questions.append("Is it full-time, part-time or an internship?")
    if match.get("location_note"):
        questions.append("Where exactly can the work be done from?")
    for unit in _units(match, "required"):
        if unit.get("type") == "ambiguous":
            questions.append(f"Are all of {unit['text']} needed, or some of them?")
    for item in match.get("education") or []:
        if item.get("status") == "alternative":
            # Phase 4D.2.1: the question names what is open, and never says the degree is required.
            if item.get("kind") == "unclear":
                questions.append("Which of the posting's degree and experience requirements does the employer need?")
            elif item.get("kind") == "alternative":
                questions.append("Would your background meet one of the posting's qualification paths (the degree or the experience)?")
            else:
                questions.append("Does the employer accept equivalent experience instead of the degree?")
    if (match.get("experience") or {}).get("status") in ("uncertain", "transferable"):
        questions.append("Would your other work count toward the years the posting asks for?")
    if match.get("eligibility"):
        questions.append("The posting has an eligibility statement - read it, and ask the employer if you are unsure.")
    for topic in topics:
        topic["covered"] = False  # set by the server when a saved practice question already covers it
    return {"topics": topics[:10], "questions": list(dict.fromkeys(questions))[:5]}


def guidance(candidate, match, job):
    """Local, free guidance for one job (from a detail match and the job as read)."""
    skill_gaps = []
    for cls in ("required", "preferred"):
        for unit in _units(match, cls):
            kind, label = GAP_KINDS.get(unit["outcome"], GAP_KINDS["none"])
            if cls == "preferred" and unit["outcome"] == "none":
                kind, label = "preferred_missing", "Preferred, no evidence found"
            elif cls == "preferred" and unit["outcome"] == "supported":
                # Phase 3G: was labelled "Required skill with evidence".
                label = "Preferred qualification with evidence"
            if unit.get("type") == "ambiguous" and unit["outcome"] not in ("supported", "self_reported"):
                kind, label = "unknown_requirement", "Unclear requirement"
            # Phase 3G: "matched" - the candidate's own skills that meet it
            # (Python for "Python or Java"), so no view repeats the options.
            skill_gaps.append({"text": unit["text"], "class": cls, "kind": kind, "label": label,
                               "matched": list(unit.get("matched") or []),
                               "step": _gap_step(unit, cls, _records(unit))})
    projects = project_suggestions(candidate, match, job)
    emphasis = resume_emphasis(candidate, match, projects)
    interview = interview_topics(match, job, projects)
    next_steps = []
    review = [g for g in skill_gaps if g["class"] == "required" and g["kind"] in ("insufficient", "related", "unknown_requirement")]
    if review:
        next_steps.append(f"Check the {_plural(len(review), 'requirement', 'requirements')} without enough evidence below.")
    if projects["highlight"]:
        next_steps.append(f"Make sure {projects['highlight'][0]['project']} is easy to find in your resume.")
    experience = requirements_status(match, skill_gaps)
    if experience["key"] == "experience_to_confirm":
        next_steps.insert(0, "Be ready to explain how your earlier work meets the years of experience the posting asks for.")
    if interview["questions"]:
        next_steps.append("Note the questions to ask the employer.")
    return {"version": EXPLANATION_VERSION, "skill_gaps": skill_gaps, "projects": projects,
            "resume_emphasis": emphasis, "interview": interview, "next_steps": next_steps[:3],
            "requirements_status": experience}


# Phase 3G.2: one sentence about what the requirements show, that never
# says "every requirement is shown" while the years asked for are still
# unresolved. Supported skills and unresolved experience are kept apart.
REQUIREMENT_STATUS_TEXT = {
    "all_shown": "Every required skill the posting names is shown in your work, projects or studies.",
    "experience_to_confirm": ("Your required technical skills are supported. The employer may still need to confirm "
                              "whether your previous experience meets the requirement."),
    "experience_gap": ("Your required technical skills are supported. The years of experience the posting asks for "
                       "are not shown in your profile - see the gaps above."),
    "skills_to_work_on": "",
}


def requirements_status(match, skill_gaps=None):
    """{"key", "text"}: the required skills next to the experience the posting asks for."""
    if skill_gaps is None:
        skill_gaps = [{"class": cls, "kind": GAP_KINDS.get(u["outcome"], GAP_KINDS["none"])[0]}
                      for cls in ("required",) for u in _units(match, cls)]
    open_required = [g for g in skill_gaps if g.get("kind") != "evidence" and g.get("class") == "required"]
    experience = match.get("experience") or {}
    stated = experience.get("min_years") is not None
    if open_required:
        key = "skills_to_work_on"
    elif stated and (experience.get("needs_confirmation") or experience.get("status") == "unknown"):
        key = "experience_to_confirm"
    elif stated and experience.get("status") == "below":
        key = "experience_gap"
    else:
        key = "all_shown"
    return {"key": key, "text": REQUIREMENT_STATUS_TEXT[key]}
