# KinetRole

> **Stop scrolling endless, noisy job boards. Know where you fit, what skills unlock next, and how to get shortlisted.**

**KinetRole** (live at **https://kinetrole.duckdns.org**) is an AI-powered career intelligence & startup discovery platform built for engineering students and early-career builders across **SDE / Software, AI & LLMs, EV & Robotics, Space & DeepTech, Embedded/VLSI, Mechanical, and Core Engineering**.

Instead of dumping thousands of unranked listings like traditional portals, KinetRole connects **your resume, GitHub proof-of-work, and target roles** to live ATS job feeds and `115+` curated high-growth startups — then helps you **score, tailor, backchannel, and interview-prep** for every single role.

---

## Why KinetRole vs. Traditional Job Platforms

| Capability | LinkedIn / Naukri / Indeed | Static Startup Directories | **KinetRole** |
|---|---|---|---|
| **Job Ranking & Fit** | Promoted ads & noisy keyword feeds | Unranked lists of companies | **0–100 Explainable Match Score** + **AI Scout (5 × 20-pt strict recruiter rubric)** |
| **Role Matching** | Misses `SDE` ↔ `Software Engineer` or `ML` ↔ `Machine Learning` | Manual search only | **Unified Engineering Synonyms** (`SDE`/`SWE`/`Software Developer`, `VLSI`, `CAD`, `RTOS`, `LLM`, etc.) |
| **Startup Discovery** | Buried under staffing agencies | Flat table of company names | **3 Interactive Explorers**: **Startup Match Orbit**, **What-If Skill Unlocker**, & **Engineering Frontier Explorer** |
| **Resume → Target Roles** | You manually type & guess job titles | None | **Automatic Skill-to-Role Inference** from PDF resume + profile skills (works even without AI) |
| **Proof of Work** | Plain text profile | Links only | **GitHub Repo & Skill Sync** + shareable **`/u/<slug>` Public Proof-of-Work Card** |
| **Ghost Jobs & Eligibility** | Apply blindly into ATS black holes | No freshness check | **Hiring Pulse & Ghost-Job Check**, **"Am I Eligible?"**, & **Backchannel Referral Playbook** |
| **Tailoring & Prep** | Generic AI chat outside the site | None | **1-Page Tailored ATS PDF**, **3-Tone Cover Letter & "Why Us?"**, **Weekend Micro-Project**, & **1–10 Graded Mock Interviews** |
| **Application Workflow** | "Applied" tab with zero tracking | External tabs everywhere | **Drag-and-Drop Kanban Pipeline**, **Quick-Apply Copy Kit**, & **Chrome Extension Copilot** |
| **Alerts & Digests** | Generic spam emails with repeated jobs | None | **In-App Notification Center + Rotating Unseen Top-5 Digests** (country filter, score threshold, clickable apply links, HTML/Discord) |

---

## Standout Features

### 1. Interactive Startup Intelligence Suite (`/startups`)
Go far beyond static startup tables with three purpose-built explorers covering **115+ curated Indian & global startups** synced with live ATS openings:
- **Startup Match Orbit**: Visualizes startups in concentric rings (**Inner = Best Fit**, **Middle = Close Match**, **Outer = Explore Frontier**) based on your target roles and skills, with instant filtering across **SDE & Software**, **AI & LLMs**, **EV & Robotics**, **Space & DeepTech**, **Fintech**, **SaaS & DevTools**, and **Consumer & Logistics**.
- **Startup Readiness & What-If Skill Unlocker**: Calculates your current startup unlock percentage and recommends the highest-ROI missing skills (`Docker`, `Kubernetes`, `TypeScript`, `Node.js`, `PyTorch`, `ROS2`, etc.). Toggle any skill pill to simulate **in real time** how many additional startups and roles you unlock.
- **Engineering Frontier Explorer**: Groups startups and live openings into engineering frontier tracks with **Your % Fit**, fresher-friendly role counts, most-requested skills, and direct links to live roles.

### 2. Dual-Layer Matching: Fast Scoring, Smart Search & Strict AI Scout
- **Recommendations (Matching v2)**: Instant `0–100` scoring with pre-filtering (`country`, `opportunity_type`, `work_mode`, `experience_level` for `fresher` vs `experienced`, and `posted_within_days`), persistent filters, pagination & scroll restoration, and unified role/stream synonyms.
- **Smart Semantic Search (`/opportunities`)**: Toggle **Smart Search** to run zero-dependency TF-IDF + cosine similarity ranking (`GET /api/v1/opportunities/semantic-search`, scanning up to 5,000 roles via `load_only`) with domain concept aliases (e.g., `"building llm agents"` → `"AI Engineer - Agentic Workflows"`).
- **AI Scout Shortlist (`80+ / 100`)**: Evaluates **all** role-matching jobs in batches against your resume, graduation year, and verified GitHub skills across 5 strict 20-point dimensions (**Role Alignment, Skill Overlap, Seniority Fit, Proof of Work, Role Clarity**). Results persist in `sessionStorage` across job navigation and are cleared on **Reset** or logout.

### 3. Full Automatic Resume Sync & Skill-to-Role Inference
- Uploading a PDF resume (`pypdf`, up to 5 MB) **automatically syncs the entire profile** for every user without extra button clicks: skills, headline, location, education, graduation year, **target roles**, **GitHub Proof-of-Work** (`github.com/<username>` auto-detected), and a shareable **public `/u/<slug>` profile link**.
- **Deterministic Skill-to-Role Engine** (`POST /api/v1/profiles/me/infer-roles`): Automatically maps resume & profile skills to all matching engineering roles (`Software Engineer`, `SDE`, `Backend Engineer`, `Frontend Engineer`, `Full Stack Engineer`, `AI/ML Engineer`, `Embedded Systems Engineer`, `VLSI Design Engineer`, `Mechanical/CAD Engineer`, etc.) — even when external AI is busy or unconfigured.

### 4. Bypass the Black Hole & Ghost-Job Defense
- **Hiring Pulse & Ghost-Job Check**: Flags stale postings (`45d+`), multi-month reposts, and ATS freshness signals before you waste time applying.
- **"Am I Eligible?" Checker**: Instant rule-based graduation year, degree/stream, and experience check.
- **Backchannel Referral Playbook**: Generates targeted LinkedIn People search links, Google X-Ray queries, and project-backed DM / cold-email templates to reach hiring managers and engineers directly.

### 5. End-to-End AI Career Copilot
Powered by `GeminiAIClient` with prompt-fingerprint caching, per-user & global quota guards, and graceful fallbacks:
- **Explain My Fit + 48-Hour Micro-Project**: Pinpoints strengths, gaps, and a concrete weekend project blueprint with an unlockable resume bullet.
- **Tailor My Resume & 1-Page ATS PDF Export**: Generates a structured, print-to-PDF tailored resume with a keyword fact-check guardrail and recruiter outreach note.
- **Cover Letter & "Why Us?" Generator**: `concise`, `technical`, and `storytelling` tones grounded in your actual projects and GitHub repos.
- **Interactive Interview Prep & Live Rubric Grading**: Easy / Medium / Advanced stream-specific questions, gap-closing study plan, and **1–10 live answer grading** (with optional browser voice input) + upgraded sample answers.

### 6. Chrome Extension Copilot & Visual Kanban Pipeline
- **KinetRole Copilot (`extension/`)**: Manifest V3 extension to import any Greenhouse, Lever, or external job page in 1 click, auto-fill ATS forms (stopping safely before Submit), and insert tailored *"Why Us?"* answers.
- **Kanban + List Pipeline**: Drag-and-drop tracking (`Planned → Applied → Interviewing → Offer → Rejected / Withdrawn`) with deadline countdowns (`Overdue`, `Due today`, `Closes in Xd`), `referral_contact`, and `next_step` reminders.
- **Automated Feed Sync & Admin Console (`/admin`)**: Multi-slug ATS discovery and 12-hour background syncing across **Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Remotive, Arbeitnow, and Adzuna**, with live sync diagnostics.

### 7. Smart Notification Center & Rotating Career Digests (`/notifications`)
- **In-App Notification Center & Navbar Badge**: Live alert feed for upcoming deadlines, follow-up reminders, and top matching roles directly inside the app.
- **Daily Rotating Top-5 Roles (Zero Repeats)**: Automatically tracks `sent_opportunity_ids` so each scheduled digest sends the **next unseen top 5 matching roles** instead of repeating yesterday's jobs, deduplicates identical `(title, company)` postings, and notes when fewer than 5 roles meet your threshold.
- **Country, Score & Frequency Controls**: Filter role alerts by **Country** (e.g., `India`, `Remote`), minimum match score (`0–100`), alert category toggles, and delivery frequency (`Daily`, `Every 3 days`, `Weekly`).
- **Rich Branded HTML Emails & Discord Embeds**: Every digest includes clickable **View Role** and **Apply Direct** links, 1-click **Send Test Digest Now**, and an automated background digest scheduler.

### 8. Production Hardening & Industry-Scale Operations
- **Security & Edge Hardening**: Caddy 2 serves HTTPS with `HSTS`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `-Server`, proxies `/health`, and hides `/docs`, `/openapi.json`, and `/redoc` (`404`) in production. Logout clears all `kinetrole.*` `sessionStorage` keys.
- **Performance**: Route-based code splitting (`React.lazy` + `Suspense`), Nginx 1-year immutable caching for `/assets/*`, SQLAlchemy `load_only` projections, and bounded sliding-window rate limiting.
- **Observability & Worker Isolation**: Single-line structured JSON logging with `X-Request-ID` tracing, optional Sentry hook (`SENTRY_DSN`), an opt-in dedicated background `worker` Compose profile (`scripts/run_worker.py`), and automated daily PostgreSQL backup rotation (`scripts/backup_postgres.sh`, LF-enforced via `.gitattributes`).

---

## Tech Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, SQLite (dev), PostgreSQL 16 (Docker/prod), `uv`, `pytest`
- **Frontend**: React 19, TypeScript, Vite, React Router, TanStack Query, `openapi-typescript`, Vitest, React Testing Library, ESLint (styled in **Midnight Aurora Glass** with the **Kinetic K-Arrow** brand mark)
- **AI & DevOps**: Google Gemini API, Docker & Docker Compose (with auto-restart & log rotation), Nginx, Caddy 2 automatic HTTPS, GitHub Actions CI

---

## Architecture

```text
API (FastAPI routers)
  -> Services (matching, startup intelligence, AI copilot, feed sync)
    -> Repositories (SQLAlchemy database access)
      -> Database (SQLite dev / PostgreSQL 16 prod)
```

```text
project-atlas/
  backend/
    app/
      api/            FastAPI routers (auth, users, profiles, opportunities, recommendations, startups, applications, admin, notifications)
      core/           settings, Argon2/JWT security, auth rate limiting
      database/       SQLAlchemy base & session management
      models/         ORM tables
      repositories/   query layer
      schemas/        Pydantic v2 schemas & PaginatedResponse
      services/       matching v2, AI Scout, startup orbit/readiness/frontier, resume parser, feed sync, notifications
      utils/          country/location helpers
      main.py         FastAPI app, CORS, consistent error handlers
    alembic/          database migrations
    scripts/          seed, link, import, manage_opportunities, discover_ats, fetch_feeds, send_notifications, make_admin
    data/templates/   CSV & feed config templates
    tests/            pytest suite (in-memory DB, mocked AI/HTTP/SMTP)
  frontend/
    src/
      api/            OpenAPI-generated schema.d.ts, typed client with single-flight token refresh
      auth/           AuthProvider & ProtectedRoute
      components/     Layout, StartupOrbit, SkillUnlocker, EngineeringFrontierExplorer, SearchableSelect
      data/           curated engineering roles, skills, locations, streams, countries
      pages/          Login, Register, Recommendations, Opportunities, OpportunityDetail,
                      Startups, Saved, Applications, Notifications, Profile, PublicProfile, Admin
  extension/          Manifest V3 Chrome Extension (KinetRole Copilot)
  docker/             backend & frontend Dockerfiles + nginx.conf + Caddyfile
  docker-compose.yml  PostgreSQL 16 + FastAPI + Nginx-served React + Caddy 2 HTTPS
  .github/workflows/  CI (pytest, alembic check, vitest, tsc/vite build, eslint)
```

---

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

Optionally set `AI_API_KEY` (Google Gemini key) and `AI_MODEL=gemini-3.8-flash` to enable live AI analysis, resume tailoring, and AI Scout.

Create database tables and start the backend:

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

### 3. Docker Compose (Production / EC2)

From `project-atlas/` with `.env` configured (`ENVIRONMENT=production`, 32+ char `SECRET_KEY`, `CORS_ORIGINS`, `VITE_API_BASE_URL`, `DOMAIN_NAME`):

```bash
docker compose up -d --build
```

---

## Key API Endpoints

All list endpoints return a paginated envelope: `{"items": [...], "total": N, "limit": L, "offset": O}`. Timestamps use explicit UTC `Z`.

| Endpoint | What it does |
|---|---|
| `POST /api/v1/users/` | Register account (rate-limited) |
| `POST /api/v1/auth/login`, `/refresh`, `/logout` | JSON login + rotating refresh token flow |
| `POST /api/v1/auth/forgot-password`, `/reset-password`, `/verify-email` | Account recovery & email verification |
| `GET`, `PUT /api/v1/profiles/me` | Read or update career profile |
| `POST`, `DELETE /api/v1/profiles/me/resume` | Upload PDF resume (AI + deterministic skill/role extraction) or delete |
| `POST /api/v1/profiles/me/infer-roles` | Automatically infer all matching target roles from saved resume & skills |
| `POST /api/v1/profiles/me/github` | Sync GitHub public repos & extract verified skills |
| `GET /api/v1/profiles/public/{slug}` | Public Proof-of-Work card (no auth required) |
| `GET /api/v1/opportunities` | List postings (`opportunity_type`, `work_mode`, `experience_level`, `country`, `posted_within_days`, `hide_stale`, `search`, `startup_id`) |
| `GET /api/v1/opportunities/semantic-search` | Zero-dependency TF-IDF + cosine similarity Smart Search (`q`, `limit`, `country`, `experience_level`) |
| `POST /api/v1/opportunities/import-url` | Import & deduplicate any Greenhouse, Lever, JSON-LD, or pasted JD URL |
| `GET /api/v1/opportunities/{id}/eligibility`, `/pulse`, `/backchannel` | Eligibility check, Ghost-Job Pulse, and Backchannel Referral Playbook |
| `POST /api/v1/opportunities/{id}/analysis`, `/tailor`, `/cover-letter`, `/interview-prep`, `/interview-prep/grade` | Full AI Career Copilot suite |
| `GET /api/v1/recommendations` | Opportunities ranked `0–100` with match reasons |
| `POST /api/v1/recommendations/ai-scout` | Batch-evaluates all role-matching jobs across 5 × 20-pt criteria (`>= min_score`, default `80`) |
| `GET /api/v1/startups`, `/orbit`, `/readiness`, `/frontier` | Startup directory + Match Orbit + What-If Skill Unlocker + Engineering Frontier Explorer |
| `POST`, `GET`, `PATCH`, `DELETE /api/v1/applications` | Kanban & list pipeline tracking |
| `GET`, `PUT /api/v1/notifications/preferences` | Email / Discord digest preferences (`frequency`, `min_match_score`, `preferred_country`, category toggles) |
| `GET /api/v1/notifications/feed`, `POST .../test` | Live in-app Notification Center feed & 1-click test digest delivery |
| `GET /api/v1/admin/overview`, `POST /api/v1/admin/sync-feeds` | Admin-only health metrics & live feed sync (`403` for non-admins) |
| `GET /health` | Service health check |

---

## Data Ingestion, Scripts & Tests

### Public Feed Sync & ATS Discovery

```powershell
cd backend
uv run python -m scripts.discover_ats "Swiggy" "Freshworks" "InMobi"
uv run python -m scripts.fetch_feeds --preset india-core
uv run python -m scripts.make_admin you@example.com
```

### Tests

Backend (in-memory SQLite, mocked AI/HTTP/SMTP):

```powershell
cd backend
uv run pytest
```

Frontend:

```powershell
cd frontend
npm test -- --run
npm run build
npm run lint
```

---

## Security

- Never commit `.env`, `atlas.db`, or `backend/data/*`.
- Passwords use Argon2 hashes; refresh tokens use SHA-256 hashes with rotation and reuse revocation.
- `ENVIRONMENT=production` enforces a 32+ character non-placeholder `SECRET_KEY`.
- Auth endpoints are rate-limited, and AI prompts never include user names or email addresses.
