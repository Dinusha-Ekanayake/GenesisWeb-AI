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

## Features

- **Prompt to plan:** describe an app in plain language and get an editable plan of pages, components and data entities, from a language model or, with no API key, from built-in blueprints.
- **Plan review:** change anything in the plan before a single file is written; nothing is generated until you approve it.
- **Deterministic compiler:** six planning graphs, rule checks with an integrity score, and generators that give byte-identical output for the same plan.
- **Verified builds:** every generated app is compiled and its own test suite run before it is packaged.
- **Optional AI code fill:** a model can write the placeholder pages and components, with unsafe code rejected and an automatic roll-back if the build breaks.
- **Dashboard:** live run status, planning reports, interactive architecture graphs, a file browser, artifact downloads, notifications and a command palette.
- **Secure API:** JWT sign-in with role-based permissions and path validation on every file access.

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
approve. The result shows the build status and the verification checks, and
the run's pages link to the planning report, architecture graphs, workspace
files and the artifacts page, where you can download the bundle. The
[Dashboard guide](docs/DashboardGuide.md) covers every screen.

Through the API (with the backend running):

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/v1/auth/token \
  -d "username=developer&password=devpassword" | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

curl -s -X POST http://127.0.0.1:8000/api/v1/genesis/propose \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"prompt": "A small CRM to track customers and deals"}'
```

Send the returned plan (`data.plan`), edited if you like, to `POST /genesis/approve-and-generate` with
`"approval": {"approved": true}`. Every route is described in the
[API reference](docs/API.md).

Without the API, from the repository root:

```bash
python -m genesis_engine.cli.main run path/to/spec.json
```

See the [Genesis Engine README](genesis_engine/README.md) for the
specification format and for calling the engine from Python.

### Docker

```bash
cp .env.example .env
docker compose up --build
```

This starts Postgres, the backend on port 8000 and the dashboard on port 3000.
Generated projects are kept in the `genesis_workspace` volume and their
bundles in `genesis_dist`. Production advice (HTTPS, proxies, backups) is in
[Deployment](docs/Deployment.md).

## Configuration

All settings are environment variables; see [.env.example](.env.example) and
the full list in [Configuration](docs/Configuration.md). The ones you are most
likely to change:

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

Run the main checks in the order CI runs them, offline (no paid API calls):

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

# Two compiles of one spec give identical files and bundle
python scripts/test_determinism.py

# Dashboard
cd frontend && npm run lint && npm run typecheck && npx vitest run && npm run build

# End-to-end checks (start the backend first)
python scripts/validate_m38.py

# AI code fill against a local stand-in for OpenAI (starts its own backend, no paid calls)
python scripts/validate_m41.py

# Generated app benchmark, including a production build of each frontend (slow)
python scripts/benchmark_genesis.py --frontend-build
```

GitHub Actions runs the engine and backend tests, the contract and
determinism checks, the end-to-end generation and AI code fill checks, and the
dashboard lint, typecheck, unit tests and production build, and the Playwright
browser test of the dashboard, on every pull request. The [Testing guide](docs/TestingGuide.md) describes each suite.

## Documentation

| Guide | What it covers |
|---|---|
| [Architecture](docs/Architecture.md) | How the engine, API and dashboard fit together; every pipeline stage |
| [Dashboard guide](docs/DashboardGuide.md) | Every screen, the plan review, run pages, notifications and shortcuts |
| [API reference](docs/API.md) | Every route, request and response, error codes, `curl` examples |
| [Configuration](docs/Configuration.md) | Every environment variable and its default |
| [Deployment](docs/Deployment.md) | Docker Compose, running without Docker, production checklist, running a generated app |
| [Security](docs/Security.md) | Sign-in, permissions, file access, paid model calls, hardening |
| [Developer guide](docs/DeveloperGuide.md) | Setup, code layout, adding rules and generators, conventions |
| [Testing guide](docs/TestingGuide.md) | Test suites, quality gate, CI, writing tests |
| [Troubleshooting](docs/Troubleshooting.md) | Common problems and their fixes |
| [Benchmarks](docs/BenchmarkReport.md), [generated app benchmark](docs/GeneratedAppBenchmark.md) | Measured compile times and generated app results |
| [Release notes](docs/ReleaseFreeze.md), [release checklist](docs/ReleaseChecklist.md) | What is stable in 1.0, known limits, how to cut a release |
| [Milestone history](docs/project/MILESTONES.md) | How the project was built, milestone by milestone |

Each part also has its own README: [backend](backend/README.md),
[frontend](frontend/README.md) and [genesis_engine](genesis_engine/README.md).

## Known limits

- Generated apps do not include sign-in, and entities have no relations between them yet.
- Generated UI components are created as files but not yet placed on pages.
- AI code fill writes only the placeholder pages and components, one model call per file (12 at most per run). Entity pages, the API and the tests stay deterministic.
- Each project keeps only its latest run, and the platform has three built-in accounts rather than a user database.

The full list is in the [release notes](docs/ReleaseFreeze.md#known-limits). If
something does not work, see [Troubleshooting](docs/Troubleshooting.md).
