# Genesis Engine

The compiler at the heart of GenesisWeb AI. It takes a project specification, plans it as six linked graphs, checks the plan against rules, generates a FastAPI backend and a Next.js frontend, verifies that the result builds and passes its tests, and packages it as a reproducible bundle.

The engine is a plain Python package with no web framework. The [platform API](../backend/README.md) calls it, and so can the command line or your own code. The design is described in [Architecture](../docs/Architecture.md).

## Use it from Python

Run from the repository root, with the backend requirements installed (`pip install -r backend/requirements.txt`):

```python
from genesis_engine.core.orchestrator import ExecutionOrchestrator
from genesis_engine.models.spec import ProjectSpecification

spec = ProjectSpecification(
    project_id="task_tracker",
    name="Task Tracker",
    description="Track tasks and who owns them.",
    pages=["Dashboard", "Tasks", "Settings"],
    components=["Navbar", "TaskTable"],
    entities=["Task"],
    entity_definitions=[{"name": "Task", "fields": [
        {"name": "title", "type": "string"},
        {"name": "done", "type": "boolean"},
    ]}],
)

orchestrator = ExecutionOrchestrator("workspace")
report = orchestrator.validate_spec(spec)          # plan and rules only
print(report.graph_integrity_score)

manifest = orchestrator.run_full_pipeline(spec)    # the whole pipeline
print(manifest.build_status, manifest.deployment_hash)
```

Generated files go to `workspace/task_tracker/`, planning artifacts to `workspace/task_tracker/artifacts/`, and the bundle and manifest to `dist/task_tracker/` (next to the workspace folder).

`run_full_pipeline(spec, code_fill=True)` also lets a model write the placeholder pages and components. That needs `OPENAI_API_KEY` and costs money, so it is off unless asked for.

## Use it from the command line

```bash
python -m genesis_engine.cli.main validate spec.json    # plan and rules; prints the integrity score
python -m genesis_engine.cli.main run spec.json         # full pipeline
python -m genesis_engine.cli.main deploy task_tracker   # re-package an existing workspace
```

`spec.json` holds the same fields as `ProjectSpecification`.

## The specification

| Field | Required | Meaning |
|---|---|---|
| `project_id` | yes | Folder name: letters, numbers, `-` and `_` |
| `name`, `description` | yes | App name and one-line description, used in the generated README and UI |
| `pages` | no | Page names; each becomes a route |
| `components` | no | UI component names |
| `entities` | no | Data entity names; each gets a table, CRUD routes and list and create pages |
| `entity_definitions` | no | Fields per entity (`name`, `type`). Without them, fields are inferred from the entity name and `app_type` |
| `api_routes` | no | Routes such as `GET /reports`, used when there are no entities (otherwise each entity's CRUD routes are generated) |
| `architecture_summary`, `app_type`, `target_users` | no | Free text carried into the generated README |

The remaining fields (`auth_requirements`, `roles_permissions`, `navigation_structure`, `tools_libraries`, `assumptions`, `warnings`, `deployment_target`) are recorded with the plan.

## Pipeline

| Stage | Module | Output |
|---|---|---|
| Planning | `core/planning_engine.py`, `pipeline/planners/` | Feature, page, component, API, database and dependency graphs |
| Rule validation | `rules/` | Planning report with an integrity score and every rule result |
| Generation | `core/generation_engine.py`, `plugins/implementations/` | Backend, frontend and README files |
| Code fill (optional) | `codefill/` | Model-written placeholder pages and components, checked for unsafe code |
| Verification | `verification/build_verifier.py` | Backend compile, generated tests, frontend syntax, optional `npm run build` |
| Repair (optional) | `verification/repair.py` | Up to two model fixes of a failing build |
| Packaging | `deployment/packager.py` | `deployment_bundle.zip` and `deployment_manifest.json` |

Each project is locked (`.compiler_lock`) for the length of a run, and every stage emits telemetry events that are saved to `execution_trace.json` and streamed by the API.

## Guarantees

- **Deterministic:** the same specification gives byte-identical files, workspace hash and bundle. `scripts/test_determinism.py` checks this in CI.
- **Verified:** the manifest's `build_status` is `SUCCESS`, `FAILED` or `UNVERIFIED`, from the checks that actually ran.
- **Tamper-evident:** the planning report and graphs are hashed, and re-packaging refuses a workspace whose plan no longer matches.
- **Offline by default:** no model is called unless a key is set and the feature is turned on.

## Extending

How to add a rule or a generator plugin, with examples, is in the [Developer guide](../docs/DeveloperGuide.md#adding-a-rule).

## Tests

```bash
python -m pytest -q genesis_engine/tests
```

The tests cover planning and rules, the generated app (including running its own test suite), build verification and repair, code fill with a stand-in model, and packaging. None call a paid model.
