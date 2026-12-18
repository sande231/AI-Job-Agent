"""
Phase 3D offline ranking experiment (9 candidates x 44 jobs, C9 kept).

Not app code and not a new matcher: the app keeps ranking by the AI's
match score, and the legacy keyword matcher (services/job_matcher.py
analyze_job) is unchanged. This only asks what the SAME formulas would do
if the profile skills they receive were filtered by what each resume
actually shows (services/resume_understanding.py). No weights are added
and no relevance grade is changed.

Inputs compared:
  A  profile skills        - the candidate's confirmed skills, as today
  B  without unsupported   - A minus skills the resume shows only in a
                              keyword list or only as an interest, plan,
                              something being learned, a negation or a
                              team's tools (skills the resume never
                              mentions are kept: the person stated them)
  C  demonstrated only     - A limited to skills the resume shows in
                              projects or work (employment, internship,
                              research, teaching, volunteer, project)

Each input is scored by the legacy keyword formula and by the catalog
overlap probe (both from run_baseline.py), with the same metrics:
P@5, nDCG@10, MRR, tie-aware means, means without C9, irrelevant jobs in
the top 5, per candidate, and the remaining false positives / negatives.

Run: venv/bin/python -m evaluation.phase3d_ranking  (writes the results)
"""

import json
import sys

from evaluation import dataset
from evaluation.metrics import mean, rank_by_score

RESULTS_PATH = dataset.HERE / "results" / "phase3d_ranking.json"
WORK_KINDS = {"employment", "internship", "research", "teaching", "volunteer", "project"}

VARIANTS = {
    "A_profile_skills": "The candidate's confirmed profile skills, as the app uses them today.",
    "B_without_unsupported": "Profile skills minus those the resume shows only in a keyword list or only as an interest, "
                             "plan, learning, negation or a team's tools. Skills the resume never mentions are kept.",
    "C_demonstrated_only": "Profile skills the resume shows in projects or work only.",
}


def skill_inputs(candidate):
    """{variant: [skills]} plus what was dropped and why (for the report)."""
    from services.resume_understanding import understand_resume
    from services.skill_catalog import canonical_skill

    reading = understand_resume(candidate["resume_text"], reference_date=dataset.resume_reference_date_phase3d("dev"))
    by_key = {canonical_skill(name).lower(): entry for name, entry in reading["skills"].items()}
    profile = candidate["profile"]["skills"]
    out = {"A_profile_skills": list(profile), "B_without_unsupported": [], "C_demonstrated_only": []}
    dropped = {"B_without_unsupported": [], "C_demonstrated_only": []}
    for skill in profile:
        entry = by_key.get(canonical_skill(skill).lower())
        kinds = set(entry["kinds"]) if entry else set()
        if entry is None:
            reason_b = None
        elif kinds - {"keyword_list"}:
            reason_b = None
        elif "keyword_list" in kinds:
            reason_b = "only in a keyword list"
        elif entry["not_credited"]:
            reason_b = "only " + "/".join(sorted({item["reason"] for item in entry["not_credited"]}))
        else:
            reason_b = None
        if reason_b:
            dropped["B_without_unsupported"].append(f"{skill} ({reason_b})")
        else:
            out["B_without_unsupported"].append(skill)
        if kinds & WORK_KINDS:
            out["C_demonstrated_only"].append(skill)
        else:
            dropped["C_demonstrated_only"].append(skill)
    return out, dropped


def _explain_top5(scores, grades):
    """Why P@5 and 'irrelevant in the top 5' are different counts."""
    ranked = rank_by_score(scores)[:5]
    relevant_total = sum(1 for grade in grades.values() if grade >= 2)
    return {
        "relevant_jobs_in_dataset": relevant_total,
        "best_possible_precision_at_5": round(min(5, relevant_total) / 5, 3),
        "top5_relevant_grade_2_3": sum(1 for job in ranked if grades[job] >= 2),
        "top5_weak_grade_1": sum(1 for job in ranked if grades[job] == 1),
        "top5_irrelevant_grade_0": sum(1 for job in ranked if grades[job] == 0),
        # A job scored 0 (or -1: no catalog skills) is not a match at all:
        # its place in a "top 5" is unfilled, not a wrong recommendation.
        "top5_unfilled_score_0": sum(1 for job in ranked if scores[job] <= 0),
        "top5_irrelevant_scored_above_0": sum(1 for job in ranked if grades[job] == 0 and scores[job] > 0),
    }


