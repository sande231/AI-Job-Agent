"""
Phase 3C.1 evaluation: compare what the extractor reads from a posting with
the hand-written labels (ground_truth/*phase3c1*, phase3c1_label_guide.md).

    python -m evaluation.phase3c1 dev          # full detail, for rule writing
    python -m evaluation.phase3c1 heldout      # aggregate numbers only

Counting rules:
- Every number keeps its denominator (correct / total).
- A label is "positive" when the posting states the fact, and "absent" when it
  does not (null, [], "not_stated", false). The two are counted separately,
  so an extractor that reports nothing cannot look accurate: it scores 0 on
  positive cases however many absent ones it "gets right".
- Skills are scored per class with true positives, false positives and false
  negatives (precision, recall and F1).
- Evidence is checked mechanically: every quote the extractor returns must be
  the exact text at its offsets in the posting text it was read from.

Nothing here reads the extractor's code, and nothing in ground_truth/ was
produced by it.
"""

import json
import sys

from evaluation import dataset
from services import job_requirements, skill_catalog

SKILL_CLASSES = ("required", "preferred", "responsibility", "company", "not_required", "informational")
EXPERIENCE_KEYS = ("min_years", "max_years", "level", "specific", "optional", "internship_experience")
EDUCATION_KEYS = ("level", "required", "status", "majors", "min_gpa", "returning_student")
LOCATION_KEYS = ("restrictions", "office_days", "relocation", "travel")
ELIGIBILITY_KEYS = (
    "work_authorization_required", "sponsorship", "no_future_sponsorship", "citizenship_required",
    "permanent_residents_accepted", "clearance", "export_control", "cpt_opt", "enrollment_required",
)


# ---------------------------------------------------------------- reading the output

def facts(output):
    """
    The extractor's output in the labels' shape. Phase 3C.1 output carries the
    richer keys; Phase 3C output (version "3c.1") is mapped as far as it goes,
    and every fact it cannot express is reported as absent.
    """
    if "skill_classes" in output:
        classes = {
            name: [item["skill"] for item in output["skill_classes"].get(name, [])] for name in SKILL_CLASSES
        }
        experience = {key: output["experience"].get(key) for key in EXPERIENCE_KEYS}
        education = (
            {key: output["education"].get(key) for key in EDUCATION_KEYS} if output.get("education") else None
        )
        employment_types = [item["value"] for item in output.get("employment_types", [])]
        location = {
            "restrictions": [
                {"kind": item["kind"], "value": item["value"]} for item in output["location"]["restrictions"]
            ],
            "office_days": output["location"].get("office_days"),
            "relocation": output["location"].get("relocation"),
            "travel": output["location"].get("travel"),
        }
        compensation = [
            {key: item.get(key) for key in ("kind", "min", "max", "period", "currency", "location")}
            for item in output.get("compensation", [])
        ]
        groups = [_group_shape(group) for group in output.get("groups", [])]
        conflicts = sorted({item["kind"] for item in output.get("conflicts", [])})
    else:
        legacy = output["skills"]
        classes = {name: [] for name in SKILL_CLASSES}
        classes["required"] = [item["skill"] for item in legacy["required"]]
        classes["preferred"] = [item["skill"] for item in legacy["preferred"]]
        classes["informational"] = [item["skill"] for item in legacy["other"]]
        classes["not_required"] = [
            item["skill"] for item in output.get("ignored", []) if item.get("reason") == "negated"
        ]
        experience = {key: None for key in EXPERIENCE_KEYS}
        experience["specific"] = {}
        if output.get("min_years"):
            experience["min_years"] = output["min_years"]["years"]
        degree = output.get("degree")
        education = None
        if degree:
            education = {key: None for key in EDUCATION_KEYS}
            education.update(level=degree["level"], required=degree["required"], majors=[], returning_student=False)
        employment_types = [output["employment_type"]["value"]] if output.get("employment_type") else []
        location = {"restrictions": [], "office_days": None, "relocation": None, "travel": None}
        if output.get("location_restriction"):
            location["restrictions"] = [{"kind": None, "value": output["location_restriction"]["quote"]}]
        salary = output.get("salary")
        compensation = []
        if salary:
            compensation = [{
                "kind": "salary", "min": salary["min"], "max": salary["max"], "period": salary["period"],
                "currency": salary["currency"], "location": None,
            }]
        groups = []
        conflicts = []

    eligibility = {key: output.get("eligibility", {}).get(key) for key in ELIGIBILITY_KEYS}
    if not eligibility["sponsorship"]:
        eligibility["sponsorship"] = "not_stated"
    ignored = {
        "keyword_list": any(item.get("reason") == "keyword_list" for item in output.get("ignored", [])),
        "instructions_to_ai": any(item.get("reason") == "instructions_to_ai" for item in output.get("ignored", [])),
    }

    return {
        "skills": classes,
        "groups": groups,
        "experience": experience,
        "education": education,
        "graduation_window": _window(output.get("graduation_window")),
        "employment_types": employment_types,
        "work_arrangements": list(output.get("work_arrangements") or []),
        "location": location,
        "compensation": compensation,
        "eligibility": eligibility,
        "conflicts": conflicts,
        "ignored": ignored,
    }


