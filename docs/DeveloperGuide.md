# Developer Guide

How to set up GenesisWeb AI for development, how the code is organised, and how to extend the engine with new rules and generators. For the overall design, read [Architecture](Architecture.md) first.

## Requirements

| Tool | Version | Used for |
|---|---|---|
| Python | 3.11 | Genesis Engine, platform API, scripts |
| Node.js | 20 | Dashboard and the generated frontends |
| Git | any recent | Version control |
| Docker | optional | Running the full stack with Postgres |
| PostgreSQL | 15, optional | Only the `/projects` database API |

## Setting up

```bash
git clone https://github.com/Dinusha-Ekanayake/GenesisWeb-AI.git
cd GenesisWeb-AI

# Python (engine, backend, scripts)
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r backend/requirements-dev.txt

# Dashboard
cd frontend && npm ci && cd ..
```

Run the two parts in separate terminals:

```bash
cd backend && python -m uvicorn main:app --reload --port 8000
cd frontend && npm run dev
```

Open http://localhost:3000 and sign in as `developer` / `devpassword`. The API's interactive docs are at http://127.0.0.1:8000/docs.

No setting is required for development. To change one, copy `.env.example` to `backend/.env` (backend) or set `NEXT_PUBLIC_API_URL` in `frontend/.env.local` (dashboard). All settings are described in [Configuration](Configuration.md).

## Repository structure

```
genesis_engine/            the compiler (pure Python, no web framework)
  core/                    orchestrator (the pipeline), planning and generation engines
  models/                  pydantic models: specification, graphs, plans, outputs
  pipeline/planners/       one planner per graph, plus the generation plan builder
  rules/                   rule base class, registry and standard rules
  plugins/implementations/ code generators: FastAPI, Next.js, project README
  plugins/validators/      Python and TSX syntax checks for generated files
  verification/            build verifier and optional model repair loop
  codefill/                optional model-written placeholder pages and components
  deployment/              packager (zip + manifest) and build orchestrator
  telemetry/               event emitter and execution trace
  utils/                   hashing, file lock, scoring, workspace adapter
  cli/                     command line interface
  tests/                   engine tests
backend/
  main.py                  FastAPI app: CORS, routers, /health
  app/api/                 auth and Genesis controllers (mounted under /api/v1)
  app/services/            compiler, planning and file system services
  app/security/            JWT, users and permissions, path validation
  app/core/                settings and error types
  app/db, models, schemas, crud   database layer for the /projects database API
  tests/                   backend tests
frontend/
  src/app/                 Next.js routes; (app)/ holds the signed-in screens
  src/components/          screens and shared UI, grouped by feature
  src/lib/                 API base URL, sign-in, notifications, view-model adapters
  tests/                   Vitest unit tests
  e2e/                     Playwright end-to-end test
scripts/                   quality gate, contract check, benchmarks, validation scripts
docs/                      guides and references; docs/project/ holds the project history
```

`backend/app/agents/`, `backend/app/api/endpoints/projects.py` and `backend/app/core/workspace.py` are earlier experiments that are not mounted in the running API. They are kept for reference; new work should not build on them.

## How a request flows

1. The dashboard calls the platform API with a bearer token.
2. `genesis_controller.py` checks the permission, validates ids and paths, and hands the work to `CompilerService`.
3. `CompilerService` runs `ExecutionOrchestrator.run_full_pipeline()` in a worker thread, so the web server stays responsive, and forwards the engine's telemetry events to the event stream.
4. The orchestrator plans, validates, generates, verifies and packages, writing to `workspace/{project_id}/` and `dist/{project_id}/`.

