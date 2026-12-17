# Testing

## Commands

```bash
# Backend (from backend/, with the venv active)
python -m pytest -q

# Frontend (from frontend/)
npm test          # node --test, no browser needed
npm run lint      # oxlint
npm run build     # also catches import and syntax errors
```

Results at the end of Phase 2G.1 (2026-12-16): backend 866 passed with
no warnings; frontend 390 passed; lint has no warnings; the build
succeeds.

Phase 2G.1 added:

- `backend/test_populated_migrations.py`: temporary databases built from
  all 8 historical schemas in `backend/test_data/legacy_schemas/`, filled
  with synthetic records and upgraded three times (see
  [MIGRATIONS.md](MIGRATIONS.md)).
- `backend/test_ai_privacy_matrix.py`: each AI feature's exact request,
  recorded by a fake AI client and checked against its privacy contract,
  plus invented-claim removal for the six text features (see
  [PRIVACY.md](PRIVACY.md)).
- Lifespan tests in `backend/test_email_scheduler.py` and an app-wide
  "nothing can submit an application or contact anyone" check in
  `frontend/src/preparation.test.js`.

## Safety built into the backend tests

`backend/conftest.py` makes every test safe to run on a machine that
holds real data:

- `JOB_AGENT_TESTING=1` is set before the database module loads. The
  database layer then refuses to open the real `backend/applications.db`,
  in the test process and in any subprocess.
- Each test runs in its own temporary folder, so `applications.db` is
  always a new, empty file.
- The real database file is fingerprinted at the start of the run and
  checked at the end. Any change fails the run.
- The OpenAI client, the Adzuna request function and the Gmail service
  are replaced with functions that fail the test if called. Tests that
  need AI output pass a fake response.

Do not import `backend/main.py` outside pytest (for example in a quick
script): importing it creates and upgrades the database in the current
folder.

## Frontend tests

Tests live next to the code (`src/**/*.test.js`) and use `node:test`.
Components are compiled with `src/testing/compileComponent.js` and
rendered to HTML with React's server renderer, so no DOM or browser is
needed. Some tests read CSS files to check rules that matter for
accessibility (focus outlines, target sizes, contrast tokens).

## Browser checks

Layout, keyboard and privacy checks in Phases 2A-2G were done with a
headless Chrome driven over the DevTools protocol, against a temporary
backend with synthetic data, a fake AI and outbound network blocked.
That harness is not part of the repository. What was checked, and the
results, are recorded in `PROJECT_HANDOFF.md` under each phase.

Not done: testing on real phones or tablets, and with screen readers.
