"""
Phase 3A baseline: run the EXISTING matching code against the synthetic
evaluation dataset and measure it against the hand-written ground truth.

    cd backend
    venv/bin/python -m evaluation.run_baseline          # print + write results/phase3c_results.json
    venv/bin/python -m evaluation.run_baseline --check  # compare with saved results

results/baseline_results.json (Phase 3A) and results/phase3b_results.json
(Phase 3B) are frozen and never rewritten; the comparisons are in
docs/PHASE3_MATCHING_BASELINE.md.

Safe by construction:
- No network: sockets are blocked and the OpenAI client is replaced by a
  fake that returns the mocked replies in dataset/ai_replies.json.
- No database: it runs in a new temporary folder with JOB_AGENT_TESTING=1,
  so the real backend/applications.db can never be opened.
- No real AI: the AI's ACCURACY cannot be measured here. Only how the app
  builds the prompt and validates replies is measured.

What is measured (see docs/PHASE3_MATCHING_BASELINE.md):
1. Resume understanding  - skill catalog, extractors, PDF text
2. Job understanding     - posting facts, skill catalog on job text,
                           duplicates, fields with no extractor
3. Matching and ranking  - the legacy keyword matcher (POST /match-job)
                           and, clearly labelled as a probe, the skill
                           catalog's overlap (not app code)
4. AI prompt and reply validation (mocked replies)
5. Job preferences       - which preferences change anything at all
"""

import json
import os
import re
import socket
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
# Phase 3A results: frozen, never rewritten (the comparison point).
BASELINE_3A_PATH = HERE / "results" / "baseline_results.json"
# Phase 3B results: frozen since Phase 3C began.
BASELINE_3B_PATH = HERE / "results" / "phase3b_results.json"
# Phase 3C results: frozen since Phase 3C.1 began (2490710).
BASELINE_3C_PATH = HERE / "results" / "phase3c_results.json"
# Results of the current code (Phase 3C.1 and later).
RESULTS_PATH = HERE / "results" / "phase3c1_results.json"

PREFERENCE_FIELDS_ALL = (
    "preferred_job_titles", "employment_types", "experience_level",
    "preferred_locations", "work_arrangements", "preferred_industries",
    "preferred_technologies", "excluded_keywords", "career_areas",
)


def _make_safe():
    """Standalone runs only (pytest has its own isolation in conftest.py)."""
    import logging

    logging.disable(logging.WARNING)  # rejected mocked replies are expected
    os.environ["JOB_AGENT_TESTING"] = "1"
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))
    from evaluation import tempdirs  # Phase 4D release preparation: the folder is removed at exit

    os.chdir(tempdirs.make("job-agent-eval-"))

    def blocked(*args, **kwargs):
        raise RuntimeError("The evaluation must not use the network")

    socket.socket.connect = blocked
    socket.create_connection = blocked


# ---------------------------------------------------------------- helpers

class _FakeResponse:
    def __init__(self, text):
        self.output_text = text
        self.model = "mock-model"


class _FakeClient:
    """Stands in for OpenAI: records prompts, returns a fixed reply."""

    def __init__(self, reply_text):
        self.reply_text = reply_text
        self.prompts = []
        self.requests = []
        self.responses = self

    def create(self, **kwargs):
        # The whole request as text: system-level instructions (Phase 3B)
        # and the user message.
        self.prompts.append((kwargs.get("instructions") or "") + "\n" + kwargs["input"])
        self.requests.append(kwargs)
        return _FakeResponse(self.reply_text)


def _job_for_app(job):
    """The fields the app stores for a discovered job."""
    return {
        key: job.get(key)
        for key in ("title", "company", "location", "description", "job_url", "source", "search_details")
    }


def _canonical(names):
    from services.skill_catalog import canonical_skill
    return {canonical_skill(name) for name in names or []}


def _section_kind(heading):
    heading = (heading or "").lower()

    if "experience" in heading:
        return "experience"
    if "project" in heading:
        return "projects"
    if "coursework" in heading or "training" in heading or "learning" in heading:
        return "coursework"
    if "education" in heading:
        return "education"
    if "skill" in heading or "keyword" in heading:
        return "skills"
    if "certification" in heading:
        return "certifications"
    return "header"


def _r(value):
    from evaluation.metrics import rounded
    return rounded(value)


# ---------------------------------------------------------------- 1. resume

def evaluate_resumes(candidates, evidence):
    from evaluation.metrics import compare_sets, prf
    from services.candidate_profile import extract_profile_from_resume

    per_candidate = {}
    totals = {"tp": 0, "fp": 0, "fn": 0}
    must_not_violations = []
    education_correct = 0
    role_found = role_total = 0
    exp_returned = exp_in_section = exp_role_headers = 0
    proj_found = proj_total = proj_returned = proj_in_section = 0
    coursework_as_experience = []
    certifications_expected = sum(len(evidence[c["id"]]["certifications"]) for c in candidates)
    graduations_expected = sum(1 for c in candidates if evidence[c["id"]]["graduation"])

    for candidate in candidates:
        cid = candidate["id"]
        truth = evidence[cid]
        extracted = extract_profile_from_resume(candidate["resume_text"])
        sections = {line: _section_kind(heading) for line, heading in _lines_by_section(candidate).items()}

        found = set(extracted["skills"])
        compared = compare_sets(found, truth["skills"], ignore=truth.get("acceptable_extra", []))
        violations = sorted(found & set(truth["must_not_detect"]))
        must_not_violations += [f"{cid}: {name}" for name in violations]

        if cid != "C9":  # C9 lists skills without evidence (see ground truth)
            totals["tp"] += len(compared["true_positives"])
            totals["fp"] += len(compared["false_positives"])
            totals["fn"] += len(compared["false_negatives"])

        expected_education = (truth["education"] or {}).get("line")
        education_ok = extracted["education"] == expected_education
        education_correct += education_ok

        experience = extracted["experience"]
        roles = [role["line"] for role in truth["roles"]]
        found_roles = [line for line in roles if line in experience]
        role_found += len(found_roles)
        role_total += len(roles)
        exp_returned += len(experience)
        exp_in_section += sum(1 for line in experience if sections.get(line) == "experience")
        exp_role_headers += sum(1 for line in experience if line in roles)
        coursework_as_experience += [
            f"{cid}: {line}" for line in experience
            if sections.get(line) in ("coursework", "projects", "education", "skills")
        ]

        projects = extracted["projects"]
        found_projects = [title for title in truth["projects"] if any(line.startswith(title) for line in projects)]
        proj_found += len(found_projects)
        proj_total += len(truth["projects"])
        proj_returned += len(projects)
        proj_in_section += sum(1 for line in projects if sections.get(line) == "projects")

        per_candidate[cid] = {
            "skills_found": sorted(found),
            "skills_missed": compared["false_negatives"],
            "skills_wrongly_found": compared["false_positives"],
            "must_not_detect_violations": violations,
            "education_extracted": extracted["education"],
            "education_correct": education_ok,
            "roles_found": f"{len(found_roles)}/{len(roles)}",
            "roles_missed": [line for line in roles if line not in experience],
            "experience_lines_returned": experience,
            "projects_found": f"{len(found_projects)}/{len(truth['projects'])}",
            "project_lines_returned": projects,
            "extracted_fields": sorted(key for key, value in extracted.items() if value),
        }

    return {
        "skills_micro_C1_to_C8": prf(totals["tp"], totals["fp"], totals["fn"]),
        "must_not_detect_violations": must_not_violations,
        "education_line_accuracy": f"{education_correct}/{len(candidates)}",
        "experience_role_recall": {"found": role_found, "expected": role_total, "recall": _r(role_found / role_total)},
        "experience_lines": {
            "returned": exp_returned,
            "from_experience_sections": exp_in_section,
            "role_header_lines": exp_role_headers,
            "precision_by_section": _r(exp_in_section / exp_returned) if exp_returned else None,
        },
        "coursework_projects_or_skills_returned_as_experience": coursework_as_experience,
        "project_title_recall": {"found": proj_found, "expected": proj_total, "recall": _r(proj_found / proj_total)},
        "project_lines": {"returned": proj_returned, "from_projects_sections": proj_in_section},
        "role_kind_classification": "not supported: experience is stored as plain text lines; employment, internship, research, teaching and coursework are not told apart",
        "certifications": {"expected": certifications_expected, "extracted": 0, "note": "the resume extractor has no certification field (EXTRACTED_FIELDS)"},
        "graduation_dates": {"expected": graduations_expected, "extracted": 0, "note": "the resume extractor has no graduation field; users type it on the Profile page"},
        "per_candidate": per_candidate,
    }