The [Architecture](Architecture.md#the-genesis-engine-pipeline) document lists every stage.

## Adding a rule

Rules check the planning graphs before any code is generated. A rule with an `ERROR` result lowers the integrity score and is reported in the planning report.

1. Create a class in `genesis_engine/rules/standards/` (or add to an existing file there):

   ```python
   from ..base import Rule, RuleContext
   from ...models.outputs import RuleCategory, RuleSeverity, RuleResult

   class PageRouteRequiredRule(Rule):
       @property
       def id(self): return "UI.001.PageRouteRequired"
       @property
       def description(self): return "Every page must have a route."
       @property
       def category(self): return RuleCategory.UI
       @property
       def priority(self): return 1
       @property
       def depends_on_graphs(self): return ["PageGraph"]

       def evaluate(self, context: RuleContext) -> list:
           results = []
           for page in context.page_graph.pages:
               if not page.route.strip():
                   results.append(RuleResult(
                       rule_id=self.id,
                       severity=RuleSeverity.ERROR,
                       message=f"Page '{page.name}' has no route.",
                       affected_nodes=[page.id],
                   ))
           return results
   ```

2. Register it in `PlanningEngine.__init__` in `genesis_engine/core/planning_engine.py`, next to the existing `self.rule_registry.register(...)` calls.
3. Add a test in `genesis_engine/tests/test_planning.py` with one specification that passes and one that triggers the rule.

Rule ids follow `AREA.NNN.Name`. The registry runs rules by category (database, API, UI, cross-graph) and then by priority, and skips a rule whose graphs are missing.

## Adding a generator plugin

Generators turn the graphs into files. Each is a `GenerationPlugin` (`genesis_engine/interfaces/plugin.py`):

```python
from typing import List
from ...interfaces.plugin import GenerationPlugin
from ...models.outputs import FileArtifact
from ...rules.base import RuleContext

class DeployNotesPlugin(GenerationPlugin):
    @property
    def name(self): return "DeployNotesGenerator"
    @property
    def target_framework(self): return "docs"

    def generate(self, context: RuleContext) -> List[FileArtifact]:
        tables = context.database_graph.tables if context.database_graph else []
        lines = ["# Deployment notes", ""] + [f"- table `{t.name}`" for t in tables]
        return [FileArtifact(path="DEPLOY.md", content="\n".join(lines) + "\n")]
```

A plugin runs only when the generation plan has a step for it:

1. Put the class in `genesis_engine/plugins/implementations/`.
2. Add a `GenerationStep` with `target_plugin="DeployNotesGenerator"` in `genesis_engine/pipeline/planners/generation_builder.py`. Its `execution_priority` sets the order.
3. Register an instance in `ExecutionOrchestrator.run_full_pipeline` (`genesis_engine/core/orchestrator.py`), next to `FastApiPlugin`, `NextJsPlugin` and `ProjectDocsPlugin`.
4. Add a test in `genesis_engine/tests/test_generated_app.py` that runs the pipeline and checks the new file.

Paths in `FileArtifact` are relative to the project folder. Large generators are split into helper modules, as in `fastapi_generators/` and `nextjs_generators/`.

## Rules for generated code

- **Deterministic:** the same specification must produce byte-identical files. Do not use the current time, random values or unordered sets in generated output; sort anything that comes from a dictionary or set. `scripts/test_determinism.py` checks this.
- **Self-contained:** generated apps must run with only the dependencies they list, and their own test suite must pass. Build verification runs it on every compile.
- **No paid calls by default:** anything that calls a model must be off unless its setting or the per-run option turns it on, and tests must mock the model.

## Working on the platform API

- Add routes to `backend/app/api/genesis_controller.py`, or to a new controller included in `app/api/api_v1.py`.
- Protect each route with `dependencies=[Depends(RequirePermission(Permission.READ_WORKSPACE))]`, using the permission it needs, and validate every id and path with `PathValidator` before touching the file system.
- Do file system work through `FileSystemService` or `CompilerService` rather than in the route itself, so the event loop is not blocked.
- Raise the existing error types from `app/core/exceptions.py` so the response envelope stays consistent ([API reference](API.md#response-envelope)).
- When you add or rename a route the dashboard calls, run `python scripts/verify_contracts.py`.

## Working on the dashboard

- New signed-in screens go under `frontend/src/app/(app)/`, which wraps them in the app shell and the sign-in guard.
- Call the API through the React Query hooks in `src/app/dashboard/lib/hooks.ts`, so loading, error and token handling stay consistent.
- Convert API responses to view models with `src/lib/genesis/adapters.ts` before rendering.
- Use the shared components in `src/components/ui/` and the colour variables from `globals.css`.
- Add a Vitest test in `frontend/tests/` for each new screen or helper.

## Command line interface

The engine can be used without the API:

```bash
python -m genesis_engine.cli.main validate path/to/spec.json   # rules only, prints the integrity score
python -m genesis_engine.cli.main run path/to/spec.json        # full pipeline
python -m genesis_engine.cli.main deploy PROJECT_ID            # package an existing workspace
```

Run these from the repository root. Output goes to `workspace/` and `dist/`.

## Checks before a pull request

```bash
python scripts/quality_gate.py
```

This runs, in order and offline: engine tests, backend tests, the contract check, dashboard lint, type check, unit tests and production build. CI runs the same checks plus the end-to-end generation and code fill scripts. Details are in the [Testing guide](TestingGuide.md).

## Commits and pull requests

- Work on a branch and open a pull request into `main`.
- Keep commits focused, with a message that says what changed and why.
- Merge only when CI is green, and never force-push `main`.
- Update the matching document in `docs/` in the same pull request when behaviour, routes or settings change, and add an entry to `docs/project/DEVELOPMENT_LOG.md` for notable work.

## Troubleshooting

See [Troubleshooting](Troubleshooting.md) for common setup and run-time problems.