def _window(value):
    return {"from": value["from"], "to": value["to"]} if value else None


def _group_shape(group):
    shaped = {"type": group["type"], "class": group.get("class")}
    if group["type"] == "alternative":
        # Alternative qualifications are compared on their options: the
        # labels did not record a class for them.
        shaped = {"type": "alternative", "options": group["options"]}
    else:
        shaped["items"] = [_group_shape(item) if isinstance(item, dict) else item for item in group["items"]]
    if group["type"] == "at_least":
        shaped["min"] = group["min"]
    return shaped


# ---------------------------------------------------------------- comparing

def _empty(value):
    return value is None or value is False or value == "not_stated" or value == [] or value == {}


def _norm_place(text):
    text = (text or "").lower().replace(".", "")
    for long, short in (("united states", "us"), ("usa", "us"), ("u s", "us")):
        text = text.replace(long, short)
    return " ".join(text.split())


def _restrictions_equal(label, predicted):
    if len(label) != len(predicted):
        return False
    remaining = list(predicted)
    for item in label:
        found = next(
            (
                other for other in remaining
                if other["kind"] == item["kind"]
                and (_norm_place(item["value"]) in _norm_place(other["value"])
                     or _norm_place(other["value"]) in _norm_place(item["value"]))
                and _norm_place(other["value"])
            ),
            None,
        )
        if found is None:
            return False
        remaining.remove(found)
    return True


def _canonical_group(group):
    if not isinstance(group, dict):
        return json.dumps(group)
    shaped = dict(group)
    if "items" in shaped:
        shaped["items"] = sorted(_canonical_group(item) for item in shaped["items"])
    if "options" in shaped:
        shaped["options"] = sorted(json.dumps(option, sort_keys=True) for option in shaped["options"])
    return json.dumps(shaped, sort_keys=True)


def _compensation_equal(label, predicted):
    if len(label) != len(predicted):
        return False
    remaining = list(predicted)
    for item in label:
        found = next(
            (other for other in remaining if all(other.get(key) == value for key, value in item.items())),
            None,
        )
        if found is None:
            return False
        remaining.remove(found)
    return True


def _equal(path, label, predicted):
    if path == "location.restrictions":
        return _restrictions_equal(label, predicted)
    if path == "groups":
        return sorted(_canonical_group(g) for g in label) == sorted(_canonical_group(g) for g in predicted)
    if path == "compensation":
        return _compensation_equal(label, predicted)
    if path in ("employment_types", "work_arrangements", "conflicts", "education.majors"):
        return sorted(label or []) == sorted(predicted or [])
    if path == "experience.specific":
        return {str(k).lower(): v for k, v in (label or {}).items()} == {
            str(k).lower(): v for k, v in (predicted or {}).items()
        }
    if path == "education.required" and label is True:
        return predicted is True
    if path == "eligibility.clearance":
        return (label or "").lower() == (predicted or "").lower()
    return label == predicted