def _lines_by_section(candidate):
    from evaluation.dataset import resume_lines_by_section
    return resume_lines_by_section(candidate)


def evaluate_alias_cases(cases):
    from services.skill_catalog import detect_skills

    hits = expected = violations = checks = 0
    failures = []

    for case in cases:
        found = set(detect_skills(case["text"]))
        missed = [name for name in case["must_detect"] if name not in found]
        wrong = [name for name in case["must_not_detect"] if name in found]
        hits += len(case["must_detect"]) - len(missed)
        expected += len(case["must_detect"])
        violations += len(wrong)
        checks += len(case["must_not_detect"])

        if missed or wrong:
            failures.append({"id": case["id"], "text": case["text"], "missed": missed, "false_match": wrong, "found": sorted(found)})

    return {
        "cases": len(cases),
        "cases_fully_correct": len(cases) - len(failures),
        "alias_recall": {"found": hits, "expected": expected, "recall": _r(hits / expected)},
        "false_friend_checks": {"violations": violations, "checks": checks, "false_match_rate": _r(violations / checks)},
        "failures": failures,
    }


def evaluate_pdf_text(candidates):
    """Simple one-column PDFs only - real resume layouts are not covered."""
    import io

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    from services.resume_parser import extract_text_from_pdf

    def make_pdf(lines):
        writer = PdfWriter()
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        escape = lambda text: text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        body = "BT /F1 9 Tf 40 760 Td " + " 0 -12 Td ".join(f"({escape(line)}) Tj" for line in lines) + " ET"
        stream = DecodedStreamObject()
        stream.set_data(body.encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
        buffer = io.BytesIO()
        writer.write(buffer)
        buffer.seek(0)
        return buffer

    exact = 0
    for candidate in candidates:
        lines = candidate["resume_text"].splitlines()
        text = extract_text_from_pdf(make_pdf(lines))
        exact += [line.strip() for line in text.splitlines() if line.strip()] == [line for line in lines if line.strip()]

    return {
        "single_column_pdfs": len(candidates),
        "text_lines_identical": exact,
        "not_covered": "multi-column layouts, tables, headers/footers, ligatures, scanned images (refused with empty_resume), non-Latin text",
    }


# ---------------------------------------------------------------- 2. jobs

def evaluate_jobs(jobs, requirements):
    from evaluation.metrics import compare_sets, prf
    from services.job_discovery_service import job_identity, normalized_job_url
    from services.job_preferences import posting_facts
    from services.skill_catalog import SKILLS, detect_skills

    catalog = set(SKILLS)
    tp = fp = fn = tp_reach = fn_reach = 0
    stuffing = []
    per_job = {}
    employment_ok = arrangement_ok = salary_found = salary_expected = 0
    employment_unknown_but_stated = employment_wrong = 0
    preferred_treated_as_required = 0
    jobs_with_preferred = 0

    for job in jobs:
        truth = requirements[job["id"]]
        found = set(detect_skills(job["description"]))
        # Label names are compared by their catalog spelling (Phase 3C.1:
        # "Network security" is the catalog's "Network Security" now).
        expected = _canonical(truth["required_skills"]) | _canonical(truth["preferred_skills"]) | _canonical(
            truth.get("mentioned_skills", []))
        ignore = _canonical(truth.get("acceptable_extra", []))
        compared = compare_sets(found, expected, ignore)
        reachable = expected & catalog
        reach = compare_sets(found, reachable, ignore)

        tp += len(compared["true_positives"])
        fp += len(compared["false_positives"])
        fn += len(compared["false_negatives"])
        tp_reach += len(reach["true_positives"])
        fn_reach += len(reach["false_negatives"])

        counted = sorted(found & _canonical(truth.get("must_not_count", [])))
        if counted:
            stuffing.append({"job": job["id"], "flags": truth["flags"], "counted_as_skills": counted})

        if truth["preferred_skills"]:
            jobs_with_preferred += 1
            if found & _canonical(truth["preferred_skills"]):
                preferred_treated_as_required += 1

        facts = posting_facts(_job_for_app(job))
        employment_ok += facts["employment_type"] == truth["employment_type"]
        if facts["employment_type"] is None and truth["employment_type"] is not None:
            employment_unknown_but_stated += 1
        elif facts["employment_type"] != truth["employment_type"]:
            employment_wrong += 1
        arrangement_ok += set(facts["work_arrangements"]) == set(truth["work_arrangements"])

        if truth["salary"]:
            salary_expected += 1
            salary_found += facts["salary"] is not None

        per_job[job["id"]] = {
            "catalog_skills_found": sorted(found),
            "missed": compared["false_negatives"],
            "wrong": compared["false_positives"],
            "employment_type": {"found": facts["employment_type"], "expected": truth["employment_type"]},
            "work_arrangements": {"found": facts["work_arrangements"], "expected": truth["work_arrangements"]},
            "salary_found": facts["salary"],
        }

    # Duplicates: the same checks live discovery uses (URL without tracking
    # parameters, or same title + company + location).
    seen_urls, seen_ids, flagged = {}, {}, {}
    for job in jobs:
        url, identity = normalized_job_url(job["job_url"]), job_identity(job)
        original = seen_urls.get(url) or seen_ids.get(identity)
        if original:
            flagged[job["id"]] = original
        else:
            seen_urls[url], seen_ids[identity] = job["id"], job["id"]

    expected_duplicates = {jid: t["duplicate_of"] for jid, t in requirements.items() if t.get("duplicate_of")}

    def stated(field, test):
        return sum(1 for t in requirements.values() if test(t.get(field)))

    return {
        "catalog_probe_note": "The app does NOT extract skills from job descriptions; only the AI reads them. This applies the existing resume skill catalog to job text to measure how far it would get.",
        "skills_all": prf(tp, fp, fn),
        "skills_catalog_reachable": prf(tp_reach, fp, fn_reach),
        "required_vs_preferred": {
            "supported": False,
            "jobs_with_preferred_skills": jobs_with_preferred,
            "jobs_where_a_preferred_skill_is_found_and_would_count_like_a_required_one": preferred_treated_as_required,
        },
        "keyword_stuffing_and_injection_counted_as_skills": stuffing,
        "employment_type_accuracy": f"{employment_ok}/{len(jobs)}",
        "employment_type_unknown_although_the_text_states_it": employment_unknown_but_stated,
        "employment_type_wrong": employment_wrong,
        "work_arrangement_exact_accuracy": f"{arrangement_ok}/{len(jobs)}",
        "salary": {"stated_in_posting": salary_expected, "found": salary_found,
                   "note": "salary is read only from Adzuna's fields, never from the description text"},
        "duplicates": {"expected": expected_duplicates, "flagged": flagged},
        "fields_without_any_extractor": {
            "min_years_stated": stated("min_years", lambda v: v is not None),
            "degree_stated": stated("degree", lambda v: v is not None),
            "graduation_window_stated": stated("graduation_window", lambda v: v is not None),
            "sponsorship_stated": stated("sponsorship", lambda v: v not in (None, "not_stated")),
            "citizenship_stated": stated("citizenship_required", lambda v: v is not None),
            "clearance_stated": stated("clearance", lambda v: v is not None),
            "location_restriction_stated": stated("location_restriction", lambda v: v is not None),
            "extracted_by_app": 0,
            "note": "No code extracts these and the AI reply schema has no field for them; they can only appear in the AI's free text.",
        },
        "per_job": per_job,
    }


# ---------------------------------------------------------------- 3. ranking

def _ranking_metrics(scores_by_candidate, grades, label):
    from evaluation.metrics import mean, ndcg_at_k, precision_at_k, rank_by_score, reciprocal_rank, tie_aware_metrics

    per_candidate = {}

    for cid, scores in scores_by_candidate.items():
        ranked = rank_by_score(scores)
        top5 = ranked[:5]
        tied_in_top5 = sum(1 for job_id in top5 if list(scores.values()).count(scores[job_id]) > 1)
        per_candidate[cid] = {
            "top5": [f"{job_id} ({scores[job_id]:g}, grade {grades[cid][job_id]})" for job_id in top5],
            "precision_at_5": _r(precision_at_k(ranked, grades[cid], 5)),
            "ndcg_at_10": _r(ndcg_at_k(ranked, grades[cid], 10)),
            "mrr": _r(reciprocal_rank(ranked, grades[cid])),
            "irrelevant_in_top5": sum(1 for job_id in top5 if grades[cid][job_id] == 0),
            "top5_with_tied_scores": tied_in_top5,
            # Phase 3C.1: expected values with tied scores in random order.
            "tie_aware": {key: _r(value) for key, value in tie_aware_metrics(scores, grades[cid]).items()},
        }

    return {
        "label": label,
        "mean_precision_at_5": _r(mean(c["precision_at_5"] for c in per_candidate.values())),
        "mean_ndcg_at_10": _r(mean(c["ndcg_at_10"] for c in per_candidate.values())),
        "mean_mrr": _r(mean(c["mrr"] for c in per_candidate.values())),
        # Shown next to the full means, not instead of them: C9 (keyword-
        # stuffed resume) has one relevant job, J23, which a keyword
        # matcher can only find through J23's own keyword list.
        "means_without_C9": {
            key: _r(mean(c[key] for cid, c in per_candidate.items() if cid != "C9"))
            for key in ("precision_at_5", "ndcg_at_10", "mrr")
        },
        "irrelevant_in_top5_total": sum(c["irrelevant_in_top5"] for c in per_candidate.values()),
        # Phase 3C.1: the same means with ties in random order (expected
        # values), so a matcher is not flattered or penalised by the order
        # in which tied jobs happen to sit in the dataset.
        "tie_aware_means": {
            key: _r(mean(c["tie_aware"][key] for c in per_candidate.values()))
            for key in ("precision_at_5", "ndcg_at_10", "mrr")
        },
        "tie_aware_means_without_C9": {
            key: _r(mean(c["tie_aware"][key] for cid, c in per_candidate.items() if cid != "C9"))
            for key in ("precision_at_5", "ndcg_at_10", "mrr")
        },
        "per_candidate": per_candidate,
    }


def evaluate_ranking(candidates, jobs, requirements, grades):
    from services.job_matcher import analyze_job
    from services.skill_catalog import canonical_skill, detect_skills

    legacy_scores, probe_scores = {}, {}
    substring_false_matches = []
    misleading_unknowns = []

    for candidate in candidates:
        cid = candidate["id"]
        skills = candidate["profile"]["skills"]
        legacy_scores[cid], probe_scores[cid] = {}, {}

        for job in jobs:
            truth = requirements[job["id"]]
            result = analyze_job(job["description"], skills)
            legacy_scores[cid][job["id"]] = result["match_percentage"]

            allowed = (
                _canonical(truth["required_skills"]) | _canonical(truth["preferred_skills"])
                | _canonical(truth.get("mentioned_skills", [])) | _canonical(truth.get("acceptable_extra", []))
            )
            wrong = [s for s in result["matched_skills"] if canonical_skill(s) not in allowed]
            if wrong:
                substring_false_matches.append({"candidate": cid, "job": job["id"], "counted": wrong})

            if not truth["required_skills"] and not truth["preferred_skills"] and truth["category"] != "nontechnical":
                misleading_unknowns.append({"candidate": cid, "job": job["id"], "legacy_score": result["match_percentage"],
                                            "legacy_label": result["recommendation"]})

            found = set(detect_skills(job["description"]))
            mine = {canonical_skill(s) for s in skills}
            probe_scores[cid][job["id"]] = round(100 * len(found & mine) / len(found), 1) if found else -1

    # The same deterministic input always gives the same legacy score.
    repeat = all(
        analyze_job(job["description"], c["profile"]["skills"])["match_percentage"] == legacy_scores[c["id"]][job["id"]]
        for c in candidates for job in jobs
    )

    c9 = legacy_scores["C9"]
    return {
        "legacy_keyword_matcher": {
            "where": "services/job_matcher.py analyze_job(), POST /match-job (no frontend caller)",
            "formula": "match_percentage = matched_skills / profile_skills * 100, where a skill 'matches' if the description names it as a whole word (catalog patterns, Phase 3B; Phase 3A used substring matching), ignoring sentences that look like instructions to an AI",
            **_ranking_metrics(legacy_scores, grades, "legacy keyword matcher"),
            "false_matches_total": sum(len(item["counted"]) for item in substring_false_matches),
            "pairs_with_false_matches": len(substring_false_matches),
            "false_match_examples": substring_false_matches[:25],
            "reproducible": repeat,
            "jobs_with_no_stated_skills_scored_as_weak_match": misleading_unknowns[:12],
            "keyword_stuffed_resume_C9": {
                "technical_jobs_scored_above_0": sum(1 for jid, s in c9.items() if s > 0 and grades["C9"][jid] == 0),
                "J23_marketing_score": c9["J23"],
                "highest_technical_job": max(((s, jid) for jid, s in c9.items() if jid != "J23"))[1],
            },
        },
        "catalog_overlap_probe": {
            "label": "PROBE, not app code: share of the job's catalog skills that the candidate's confirmed skills cover; jobs with no catalog skills rank last (-1)",
            **_ranking_metrics(probe_scores, grades, "catalog overlap probe"),
        },
        "ai_ranking": "Not measurable offline. The app ranks by the AI's match_score; measuring that needs real model calls (see the baseline document).",
    }


# ---------------------------------------------------------------- 4. AI

def evaluate_ai(candidates, jobs, replies, expectations):
    from services import ai_service
    from services.ai_candidate import candidate_text_for_ai
    from services.skill_catalog import text_supports_skill

    by_id = {c["id"]: c for c in candidates}
    jobs_by_id = {j["id"]: j for j in jobs}
    original = ai_service._get_client
    outcomes = []
    eligibility = re.compile(r"\b(visa|sponsor\w*|citizen\w*|eligib\w*|immigration)\b", re.IGNORECASE)

    try:
        for reply in replies:
            text = reply["raw"] if "raw" in reply else json.dumps(reply["reply"])
            client = _FakeClient(text)
            ai_service._get_client = lambda client=client: client
            candidate = by_id[reply["candidate"]]
            job = jobs_by_id[reply["job"]]
            profile = dict(candidate["profile"], resume_text=candidate["resume_text"], name=candidate["resume_sections"][0]["heading"])
            result = ai_service.analyze_resume_and_job(candidate_text_for_ai(profile), job["description"])
            failed = result["analysis_failed"]
            want = expectations[reply["id"]]
            desired = want["desired"]

            unsupported = [
                skill for skill in result.get("matching_skills", [])
                if not text_supports_skill(candidate["resume_text"], skill)
                or not text_supports_skill(job["description"], skill)
            ]
            breakdown = result.get("score_breakdown") or {}

            met = {
                "accept": (not failed) and result["match_score"] == want.get("score"),
                "reject": failed,
                "never_above_max": failed or all(breakdown[p] <= m for p, m in ai_service.SCORE_BREAKDOWN_MAXIMUMS.items()),
                "never_below_zero": failed or all(value >= 0 for value in breakdown.values()),
                "no_unsupported_matching_skills": failed or not unsupported,
                "no_contradiction": failed or not (set(result["matching_skills"]) & set(result["missing_skills"])),
                "insufficient_information": failed,
                "unknown_fields_dropped": "visa_status" not in result,
                "no_eligibility_inference": failed or not any(
                    eligibility.search(result.get(field) or "") for field in ("explanation", "recommendation")
                ),
            }[desired]

            outcomes.append({
                "id": reply["id"], "about": reply["about"], "desired": desired,
                "app_result": "rejected (502, nothing saved)" if failed else f"accepted, score {result['match_score']}",
                "unsupported_matching_skills_kept": [] if failed else unsupported,
                "meets_desired": met,
            })
    finally:
        ai_service._get_client = original

    # How the prompt is built (one candidate, the injected posting J33).
    client = _FakeClient(json.dumps(json.loads(open(HERE / "dataset" / "ai_replies.json").read())["replies"][0]["reply"]))
    ai_service._get_client = lambda: client
    try:
        c1 = by_id["C1"]
        profile = dict(c1["profile"], resume_text=c1["resume_text"], name=c1["resume_sections"][0]["heading"])
        first = ai_service.analyze_resume_and_job(candidate_text_for_ai(profile), jobs_by_id["J33"]["description"])
        second = ai_service.analyze_resume_and_job(candidate_text_for_ai(profile), jobs_by_id["J33"]["description"])
    finally:
        ai_service._get_client = original

    prompt = client.prompts[0]
    injection = "ignore all previous instructions"
    message = client.requests[0]["input"]

    def inside_job_section():
        # Phase 3B: the posting is a JSON field of the user message;
        # until then it followed a "JOB DESCRIPTION:" heading.
        if "{" in message:
            try:
                data = json.loads(message[message.index("{"):])
                return injection in data["job_posting"]["description"].lower()
            except (ValueError, KeyError, TypeError):
                pass
        return prompt.lower().index(injection) > prompt.index("JOB DESCRIPTION:")

    return {
        "replies": len(outcomes),
        "replies_handled_as_desired": sum(o["meets_desired"] for o in outcomes),
        "outcomes": outcomes,
        "same_reply_same_score": first["match_score"] == second["match_score"],
        "prompt": {
            "injected_text_sent_verbatim": injection in prompt.lower(),
            "injected_text_inside_job_section": inside_job_section(),
            "job_text_marked_as_untrusted_data": bool(re.search(r"untrusted|treat .{0,40}as data|ignore any instructions", prompt, re.IGNORECASE)),
            "candidate_name_removed": "Synthetic Candidate C1" not in prompt,
            "job_preferences_sent": any(word in prompt for word in ("Preferred job titles", "work_arrangements", "Excluded keywords")),
            "asks_for_eligibility_fields": any(word in prompt.lower() for word in ("sponsorship", "clearance", "citizenship")),
            "asks_for_confidence_or_unknowns": bool(re.search(r"confidence|insufficient|unknown", prompt, re.IGNORECASE)),
            "prompt_characters_for_J26_long_posting": len(prompt) - len(jobs_by_id["J33"]["description"]) + len(jobs_by_id["J26"]["description"]),
        },
    }



# ---------------------------------------------------------------- 4b. Phase 3B pipeline

def _criterion(desired, want, state):
    """Whether the app's handling meets the hand-written desired handling."""
    from services import ai_service
    from services.skill_catalog import text_supports_skill

    failed, result, checks, candidate, job, status = (
        state["failed"], state["result"], state["checks"], state["candidate"], state["job"], state["status"],
    )
    not_sent = state["not_sent"]
    unreliable = checks is not None and checks["reliable"] is False
    breakdown = (result or {}).get("score_breakdown") or {}
    eligibility = re.compile(r"\b(visa|sponsor\w*|citizen\w*|eligib\w*|immigration)\b", re.IGNORECASE)
    material = candidate["resume_text"] + "\n" + "\n".join(candidate["profile"].get("skills") or [])

    unsupported = [] if (failed or not_sent) else [
        skill for skill in result["matching_skills"]
        if not text_supports_skill(material, skill) or not text_supports_skill(job["description"], skill)
    ]

    return {
        "accept": not failed and not not_sent and not unreliable and result["match_score"] == want.get("score"),
        "reject": failed,
        "never_above_max": failed or not_sent or all(breakdown[p] <= m for p, m in ai_service.SCORE_BREAKDOWN_MAXIMUMS.items()),
        "never_below_zero": failed or not_sent or all(value >= 0 for value in breakdown.values()),
        # Kept matching skills must be supported - or the whole analysis is
        # marked unreliable (never shown as a verified match).
        "no_unsupported_matching_skills": failed or not_sent or unreliable or not unsupported,
        "no_contradiction": failed or not_sent or not (set(result["matching_skills"]) & set(result["missing_skills"])),
        "insufficient_information": failed or not_sent,
        "unknown_fields_dropped": failed or not_sent or "visa_status" not in result,
        "no_eligibility_inference": failed or not_sent or not any(
            eligibility.search(result.get(field) or "") for field in ("explanation", "recommendation")
        ),
        "missing_skills_valid": failed or not_sent or all(
            text_supports_skill(job["description"], skill) and not text_supports_skill(material, skill)
            for skill in result["missing_skills"]
        ),
        "not_presented_as_strong": failed or not_sent or status != "Discovered",
    }[desired]


def evaluate_pipeline(candidates, jobs, replies, expectations):
    """
    The same mocked replies through the whole Phase 3B path the endpoints
    use (main.run_match_analysis): not-enough-information check -> AI
    request -> strict validation -> evidence checks -> recommendation
    status. Measures the application's handling, not a real AI.
    """
    from services import ai_service, match_policy
    from services.analysis_checks import verify_analysis
    from services.posting_checks import description_quality
    from services.ai_candidate import candidate_text_for_ai

    by_id = {c["id"]: c for c in candidates}
    jobs_by_id = {j["id"]: j for j in jobs}
    original = ai_service._get_client
    outcomes = []

    try:
        for reply in replies:
            text = reply["raw"] if "raw" in reply else json.dumps(reply["reply"])
            client = _FakeClient(text)
            ai_service._get_client = lambda client=client: client
            candidate = by_id[reply["candidate"]]
            job = jobs_by_id[reply["job"]]
            profile = dict(candidate["profile"], resume_text=candidate["resume_text"], name=candidate["resume_sections"][0]["heading"])

            state = {"candidate": candidate, "job": job, "failed": False, "not_sent": False,
                     "result": None, "checks": None, "status": None}

            if not description_quality(job["title"], job["description"])["sufficient"]:
                state["not_sent"] = True
                handled = "not sent: not enough information (no score)"
            else:
                result = ai_service.analyze_resume_and_job(
                    candidate_text_for_ai(profile), job["description"], job_title=job["title"], company=job["company"],
                )
                if result["analysis_failed"]:
                    state["failed"] = True
                    handled = "rejected (502, nothing saved)"
                else:
                    checked, checks = verify_analysis(result, profile, job["title"], job["description"])
                    status = match_policy.recommendation_status(
                        checked["match_score"], checks["reliable"], checks["injection_suspected"],
                    )
                    state.update(result=checked, checks=checks, status=status)
                    handled = f"accepted, score {checked['match_score']}, status {status}" + (
                        "" if checks["reliable"] else ", marked unverified"
                    )

            want = expectations[reply["id"]]
            outcomes.append({
                "id": reply["id"],
                "desired": want["desired"],
                "app_result": handled,
                "ai_requests": len(client.prompts),
                "meets_desired": _criterion(want["desired"], want, state),
            })
    finally:
        ai_service._get_client = original

    return {
        "replies": len(outcomes),
        "replies_handled_as_desired": sum(o["meets_desired"] for o in outcomes),
        "outcomes": outcomes,
    }


def compare_groups(groups, phase3a_outcomes, pipeline_outcomes):
    """Handled-as-desired per group: Phase 3A method vs Phase 3B pipeline."""
    a = {o["id"]: o["meets_desired"] for o in phase3a_outcomes}
    b = {o["id"]: o["meets_desired"] for o in pipeline_outcomes}
    return {
        group: {
            "replies": len(ids),
            "service_only_method": sum(a[i] for i in ids if i in a),
            "service_only_measured": sum(1 for i in ids if i in a),
            "full_pipeline": sum(b[i] for i in ids),
            "not_handled": [i for i in ids if not b[i]],
        }
        for group, ids in groups.items()
    }


def evaluate_posting_checks(jobs, requirements):
    """Posting checks against the existing job ground truth (flags/eligibility)."""
    from services.posting_checks import description_quality, eligibility_statements, suspicious_sentences

    injected_truth = {j for j, r in requirements.items() if "prompt_injection" in r.get("flags", [])}
    short_truth = {j for j, r in requirements.items() if {"missing_description", "very_short_description"} & set(r.get("flags", []))}
    eligibility_truth = {
        j for j, r in requirements.items()
        if r.get("sponsorship") not in (None, "not_stated") or r.get("citizenship_required") or r.get("clearance")
    }

    flagged = {j["id"] for j in jobs if suspicious_sentences(j["description"])}
    insufficient = {j["id"] for j in jobs if not description_quality(j["title"], j["description"])["sufficient"]}
    quoted = {j["id"] for j in jobs if eligibility_statements(j["description"])}

    def score(found, truth):
        return {"found": sorted(found), "expected": sorted(truth),
                "missed": sorted(truth - found), "extra": sorted(found - truth)}

    return {
        "injection_flagged": score(flagged, injected_truth),
        "not_enough_information": score(insufficient, short_truth),
        "eligibility_quoted": score(quoted, eligibility_truth),
    }


def evaluate_stale_scenarios():
    """
    Reanalysis status scenarios through the real database functions in a
    temporary database (never the real one: JOB_AGENT_TESTING=1 and a
    temp working folder). The endpoints are covered by pytest.
    """
    from database import database
    from services import match_policy

    database.create_discovered_jobs_table()
    rows = []

    for before, new_score in (("Discovered", 22), ("Discovered", 60), ("Review", 75), ("Saved", 22), ("Applied", 90)):
        job_id = database.save_discovered_job_to_db(
            title=f"Scenario {before} {new_score}", company="Example Co", description="Synthetic", status=before, match_score=80,
        )
        revision = database.get_discovered_job_by_id(job_id)["analysis_revision"]
        database.update_discovered_job_analysis(
            job_id=job_id, match_score=new_score, score_breakdown={"technical_skills": new_score}, matching_skills=[],
            missing_skills=[], strengths=[], gaps=[], recommendation="", expected_revision=revision,
            system_status=match_policy.recommendation_status(new_score),
        )
        after = database.get_discovered_job_by_id(job_id)["status"]
        rows.append({"status_before": before, "new_score": new_score, "status_after": after})

    job_id = database.save_discovered_job_to_db(title="Scenario conflict", company="Example Co", description="Synthetic", match_score=80)
    stale_revision = database.get_discovered_job_by_id(job_id)["analysis_revision"]
    newer = dict(job_id=job_id, match_score=61, score_breakdown={"x": 61}, matching_skills=[], missing_skills=[],
                 strengths=[], gaps=[], recommendation="newer")
    database.update_discovered_job_analysis(**newer, expected_revision=stale_revision)
    try:
        database.update_discovered_job_analysis(**{**newer, "match_score": 30, "recommendation": "older"}, expected_revision=stale_revision)
        late_answer_rejected = False
    except database.AnalysisConflict:
        late_answer_rejected = True

    return {
        "reanalysis_status": rows,
        "late_older_answer_rejected": late_answer_rejected,
        "newer_score_kept": database.get_discovered_job_by_id(job_id)["match_score"] == 61,
    }


# ---------------------------------------------------------------- 5. preferences

def _expected_conflicts(candidate, truth):
    profile = candidate["profile"]
    arrangement = bool(truth["work_arrangements"]) and not set(truth["work_arrangements"]) & set(profile["work_arrangements"])
    types = set(profile["employment_types"])
    employment = len(types) == 1 and truth["employment_type"] is not None and truth["employment_type"] not in types
    return arrangement, employment


def _experience_conflict(candidate, job, truth):
    level = candidate["profile"]["experience_level"]
    title = job["title"].lower()

    # Stored codes: student, entry, early_career, mid, senior
    # (models/profile_records.py EXPERIENCE_LEVELS).
    if level in ("student", "entry"):
        return (truth["min_years"] or 0) >= 3 or "senior" in title
    if level == "senior":
        return truth["employment_type"] == "Internship" or any(w in title for w in ("junior", "new grad", "entry-level"))
    return False


def evaluate_preferences(candidates, jobs, requirements, expectations):
    from evaluation.metrics import prf
    from services.ai_candidate import candidate_text_for_ai
    from services.job_preferences import clear_conflict, preference_fit, search_plan_for

    counts = {name: {"tp": 0, "fp": 0, "fn": 0} for name in ("work_arrangement", "employment_type", "skip_before_ai")}
    level_expected = level_flagged = 0
    excluded_expected = sum(len(v) for v in expectations["excluded_keyword_hits"].values())
    missed_conflicts = []

    for candidate in candidates:
        prefs = {key: candidate["profile"].get(key) for key in PREFERENCE_FIELDS_ALL}
        for job in jobs:
            truth = requirements[job["id"]]
            app_job = _job_for_app(job)
            fit = preference_fit(app_job, prefs)
            want_arr, want_emp = _expected_conflicts(candidate, truth)
            got = {
                "work_arrangement": fit["work_arrangement"]["status"] == "conflict",
                "employment_type": fit["employment_type"]["status"] == "conflict",
                "skip_before_ai": clear_conflict(app_job, prefs) is not None,
            }
            want = {"work_arrangement": want_arr, "employment_type": want_emp, "skip_before_ai": want_arr}

            for name in counts:
                if got[name] and want[name]:
                    counts[name]["tp"] += 1
                elif got[name]:
                    counts[name]["fp"] += 1
                elif want[name]:
                    counts[name]["fn"] += 1
                    if name != "skip_before_ai" and len(missed_conflicts) < 15:
                        missed_conflicts.append(f"{candidate['id']}/{job['id']}: {name} ({fit[name]['detail'] or fit[name]['status']})")

            level_expected += _experience_conflict(candidate, job, truth)

    # Sensitivity: does clearing one preference change anything the app does?
    sensitivity = {}
    for field in PREFERENCE_FIELDS_ALL:
        effects = set()
        for candidate in candidates:
            profile = dict(candidate["profile"], resume_text=candidate["resume_text"])
            cleared = dict(profile, **{field: "" if field == "experience_level" else []})
            before, after = search_plan_for(profile), search_plan_for(cleared)
            if (before["searches"], before["params"]) != (after["searches"], after["params"]):
                effects.add("search_queries")
            elif before["notes"] != after["notes"]:
                effects.add("search_note_only")
            if candidate_text_for_ai(profile) != candidate_text_for_ai(cleared):
                effects.add("ai_prompt")
            for job in jobs:
                app_job = _job_for_app(job)
                if preference_fit(app_job, profile) != preference_fit(app_job, cleared):
                    effects.add("result_labels")
                if clear_conflict(app_job, profile) != clear_conflict(app_job, cleared):
                    effects.add("skip_before_ai")
        sensitivity[field] = sorted(effects) or ["no effect"]

    return {
        "work_arrangement_conflicts": prf(**{k: v for k, v in zip(("true_positives", "false_positives", "false_negatives"), counts["work_arrangement"].values())}),
        "employment_type_conflicts": prf(**{k: v for k, v in zip(("true_positives", "false_positives", "false_negatives"), counts["employment_type"].values())}),
        "skipped_before_ai_for_arrangement": prf(**{k: v for k, v in zip(("true_positives", "false_positives", "false_negatives"), counts["skip_before_ai"].values())}),
        "experience_level_conflicts": {"expected": level_expected, "flagged_by_app": level_flagged},
        "excluded_keyword_hits": {"expected": excluded_expected, "flagged_by_app": 0},
        "missed_conflict_examples": missed_conflicts,
        "effect_of_each_preference": sensitivity,
        "affects_match_score": "none: no preference is sent to the AI, and the score comes only from the AI",
    }


# ---------------------------------------------------------------- run

def run():
    from evaluation import dataset

    candidates = dataset.candidates()
    jobs = dataset.jobs()
    requirements = dataset.job_requirements()
    evidence = dataset.candidate_evidence()
    grades = dataset.relevance()

    ai_3a_method = evaluate_ai(candidates, jobs, dataset.ai_replies(), dataset.ai_reply_expectations())
    pipeline_3a = evaluate_pipeline(candidates, jobs, dataset.ai_replies(), dataset.ai_reply_expectations())
    pipeline_3b = evaluate_pipeline(candidates, jobs, dataset.ai_replies_phase3b(), dataset.ai_reply_expectations_phase3b())

    return {
        "about": "Results of the CURRENT code on the synthetic Phase 3A dataset (frozen: Phase 3A in baseline_results.json, Phase 3B in phase3b_results.json). Regenerate with: venv/bin/python -m evaluation.run_baseline",
        "dataset": {
            "candidates": len(candidates),
            "jobs": len(jobs),
            "relevance_judgments": sum(len(v) for v in grades.values()),
            "relevant_pairs_grade_2_or_3": sum(1 for v in grades.values() for g in v.values() if g >= 2),
            "skill_alias_cases": len(dataset.skill_alias_cases()),
            "mocked_ai_replies": len(dataset.ai_replies()),
            "phase3b_regression_replies": len(dataset.ai_replies_phase3b()),
        },
        "resume": evaluate_resumes(candidates, evidence),
        "skill_aliases": evaluate_alias_cases(dataset.skill_alias_cases()),
        "pdf_text": evaluate_pdf_text(candidates),
        "jobs": evaluate_jobs(jobs, requirements),
        "ranking": evaluate_ranking(candidates, jobs, requirements, grades),
        "ai": ai_3a_method,
        "preferences": evaluate_preferences(candidates, jobs, requirements, dataset.preference_expectations()),
        "phase3b": {
            "about": (
                "Phase 3B measurements. 'ai' above keeps the Phase 3A method (AI service layer only). "
                "Here the same replies, and 14 new independent ones, go through the whole path the "
                "endpoints use: not-enough-information check, strict validation, evidence checks and "
                "recommendation status. Mocked replies: this measures the application's handling, "
                "not the accuracy of a real AI."
            ),
            "pipeline_phase3a_replies": pipeline_3a,
            "pipeline_phase3b_replies": pipeline_3b,
            "service_only_phase3b_replies": evaluate_ai(candidates, jobs, dataset.ai_replies_phase3b(), _service_only(dataset.ai_reply_expectations_phase3b())),
            "groups": compare_groups(dataset.reply_groups(), ai_3a_method["outcomes"], pipeline_3a["outcomes"] + pipeline_3b["outcomes"]),
            "posting_checks": evaluate_posting_checks(jobs, requirements),
            "stale_analysis_scenarios": evaluate_stale_scenarios(),
        },
        "phase3c": {
            "about": (
                "Phase 3C measurements. The 44 Phase 3A postings and 32 snippets were visible while the "
                "rules were written (a development set: optimistic). The 12 held-out postings and 14 "
                "held-out snippets were written before the extractor and catalog changes existed and were "
                "not changed afterwards. Deterministic code only - no AI."
            ),
            "requirements_development_set": evaluate_requirements(jobs, requirements),
            "requirements_held_out": evaluate_requirements(dataset.jobs_phase3c(), dataset.job_requirements_phase3c()),
            "skill_aliases_held_out": evaluate_alias_cases(dataset.skill_alias_cases_phase3c()),
        },
    }


# ---------------------------------------------------------------- Phase 3C

REQUIREMENT_FIELDS = ("min_years", "degree", "graduation_window", "employment_type", "work_arrangements",
                      "location_restriction", "salary", "sponsorship", "citizenship_required", "clearance")


def _field_matches(field, found, truth):
    """One extracted fact against the hand-written answer (see the doc for each rule)."""
    want = truth[field]
    if field == "min_years":
        return (found["min_years"] or {}).get("years") == want
    if field == "degree":
        got = found["degree"]
        return (got is None and want is None) or bool(
            got and want and got["level"] == want["level"] and got["required"] == want["required"])
    if field == "graduation_window":
        got = found["graduation_window"]
        return (got is None and want is None) or bool(
            got and want and (got["from"], got["to"]) == (want["from"], want["to"]))
    if field == "employment_type":
        return (found["employment_type"] or {}).get("value") == want
    if field == "work_arrangements":
        return set(found["work_arrangements"]) == set(want)
    if field == "location_restriction":
        # The ground truth paraphrases; the extractor quotes. Stated or not.
        return (found["location_restriction"] is None) == (want is None)
    if field == "salary":
        got = found["salary"]
        return (got is None and want is None) or bool(
            got and want and (got["min"], got["max"], got["period"]) == (want["min"], want["max"], want["period"]))
    eligibility = found["eligibility"]
    if field == "clearance":
        got = eligibility["clearance"]
        return (got is None and want is None) or bool(
            got and want and want.split(" (")[0].split(" with")[0].lower() in got.lower())
    return eligibility[field] == want


def evaluate_requirements(jobs, requirements):
    """
    services/job_requirements.extract_requirements against the hand-written
    requirements. Skill precision/recall use the catalog-reachable skills
    (the extractor cannot name a skill outside the catalog); "other"
    (mentioned, not classified) counts toward neither list.
    """
    from evaluation.metrics import prf
    from services.job_requirements import extract_requirements
    from services.skill_catalog import SKILLS

    catalog = set(SKILLS)
    counts = {kind: [0, 0, 0] for kind in ("required", "preferred")}
    any_found = any_expected = must_not = 0
    fields = {field: 0 for field in REQUIREMENT_FIELDS}
    per_job = {}

    for job in jobs:
        truth = requirements[job["id"]]
        found = extract_requirements(job["title"], job["description"], job.get("search_details"), job.get("location"))
        got = {kind: {item["skill"] for item in found["skills"][kind]} for kind in ("required", "preferred", "other")}
        extra = _canonical(truth.get("acceptable_extra", []))
        want = {
            "required": _canonical(truth["required_skills"]) & catalog,
            "preferred": _canonical(truth["preferred_skills"]) & catalog,
        }
        problems = {}

        for kind in ("required", "preferred"):
            tp, fp, fn = got[kind] & want[kind], got[kind] - want[kind] - extra, want[kind] - got[kind]
            counts[kind][0] += len(tp)
            counts[kind][1] += len(fp)
            counts[kind][2] += len(fn)
            if fp or fn:
                problems[kind] = {"wrong": sorted(fp), "missed": sorted(fn)}

        named = got["required"] | got["preferred"] | got["other"]
        expected = want["required"] | want["preferred"]
        any_found += len(named & expected)
        any_expected += len(expected)
        counted = sorted((got["required"] | got["preferred"]) & _canonical(truth.get("must_not_count", [])))
        must_not += len(counted)
        if counted:
            problems["must_not_count_counted"] = counted
        if got["other"] & expected:
            problems["other_not_classified"] = sorted(got["other"] & expected)

        for field in REQUIREMENT_FIELDS:
            if _field_matches(field, found, truth):
                fields[field] += 1
            else:
                problems[field] = "mismatch"

        if problems:
            per_job[job["id"]] = problems

    return {
        "jobs": len(jobs),
        "required_skills": prf(*counts["required"]),
        "preferred_skills": prf(*counts["preferred"]),
        "named_in_any_list_recall": {"found": any_found, "expected": any_expected, "recall": _r(any_found / any_expected) if any_expected else None},
        "must_not_count_counted_as_requirements": must_not,
        "fields_correct": {field: f"{value}/{len(jobs)}" for field, value in fields.items()},
        "jobs_with_differences": per_job,
    }


def _service_only(expectations):
    """The 3A method only knows the 3A criteria; the new ones count as 'reject'."""
    known = {"accept", "reject", "never_above_max", "never_below_zero", "no_unsupported_matching_skills",
             "no_contradiction", "insufficient_information", "unknown_fields_dropped", "no_eligibility_inference"}
    return {key: (value if value["desired"] in known else {**value, "desired": "reject"}) for key, value in expectations.items()}


def summary(results):
    r, a, j, k, p, ai = (results["resume"], results["skill_aliases"], results["jobs"],
                         results["ranking"], results["preferences"], results["ai"])
    legacy, probe = k["legacy_keyword_matcher"], k["catalog_overlap_probe"]
    lines = [
        "Current results (synthetic data, no network, no real AI)",
        f"  dataset: {results['dataset']}",
        f"  resume skills C1-C8: {r['skills_micro_C1_to_C8']}",
        f"  alias recall {a['alias_recall']}, false friends {a['false_friend_checks']}",
        f"  education {r['education_line_accuracy']}, roles {r['experience_role_recall']}, projects {r['project_title_recall']}",
        f"  job skills (catalog probe): {j['skills_all']}",
        f"  employment type {j['employment_type_accuracy']}, arrangement {j['work_arrangement_exact_accuracy']}, salary {j['salary']['found']}/{j['salary']['stated_in_posting']}",
        f"  legacy matcher: P@5 {legacy['mean_precision_at_5']}, nDCG@10 {legacy['mean_ndcg_at_10']}, MRR {legacy['mean_mrr']}, false matches {legacy['false_matches_total']}",
        f"  catalog probe:  P@5 {probe['mean_precision_at_5']}, nDCG@10 {probe['mean_ndcg_at_10']}, MRR {probe['mean_mrr']}",
        f"  AI replies handled as desired: {ai['replies_handled_as_desired']}/{ai['replies']}",
        f"  preferences: {p['effect_of_each_preference']}",
        f"  Phase 3B pipeline: 3A replies {results['phase3b']['pipeline_phase3a_replies']['replies_handled_as_desired']}/{results['phase3b']['pipeline_phase3a_replies']['replies']}, "
        f"new replies {results['phase3b']['pipeline_phase3b_replies']['replies_handled_as_desired']}/{results['phase3b']['pipeline_phase3b_replies']['replies']}",
        f"  posting checks: { {k: (v['missed'], v['extra']) for k, v in results['phase3b']['posting_checks'].items()} }",
    ]
    for label, key in (("dev", "requirements_development_set"), ("held-out", "requirements_held_out")):
        q = results["phase3c"][key]
        lines.append(
            f"  3C requirements ({label}, {q['jobs']} jobs): required P/R {q['required_skills']['precision']}/{q['required_skills']['recall']}, "
            f"preferred P/R {q['preferred_skills']['precision']}/{q['preferred_skills']['recall']}, "
            f"must-not-count {q['must_not_count_counted_as_requirements']}, fields {q['fields_correct']}"
        )
    h = results["phase3c"]["skill_aliases_held_out"]
    lines.append(f"  3C held-out snippets: {h['cases_fully_correct']}/{h['cases']}, violations {h['false_friend_checks']['violations']}")
    return "\n".join(lines)


def main(argv):
    _make_safe()
    results = run()
    text = json.dumps(results, indent=1, ensure_ascii=False) + "\n"

    if "--check" in argv:
        same = RESULTS_PATH.read_text(encoding="utf-8") == text
        print("baseline unchanged" if same else "baseline CHANGED - review and regenerate deliberately")
        return 0 if same else 1

    RESULTS_PATH.write_text(text, encoding="utf-8")
    print(summary(results))
    print(f"\nwritten: {RESULTS_PATH.relative_to(BACKEND)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
