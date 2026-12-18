# Architecture

GenesisWeb AI has three parts that run as two services:

| Part | Folder | Runs as | Role |
|---|---|---|---|
| Genesis Engine | `genesis_engine/` | Python library inside the backend (or the CLI) | Turns a specification into graphs, validates them, generates code, verifies the build and packages it |
| Platform API | `backend/` | FastAPI service on port 8000 | Sign-in, prompt planning, approval-gated generation, project and artifact reads, live events |
| Dashboard | `frontend/` | Next.js app on port 3000 | Compiler workspace, plan review, projects, runs, telemetry, notifications |

```
 Browser ──HTTP/SSE──▶ Platform API (FastAPI) ──calls──▶ Genesis Engine
   ▲                        │                              │
   │                        ├── PlanningService (optional   ├── workspace/{id}/   generated app, spec, trace, artifacts
   │                        │   OpenAI planning call)       └── dist/{id}/        deployment bundle + manifest
   └──── Dashboard ◀────────┘
```

## Request flow: from prompt to bundle

1. **Propose.** `POST /genesis/propose` sends the prompt to `PlanningService`. With `OPENAI_API_KEY` set it makes one structured model call; without a key it picks a built-in blueprint by app type (CRM, portfolio, booking, task management, blog, e-commerce, LMS, SaaS dashboard, general web app). Nothing is written to disk.
2. **Review.** The dashboard shows the proposed pages, components, entities and fields. The user edits and approves.
3. **Approve and generate.** `POST /genesis/approve-and-generate` checks the approval, validates the plan, rejects unsupported stacks (only Next.js and FastAPI are generated), merges repeated names, converts the plan into a `ProjectSpecification` and runs the pipeline.
4. **Pipeline.** `ExecutionOrchestrator.run_full_pipeline` (below) produces the app, verifies it and packages it.
5. **Read.** The dashboard reads status, telemetry, graphs, files and artifacts through the project endpoints and listens to `GET /genesis/events` for live updates.

## The Genesis Engine pipeline

`genesis_engine/core/orchestrator.py` runs each stage in a fixed order under a per-project file lock (`.compiler_lock`), so two runs on one project never overlap.

| Stage | Code | Output |
|---|---|---|
| 1. Planning | `core/planning_engine.py`, `pipeline/planners/*` | Six graphs: feature, page, component, API, database, dependency; an intermediate representation; architecture decisions |
| 2. Rule validation | `rules/registry.py`, `rules/standards/*` | Planning report with integrity score, rule traces, coverage and failed rules |
| 3. Generation | `core/generation_engine.py`, `plugins/implementations/*` | Files in `workspace/{id}/` from the FastAPI, Next.js and project docs plugins |
| 4. AI code fill (optional) | `codefill/*` | Model-written placeholder pages and components, each checked before it is written |
| 5. Build verification | `verification/build_verifier.py` | `backend_compile`, `backend_tests`, `frontend_syntax` and, if enabled, `frontend_build` checks |
| 6. Repair (optional) | `verification/repair.py` | Up to two model attempts to fix a failing build, rolled back if they do not help |
| 7. Packaging | `deployment/build_orchestrator.py`, `deployment/packager.py` | `dist/{id}/deployment_bundle.zip` and `deployment_manifest.json` with SHA-256 hashes |
| 8. Artifacts | `core/orchestrator.py` | `workspace/{id}/artifacts/*.json` for the API and dashboard |

### Rules

The rule engine runs every registered rule against the graphs. A rule with severity `ERROR` fails validation.

| Rule | Checks |
|---|---|
| `API.001.SecureMutations` | POST, PUT and DELETE endpoints require authentication |
| `CG.001.ApiToDatabaseMapping` | Every endpoint's target entity exists as a database table |
| `CG.002.OrphanPage` | Every page belongs to at least one feature |
| `DB.001.PrimaryKeyRequired` | Every table defines a primary key |

### Generation plugins

| Plugin | Writes |
|---|---|
| `FastApiPlugin` | `backend/app/` (settings, database, models, schemas, one router per entity, CORS), `backend/tests/`, requirements |
| `NextJsPlugin` | `frontend/app/` pages (entity list/create/edit/delete pages and static pages), `frontend/components/`, `frontend/lib/api.ts` and `types.ts`, Tailwind and Next.js config |
| `ProjectDocsPlugin` | `README.md`, `.env.example` files, Dockerfiles and `docker-compose.yml` for the generated app |

Generated Python is checked by `plugins/validators/python_validator.py` and TSX by `tsx_validator.py` before it is written.

### Determinism