class Tally:
    """Outcomes per field: correct / wrong / missed on positive labels; correct / false on absent ones."""

    def __init__(self):
        self.fields = {}

    def add(self, path, label, predicted, case_id):
        entry = self.fields.setdefault(path, {
            "positive": 0, "positive_correct": 0, "wrong": 0, "missed": 0,
            "absent": 0, "absent_correct": 0, "errors": [],
        })
        if _empty(label):
            entry["absent"] += 1
            if _empty(predicted):
                entry["absent_correct"] += 1
            else:
                entry["errors"].append({"case": case_id, "expected": label, "got": predicted})
            return
        entry["positive"] += 1
        if _equal(path, label, predicted):
            entry["positive_correct"] += 1
        elif _empty(predicted):
            entry["missed"] += 1
            entry["errors"].append({"case": case_id, "expected": label, "got": None})
        else:
            entry["wrong"] += 1
            entry["errors"].append({"case": case_id, "expected": label, "got": predicted})


class SkillTally:
    def __init__(self):
        self.classes = {name: {"tp": 0, "fp": 0, "fn": 0, "errors": []} for name in SKILL_CLASSES}
        self.mentioned = {"tp": 0, "fp": 0, "fn": 0}

    def add(self, label, predicted, case_id, classes=SKILL_CLASSES):
        for name in classes:
            expected, got = set(label.get(name, [])), set(predicted.get(name, []))
            entry = self.classes[name]
            entry["tp"] += len(expected & got)
            entry["fp"] += len(got - expected)
            entry["fn"] += len(expected - got)
            if expected != got:
                entry["errors"].append({
                    "case": case_id, "missing": sorted(expected - got), "extra": sorted(got - expected),
                })
        if set(classes) == set(SKILL_CLASSES):
            expected = {s for name in SKILL_CLASSES for s in label.get(name, [])}
            got = {s for name in SKILL_CLASSES for s in predicted.get(name, [])}
            self.mentioned["tp"] += len(expected & got)
            self.mentioned["fp"] += len(got - expected)
            self.mentioned["fn"] += len(expected - got)


def _prf(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and precision + recall else None
    )
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": None if precision is None else round(precision, 3),
        "recall": None if recall is None else round(recall, 3),
        "f1": None if f1 is None else round(f1, 3),
    }


# ---------------------------------------------------------------- evidence

