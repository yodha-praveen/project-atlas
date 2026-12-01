# Project Atlas

Project Atlas is an AI-powered career intelligence platform that helps engineering students and graduates across all streams find relevant internships and jobs, keep track of the ones they like, follow their applications, and see why an opportunity fits them.

## Status

The backend covers the whole core loop and is tested. The frontend, notifications and deployment are not built yet.

Working today:

- Accounts and login (Argon2 password hashing, JWT access tokens)
- Career profile (target roles, skills, work-mode preference, education)
- Opportunities: browse, filter, search, link to startups
- Startup directory: browse, filter, search
- Saved opportunities and application tracking (applied, interviewing, offer, rejected, withdrawn)
- Ranked recommendations with the reasons behind each score
- CSV import for real postings and startups
- AI fit analysis endpoint (needs an AI provider to be configured, see below)

Not built yet: a frontend, notifications, deployment, a real AI provider client, automatic fetching of postings.

## Tech stack

In use now: Python 3.12, FastAPI, SQLAlchemy 2, Pydantic, Alembic, SQLite, uv, pytest.

Planned: PostgreSQL (production), React + TypeScript (frontend), Docker, an AI provider.

## Architecture

```text
API (FastAPI routers)
  -> Services (rules and decisions)
    -> Repositories (database access)
      -> Database
```

```text
backend/
  app/
    api/            routers, one file per feature
    core/           settings and security
    database/       base class and connection
    models/         SQLAlchemy tables
    repositories/   database queries
    schemas/        Pydantic request and response shapes
    services/       business logic
    main.py         the FastAPI app
  alembic/          database migrations
  scripts/          seed, link and import scripts
  data/templates/   CSV templates for importing
  tests/
```

## Getting started

