# Setup

AI Job Agent runs on your own computer: a FastAPI backend with a SQLite
database, and a React (Vite) frontend. Nothing is hosted.

Tested with Python 3.14 and Node.js 25 on macOS. Other recent versions
probably work but have not been checked.

## 1. Get the code

```bash
git clone https://github.com/sande231/AI-Job-Agent.git
cd AI-Job-Agent
```

## 2. Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then edit .env
uvicorn main:app --reload       # http://127.0.0.1:8000, API docs at /docs
```

The first start creates `backend/applications.db` and its tables. Later
starts upgrade an older database in place (see [MIGRATIONS.md](MIGRATIONS.md)).

### Environment variables (`backend/.env`)

| Variable | Needed for | Without it |
| --- | --- | --- |
| `OPENAI_API_KEY` | Every AI button (match analysis, materials, interview questions, summary suggestion) | AI buttons return an error; everything else works |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Live job search on Discover | Discover can only show saved jobs |
| `NOTIFICATION_EMAIL` | Address for reports and interview reminders | No email is sent |
| `ENABLE_EMAIL_SCHEDULER` | `true` turns on the background emails | Default `false`: no automatic email is ever sent |

Gmail sign-in uses two files in `backend/`, not variables:
`credentials.json` (the OAuth client from Google Cloud Console) and
`token.json` (created after the first sign-in). Both are ignored by Git.
The Gmail scopes are read-only mail plus send.

The AI model is set in `backend/services/ai_service.py` (`AI_MODEL`).
AI requests cost money on your OpenAI account. The app makes one only
when you press an AI button and confirm; no page calls the AI when it
opens.

## 3. Frontend

In a second terminal:

```bash
cd frontend
npm ci
npm run dev                     # http://localhost:5173
```

The backend allows the frontend from ports 5173, 5174 and 5175 on
`localhost` and `127.0.0.1` (CORS, `backend/main.py`). If the backend
is not on `http://127.0.0.1:8000`, copy `frontend/.env.example` to
`frontend/.env.local` and set `VITE_API_BASE_URL`.

Production build: `npm run build` (output in `frontend/dist/`, ignored
by Git), then `npm run preview`.

## What stays on your computer

- `backend/applications.db`: everything you save. Back it up by copying
  it while the backend is stopped.
- `backend/.env`, `credentials.json`, `token.json`: your keys.

All of these are listed in `.gitignore`. See [PRIVACY.md](PRIVACY.md)
for what is sent to the AI and what the browser keeps.
