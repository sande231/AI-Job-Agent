"""
Phase 4D: the salary evaluation's guide and labels are frozen before any
case is run (labels version 4d.1). A changed file fails here.
"""

import hashlib
import json
from pathlib import Path

from evaluation import make_salary_phase4d as make

HERE = Path(__file__).parent / "evaluation"
FROZEN = {
    "ground_truth/phase4d_salary_label_guide.md": "4427907f15a4e72f9d0ab43e1bbc79b16126b18129c5f4a3343d1452513dcfc3",
    "dataset/salary_phase4d_dev.json": "4abd966960cf927c1c20027dc349ba2cefcd78841d75042c2759e9aadd08a12a",
    "dataset/salary_phase4d_heldout.json": "6b20315e74fd6994df71577be0a3e0524cac0001951abcefd6d2348a7b892ee8",
}


def test_the_guide_and_labels_are_frozen():
    for path, digest in FROZEN.items():
        assert hashlib.sha256((HERE / path).read_bytes()).hexdigest() == digest, path


def test_the_generator_reproduces_both_sets_and_covers_every_area():
    built = make.build()
    for name, path in make.OUT.items():
        assert json.loads(path.read_text(encoding="utf-8")) == json.loads(json.dumps(built[name]))
        covered = {area for case in built[name]["cases"] for area in case["areas"]}
        assert covered == set(make.AREAS)


def test_dev_and_heldout_share_no_wording():
    def texts(name):
        cases = make.build()[name]["cases"]
        return {case.get("description") for case in cases} | {m["description"] for case in cases
                                                               for m in case.get("members", [])}
    shared = (texts("dev") & texts("heldout")) - {make.member("")["description"], None}
    assert shared == set()


def test_labels_never_infer_a_currency_from_a_dollar_sign():
    for name in ("dev", "heldout"):
        for case in make.build()[name]["cases"]:
            for label in case.get("labels", []):
                pay = case["description"] if label["origin"] == "description" else ""
                if label["origin"] == "description" and label["currency"] == "USD":
                    assert "USD" in pay or "US$" in pay, case["id"]


def test_the_results_file_is_this_readers_result():
    """Results reproduce (the reader is unchanged in Phase 4D; failed cases stay listed)."""
    from evaluation import phase4d_salary
    report = phase4d_salary.evaluate()
    # Phase 4D.1 (changed assertion): the Phase 4D results (reader 4c.1) are
    # kept byte for byte and reproduce with that version (commit 9a4c9a7);
    # the corrected reader's results on the same frozen labels are recorded
    # apart in results/phase4d1_current/phase4d_salary.json.
    assert hashlib.sha256(phase4d_salary.RESULTS.read_bytes()).hexdigest() == \
        "4cd5c6bba74a5a5ea1420105fde7d8fdc08e1423c9405607f95882c535b66687"
    # Phase 4D.2 (changed assertion): the Phase 4D.1 record is kept byte for
    # byte; the current one (results/phase4d2_current/) differs from it only
    # in the posting reader's version named in "reader" (the pay readings are
    # the same).
    phase4d1 = phase4d_salary.RESULTS.parent / "phase4d1_current" / "phase4d_salary.json"
    assert hashlib.sha256(phase4d1.read_bytes()).hexdigest() == \
        "dde6122b629ee3715799bef20e2c7c8656f1011314966d1835a30a49d3818e8d"
    # Phase 4D.2.1 (changed assertion): the Phase 4D.2 record is kept byte for
    # byte; the current one (results/phase4d21_current/) differs from it only
    # in the posting reader's version named in "reader".
    phase4d2 = phase4d_salary.RESULTS.parent / "phase4d2_current" / "phase4d_salary.json"
    assert hashlib.sha256(phase4d2.read_bytes()).hexdigest() == \
        "7f47f1f39e1ea44456ec64e4fb5de68cd9b83f4eb7d781f65252962c5c6382b2"
    # Phase 4D.2.2 (changed assertion): the Phase 4D.2.1 record is kept byte for byte; the current one
    # (results/phase4d22_current/) differs from it only in the posting reader's version named in "reader":
    # every pay reading is the same (salary behaviour unchanged).
    phase4d21 = phase4d_salary.RESULTS.parent / "phase4d21_current" / "phase4d_salary.json"
    assert hashlib.sha256(phase4d21.read_bytes()).hexdigest() == \
        "6ba962e05a52838789ab2925c20ad3ab7d4ae2be9e08d4501ca4e04b09cb10b9"
    # Phase 4D.2.3 (changed assertion): the Phase 4D.2.2 record (rules 4d21.2) is kept byte for byte and
    # reproduces with that version (commit af499b9); the 4d21.3 results are recorded apart, with every
    # difference, in results/phase4d23_current/ (evaluation/phase4d23_history.py).
    assert hashlib.sha256((phase4d_salary.RESULTS.parent / "phase4d22_current" / "phase4d_salary.json").read_bytes()).hexdigest() == \
        "7a10b8be901f12f8c2c499559f2be33e8ed9b6f5fe8017edf97b417f547c9da6"
    # Phase 4D.2.4 (changed assertion): the Phase 4D.2.3 record (rules 4d21.3) is kept byte for byte and
    # reproduces with that version (commit 3c8dbd3); the 4d21.4 results are recorded apart, with every
    # difference, in results/phase4d24_current/ (evaluation/phase4d24_history.py).
    assert hashlib.sha256((phase4d_salary.RESULTS.parent / "phase4d23_current" / "phase4d_salary.json").read_bytes()).hexdigest() == \
        "fdac618e035ca3edecc949ed1052ea969a6e0ecabac7f12c5a3a473833da06c6"
    # Phase 4D FINAL (changed assertion): the Phase 4D.2.4 record (rules 4d21.4) is kept byte for byte and
    # reproduces with that version (commit 89a3a62); the 4d21.5 results are recorded apart, with every
    # difference, in results/phase4dfinal_current/ (evaluation/phase4dfinal_history.py).
    assert hashlib.sha256((phase4d_salary.RESULTS.parent / "phase4d24_current" / "phase4d_salary.json").read_bytes()).hexdigest() == \
        "4007c55c8b90016b0eed17fb2dc1dd4ffc0c39a0261439268bfea8aa20515c30"
    # Phase 4D release preparation (changed assertion): the Phase 4D FINAL record (rules 4d21.5) is kept byte for byte and
    # reproduces with that version (commit 65f5739); the 4d21.6 results (F1) are recorded apart, with every
    # difference, in results/phase4drelease_current/ (evaluation/phase4drelease_history.py).
    assert hashlib.sha256((phase4d_salary.RESULTS.parent / "phase4dfinal_current" / "phase4d_salary.json").read_bytes()).hexdigest() == \
        "3b0ee91745eafe4fc59cacb331f6717ca623946712dd5b701027a20a35e0aa45"
    saved = json.loads((phase4d_salary.RESULTS.parent / "phase4drelease_current" / "phase4d_salary.json")
                       .read_text(encoding="utf-8"))
    assert {key: value for key, value in json.loads(phase4d21.read_text(encoding="utf-8")).items() if key != "reader"} == \
        {key: value for key, value in saved.items() if key != "reader"}
    assert report == saved
    before = json.loads(phase4d1.read_text(encoding="utf-8"))
    assert {key: value for key, value in before.items() if key != "reader"} == \
        {key: value for key, value in report.items() if key != "reader"}
    for name in ("dev", "heldout"):
        failed = [case["id"] for case in report["cases"][name] if not case["correct"]]
        assert sorted({d["case"] for d in report["disagreements"][name]}) == sorted(failed)