def _evidence_items(value):
    if isinstance(value, dict):
        if {"quote", "start", "end"} <= set(value):
            yield value
        for inner in value.values():
            yield from _evidence_items(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _evidence_items(inner)


def check_evidence(output, description):
    """(exact, total): evidence quotes that are the exact text at their offsets."""
    reader = getattr(job_requirements, "posting_text", None)
    if reader is None:
        return 0, 0
    text = reader(description)["text"]
    items = list(_evidence_items(output))
    exact = sum(1 for item in items if text[item["start"]:item["end"]] == item["quote"])
    return exact, len(items)


# ---------------------------------------------------------------- the three sets

def _run(title, text, location=None, search_details=None):
    return job_requirements.extract_requirements(title, text, search_details, location)


def evaluate_jobs(split):
    jobs = dataset.jobs_phase3c1(split)
    truth = dataset.job_requirements_phase3c1(split)
    fields, skills = Tally(), SkillTally()
    evidence = [0, 0]

    for job in jobs:
        output = _run(job["title"], job["description"], job.get("location"), job.get("search_details"))
        got = facts(output)
        label = truth[job["id"]]
        skills.add(label["skills"], got["skills"], job["id"])
        _compare_all(fields, label, got, job["id"])
        exact, total = check_evidence(output, job["description"])
        evidence[0] += exact
        evidence[1] += total

    return {"jobs": len(jobs), "fields": fields.fields, "skills": skills, "evidence": evidence}


def _compare_all(tally, label, got, case_id, only=None):
    def wanted(path):
        return only is None or path in only

    for key in ("groups", "graduation_window", "employment_types", "work_arrangements", "compensation", "conflicts"):
        if wanted(key):
            tally.add(key, label.get(key), got[key], case_id)
    for parent, keys in (("experience", EXPERIENCE_KEYS), ("location", LOCATION_KEYS), ("eligibility", ELIGIBILITY_KEYS)):
        for key in keys:
            path = f"{parent}.{key}"
            if wanted(path):
                tally.add(path, (label.get(parent) or {}).get(key), got[parent][key], case_id)
    if label.get("education") is None or "education" in (only or ()):
        if wanted("education"):
            tally.add("education", label.get("education"), got["education"], case_id)
    for key in EDUCATION_KEYS:
        path = f"education.{key}"
        if label.get("education") is not None and wanted(path):
            tally.add(path, label["education"].get(key), (got["education"] or {}).get(key), case_id)
    for key in ("keyword_list", "instructions_to_ai"):
        path = f"ignored.{key}"
        if wanted(path):
            tally.add(path, (label.get("ignored") or {}).get(key), got["ignored"][key], case_id)


def _expected_paths(expect):
    paths = set()
    for key, value in expect.items():
        if key == "skills":
            continue
        if key in ("experience", "location", "eligibility", "ignored") or (key == "education" and value):
            paths |= {f"{key}.{inner}" for inner in value}
        else:
            paths.add(key)
    return paths


def evaluate_snippets(split):
    by_category = {}

    for case in dataset.requirement_cases_phase3c1(split):
        output = _run(case["title"], case["text"], case.get("location"), case.get("search_details"))
        got = facts(output)
        expect = case["expect"]
        entry = by_category.setdefault(case["category"], {
            "cases": 0, "cases_fully_correct": 0, "fields": Tally(), "skills": SkillTally(), "evidence": [0, 0],
        })
        entry["cases"] += 1
        before = _error_count(entry["fields"], entry["skills"])
        if "skills" in expect:
            entry["skills"].add(expect["skills"], got["skills"], case["id"], classes=tuple(expect["skills"]))
        label = dict(expect)
        _compare_all(entry["fields"], label, got, case["id"], only=_expected_paths(expect))
        if _error_count(entry["fields"], entry["skills"]) == before:
            entry["cases_fully_correct"] += 1
        exact, total = check_evidence(output, case["text"])
        entry["evidence"][0] += exact
        entry["evidence"][1] += total

    return by_category


def _error_count(tally, skills):
    return sum(len(f["errors"]) for f in tally.fields.values()) + sum(
        len(c["errors"]) for c in skills.classes.values()
    )


def _mentions(text):
    """[(skill, version or None, ambiguous)] using the catalog's richest reader."""
    reader = getattr(skill_catalog, "skill_mentions", None)
    if reader is None:
        return [(name, None, False) for name in skill_catalog.detect_skills(text)]
    return [(m["skill"], m.get("version"), m.get("ambiguous", False)) for m in reader(text)]


def evaluate_skill_cases(split):
    result = {}

    for case in dataset.skill_cases_phase3c1(split):
        entry = result.setdefault(case["kind"], {
            "cases": 0, "cases_correct": 0,
            "canonical": [0, 0], "alias": [0, 0], "must_not_detect": [0, 0],
            "extra_detections": 0, "versions": [0, 0], "ambiguous_flagged": [0, 0], "errors": [],
        })
        entry["cases"] += 1
        found = _mentions(case["text"])
        # An ambiguous mention is reported, not detected (label guide).
        names = {name for name, _, ambiguous in found if not ambiguous}
        versions = {name: version for name, version, _ in found if version}
        flagged = {name for name, _, ambiguous in found if ambiguous}
        problems = []

        for name in case["must_detect"]:
            # Written the canonical way (any case) or through an alias.
            bucket = "canonical" if name.lower() in case["text"].lower() else "alias"
            entry[bucket][1] += 1
            if name in names:
                entry[bucket][0] += 1
            else:
                problems.append(f"missed {name}")
        for name in case["must_not_detect"]:
            entry["must_not_detect"][1] += 1
            if name not in names:
                entry["must_not_detect"][0] += 1
            else:
                problems.append(f"false {name}")
        extra = names - set(case["must_detect"]) - set(case["must_not_detect"]) - set(case.get("ambiguous", []))
        entry["extra_detections"] += len(extra)
        problems += [f"extra {name}" for name in sorted(extra)]
        for name, version in (case.get("versions") or {}).items():
            entry["versions"][1] += 1
            if versions.get(name) == version:
                entry["versions"][0] += 1
            else:
                problems.append(f"version {name}: {versions.get(name)}")
        for name in case.get("ambiguous", []):
            entry["ambiguous_flagged"][1] += 1
            if name in flagged:
                entry["ambiguous_flagged"][0] += 1
            else:
                problems.append(f"not flagged {name}")
        if problems:
            entry["errors"].append({"case": case["id"], "problems": problems})
        else:
            entry["cases_correct"] += 1

    return result


# ---------------------------------------------------------------- report

def _field_summary(fields, detail):
    summary = {}
    for path, entry in sorted(fields.items()):
        item = {
            "positive": f"{entry['positive_correct']}/{entry['positive']}",
            "wrong": entry["wrong"], "missed": entry["missed"],
            "absent": f"{entry['absent_correct']}/{entry['absent']}",
        }
        if detail and entry["errors"]:
            item["errors"] = entry["errors"]
        summary[path] = item
    return summary


def _skill_summary(skills, detail):
    summary = {}
    for name, entry in skills.classes.items():
        if not (entry["tp"] or entry["fp"] or entry["fn"]):
            continue
        summary[name] = _prf(entry["tp"], entry["fp"], entry["fn"])
        if detail and entry["errors"]:
            summary[name]["errors"] = entry["errors"]
    if skills.mentioned["tp"] or skills.mentioned["fp"] or skills.mentioned["fn"]:
        summary["any_class"] = _prf(**skills.mentioned)
    return summary


def report(split, detail=None):
    detail = split == "dev" if detail is None else detail
    jobs = evaluate_jobs(split)
    snippets = evaluate_snippets(split)
    skill_cases = evaluate_skill_cases(split)

    def skill_case_summary(entry):
        out = {key: (f"{value[0]}/{value[1]}" if isinstance(value, list) and key != "errors" else value)
               for key, value in entry.items() if key != "errors"}
        if detail:
            out["errors"] = entry["errors"]
        return out

    return {
        "split": split,
        "extractor_version": job_requirements.EXTRACTOR_VERSION,
        "skill_cases": {kind: skill_case_summary(entry) for kind, entry in skill_cases.items()},
        "jobs": {
            "count": jobs["jobs"],
            "skills": _skill_summary(jobs["skills"], detail),
            "fields": _field_summary(jobs["fields"], detail),
            "evidence_exact": f"{jobs['evidence'][0]}/{jobs['evidence'][1]}",
        },
        "snippets": {
            category: {
                "cases_fully_correct": f"{entry['cases_fully_correct']}/{entry['cases']}",
                "skills": _skill_summary(entry["skills"], detail),
                "fields": _field_summary(entry["fields"].fields, detail),
                "evidence_exact": f"{entry['evidence'][0]}/{entry['evidence'][1]}",
            }
            for category, entry in sorted(snippets.items())
        },
    }


RESULTS_PATH = dataset.HERE / "results" / "phase3c1_evaluation.json"
FIRST_RUN_PATH = dataset.HERE / "results" / "phase3c1_heldout_first_run.json"
BEFORE_PATH = dataset.HERE / "results" / "phase3c1_before_changes.json"


def current():
    """Both splits with full detail (the held-out split has been run, so its errors are shown)."""
    return {
        "_about": "Phase 3C.1 rules on the Phase 3C.1 data. The first held-out run, before any fix, is "
                  "results/phase3c1_heldout_first_run.json; the unchanged Phase 3C code is "
                  "results/phase3c1_before_changes.json.",
        "dev": report("dev", detail=True),
        "heldout": report("heldout", detail=True),
    }


def main(argv):
    if argv and argv[0] in dataset.PHASE3C1_SPLITS:
        print(json.dumps(report(argv[0]), indent=1, ensure_ascii=False))
        return 0
    text = json.dumps(current(), indent=1, ensure_ascii=False) + "\n"
    if "--check" in argv:
        same = RESULTS_PATH.read_text(encoding="utf-8") == text
        print("unchanged" if same else "CHANGED")
        return 0 if same else 1
    RESULTS_PATH.write_text(text, encoding="utf-8")
    print(f"written: {RESULTS_PATH.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
