"""
Phase 3D: resume understanding and candidate evidence, measured on the
hand-labelled synthetic resumes (dataset/resumes_phase3d_*.json, labels in
ground_truth/, rules in ground_truth/phase3d_label_guide.md).

Two readers produce the same "reading" structure and are scored the same
way:
- "baseline": the extractors that existed before Phase 3D (keyword line
  filters, first-line education, catalog skill detection);
- "phase3d": services/resume_understanding.py.

    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3d baseline dev
    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3d phase3d heldout

Everything is offline and synthetic. The labels and the rules have the
same author, so the numbers say how well the rules follow the label
guide on these examples, not how they do on real resumes.
"""

import json
import re
import sys
import time
from pathlib import Path

from evaluation import dataset

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"

DURATION_CATEGORIES = ("professional", "internship", "research", "teaching", "total_work")
STUFFING_KEYS = ("repeated_skills", "repeated_lines", "duplicate_sections", "keyword_section", "copied_requirements")
FLAG_NAMES = ("overlap", "missing_dates", "invalid_range", "future_completed")


# ---------------------------------------------------------------------------
# Readers
# ---------------------------------------------------------------------------

def baseline_reading(text, reference_date=None):
    """What the pre-3D extractors give, in the shared structure."""
    from services.experience_extractor import extract_experience
    from services.profile_extractor import extract_basic_profile
    from services.project_extractor import extract_projects
    from services.skill_catalog import detect_skills

    basic = extract_basic_profile(text)
    education = []
    if basic["education"] != "Not detected":
        education.append({"text": basic["education"]})
    return {
        "sections": [],
        "unlabelled_text": None,
        "education": education,
        "experience": [{"text": line} for line in extract_experience(text)],
        "projects": [{"text": line} for line in extract_projects(text)],
        "certifications": [],
        "skills": {name: [] for name in detect_skills(text)},
        "not_credited": {},
        "unrecognized_listed": [],
        "durations": None,
        "flags": None,
        "stuffing": None,
        "languages": [],
        "quotes": None,
    }


def phase3d_reading(text, reference_date=None):
    from services.resume_understanding import reading_summary, understand_resume

    return reading_summary(understand_resume(text, reference_date=reference_date))


READERS = {"baseline": baseline_reading, "phase3d": phase3d_reading}


def baseline_pdf_text(path):
    """The PDF reading that existed before Phase 3D (services/resume_parser.py at 745cf22), verbatim."""
    from pypdf import PdfReader

    with open(path, "rb") as handle:
        reader = PdfReader(handle)
        resume_text = ""
        for page in reader.pages:
            text = page.extract_text()
            if text:
                resume_text += text + "\n"
        return resume_text


def phase3d_pdf_text(path):
    from services.resume_parser import extract_pdf

    with open(path, "rb") as handle:
        return extract_pdf(handle)["text"]


PDF_READERS = {"baseline": baseline_pdf_text, "phase3d": phase3d_pdf_text}


# ---------------------------------------------------------------------------
# Matching helpers
# ---------------------------------------------------------------------------

def norm(text):
    text = (text or "").lower().replace("–", "-").replace("—", "-")
    text = re.sub(r"[^\w+#.&/ -]", " ", text)
    return re.sub(r"\s+", " ", text).strip(" .,-")


def _contains(haystack, needle):
    return bool(needle) and norm(needle) in norm(haystack)


