"""
Phase 4D.2.2 benchmark: Phase 4D.2.1 (git archive of 99ef84b: reader and
matching 4d21.1) and Phase 4D.2.2 (4d21.2) on the same synthetic inputs (no
network, no real data, no AI).

    cd backend
    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase4d22 OUT.json [--backend DIR] [--runs 3]

Everything evaluation/benchmark_phase4d21.py measures (which includes all of
the Phase 4D.2 benchmark), with the Phase 4D.2.2 development inputs for the
qualification measures:
- qualification_text_ms: the posting reader on `size` texts of the 4D.2.2 dev
  and regression postings, repeated, caches cleared first
- qualification_match_ms: matching one synthetic candidate against `size` of
  the 4D.2.2 end-to-end dev postings (build_job and match, detail)

Only development inputs (never the held-out sets). Same safety as the 4D.2.1
benchmark: JOB_AGENT_TESTING=1, a new temporary folder for every run, no .env,
requests.get replaced, no AI.
"""

from evaluation import benchmark_phase4d21 as base
from evaluation import dataset

_job_description = dataset.job_description


def _raw_description(job):
    """The 4D.2.2 end-to-end postings are raw text ("description"); older sets have description_lines."""
    return job["description"] if "description" in job else _job_description(job)


dataset.job_description = _raw_description

base.QUALIFICATION = [base.HERE / "dataset" / "qualification_phase4d22_dev.json",
                      base.HERE / "dataset" / "qualification_phase4d22_regression.json"]
base.APPLICANTS_DEV = base.HERE / "dataset" / "qualification_phase4d22_e2e_dev.json"

if __name__ == "__main__":
    base.main_cli()
