# GenesisWeb AI

GenesisWeb AI turns a plain-language description of a web app into a working,
tested full-stack project: a FastAPI backend and a Next.js frontend, packaged
as a deployment bundle.

The core is the **Genesis Engine**, a deterministic compiler. The same approved
plan always produces the same files, and every build is checked before it is
packaged.

```
prompt ──▶ proposed plan ──▶ you review and edit ──▶ generate ──▶ verify ──▶ package
            (LLM or built-in       (dashboard)          (plugins)    (pytest,      (zip +
             blueprints)                                              tsx, npm)     manifest)
```

## What it generates

For each approved plan the engine writes a project with:

- **Backend:** FastAPI with SQLAlchemy models, CRUD routers for every data entity, CORS, settings from environment variables and a generated pytest suite.
- **Frontend:** Next.js pages with navigation, plus list and create pages wired to the backend API for each entity.
- **Project files:** README, `.env.example`, Dockerfiles and `docker-compose.yml`.
- **Artifacts:** planning report, dependency graphs, build verification report and a deployment bundle with a SHA-256 manifest.

Before packaging, the engine compiles the backend, runs the generated tests and
checks the frontend sources. The manifest records the result as `SUCCESS`,
`FAILED` or `UNVERIFIED`. See [docs/GeneratedAppBenchmark.md](docs/GeneratedAppBenchmark.md)
for measured results.

## Repository layout

| Path | What it is |
|---|---|
| `genesis_engine/` | The compiler: planning graphs, rule engine, code generation plugins, build verification, packaging |
| `backend/` | Platform API (FastAPI): sign-in, prompt planning, approve-and-generate, project and artifact endpoints |
| `frontend/` | Platform dashboard (Next.js): compiler workspace, plan review, runs, artifacts |
| `scripts/` | End-to-end validation scripts (`validate_m*.py`), benchmark and smoke tests |
| `docs/` | Architecture, API, security, testing and benchmark reports; `docs/project/` holds the milestone history, decision log and development log |
| `workspace/` | Generated projects (created at run time, not committed) |

## Quick start

### Requirements

- Python 3.11
- Node.js 20
- PostgreSQL 15 is optional. Only the `/projects` database API uses it; generation works without it.

### 1. Backend

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cd backend
python -m uvicorn main:app --port 8000
```

The API docs are at http://127.0.0.1:8000/docs.

### 2. Dashboard

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000 and sign in. The built-in local accounts are:

| User | Password | Can |
|---|---|---|
| `developer` | `devpassword` | plan, generate, deploy, download |
| `viewer` | `viewpassword` | read projects and download artifacts |
| `admin` | value of `ADMIN_BOOTSTRAP_PASSWORD` (default `admin`) | everything |

These accounts are for local use only. Set `SECRET_KEY` and
`ADMIN_BOOTSTRAP_PASSWORD` before exposing the API anywhere.

### 3. Generate an app

In the dashboard, open **Compiler** and choose **Or start from a prompt and review the plan first**. Describe the app,
review and edit the proposed pages, components and data entities, then
approve. The run page shows the build status and the verification checks, and
links to the planning report, architecture graphs, workspace files and the
artifacts page, where you can download the bundle.

From the command line:

```bash
python scripts/smoke_test_genesis.py --generate
```

### Docker

```bash
cp .env.example .env
docker compose up --build
```

This starts Postgres, the backend on port 8000 and the dashboard on port 3000.
Generated projects are kept in the `genesis_workspace` volume.

## Configuration

All settings are environment variables; see [.env.example](.env.example).
The ones you are most likely to change:

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | empty | Optional. Read from the shell or `backend/.env`. When set, each prompt proposal makes one model call for planning; without it, planning uses built-in blueprints. AI code fill and model repair also need it. |
| `GENESIS_VERIFY_BUILD` | `1` | Set `0` to skip build verification. |
| `GENESIS_VERIFY_FRONTEND` | `0` | Set `1` to also run `npm install` and `npm run build` on generated frontends. |
| `GENESIS_REPAIR_WITH_LLM` | `0` | Set `1` (with an API key) to let a model try to fix a failing build. |
| `GENESIS_CODE_FILL` | `0` | Set `1` (with an API key) to let a model write the placeholder pages and components of every generated app. The dashboard has a per-run checkbox instead. |
| `GENESIS_CODE_FILL_MODEL` | `gpt-4o-mini` | Model used for AI code fill. |
| `SQLALCHEMY_DATABASE_URL` | local Postgres | Database for the projects API. |
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000/api/v1` | API address used by the dashboard. |

Calls to a language model cost money on your provider account, so every
model-based feature is off unless you turn it on.

## Tests

Run every check CI runs, in the same order, offline (no paid API calls):

```bash
python scripts/quality_gate.py
```

Or run the parts on their own:

```bash
# Engine unit tests
python -m pytest -q genesis_engine/tests

# Platform backend tests
pip install -r backend/requirements-dev.txt
cd backend && python -m pytest -q

# Dashboard API calls match real backend routes
python scripts/verify_contracts.py

# Dashboard
cd frontend && npm run lint && npm run typecheck && npx vitest run && npm run build

# End-to-end checks (start the backend first)
python scripts/validate_m38.py

# AI code fill against a local stand-in for OpenAI (starts its own backend, no paid calls)
python scripts/validate_m41.py
python scripts/benchmark_genesis.py --frontend-build
```

GitHub Actions runs the engine and backend tests, the contract check, the
end-to-end generation and AI code fill checks, and the dashboard lint,
typecheck, unit tests and production build on every pull request.

## Documentation

- [Architecture](docs/Architecture.md)
- [API reference](docs/API.md)
- [Developer guide](docs/DeveloperGuide.md)
- [Testing guide](docs/TestingGuide.md)
- [Security](docs/Security.md)
- [Generated app benchmark](docs/GeneratedAppBenchmark.md)
- [Milestone history](docs/project/MILESTONES.md)

## Known limits

- Generated apps do not include sign-in, and entities have no relations between them yet.
- Generated UI components are created as files but not yet placed on pages.
- AI code fill writes only the placeholder pages and components, one model call per file (12 at most per run). Entity pages, the API and the tests stay deterministic.