You need Python 3.12, [uv](https://docs.astral.sh/uv/) and Git. The commands below are for Windows PowerShell.

1. Get the code and install the dependencies:

```powershell
git clone https://github.com/yodha-praveen/project-atlas.git
cd project-atlas/backend
uv sync
```

2. Create your settings file. The `.env` file lives at the project root, next to the `backend` folder, and is ignored by Git:

```powershell
Copy-Item ../.env.example ../.env
```

Open `.env` and replace `SECRET_KEY` with a long random value. You can generate one with:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

`OPENAI_API_KEY` can stay as it is. Nothing reads it yet.

3. Create the database tables:

```powershell
uv run alembic upgrade head
```

4. Optional: load fictional sample data (safe to run more than once):

```powershell
uv run python -m scripts.seed_startups
uv run python -m scripts.seed_opportunities
uv run python -m scripts.link_startups
```

5. Start the server:

```powershell
uv run uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API page.

## Using the API

Register with `POST /api/v1/users/` (email, full_name, password of at least 8 characters). In the `/docs` page, click **Authorize** and enter the email as the username, plus the password. There is a button at the bottom of the dialog; if you cannot see it, zoom the browser out. Then try the endpoints.

| Endpoint | What it does |
|---|---|
| `POST /api/v1/auth/login` | Log in with JSON (`email`, `password`), returns a token |
| `POST /api/v1/auth/token` | The same with form fields, used by the Authorize button |
| `GET /api/v1/users/me` | The logged-in user |
| `GET`, `PUT /api/v1/profiles/me` | Read or replace your profile |
| `GET /api/v1/opportunities` | List open postings (hides closed by default), with `opportunity_type`, `work_mode`, `search`, `startup_id`, `include_closed`, `limit`, `offset` |
| `GET /api/v1/opportunities/{id}` | One opportunity |
| `POST /api/v1/opportunities/{id}/analysis` | AI fit analysis (see below) |
| `GET /api/v1/recommendations` | Opportunities ranked for your profile |
| `GET /api/v1/startups`, `GET /api/v1/startups/{id}` | Startup directory, with `funding_stage`, `is_hiring`, `search` |
| `GET /api/v1/saved-opportunities` | Your saved opportunities |
| `PUT`, `DELETE /api/v1/saved-opportunities/{id}` | Save or unsave |
| `POST`, `GET /api/v1/applications` | Create or list your applications (`status` filter) |
| `GET`, `PATCH`, `DELETE /api/v1/applications/{id}` | One application |
| `GET /health` | Health check |

## Importing real postings

Real postings go in through CSV files. Atlas does not scrape websites.

1. Copy a template from `backend/data/templates/` (`opportunities_template.csv`, `startups_template.csv`) into `backend/data/` and fill it in with a spreadsheet. Files in `backend/data/` are ignored by Git, so your collection stays private. Only the templates are tracked.
2. Save as **CSV UTF-8** (in Excel, choose "CSV UTF-8").
3. Check the file first, without writing anything:

```powershell
uv run python -m scripts.import_data startups data/my-startups.csv --dry-run
```

4. If the report looks right, run it again without `--dry-run`. Import startups before opportunities. After an opportunities import, Atlas links each posting to the startup with the same name.

Rules for the columns:

- Required for opportunities: `title`, `company_name`, `opportunity_type` (`internship` or `job`), `application_url`.
- Required for startups: `name`, `website`.
- `work_mode` is `remote`, `hybrid` or `onsite`. `funding_stage` is `pre_seed`, `seed`, `series_a`, `series_b` or `later`.
- Dates are `YYYY-MM-DD`. `is_hiring` is `true` or `false`. Empty cells mean no value.
- Duplicates are skipped (same `application_url` for opportunities, same `website` for startups), so running a file twice is safe.
- Bad rows are reported by row number and skipped. The good rows still go in.

## Managing opportunities

Closed postings stay in the database so saved items, applications, and analyses keep working, but they are hidden from `GET /api/v1/opportunities` (unless `include_closed=true`) and from `GET /api/v1/recommendations` by default.

Use the server-side management CLI from `backend/` to inspect, close, reopen, edit, or safely delete postings:

```powershell
uv run python -m scripts.manage_opportunities list
uv run python -m scripts.manage_opportunities list --include-closed
uv run python -m scripts.manage_opportunities show 1
uv run python -m scripts.manage_opportunities close 1
uv run python -m scripts.manage_opportunities reopen 1
uv run python -m scripts.manage_opportunities update 1 --title "New Title" --work-mode hybrid
uv run python -m scripts.manage_opportunities delete 1
```

- Pass `""` to clear an optional field in `update` (for example `--location ""`).
- `delete` refuses if any saved opportunity, application, or analysis still references the posting.

## Recommendations

`GET /api/v1/recommendations` scores every opportunity against your profile from 0 to 100:

- 40 points if a target role matches the title (all words of the role must appear)
- 8 points for each of your skills found as a whole word in the title or description, up to 40
- 20 points if the work mode matches your preference (10 if the posting does not say)

Only opportunities that match at least one role or skill are returned, and each result lists why it matched. The matching is literal: "ML Engineer" does not match "Machine Learning". Closing that gap is what the AI analysis is for.

## AI fit analysis

`POST /api/v1/opportunities/{id}/analysis` asks a language model to explain how well your profile fits an opportunity: a summary, strengths, gaps, and tips for tailoring an application.

The model is behind `AIClient` (`app/services/ai_client.py`). When `AI_API_KEY` is set in `.env` (default provider: `gemini`, model: `gemini-3.8-flash`), `GeminiAIClient` calls the Gemini API; when no key is configured, it falls back to `UnavailableAIClient` (`503 AI analysis is not configured`). Responses are validated and cached by prompt fingerprint, with a limit of 20 successful new analyses per user per rolling 24 hours (failed provider requests do not count toward the limit).

**Privacy:** The prompt sent to the AI provider contains your target roles, skills, preferences, education, and the posting text. It never contains your name or email, and Atlas never logs API keys or prompts.

## Database migrations

```powershell
uv run alembic upgrade head
uv run alembic current
uv run alembic check
uv run alembic revision --autogenerate -m "describe the change"
```

SQLite cannot alter constraints on an existing table. For changes like that, edit the generated migration to use `op.batch_alter_table`, back up `atlas.db` first, and read every migration before applying it.

## Tests

```powershell
uv run pytest
```

The tests use an in-memory database and a fake AI client. They never touch `atlas.db` and never call a real AI service.

## Security

- Never commit `.env` or any real secret. It is already in `.gitignore`.
- Passwords are stored as Argon2 hashes, never in plain text.
- Each user can only see and change their own profile, saved opportunities, applications and analyses.