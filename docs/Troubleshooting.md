# Troubleshooting

Common problems when running GenesisWeb AI locally or in Docker, what causes them and how to fix them. Each entry names the symptom you see first.

For settings mentioned below, see [Configuration](Configuration.md). For the API's error format, see [API reference](API.md#response-envelope).

## Starting the backend

### `ModuleNotFoundError: No module named 'app'` or `'genesis_engine'`

Start the backend from the `backend/` folder, with the entry point `main:app`:

```bash
cd backend
python -m uvicorn main:app --port 8000
```

The platform API imports its own modules as `app.*` and finds `genesis_engine` one folder up, so both need `backend/` as the working folder. Starting uvicorn from another folder, or as `uvicorn app.main:app`, fails because there is no `app/main.py`. (Generated apps are different: they do use `uvicorn app.main:app`.)

### "Could not connect to PostgreSQL database during startup"

This warning is harmless when you only use the Genesis pipeline. The database backs the optional `/projects` database API; planning, generation, runs, artifacts and events all work from the file system. To silence it, start Postgres (`docker compose up db`) or point `SQLALCHEMY_DATABASE_URL` at a running database.

### `Address already in use` on port 8000 or 3000

Another process holds the port. Stop it, or pick another port:

```bash
python -m uvicorn main:app --port 8001
```

If you move the backend, set `NEXT_PUBLIC_API_URL=http://127.0.0.1:8001/api/v1` in `frontend/.env.local` and restart the dashboard.

## Signing in and permissions

### 401 `UNAUTHORIZED` after it worked earlier

Tokens last eight days by default (`ACCESS_TOKEN_EXPIRE_MINUTES`). A token also stops working when `SECRET_KEY` changes, for example after a restart with a different `.env`. Sign in again.

### 403 `FORBIDDEN`

The signed-in user lacks the permission that route needs. `viewer` can read and download but cannot plan, generate or deploy. Sign in as `developer`. The permission per route is listed in [Security](Security.md#users-and-permissions).

### The `admin` password does not work

The admin password comes from `ADMIN_BOOTSTRAP_PASSWORD` when the backend starts (default `admin`). Check the value in your shell, `backend/.env` or the Docker `.env`, then restart the backend.

## Dashboard

### The dashboard says "Cannot reach the backend", or the browser blocks requests (CORS)

1. Check that the backend is running: `curl http://127.0.0.1:8000/health` should return `{"status":"ok"}`.
2. Check `NEXT_PUBLIC_API_URL`. It must include `/api/v1`. Next.js reads it when the dev server starts or the image is built, so restart `npm run dev` or rebuild the image after changing it.
3. If the dashboard runs on another origin than `http://localhost:3000` or `http://127.0.0.1:3000`, add that origin to `ALLOWED_ORIGINS` (comma-separated) and restart the backend.

### Live status never updates

The run status comes from the server-sent events stream at `/genesis/events`. Behind nginx or another proxy, turn off response buffering for that path (`proxy_buffering off;`) and allow long-lived connections, as described in [Deployment](Deployment.md#production-checklist). The stream sends a heartbeat every 20 seconds, so a proxy timeout above that is enough.

### `npm ci` fails

The dashboard needs Node.js 20. Check with `node --version`. Delete `node_modules` and run `npm ci` again after switching versions.

## Planning and generation

### Proposals look generic

Without `OPENAI_API_KEY`, the planner chooses one of the built-in blueprints (CRM, portfolio, booking platform, task management, blog, e-commerce, learning platform, SaaS dashboard, or a general web app) from keywords in your prompt. The response's `generation_method` field says `deterministic_fallback` when this happened. Edit the plan in the review screen, or set a key to let a model plan from your full description.

### 400 "approval.approved must be true"

Approve-and-generate only runs on an approved plan. The dashboard sends the approval when you press **Approve and generate**; API clients must send `"approval": {"approved": true}`.

### 422 `VALIDATION_ERROR` on generate or approve

The plan or specification failed validation, and the message names the field. Common causes: an empty app name, a plan with no pages, or a frontend or backend framework other than Next.js and FastAPI. Repeated page, entity or component names are not an error; the engine keeps the first of each.

### 403 "Invalid project ID format"

Project ids may contain only letters, numbers, `-` and `_`, because the id becomes a folder name. Rename the project in the plan review.

### 500 "Could not acquire lock"

Each project has a `.compiler_lock` file while a run is in progress, so two runs cannot write the same workspace. Wait for the first run to finish and try again. A lock left behind by a process that has exited is removed automatically on the next run.

### Build status `FAILED`

Verification found a problem in the generated code. Open the run's overview in the dashboard, or `workspace/{project_id}/artifacts/build_verification.json`, to see which check failed (`backend_compile`, `backend_tests`, `frontend_syntax` or `frontend_build`) and its output. With `GENESIS_REPAIR_WITH_LLM=1` and a key, the engine tries up to two repairs before packaging.

### Build status `UNVERIFIED`

No check ran, usually because verification was turned off with `GENESIS_VERIFY_BUILD=0`. The bundle is still produced.

A related case: the overview shows `SUCCESS` but `backend_tests` as `SKIPPED`. The generated tests need `fastapi`, `sqlalchemy`, `pydantic`, `pytest` and `httpx` in the Python environment that runs the backend; the check's detail names the missing ones. All of them are in `backend/requirements.txt`, so install that file into the environment that runs the backend.

### Generation is slow

`GENESIS_VERIFY_FRONTEND=1` runs `npm install` and `npm run build` on every generated frontend, which takes minutes. Leave it at `0` for day-to-day use; the frontend syntax check still runs.

### AI code fill changed nothing

Code fill needs `OPENAI_API_KEY` on the server, and either the plan-review checkbox or `GENESIS_CODE_FILL=1`. The run's code fill summary (also saved as `artifacts/code_fill.json`) gives the outcome: `skipped` means no key was available, `partial` lists the rejected files and why (unsafe or invalid code), `rolled_back` means the filled code broke the build and the placeholders were put back, and `no_targets` means the app had no placeholder pages or components.

## Files and artifacts

### 404 when downloading the bundle

The bundle exists only after a successful compile of that project. Run generation first. The backend looks for `dist/{project_id}/deployment_bundle.zip` and then the older `workspace/{project_id}/exports/` location.

### 403 when opening a workspace file

The file browser refuses hidden and build folders such as `.env`, `.git`, `.compiler_lock`, `node_modules` and `.next`, and any path that leaves the project folder. This is intended.

### 415 when previewing a file

The preview shows text files up to 2 MB. Binary files and larger files are refused; download the bundle to get them.

## Docker

### The dashboard container cannot reach the API

The dashboard runs in the browser, so `NEXT_PUBLIC_API_URL` must be an address the browser can reach (`http://localhost:8000/api/v1` on the same machine), not the internal `http://backend:8000`. Change the build argument and rebuild with `docker compose build frontend`.

### Generated projects disappeared

They are kept in the `genesis_workspace` and `genesis_dist` volumes. `docker compose down -v` deletes the volumes and everything in them; use `docker compose down` without `-v` to keep them.

## Tests

### Tests try to call OpenAI

They should not. The test suites mock the model, and `scripts/quality_gate.py` forces `OPENAI_API_KEY` to empty. If you run pytest by hand with a key in your shell, unset it first: `OPENAI_API_KEY= python -m pytest -q`.

### `validate_m*.py` scripts fail to connect

Most of them expect a running backend on port 8000. `validate_m41.py` starts its own backend on another port and a local stand-in for the model API. See the [Testing guide](TestingGuide.md).
