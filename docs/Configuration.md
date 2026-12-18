# Configuration

Every setting is an environment variable with a working default, so a local run needs none of them.
[`.env.example`](../.env.example) lists them all.

## Where settings are read from

| Service | Reads |
|---|---|
| Backend, local run | The shell, then `backend/.env` for anything the shell has not set (`backend/main.py` loads it with `override=False`) |
| Backend, Docker | The `environment:` block in `docker-compose.yml`, which takes values from a `.env` file next to it |
| Dashboard | `frontend/.env.local` at development time; for the Docker image, the `NEXT_PUBLIC_API_URL` build argument, because Next.js bakes `NEXT_PUBLIC_*` values in at build time |

## Backend

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | built-in development key | Signs sign-in tokens. Always set it outside local use. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `11520` (8 days) | Token lifetime |
| `ADMIN_BOOTSTRAP_USERNAME` | `admin` | Name of the built-in administrator |
| `ADMIN_BOOTSTRAP_PASSWORD` | `admin` | Password of the built-in administrator |
| `ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated origins allowed by CORS |
| `SQLALCHEMY_DATABASE_URL` (or `DATABASE_URL`) | `postgresql+asyncpg://postgres:postgres@localhost:5432/genesisweb` | Database for the platform tables. Generation does not need it; if it cannot connect, the API logs a warning and carries on. |
| `SQL_ECHO` | `0` | `1` logs every SQL statement |

## Planning with a model

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | empty | Turns on model planning for `/genesis/propose`. Without it, plans come from built-in blueprints. Also needed by AI code fill and model repair. |
| `OPENAI_BASE_URL` | empty (OpenAI) | Another OpenAI-compatible endpoint. The tests use it to point at a local stand-in. |
| `GENESIS_PLANNING_MODEL` | `gpt-4-turbo` | Model for planning |

## Build verification and repair

| Variable | Default | Purpose |
|---|---|---|
| `GENESIS_VERIFY_BUILD` | `1` | `0` skips verification; the manifest then says `UNVERIFIED` |
| `GENESIS_VERIFY_FRONTEND` | `0` | `1` also runs `npm install` and `npm run build` on each generated frontend. Thorough but slow (minutes per app, needs Node.js and network access). |
| `GENESIS_REPAIR_WITH_LLM` | `0` | `1` lets a model try to fix a failing build, up to two attempts. Needs the key. |
| `GENESIS_REPAIR_MODEL` | `gpt-4o-mini` | Model for repair |

## AI code fill

| Variable | Default | Purpose |
|---|---|---|
| `GENESIS_CODE_FILL` | `0` | `1` fills the placeholder pages and components of every generated app. The dashboard's plan review checkbox and `options.ai_code_fill` choose it for a single run instead. Needs the key. |
| `GENESIS_CODE_FILL_MODEL` | `gpt-4o-mini` | Model for code fill. One call per placeholder file, 12 at most per run. |

## Dashboard

| Variable | Default | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000/api/v1` | API base address used by the browser. Trailing slashes are removed. |

## Tests and CI

| Variable | Used by | Purpose |
|---|---|---|
| `GENESIS_E2E_USER`, `GENESIS_E2E_PASSWORD` | `frontend/e2e/workflow.spec.ts` | Account for the Playwright test (defaults to the `developer` account) |

CI and `scripts/quality_gate.py` set `OPENAI_API_KEY=""`, `GENESIS_REPAIR_WITH_LLM=0` and `GENESIS_CODE_FILL=0`, so they never make a paid call.

## Files and folders

| Path | Holds | Committed |
|---|---|---|
| `workspace/{project_id}/` | Generated app, spec, trace and artifacts | No |
| `dist/{project_id}/` | Deployment bundle and manifest | No |
| `backend/.env`, `.env`, `frontend/.env.local` | Local settings and secrets | No |
