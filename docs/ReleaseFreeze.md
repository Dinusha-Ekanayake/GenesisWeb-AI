# Release Notes and Freeze: v1.0

This document records what is stable in GenesisWeb AI 1.0, the versions it is built and tested with, and its known limits. Use it with the [Release checklist](ReleaseChecklist.md) when cutting a release.

## Version

| Item | Value |
|---|---|
| Version | 1.0.0 (platform API and dashboard) |
| Milestone | 43 (documentation); the full history is in [MILESTONES.md](project/MILESTONES.md) |
| Suggested tag | `v1.0.0` on the `main` commit that passes the checklist |

## Stable parts

These parts are stable. Changing their shape is a breaking change that needs a new major version.

- **Repository layout:** `genesis_engine/` (compiler), `backend/` (platform API), `frontend/` (dashboard), `scripts/` (quality checks and benchmarks), `docs/`.
- **Platform API:** every route under `/api/v1`, as listed in the [API reference](API.md), and the response envelope. New fields may be added to responses; existing fields keep their names and types.
- **Specification format:** `ProjectSpecification` and `ProposedApplicationPlan` in `genesis_engine/models/`. New optional fields may be added.
- **Pipeline order:** planning, rule validation, generation, optional code fill, build verification, optional repair, packaging. See [Architecture](Architecture.md#the-genesis-engine-pipeline).
- **Bundle and manifest:** `dist/{project_id}/deployment_bundle.zip` and `deployment_manifest.json` with `workspace_hash`, `deployment_hash`, `graph_hashes`, `build_status` and `plugin_versions`.
- **Determinism:** the same specification gives byte-identical files and bundle (AI code fill and model repair excepted, both off by default).

## Tested versions

| Component | Version |
|---|---|
| Python | 3.11 (CI) |
| Node.js | 20 (CI) |
| FastAPI | 0.110.0 |
| Pydantic | 2.6.4 |
| SQLAlchemy | 2.0.29 |
| OpenAI Python client | 1.14.2 |
| Next.js | 14.1 |
| React | 18.2 |
| @xyflow/react | 12 |
| PostgreSQL | 15 (optional, Docker Compose) |

Exact Python versions are pinned in `backend/requirements.txt`; the dashboard's are locked in `frontend/package-lock.json`.

## Generated apps

Each generated app contains a FastAPI backend (SQLAlchemy on SQLite by default, CRUD routes per entity, a pytest suite), a Next.js frontend (pages, list and create screens per entity, an API client), a README, `.env.example` files, Dockerfiles and a `docker-compose.yml`. Every app is compiled and tested before it is packaged, and the result is recorded in its manifest.

## Known limits

- **Accounts:** the platform has three built-in accounts (`admin`, `developer`, `viewer`) defined in code. There is no sign-up, password change or user database.
- **Run history:** each project keeps only its latest run. Compiling again replaces the workspace and bundle.
- **Single process:** live events travel through an in-memory queue, so run the backend as one worker process. Several workers would each see only their own events.
- **Projects database API:** the `/projects` database routes need PostgreSQL; everything else works from the file system.
- **Generated apps:** no sign-in, no relations between entities, and generated UI components are created as files but not placed on pages.
- **AI code fill:** writes only placeholder pages and components, one model call per file and 12 at most per run.
- **Team screen:** a placeholder; there is no team or membership API.

## Not included in 1.0

- Multi-user collaboration and organisation accounts.
- Run history with more than one run per project.
- Pushing generated apps to Git hosting or cloud platforms.
- Generators for stacks other than FastAPI and Next.js.