def _errors(scores, grades):
    ranked = rank_by_score(scores)
    return {
        "irrelevant_in_top5": [job for job in ranked[:5] if grades[job] == 0],
        "relevant_outside_top10": [job for job in ranked[10:] if grades[job] >= 2],
    }


def run():
    from evaluation.run_baseline import _ranking_metrics
    from services.job_matcher import analyze_job
    from services.skill_catalog import canonical_skill, detect_skills

    candidates = dataset.candidates()
    jobs = dataset.jobs()
    grades = dataset.relevance()
    descriptions = {job["id"]: job["description"] for job in jobs}
    found_by_job = {job_id: set(detect_skills(text)) for job_id, text in descriptions.items()}

    inputs, dropped = {}, {}
    for candidate in candidates:
        inputs[candidate["id"]], dropped[candidate["id"]] = skill_inputs(candidate)

    results = {
        "about": {
            "what": "Offline experiment only. The app's ranking and the legacy matcher are unchanged; no weights were added; "
                    "no relevance grade was changed.",
            "candidates": len(candidates), "jobs": len(jobs),
            "relevant_means": "grade 2 or 3; grade 1 is 'weak' (neither relevant nor irrelevant); grade 0 is irrelevant",
            "variants": VARIANTS,
        },
        "skills_dropped": dropped,
        "formulas": {},
    }

    for formula in ("legacy_keyword_matcher", "catalog_overlap_probe"):
        results["formulas"][formula] = {}
        for variant in VARIANTS:
            scores = {}
            for candidate in candidates:
                cid = candidate["id"]
                skills = inputs[cid][variant]
                mine = {canonical_skill(s) for s in skills}
                scores[cid] = {}
                for job_id, text in descriptions.items():
                    if formula == "legacy_keyword_matcher":
                        scores[cid][job_id] = analyze_job(text, skills)["match_percentage"] if skills else 0
                    else:
                        found = found_by_job[job_id]
                        scores[cid][job_id] = round(100 * len(found & mine) / len(found), 1) if found else -1
            metrics = _ranking_metrics(scores, grades, f"{formula} / {variant}")
            for cid, item in metrics["per_candidate"].items():
                item["top5_explained"] = _explain_top5(scores[cid], grades[cid])
                item["errors"] = _errors(scores[cid], grades[cid])
            metrics["weak_grade_1_in_top5_total"] = sum(c["top5_explained"]["top5_weak_grade_1"] for c in metrics["per_candidate"].values())
            metrics["unfilled_top5_total"] = sum(c["top5_explained"]["top5_unfilled_score_0"] for c in metrics["per_candidate"].values())
            metrics["irrelevant_scored_above_0_in_top5_total"] = sum(
                c["top5_explained"]["top5_irrelevant_scored_above_0"] for c in metrics["per_candidate"].values())
            metrics["relevant_outside_top10_total"] = sum(len(c["errors"]["relevant_outside_top10"]) for c in metrics["per_candidate"].values())
            results["formulas"][formula][variant] = metrics
    return results


def summary(results):
    lines = []
    for formula, variants in results["formulas"].items():
        lines.append(formula)
        for variant, m in variants.items():
            t, w = m["tie_aware_means"], m["tie_aware_means_without_C9"]
            lines.append(
                f"  {variant:24} P@5 {m['mean_precision_at_5']:.3f} nDCG {m['mean_ndcg_at_10']:.3f} MRR {m['mean_mrr']:.3f} | "
                f"tie-aware {t['precision_at_5']:.3f}/{t['ndcg_at_10']:.3f}/{t['mrr']:.3f} | w/o C9 tie-aware "
                f"{w['precision_at_5']:.3f}/{w['ndcg_at_10']:.3f}/{w['mrr']:.3f} | irrelevant top5 {m['irrelevant_in_top5_total']} "
                f"(scored >0: {m['irrelevant_scored_above_0_in_top5_total']}, unfilled {m['unfilled_top5_total']}) "
                f"weak {m['weak_grade_1_in_top5_total']} | C9 nDCG {m['per_candidate']['C9']['ndcg_at_10']}"
            )
    return "\n".join(lines)


def main(argv):
    results = run()
    if "--check" in argv:
        saved = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        same = saved == json.loads(json.dumps(results))
        print("phase3d ranking reproduced exactly" if same else "phase3d ranking CHANGED")
        return 0 if same else 1
    RESULTS_PATH.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(summary(results))
    print(f"wrote {RESULTS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
