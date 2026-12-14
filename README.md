# KinetRole

KinetRole (formerly VedhaPath / Project Atlas) is an AI-powered career intelligence platform that helps engineering students and graduates across all streams discover startup and engineering opportunities, tailor their resumes, prepare for branch-specific interviews, and track their applications from discovery to offer.

## Status

The full-stack platform (FastAPI backend, React + TypeScript frontend, PostgreSQL + Docker + Caddy HTTPS setup, public job-board feed sync, Gemini AI copilot, notifications, and CI) is built, tested, and live at `https://kinetrole.duckdns.org`.

What is working today:

- **Accounts & Security**: Argon2 password hashing, JWT access tokens, rotating refresh tokens (`/auth/refresh`, `/auth/logout`), forgot/reset password (`/auth/forgot-password`, `/auth/reset-password`), email verification (`/auth/verify-email`, `/auth/resend-verification`, optional `REQUIRE_EMAIL_VERIFICATION=true`), auth rate limiting, and `is_admin` role + `scripts/make_admin.py`
- **Career Profile, PDF Resume Auto-Fill & GitHub Proof-of-Work**: Upload a PDF resume (`pypdf`, up to 5 MB) to auto-fill profile fields, link your GitHub username (`POST /profiles/me/github`) to extract up to 30 verified skills & top public repos from languages/READMEs, add a portfolio/CAD showcase URL, or opt in to a shareable public Proof-of-Work card (`/u/<handle>`)
- **Opportunities, External URL Import, Freshness & Ghost-Job Signals**: Browse, search, and filter by `country`, `opportunity_type`, `work_mode`, `experience_level` (`fresher` / `experienced`), `posted_within_days` (`New (<48h)`, `Last 7d`, `Last 30d`), and `hide_stale` (45d+); **+ Import External Job** (`POST /opportunities/import-url`) to parse any Greenhouse, Lever, JSON-LD, or pasted JD URL; `Core Engineering` badges; **Hiring Pulse & Ghost-Job Check** (`GET /opportunities/{id}/pulse`); startup-to-role linking; and `closed_at` soft-closing
- **"Am I Eligible?" & Backchannel Playbook**: Instant rule-based eligibility checks (`GET /opportunities/{id}/eligibility`) and a **Bypass the Black Hole** referral playbook (`GET /opportunities/{id}/backchannel`) with LinkedIn People search links and project-backed DM/cold-email templates
- **Visual Kanban Pipeline & Outreach Tracker**: Drag-and-drop Kanban board (`Planned → Applied → Interviewing → Offer → Rejected / Withdrawn`) plus List View, deadline countdown badges (`Overdue`, `Due today`, `Closes in Xd`), `referral_contact`, `next_step`, `applied_date`, and `notes`
- **Recommendations (Matching v2) & AI Scout (80+ / 100)**: Explainable 0–100 scoring with engineering-stream synonyms (`ml`/`machine learning`, `swe`/`software engineer`, `cad`, `vlsi`, `pcb`, etc.), verified GitHub skill matching, pre-filtering before ranking (`country`, `opportunity_type`, `work_mode`, `experience_level`, `posted_within_days`), persistent filter state, 5-minute TTL cache, and **AI Scout** (`POST /recommendations/ai-scout`) which batch-evaluates all role-matching jobs across 5 × 20-pt criteria against your resume & GitHub skills and returns every match scoring `80+ / 100`
- **Data Ingestion, Auto-Sync & Admin Health Dashboard**: CSV import (`scripts/import_data.py`), ATS board auto-discovery (`scripts/discover_ats.py`), and public feed sync (`scripts/fetch_feeds.py`) supporting **Greenhouse**, **Lever**, **Ashby**, **SmartRecruiters**, **Workable**, **Remotive**, **Arbeitnow**, and **Adzuna** (`--preset india-core`, `--preset adzuna-india`), plus an automated 12-hour background scheduler (`AUTO_SYNC_ENABLED`) and an admin-only `/admin` dashboard (`GET /admin/overview`, `POST /admin/sync-feeds`) with live sync history & failed-board diagnostics
- **AI Career Copilot**: `GeminiAIClient` with prompt-fingerprint DB caching, per-user (20/24h) and global daily quota guards, and transient 5xx retry:
  - **Explain My Fit + Weekend Micro-Project** (`/opportunities/{id}/analysis` — fit summary, strengths, gaps, tailoring tips, and a 48-hour micro-project blueprint with an unlockable resume bullet)
  - **Tailor My Resume & 1-Page ATS PDF Export** (`/opportunities/{id}/tailor` — full structured resume draft, Print-to-PDF export, keyword fact-check guardrail, and recruiter outreach note)
  - **Tailored Cover Letter & "Why Us?" Generator** (`/opportunities/{id}/cover-letter` — `concise`, `technical`, and `storytelling` tones with copy-ready ATS form answers grounded in your profile & GitHub repos)
  - **Interactive Interview Prep & Live Rubric Grading** (`/opportunities/{id}/interview-prep` and `/interview-prep/grade` — branch-specific questions, 1–10 answer grading with optional browser voice input, and an upgraded sample answer)
