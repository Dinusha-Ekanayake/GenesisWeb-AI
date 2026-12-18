# GenesisWeb AI: Platform API

The FastAPI service behind the dashboard. It signs users in, turns prompts into plans, runs the [Genesis Engine](../genesis_engine/README.md) to generate, verify and package apps, and serves projects, files, artifacts and live run events.

## Run it

From the repository root, with Python 3.11:

```bash
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cd backend
python -m uvicorn main:app --reload --port 8000
```

- Interactive API docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health
- Sign in as `developer` / `devpassword` (all built-in accounts are listed in [Security](../docs/Security.md#users-and-permissions)).

Always start it from `backend/` with `main:app`. The API finds `genesis_engine/` one folder up and writes generated projects to `../workspace/` and bundles to `../dist/`.

No setting is required. To change one, copy `../.env.example` to `backend/.env`; values already set in the shell win. Every setting is described in [Configuration](../docs/Configuration.md). PostgreSQL is optional: without it the server logs a warning at start-up and only the `/projects` database routes are unavailable.

## Layout

| Path | Contents |
|---|---|
| `main.py` | App entry point: loads `backend/.env`, CORS, the `/api/v1` router, `/health` |
| `app/api/auth_controller.py` | `POST /api/v1/auth/token` |
| `app/api/genesis_controller.py` | Every `/api/v1/genesis/...` route: propose, approve-and-generate, generate, validate, deploy, projects, files, artifacts, events |
| `app/services/compiler_service.py` | Runs the engine pipeline in a worker thread and records failures in the project's trace |
| `app/services/planning_service.py` | Prompt to plan, with a model when `OPENAI_API_KEY` is set and built-in blueprints otherwise |
| `app/services/filesystem_service.py` | Non-blocking file reads and writes |
| `app/security/` | JWT tokens, the built-in users and their permissions, path validation |
| `app/core/` | Settings and the error types mapped to HTTP status codes |
| `app/db/`, `app/models/`, `app/schemas/`, `app/crud/` | SQLAlchemy layer used by the database tables |
| `tests/` | Pytest suite |

`app/agents/`, `app/api/endpoints/` and `app/core/workspace.py` are earlier experiments and are not mounted.

## Endpoints at a glance

All routes are under `/api/v1` and need a bearer token, except sign-in and the event stream, which takes the token as a query parameter.

| Route | Permission | Purpose |
|---|---|---|
| `POST /auth/token` | none | Sign in, returns a JWT |
| `POST /genesis/propose` | compile | Plan an app from a prompt |
| `POST /genesis/approve-and-generate` | compile | Generate, verify and package an approved plan |
| `POST /genesis/generate` | compile | Compile a full specification |
| `POST /genesis/plan` | compile | Plan and run the rules, return the full planning report |
| `POST /genesis/validate` | validate | Plan and run the rules, return the integrity score |
| `POST /genesis/deploy/{id}` | deploy | Package an existing workspace |
| `GET /genesis/projects` and `/projects/{id}/...` | read_workspace | Projects, status, graphs, files, manifest, verification |
| `GET /genesis/projects/{id}/artifacts/{name}` | download_artifacts | Download an artifact or the bundle |
| `GET /genesis/events` | read_workspace | Live run events (server-sent events) |

Request and response bodies, error codes and `curl` examples are in the [API reference](../docs/API.md).

## Tests

```bash
pip install -r backend/requirements-dev.txt
cd backend && python -m pytest -q
```

The tests use an in-memory SQLite database and temporary workspaces, and never call a paid model.

## Docker

`backend/Dockerfile` is built from the repository root (it copies `genesis_engine/` too) and is started by the root `docker-compose.yml`. See [Deployment](../docs/Deployment.md).