The same specification always produces the same files, the same workspace hash and a byte-identical bundle. Plugins never use unseeded randomness or the current time in file content; the zip uses a fixed timestamp, sorted entries and LF line endings, and leaves out the run records (`.compiler_lock` and `execution_trace.json`). `scripts/test_determinism.py`, which CI runs, compiles one spec twice in empty folders and compares every file and both hashes. AI code fill and model repair are the only steps that can change output between runs, and both are off by default.

### Tamper detection

The planning report stores the workspace hash taken right after generation and verification. Packaging re-hashes the workspace and refuses to build a bundle if it changed (`CompilerTamperError`, HTTP 400). Artifacts are written after packaging so they do not affect the hash.

## What a run leaves on disk

```
workspace/{project_id}/
├── spec.json                     the specification that was compiled
├── execution_trace.json          every telemetry event for the project
├── backend/  frontend/           the generated app
├── README.md  docker-compose.yml  Dockerfile.backend  Dockerfile.frontend
└── artifacts/
    ├── planning_report.json      rule results, integrity score, workspace hash, build verification, code fill
    ├── architecture_graphs.json  all six graphs in one file
    ├── {feature,page,component,api,database,dependency}_graph.json
    ├── build_verification.json   check results
    ├── code_fill.json            only when AI code fill ran
    ├── approved_plan.json        only for approve-and-generate runs
    └── deployment_manifest.json  hashes and plugin versions
dist/{project_id}/
├── deployment_bundle.zip         the downloadable app
└── deployment_manifest.json
```

## Platform API

`backend/main.py` creates the FastAPI app, loads `backend/.env` without overriding the shell, sets CORS from `ALLOWED_ORIGINS` and mounts the routes under `/api/v1`.

| Module | Role |
|---|---|
| `app/api/auth_controller.py` | `POST /auth/token`, password check and JWT issue |
| `app/api/genesis_controller.py` | All `/genesis/*` routes; maps engine errors to HTTP codes |
| `app/services/compiler_service.py` | Runs the synchronous engine in a worker thread and records failed runs |
| `app/services/planning_service.py` | Prompt to plan, with model or blueprint fallback |
| `app/services/filesystem_service.py` | Async wrappers over file reads and writes |
| `app/security/` | JWT, permission checks, path validation, the built-in user list |

The engine is synchronous by design. Controllers never call it directly: `CompilerService` runs it with `asyncio.to_thread`, so one long compile does not block other requests.

Two parts of `backend/app` are present but not mounted in the running API: the database-backed `/projects` CRUD endpoints (`app/api/endpoints/projects.py`) and the LangGraph agent workflow (`app/agents/`). The PostgreSQL tables are still created on start-up when a database is reachable; generation never needs them.

## Live events

`genesis_engine/telemetry/execution_trace.py` appends every event to `execution_trace.json` and publishes it on `TelemetryEventBus`, an in-process publish and subscribe queue. `GET /genesis/events?project_id=...&token=...` streams those events as Server-Sent Events, with a heartbeat every 20 seconds. `project_id=*` subscribes to every project; the dashboard's Notification Center uses that to announce finished and failed compiles. Because the bus is in memory, events reach only clients connected to the same backend process.

## Dashboard

The dashboard is a Next.js 14 App Router app with React Query for data, Tailwind for styling, React Flow (`@xyflow/react`) for graphs and Monaco for file previews.

| Folder | Contents |
|---|---|
| `src/app/(app)/` | The main screens: projects, runs and run pages, compiler and prompt planner, telemetry, search, settings, team |
| `src/app/dashboard/` | The project control plane screens, the API client (`lib/genesis-api.ts`), data hooks (`lib/hooks.ts`) and shared types |
| `src/lib/genesis/` | Adapters that turn backend project records into run view models (see [FrontendAdapterDesign.md](FrontendAdapterDesign.md)) |
| `src/components/` | Layout shell, command palette, run views, compiler workspace and plan review, notifications, UI primitives |

Every API call goes through `fetchWrapper`, which adds the bearer token, unwraps the `{ success, data }` envelope, and on a 401 clears the token and returns to `/login`. Protected downloads are fetched with the token and saved from a blob. `scripts/verify_contracts.py` checks that every path the dashboard calls exists in the backend's OpenAPI schema.

## Design references

The product and design specifications this implementation follows are kept at the repository root:

- `genesis_product_architecture.md`: product architecture
- `genesis_engine_design_spec.md`: engine design
- `genesis_complete_specification.md`: complete UI and product specification

`docs/project/SPEC_AUTHORITY.md` explains which document wins when they disagree, and `docs/project/MILESTONES.md` records what was built in each milestone.
