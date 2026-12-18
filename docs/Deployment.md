# Deployment

GenesisWeb AI runs as two services, the Platform API and the dashboard, plus an optional
PostgreSQL database. This page covers running them with Docker Compose, running them
without Docker, and deploying an app that GenesisWeb AI generated.

## Docker Compose

```bash
cp .env.example .env        # then set SECRET_KEY and ADMIN_BOOTSTRAP_PASSWORD at least
docker compose up --build -d
docker compose ps
```

| Service | Image | Port | Notes |
|---|---|---|---|
| `db` | `postgres:15-alpine` | 5432 | Health-checked; the backend waits for it |
| `backend` | built from `backend/Dockerfile` (repository root as context) | 8000 | Python 3.11, includes Node.js and npm so it can verify generated frontends |
| `frontend` | built from `frontend/Dockerfile` | 3000 | Next.js standalone output on Node 20 |

Volumes:

| Volume | Mounted at | Holds |
|---|---|---|
| `postgres_data` | `/var/lib/postgresql/data` | Platform database |
| `genesis_workspace` | `/app/workspace` | Generated apps, specs, traces and artifacts |
| `genesis_dist` | `/app/dist` | Deployment bundles |

The dashboard image is built with `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1`, the address a browser on the same machine uses. To serve it from another host, change the `args` value in `docker-compose.yml` and rebuild the frontend image, because Next.js fixes this value at build time.

Check the API is up:

```bash
curl http://localhost:8000/health     # {"status":"ok"}
```

Stop with `docker compose down`. Add `-v` only if you also want to delete the database, generated apps and bundles.

## Without Docker

Backend:

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
```

Keep one worker. The live event stream and the per-project compile lock live in the process, so several workers would each see only their own events.

Dashboard:

```bash
cd frontend
npm ci
NEXT_PUBLIC_API_URL=https://api.example.com/api/v1 npm run build
npm run start            # port 3000
```

The backend must run from `backend/` with the repository root one level up, because it imports `genesis_engine` from there and writes `workspace/` and `dist/` next to it.

## Production checklist

- Set `SECRET_KEY`, `ADMIN_BOOTSTRAP_PASSWORD` and `ALLOWED_ORIGINS` (see [Security.md](Security.md)).
- Put both services behind HTTPS. A reverse proxy such as nginx or Caddy can serve the dashboard at `/` and the API at `/api/`.
- Turn off response buffering for `/api/v1/genesis/events` in the proxy (for nginx, `proxy_buffering off;`) and allow long-lived connections, or the live updates will arrive late.
- Allow request bodies of at least a few hundred kilobytes for large plans.
- Back up the `genesis_workspace` and `genesis_dist` volumes if generated apps must be kept.
- Leave `GENESIS_VERIFY_FRONTEND=0` unless the backend has network access to the npm registry and time to spare; each check runs a full `npm install` and `npm run build`.
- Only set `OPENAI_API_KEY` and the model feature switches if you accept the provider charges.

## Deploying a generated app

Every run produces `dist/{project_id}/deployment_bundle.zip`, which the dashboard's Artifacts page downloads. Inside it:

```
README.md                 what the app contains and how to run it
docker-compose.yml        backend on port 8010, frontend on port 3000
Dockerfile.backend        FastAPI image
Dockerfile.frontend       Next.js image
backend/                  FastAPI app, SQLAlchemy models, routers, pytest suite, .env.example
frontend/                 Next.js app, API client, pages and components, .env.example
spec.json                 the specification the app was built from
```

Run it with Docker:

```bash
unzip deployment_bundle.zip -d my_app && cd my_app
docker compose up --build        # API on http://localhost:8010, UI on http://localhost:3000
```

or without Docker, in two terminals:

```bash
cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8010
cd frontend && cp .env.example .env.local && npm install && npm run dev
```

The generated backend uses SQLite (`sqlite:///./genesis_app.db`) unless `DATABASE_URL` is set, so it runs with no database server. Its tests run with `cd backend && pip install -r requirements-dev.txt && pytest`.

`deployment_manifest.json` beside the bundle records the workspace and bundle hashes, the build verification status (`SUCCESS`, `FAILED` or `UNVERIFIED`) and the plugin versions, so you can check that a bundle is the one that was verified.
