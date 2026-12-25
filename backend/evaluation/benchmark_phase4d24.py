"""
Phase 4D.2.4 benchmark: Phase 4D.2.1 (git archive of 99ef84b: reader and
matching 4d21.1, the owner's original reference), Phase 4D.2.3 (git archive of
3c8dbd3: 4d21.3, the reference for this phase's 5% target) and Phase 4D.2.4
(4d21.4) on the same synthetic inputs (no network, no real data, no AI).

    cd backend
    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase4d24 OUT.json [--backend DIR] [--runs 3]

Everything evaluation/benchmark_phase4d22.py measures (the same inputs, so
the phases compare): Find & Save, lists, dashboard, details, trends,
duplicate review, sources, hide and restore at 100 to 20,000 saved postings,
response sizes and peak memory, and the posting reader and matching on the
Phase 4D.2.2 development qualification and end-to-end postings. Only
development inputs (never a held-out set). Same safety as before:
JOB_AGENT_TESTING=1, a new temporary folder for every run, no .env,
requests.get replaced, no AI.
"""

from evaluation import benchmark_phase4d22  # noqa: F401  (sets the 4D.2.2 development inputs)
from evaluation import benchmark_phase4d21 as base

if __name__ == "__main__":
    base.main_cli()