- **Chrome Extension & Quick-Apply Copy Kit**: Manifest V3 **KinetRole Copilot** (`extension/`) for 1-click job import, ATS form auto-fill (stopping before Submit), and "Why Us?" filling, plus an in-app **Quick-Apply Copy Kit** on every opportunity page
- **Notifications**: Opt-in email (SMTP) and Discord webhook digests for upcoming deadlines, follow-up reminders, and top matches (`scripts/send_notifications.py`), plus one-click unsubscribe
- **Frontend & HTTPS Deployment**: Vite + React + TypeScript app styled in **Midnight Aurora Glass** with the **Kinetic K-Arrow** logo, responsive mobile navbar, Caddy 2 automatic Let's Encrypt HTTPS reverse proxy (`docker/Caddyfile`), and pages for Login, Register, Forgot/Reset Password, Verify Email, Public Proof-of-Work (`/u/:slug`), Recommendations, Opportunities, Opportunity Detail, Startups, Saved, Applications (Kanban + List), Notifications, Profile, and Admin (`/admin`)

## Tech Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, SQLite (dev), PostgreSQL 16 (Docker/prod), `uv`, `pytest`
- **Frontend**: React 19, TypeScript, Vite, React Router, TanStack Query, `openapi-typescript`, Vitest, React Testing Library, ESLint
- **AI & DevOps**: Google Gemini API, Docker & Docker Compose, Nginx, GitHub Actions CI

## Architecture

```text
API (FastAPI routers)
  -> Services (rules and decisions)
    -> Repositories (database access)
      -> Database (SQLite dev / PostgreSQL prod)
```

```text
project-atlas/
  backend/
    app/
      api/            routers, one file per feature (+ admin, notifications)
      core/           settings, security, rate limiting
      database/       base class and connection (SQLite & PostgreSQL)
      models/         SQLAlchemy tables
      repositories/   database queries
      schemas/        Pydantic request/response shapes & PaginatedResponse
      services/       business logic, matching, feed sync, AI client, notifications
      utils/          shared helpers (country/location filtering)
      main.py         FastAPI app + CORS + consistent 422 handler
    alembic/          database migrations
    scripts/          seed, link, import, manage_opportunities, fetch_feeds, send_notifications, make_admin
    data/templates/   tracked CSV & feed config templates
    tests/            pytest suite (in-memory DB, mocked HTTP/AI/senders)
  frontend/
    src/
      api/            OpenAPI-generated schema.d.ts, fetch client with single-flight refresh
      auth/           AuthProvider & useAuth
      components/     Layout, ProtectedRoute, SearchableSelect
      data/           curated roles, skills, locations, engineering streams, countries
      pages/          Login, Register, Recommendations, Opportunities, OpportunityDetail,
                      Startups, Saved, Applications, Notifications, Profile
  docker/             backend & frontend Dockerfiles + nginx.conf + Caddyfile
  docker-compose.yml  PostgreSQL 16 + FastAPI + Nginx-served React + Caddy HTTPS
  .github/workflows/  CI (pytest, alembic check, vitest, tsc/vite build, eslint)
```

## Getting Started (Local Development)

### 1. Backend