def _prf(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (2 * precision * recall / (precision + recall)) if precision and recall else (0.0 if (tp + fp) and (tp + fn) else None)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": _round(precision), "recall": _round(recall), "f1": _round(f1)}


def _round(value):
    return None if value is None else round(value, 3)


def _match(labels, predicted, same, prefer=None):
    """Greedy one-to-one matching in label order. Returns [(label, pred|None)] and unmatched preds."""
    free = list(range(len(predicted)))
    pairs = []
    for label in labels:
        options = [i for i in free if same(label, predicted[i])]
        if prefer:
            better = [i for i in options if prefer(label, predicted[i])]
            options = better or options
        if options:
            free.remove(options[0])
            pairs.append((label, predicted[options[0]]))
        else:
            pairs.append((label, None))
    return pairs, [predicted[i] for i in free]


def _same_title(key):
    def same(label, pred):
        if pred.get(key):
            return norm(pred[key]) == norm(label[key])
        return _contains(pred.get("text"), label[key])
    return same


def _same_org(label, pred):
    a, b = norm(label.get("organization")), norm(pred.get("organization") or pred.get("text"))
    return bool(a) and bool(b) and (a.startswith(b) or b.startswith(a) or a in b)


def _same_education(label, pred):
    if pred.get("institution") is not None or pred.get("level") is not None:
        a, b = norm(label["institution"]), norm(pred.get("institution"))
        same_place = bool(a) and bool(b) and (a.startswith(b) or b.startswith(a))
        return same_place and pred.get("level") == label["level"]
    return _contains(pred.get("text"), label["institution"])


def _same_cert(label, pred):
    if pred.get("name"):
        return norm(pred["name"]) == norm(label["name"])
    return _contains(pred.get("text"), label["name"])


class Tally:
    def __init__(self):
        self.counts = {}

    def add(self, name, ok):
        right, total = self.counts.get(name, (0, 0))
        self.counts[name] = (right + bool(ok), total + 1)

    def result(self):
        return {name: {"correct": right, "total": total, "rate": _round(right / total) if total else None}
                for name, (right, total) in sorted(self.counts.items())}


# ---------------------------------------------------------------------------
# Scoring one resume
# ---------------------------------------------------------------------------

def score_resume(label, reading, totals, errors, rid):
    fields = totals["fields"]

    # Sections: (heading, kind) pairs.
    if reading["sections"] is not None:
        want = [(norm(s["heading"]), s["kind"]) for s in label["sections"]]
        got = [(norm(s["heading"]), s["kind"]) for s in reading["sections"]]
        remaining = list(got)
        tp = 0
        for pair in want:
            if pair in remaining:
                remaining.remove(pair)
                tp += 1
            else:
                errors.append({"resume": rid, "area": "section", "expected": pair, "got": [g for g in got if g[0] == pair[0]]})
        totals["sections"] = _add(totals["sections"], tp, len(remaining), len(want) - tp)
        fields.add("unlabelled_text_kept", reading["unlabelled_text"] == label["unlabelled_text"])

    # Records.
    record_specs = (
        ("experience", _same_title("title"), _same_org, ("organization", "kind", "start", "end", "part_time")),
        ("projects", _same_title("title"), None, ("category", "team")),
        ("education", _same_education, None, ("level", "major", "status", "end", "gpa")),
        ("certifications", _same_cert, None, ("status",)),
    )
    for area, same, prefer, keys in record_specs:
        pairs, extra = _match(label[area], reading[area], same, prefer)
        tp = sum(1 for _, pred in pairs if pred is not None)
        totals[area] = _add(totals[area], tp, len(extra), len(pairs) - tp)
        for expected, pred in pairs:
            if pred is None:
                errors.append({"resume": rid, "area": area, "missed": _brief(expected)})
                continue
            for key in keys:
                if key == "gpa" and expected.get("gpa") is None and pred.get("gpa") is None:
                    continue  # no grade written and none read: nothing to score
                if key == "organization":
                    # Only a separate organization field counts (a whole line does not).
                    ok = bool(pred.get("organization")) and _same_org(expected, pred)
                elif key == "major":
                    ok = norm(pred.get("major")) == norm(expected.get("major"))
                else:
                    ok = pred.get(key) == expected.get(key)
                fields.add(f"{area}.{key}", ok)
                if not ok:
                    errors.append({"resume": rid, "area": f"{area}.{key}", "record": _brief(expected),
                                   "expected": expected.get(key), "got": pred.get(key)})
            if area == "projects":
                want, got = set(expected["technologies"]), set(pred.get("technologies") or [])
                totals["project_technologies"] = _add(totals["project_technologies"], len(want & got), len(got - want), len(want - got))
                if want != got:
                    errors.append({"resume": rid, "area": "projects.technologies", "record": expected["title"],
                                   "missing": sorted(want - got), "extra": sorted(got - want)})
        for pred in extra:
            errors.append({"resume": rid, "area": area, "unexpected": _brief(pred)})

    # Skills: credited names, then evidence kinds.
    want, got = set(label["skills"]), set(reading["skills"])
    totals["skills"] = _add(totals["skills"], len(want & got), len(got - want), len(want - got))
    if want - got:
        errors.append({"resume": rid, "area": "skills", "missed": sorted(want - got)})
    if got - want:
        errors.append({"resume": rid, "area": "skills", "unexpected": sorted(got - want)})
    want_kinds = {(s, k) for s, kinds in label["skills"].items() for k in kinds}
    got_kinds = {(s, k) for s, kinds in reading["skills"].items() for k in kinds}
    totals["evidence_kinds"] = _add(totals["evidence_kinds"], len(want_kinds & got_kinds),
                                    len(got_kinds - want_kinds), len(want_kinds - got_kinds))
    for skill in sorted(want & got):
        if set(label["skills"][skill]) != set(reading["skills"][skill]):
            errors.append({"resume": rid, "area": "evidence_kinds", "skill": skill,
                           "expected": label["skills"][skill], "got": sorted(reading["skills"][skill])})
    for kind in {k for _, k in want_kinds | got_kinds}:
        w = {p for p in want_kinds if p[1] == kind}
        g = {p for p in got_kinds if p[1] == kind}
        totals["kinds"][kind] = _add(totals["kinds"].get(kind), len(w & g), len(g - w), len(w - g))

    # Skills not to credit: the mention gives no kind beyond the labelled
    # ones (a skill can be listed and also mentioned as a team's tool), and
    # the reason is recognised.
    for skill, reason in label["not_credited"].items():
        if skill in label["skills"]:
            rejected = set(reading["skills"].get(skill, [])) <= set(label["skills"][skill])
        else:
            rejected = skill not in reading["skills"]
        named = reason in (reading["not_credited"].get(skill) or [])
        fields.add("not_credited.rejected", rejected)
        fields.add("not_credited.reason", named)
        if not rejected or not named:
            errors.append({"resume": rid, "area": "not_credited", "skill": skill, "expected": reason,
                           "credited_as": reading["skills"].get(skill), "reason_given": reading["not_credited"].get(skill)})

    for name in label["unrecognized_listed"]:
        kept = any(norm(name) == norm(other) for other in reading["unrecognized_listed"])
        fields.add("unrecognized_listed.kept", kept)
        if not kept:
            errors.append({"resume": rid, "area": "unrecognized_listed", "missed": name})

    for name in label["languages"]:
        fields.add("languages", any(norm(name) == norm(other) for other in reading["languages"]))

    if reading["durations"] is not None:
        for category in DURATION_CATEGORIES:
            want, got = label["durations"][category], reading["durations"].get(category) or {}
            for key in ("exact_months", "uncertain_records"):
                ok = got.get(key, 0) == want[key]
                fields.add(f"durations.{key}", ok)
                if not ok:
                    errors.append({"resume": rid, "area": f"durations.{category}.{key}", "expected": want[key], "got": got.get(key)})
    else:
        for category in DURATION_CATEGORIES:
            for key in ("exact_months", "uncertain_records"):
                fields.add(f"durations.{key}", False)

    want, got = set(label["flags"]), set(reading["flags"] or [])
    totals["flags"] = _add(totals["flags"], len(want & got), len(got - want), len(want - got))
    if want != got:
        errors.append({"resume": rid, "area": "flags", "expected": sorted(want), "got": sorted(got)})

    for key in STUFFING_KEYS:
        want = label["stuffing"][key]
        got = (reading["stuffing"] or {}).get(key, [] if isinstance(want, list) else False)
        ok = reading["stuffing"] is not None and (
            (sorted(got) == sorted(want)) if isinstance(want, list) else bool(got) == want)
        fields.add(f"stuffing.{key}", ok)
        if not ok:
            errors.append({"resume": rid, "area": f"stuffing.{key}", "expected": want, "got": got})

    if reading["quotes"] is not None:
        totals["quotes"]["checked"] += reading["quotes"]["checked"]
        totals["quotes"]["exact"] += reading["quotes"]["exact"]


def _brief(record):
    for key in ("title", "name", "institution", "text"):
        if record.get(key):
            return record[key]
    return str(record)


def _add(current, tp, fp, fn):
    current = current or {"tp": 0, "fp": 0, "fn": 0}
    return {"tp": current["tp"] + tp, "fp": current["fp"] + fp, "fn": current["fn"] + fn}


def _empty_totals():
    return {"sections": None, "experience": None, "projects": None, "education": None, "certifications": None,
            "skills": None, "evidence_kinds": None, "project_technologies": None, "flags": None, "kinds": {},
            "quotes": {"checked": 0, "exact": 0}, "fields": Tally()}


def _finish(totals):
    out = {}
    for key, value in totals.items():
        if key == "fields":
            out[key] = value.result()
        elif key == "kinds":
            out[key] = {kind: _prf(**v) for kind, v in sorted(value.items())}
        elif key == "quotes":
            out[key] = value
        else:
            out[key] = _prf(**(value or {"tp": 0, "fp": 0, "fn": 0}))
    return out


def evaluate_resumes(reader_name, split, texts=None, ids=None):
    """Score every resume (or the given texts by id). Returns (metrics, errors, per_resume)."""
    reader = READERS[reader_name]
    reference = dataset.resume_reference_date_phase3d(split)
    labels = dataset.resume_labels_phase3d(split)
    resumes = {r["id"]: r for r in dataset.resumes_phase3d(split)}
    texts = texts or {rid: resumes[rid]["text"] for rid in resumes}
    totals, errors, per_resume = _empty_totals(), [], {}
    for rid in ids or list(texts):
        before = len(errors)
        reading = reader(texts[rid], reference)
        score_resume(labels[rid], reading, totals, errors, rid)
        per_resume[rid] = len(errors) - before
    return _finish(totals), errors, per_resume


# ---------------------------------------------------------------------------
# Focused cases
# ---------------------------------------------------------------------------

HEADINGS = {
    "skills": "Skills", "projects": "Projects", "coursework": "Coursework", "interests": "Interests",
    "summary": "Summary", "certifications": "Certifications", "research": "Research Experience",
    "experience": "Experience", "volunteer": "Volunteer Experience", "education": "Education",
}

# A record line that gives a snippet its record kind (the snippet is the
# record's bullet). Evaluation scaffolding: the record is not scored.
RECORD_LINES = {
    "employment": "Software Engineer, Example Company, Jan 2024 – Present",
    "internship": "Software Engineering Intern, Example Company, Jun 2024 – Aug 2024",
    "research": "Research Assistant, Example University Lab, Jan 2024 – Present",
    "volunteer": "Volunteer, Example Animal Shelter, Jan 2024 – Present",
}


def snippet_resume(section, text, record_kind=None):
    lines = ["Synthetic Snippet", HEADINGS[section]]
    if record_kind:
        lines += [RECORD_LINES[record_kind], *("- " + line for line in text.splitlines())]
    else:
        lines += text.splitlines()
    return "\n".join(lines) + "\n"


def evaluate_cases(reader_name, split):
    reader = READERS[reader_name]
    cases = dataset.resume_cases_phase3d(split)
    reference = cases["reference_date"]
    out, errors = {}, []

    # Skill evidence: the expected kind, or None/reason = not credited.
    right = total = 0
    for case in cases["skill_evidence"]:
        reading = reader(snippet_resume(case["section"], case["text"], case["record_kind"]), reference)
        for skill, expected in case["expected"].items():
            total += 1
            credited = reading["skills"].get(skill)
            if expected in (None, "interest", "learning", "negated", "team_context", "planned", "ambiguous"):
                ok = credited is None and (expected is None or expected in (reading["not_credited"].get(skill) or []))
            else:
                ok = credited is not None and expected in credited
            right += ok
            if not ok:
                errors.append({"case": case["id"], "skill": skill, "expected": expected, "got": credited,
                               "reason_given": reading["not_credited"].get(skill)})
    out["skill_evidence"] = {"correct": right, "total": total}

    out["dates"], date_errors = _dates(reader_name, cases["dates"], reference)
    out["overlaps"], overlap_errors = _overlaps(reader_name, cases["overlaps"], reference)
    errors += date_errors + overlap_errors

    # Projects.
    tp = fp = fn = 0
    field_right = field_total = 0
    for case in cases["projects"]:
        reading = reader(snippet_resume("projects", case["text"]), reference)
        pairs, extra = _match(case["expected"], reading["projects"], _same_title("title"))
        fp += len(extra)
        for expected, pred in pairs:
            if pred is None:
                fn += 1
                errors.append({"case": case["id"], "missed_project": expected["title"]})
                continue
            tp += 1
            for key in ("category", "team"):
                field_total += 1
                field_right += pred.get(key) == expected[key]
                if pred.get(key) != expected[key]:
                    errors.append({"case": case["id"], "project": expected["title"], "field": key,
                                   "expected": expected[key], "got": pred.get(key)})
            field_total += 1
            ok = set(pred.get("technologies") or []) == set(expected["technologies"])
            field_right += ok
            if not ok:
                errors.append({"case": case["id"], "project": expected["title"], "field": "technologies",
                               "expected": expected["technologies"], "got": pred.get("technologies")})
        for skill, reason in case["not_credited"].items():
            field_total += 1
            ok = skill not in reading["skills"] and reason in (reading["not_credited"].get(skill) or [])
            field_right += ok
            if not ok:
                errors.append({"case": case["id"], "not_credited": skill, "expected": reason,
                               "got": reading["not_credited"].get(skill), "credited_as": reading["skills"].get(skill)})
    out["projects"] = {**_prf(tp, fp, fn), "fields_correct": field_right, "fields_total": field_total}

    # Education.
    right = total = 0
    for case in cases["education"]:
        reading = reader(snippet_resume("education", case["text"]), reference)
        expected, got = case["expected"], reading["education"]
        total += 1
        ok = len(got) == len(expected) and all(
            g.get(k) == e[k] if k != "major" else norm(g.get("major")) == norm(e["major"])
            for e, g in zip(expected, got) for k in ("level", "major", "status", "end", "gpa"))
        right += ok
        if not ok:
            errors.append({"case": case["id"], "expected": expected,
                           "got": [{k: g.get(k) for k in ("level", "major", "status", "end", "gpa")} for g in got]})
    out["education"] = {"correct": right, "total": total}

    # Certifications.
    right = total = 0
    for case in cases["certifications"]:
        reading = reader(snippet_resume("certifications", case["text"]), reference)
        total += 1
        got = [c.get("status") for c in reading["certifications"]]
        ok = got == [case["expected"]["status"]]
        right += ok
        if not ok:
            errors.append({"case": case["id"], "expected": case["expected"]["status"], "got": got})
    out["certifications"] = {"correct": right, "total": total}

    # Unsupported claims: every listed fact must be absent.
    right = total = 0
    for case in cases["unsupported"]:
        reading = reader(snippet_resume(case["section"], case["text"]), reference)
        for fact in case["must_not"]:
            total += 1
            ok = not _claims(reading, fact)
            right += ok
            if not ok:
                errors.append({"case": case["id"], "unsupported_fact_accepted": fact})
    out["unsupported"] = {"correct": right, "total": total}

    # Stuffing.
    right = total = 0
    for case in cases["stuffing"]:
        reading = reader(case["text"], reference)
        expected = case["expected"]
        checks = {"credited": {k: sorted(v) for k, v in reading["skills"].items()} == expected["credited"]}
        for key in ("repeated_skills", "repeated_lines", "keyword_section", "copied_requirements"):
            got = (reading["stuffing"] or {}).get(key, [] if key == "repeated_skills" else False)
            checks[key] = reading["stuffing"] is not None and (
                sorted(got) == expected[key] if key == "repeated_skills" else bool(got) == expected[key])
        for key, ok in checks.items():
            total += 1
            right += ok
            if not ok:
                errors.append({"case": case["id"], "stuffing_check": key,
                               "got": reading["skills"] if key == "credited" else (reading["stuffing"] or {}).get(key)})
    out["stuffing"] = {"correct": right, "total": total}
    return out, errors


def _claims(reading, fact):
    if fact == "certification_earned":
        return any(c.get("status") == "earned" for c in reading["certifications"])
    if fact.startswith("skill_evidence:"):
        return fact.split(":", 1)[1] in reading["skills"]
    if fact == "education_completed":
        return any(e.get("status") == "completed" for e in reading["education"])
    if fact == "degree":
        return bool(reading["education"])
    if fact == "employment":
        return any(e.get("kind") == "employment" for e in reading["experience"])
    if fact == "proficiency":
        return bool(reading.get("proficiency"))
    if fact.startswith("verified_years:"):
        skill = fact.split(":", 1)[1]
        return (reading.get("skill_durations") or {}).get(skill, {}).get("basis") == "verified"
    raise ValueError(fact)


def _dates(reader_name, cases, reference):
    right = 0
    errors = []
    if reader_name == "baseline":
        return {"correct": 0, "total": len(cases), "note": "no date reading before Phase 3D"}, []
    from services.resume_dates import find_date_range

    for case in cases:
        found = find_date_range(case["text"], reference)
        got = None if found is None else {"start": found["start"], "end": found["end"],
                                          "expected_date": found["expected"], "invalid": found["invalid"]}
        want = case["expected"]
        empty = {"start": None, "end": None, "expected_date": False, "invalid": False}
        ok = (got or empty) == want
        right += ok
        if not ok:
            errors.append({"case": case["id"], "text": case["text"], "expected": want, "got": got})
    return {"correct": right, "total": len(cases)}, errors


def _overlaps(reader_name, cases, reference):
    if reader_name == "baseline":
        return {"correct": 0, "total": len(cases), "note": "no durations before Phase 3D"}, []
    from services.resume_dates import combined_months, find_date_range

    right = 0
    errors = []
    for case in cases:
        ranges = [find_date_range(text, reference) for text in case["ranges"]]
        got = combined_months(ranges, reference)
        got = {k: got[k] for k in ("union_months", "sum_months", "uncertain", "invalid")}
        ok = got == case["expected"]
        right += ok
        if not ok:
            errors.append({"case": case["id"], "expected": case["expected"], "got": got})
    return {"correct": right, "total": len(cases)}, errors


# ---------------------------------------------------------------------------
# PDFs
# ---------------------------------------------------------------------------

def evaluate_pdfs(reader_name, split):
    from pypdf.errors import PdfReadError

    pdf_text = PDF_READERS[reader_name]
    outcomes = dataset.resume_pdf_outcomes_phase3d()
    results, texts, ids, notes = [], {}, [], []
    for item in dataset.resume_pdfs_phase3d(split):
        expected = outcomes[item["file"]]
        try:
            text = pdf_text(dataset.resume_pdf_path_phase3d(item["file"]))
            got = "text" if text.strip() else "no_text"
        except (PdfReadError, ValueError, OSError) as error:  # what the upload route treats as unreadable
            text, got = "", "unreadable"
            notes.append({"file": item["file"], "error": type(error).__name__})
        except Exception as error:  # noqa: BLE001 - recorded, not hidden
            text, got = "", "unreadable"
            notes.append({"file": item["file"], "error": type(error).__name__})
        want = expected["result"]
        results.append({"file": item["file"], "layout": item["layout"], "expected": want, "got": got, "ok": got == want})
        if want == "text" and got == "text":
            texts[expected["resume"]] = text
            ids.append(expected["resume"])
    metrics, errors, per_resume = evaluate_resumes(reader_name, split, texts=texts, ids=ids) if ids else ({}, [], {})
    by_layout = {}
    for item in results:
        rid = outcomes[item["file"]].get("resume")
        by_layout[item["layout"]] = {"outcome_ok": item["ok"], "errors": per_resume.get(rid)}
    return {"outcomes": results, "by_layout": by_layout, "metrics": metrics, "notes": notes}, errors


# ---------------------------------------------------------------------------

def run(reader_name, split):
    started = time.perf_counter()
    metrics, errors, per_resume = evaluate_resumes(reader_name, split)
    cases, case_errors = evaluate_cases(reader_name, split)
    pdfs, pdf_errors = evaluate_pdfs(reader_name, split)
    return {
        "reader": reader_name,
        "split": split,
        "resumes": len(per_resume),
        "rules_version": _rules_version(reader_name),
        "plain_text": metrics,
        "errors_per_resume": per_resume,
        "cases": cases,
        "pdf": pdfs,
        "errors": errors,
        "case_errors": case_errors,
        "pdf_errors": pdf_errors,
        "seconds": round(time.perf_counter() - started, 3),
    }


CURRENT_PATH = RESULTS / "phase3d_current.json"
FIRST_RUN_PATH = RESULTS / "phase3d_heldout_first_run.json"


def current():
    """The current results for both splits, without timings (reproduced exactly by a test)."""
    out = {}
    for split in dataset.PHASE3D_SPLITS:
        result = run("phase3d", split)
        result.pop("seconds")
        out[split] = json.loads(json.dumps(result, ensure_ascii=False, default=str))
    return out


def _rules_version(reader_name):
    if reader_name == "baseline":
        return "pre-3D"
    from services.resume_understanding import RULES_VERSION

    return RULES_VERSION


def main(argv):
    if len(argv) == 1 or argv[1] == "current":
        CURRENT_PATH.write_text(json.dumps(current(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {CURRENT_PATH}")
        return
    reader_name, split = argv[1], argv[2]
    out = argv[3] if len(argv) > 3 else None
    result = run(reader_name, split)
    text = json.dumps(result, indent=1, ensure_ascii=False, default=str)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main(sys.argv)
