# Private online copy (Railway)

This branch (`deploy-private`) is the development branch at 6dbe354 plus
these deployment files only:

- `Dockerfile`, `.dockerignore` - one image: the built web page and the API.
- `deploy/start.py` - checks that a volume is mounted at `/data`, keeps the
  database there (`/data/agent/applications.db`, private to the app), drops
  root, turns the email scheduler off and starts the server on `$PORT`.
- `deploy/gateway.py` - a password in front of everything except
  `/healthz`: browser login (user name `owner`, password `AGENT_PASSWORD`),
  only the configured HTTPS domain, no cross-site requests, no-store caching
  and a strict content security policy. The API is served under `/api`.
- `deploy/constraints.txt` - the exact package versions the backend's tests
  pass with (`requirements.txt` is not pinned; newer `openai` and
  `starlette` releases broke tests).

Verified locally (Docker, empty temporary volume, synthetic data only): the
image passes all 2687 backend tests under Python 3.12; 42 deployment checks
(login, wrong password, cross-site and wrong-host refusals, frontend, API,
writes, upload, restart, new container on the same volume, refusal to start
without a volume or with a short password); and a headless-browser check of
the login prompt, the app on desktop and phone, and a save.

## Railway settings

| Setting | Value |
| --- | --- |
| Source | this repository, branch `deploy-private`, root directory `/` |
| Builder | Dockerfile (no custom start command) |
| Volume | mount path `/data` |
| Variables | `PORT=8080`, `AGENT_PASSWORD=` a new random 32+ character password from a password manager |
| Never set | `LOCAL_DOCKER_CHECK`, API keys (until you decide to), `ENABLE_EMAIL_SCHEDULER` |
| Health check | `/healthz` |
| Networking | Generate Domain, port 8080; then redeploy once |
| Replicas | 1 (SQLite: never more than one) |

Then open the `https://...up.railway.app` address: a login prompt must
appear. Check `/api/profile` in a private window without the password: it
must ask for a login too. Add only a made-up profile first, redeploy, and
check it is still there before adding real information.

The hosted copy has its own empty database; it never syncs with the Mac.
Deleting the Railway volume deletes the hosted data. Changes on the
development branch reach the hosted copy only when this branch is updated.