Requires Python 3.12, [uv](https://docs.astral.sh/uv/), and Git:

```powershell
git clone https://github.com/yodha-praveen/project-atlas.git
cd project-atlas/backend
uv sync
Copy-Item ../.env.example ../.env
```

In `.env` (at the project root, git-ignored), set a random `SECRET_KEY`:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Optionally set `AI_API_KEY` (Google Gemini key) and `AI_MODEL=gemini-3.5-flash-lite` to enable live AI fit analysis.

Create the database tables and start the backend:

```powershell
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Interactive API docs: http://127.0.0.1:8000/docs

### 2. Frontend

Requires Node.js LTS:

```powershell
cd ../frontend
npm install --legacy-peer-deps
npm run dev
```

Open http://localhost:5173 in your browser.

To regenerate TypeScript types after changing backend schemas:

```powershell
cd ../backend
uv run python -c "import json; from app.main import app; open('../frontend/openapi.json', 'w', encoding='utf-8').write(json.dumps(app.openapi(), indent=2))"
cd ../frontend
npm run gen:types
```

### 3. Docker Compose (PostgreSQL + Backend + Frontend)

From the project root (`project-atlas/`), with `.env` configured (`ENVIRONMENT=production`, 32+ char `SECRET_KEY`, `CORS_ORIGINS`, `VITE_API_BASE_URL`):

```bash
docker compose up -d --build
```

## Using the API

All list endpoints return a paginated envelope: `{"items": [...], "total": N, "limit": L, "offset": O}`. All timestamps include an explicit UTC `Z` suffix.

| Endpoint | What it does |
|---|---|
| `POST /api/v1/users/` | Register an account (rate-limited) |
| `POST /api/v1/auth/login` | Log in with JSON, returns `access_token` + `refresh_token` |
| `POST /api/v1/auth/token` | Form login for `/docs` Authorize button |
| `POST /api/v1/auth/refresh` | Rotate refresh token and get a new token pair |
| `POST /api/v1/auth/logout` | Revoke refresh token (`204`) |
| `POST /api/v1/auth/forgot-password`, `.../reset-password` | Request and complete password reset via hashed email token |
| `POST /api/v1/auth/verify-email`, `.../resend-verification` | Verify account email address or resend link |
| `GET /api/v1/users/me` | Current logged-in user (`is_verified`, `is_admin`) |
| `GET`, `PUT /api/v1/profiles/me` | Read or replace your career profile |
| `POST`, `DELETE /api/v1/profiles/me/resume` | Upload PDF resume (`pypdf` + AI auto-fill) or remove saved resume |
| `POST /api/v1/profiles/me/github` | Sync GitHub public repos & extract verified skills |
| `GET /api/v1/profiles/public/{slug}` | Opt-in public Proof-of-Work engineering card (no auth required) |
| `GET /api/v1/opportunities` | List open postings (`opportunity_type`, `work_mode`, `experience_level`, `country`, `posted_within_days`, `hide_stale`, `search`, `startup_id`, `include_closed`, `limit`, `offset`) |
| `POST /api/v1/opportunities/import-url` | Import & deduplicate an external job URL (Greenhouse, Lever, JSON-LD, or manual JD text) |
| `GET /api/v1/opportunities/{id}` | One opportunity |
| `GET /api/v1/opportunities/{id}/eligibility` | Rule-based "Am I Eligible?" breakdown |
| `GET /api/v1/opportunities/{id}/pulse` | Hiring Pulse & Ghost-Job risk breakdown |
| `GET /api/v1/opportunities/{id}/backchannel` | Target contacts, LinkedIn search links & outreach templates |
| `POST /api/v1/opportunities/{id}/analysis` | AI fit analysis + Weekend Micro-Project blueprint |
| `POST /api/v1/opportunities/{id}/tailor` | Full 1-page tailored ATS resume draft, verified keywords & outreach note |
| `POST /api/v1/opportunities/{id}/cover-letter` | Tailored cover letter & "Why Us?" ATS form answer (`concise`, `technical`, `storytelling`) |
| `POST /api/v1/opportunities/{id}/interview-prep` | Stream-specific mock interview questions, rubrics & gap-closing plan |
| `POST /api/v1/opportunities/{id}/interview-prep/grade` | Live 1–10 rubric grading & upgraded sample answer |
| `GET /api/v1/recommendations` | Opportunities ranked 0–100 with match reasons (`country`, `opportunity_type`, `work_mode`, `experience_level`, `posted_within_days`, `limit`, `offset`) |
| `POST /api/v1/recommendations/ai-scout` | Batch-evaluates all role-matching jobs against your resume & skills on a 0–100 rubric and returns matches scoring `>= min_score` (default `80`) |
| `GET /api/v1/startups`, `GET /api/v1/startups/{id}` | Startup directory (`funding_stage`, `is_hiring`, `country`, `experience_level`, `search`) |
| `GET /api/v1/saved-opportunities`, `PUT`/`DELETE .../saved-opportunities/{id}` | Manage saved postings |
| `POST`, `GET /api/v1/applications`, `GET`/`PATCH`/`DELETE .../applications/{id}` | Track applications (`planned`, `applied`, `interviewing`, `offer`, `rejected`, `withdrawn`) + `deadline`, `referral_contact`, `next_step` |
| `GET`, `PUT /api/v1/notifications/preferences` | Manage email/Discord digest preferences |
| `GET /api/v1/notifications/unsubscribe?token=...` | One-click digest opt-out |
| `GET /api/v1/admin/overview`, `POST /api/v1/admin/sync-feeds` | Admin-only health metrics, sync history & manual preset sync (`403` for non-admins) |
| `POST`/`PATCH`/`DELETE /api/v1/admin/opportunities*` | Admin-only opportunity management (`403` for non-admins) |
| `GET /health` | Health check |

### Chrome Extension (`extension/`)

Load the Manifest V3 **KinetRole Copilot** extension in Chrome/Edge/Brave:

1. Open `chrome://extensions` and enable **Developer mode**.
2. Click **Load unpacked** and select `extension/`.
3. Sign in with your `https://kinetrole.duckdns.org` account to import external jobs, auto-fill ATS forms (stopping before Submit), or generate & fill *"Why Us?"* answers.

## Data Ingestion & Management

### CSV Import

Copy a template from `backend/data/templates/` into `backend/data/` (git-ignored) and save as **CSV UTF-8**:

```powershell
uv run python -m scripts.import_data startups data/my-startups.csv --dry-run
uv run python -m scripts.import_data startups data/my-startups.csv
uv run python -m scripts.import_data opportunities data/my-opportunities.csv
```

### Public Job-Board Feed Sync (Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Remotive, Arbeitnow, Adzuna)

Sync open postings from public ATS boards and multi-company job feeds (automatically deduplicates, creates/links startups, detects internships/trainee/co-op roles, and closes postings that disappear from ATS feeds):

```powershell
uv run python -m scripts.discover_ats "Swiggy" "Freshworks" "InMobi"
uv run python -m scripts.fetch_feeds --provider greenhouse --board <board-slug> --company "<Company>" --dry-run
uv run python -m scripts.fetch_feeds --preset india-core
uv run python -m scripts.fetch_feeds --config data/feeds.json
```

### Managing Opportunities & Admins

```powershell
uv run python -m scripts.manage_opportunities list --include-closed
uv run python -m scripts.manage_opportunities close 1
uv run python -m scripts.manage_opportunities reopen 1
uv run python -m scripts.manage_opportunities update 1 --title "New Title" --work-mode hybrid
uv run python -m scripts.manage_opportunities delete 1
uv run python -m scripts.make_admin you@example.com
```

### Sending Notifications

```powershell
uv run python -m scripts.send_notifications --dry-run
uv run python -m scripts.send_notifications
```

## Recommendations (Matching v2)

`GET /api/v1/recommendations` scores each open opportunity from 0 to 100:

- **Target role match (+40)**: All words/units of a target role appear in the title, using a bidirectional synonym map across engineering streams (`ml`↔`machine learning`, `ai`↔`artificial intelligence`, `nlp`↔`natural language processing`, `swe`↔`software engineer`, `vlsi`, `pcb`, `iot`, `cad`, `fea`, `cfd`, `bim`, etc.)
- **Skill match (+8 each, up to 40)**: Whole-word or synonym match in title or description
- **Work mode (+20 match / +10 partial `hybrid` or unknown / 0 mismatch)**
- **Location match (+5)** when profile and opportunity locations match
- **Seniority mismatch (-10)** when a title signals senior/staff/principal/lead/director and your target roles do not

## AI Fit Analysis

`POST /api/v1/opportunities/{id}/analysis` uses `AIClient` (`app/services/ai_client.py`). When `AI_API_KEY` is set in `.env` (default provider: `gemini`, default model: `gemini-3.8-flash`), `GeminiAIClient` calls the Gemini API; without a key, it falls back to `UnavailableAIClient` (`503`). Responses are validated and cached by prompt fingerprint, with limits of 20 successful analyses per user per 24h and `DAILY_GLOBAL_ANALYSIS_LIMIT` (default 500) globally.

**Privacy:** The prompt contains your target roles, skills, preferences, education, and the posting text. It never contains your name or email, and Atlas never logs API keys or prompts.

## Database Migrations

```powershell
uv run alembic upgrade head
uv run alembic current
uv run alembic check
uv run alembic revision --autogenerate -m "describe the change"
```

Always back up `atlas.db` outside the repo and read generated migrations before applying them.

## Tests

Backend (uses in-memory SQLite and mocked AI/HTTP/senders):

```powershell
cd backend
uv run pytest
```

Frontend:

```powershell
cd frontend
npm test
npm run build
npm run lint
```

## Security

- Never commit `.env`, `atlas.db`, or `backend/data/*`.
- Passwords are stored as Argon2 hashes; refresh tokens are stored as SHA-256 hashes with rotation and reuse revocation.
- `ENVIRONMENT=production` requires `SECRET_KEY` to be at least 32 characters and not a placeholder.
- Auth endpoints (`/auth/login`, `/auth/token`, `/auth/refresh`, `/users/`) are rate-limited.
