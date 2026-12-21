# Testing Guide

## Quality gates (command line only, not runtime)

The quality gates run in CI (`.github/workflows/ci.yml`) and from the command line. They are
separate from the runtime compiler: the compiler pipeline never runs any of these scripts.

Run every gate CI runs, in the same order, with:

```bash
python scripts/quality_gate.py          # engine tests, backend tests, contract check, determinism check, dashboard lint, typecheck, tests, build
python scripts/quality_gate.py --e2e    # also runs the Playwright end-to-end test (needs a running backend and dashboard)
```

All gates run offline: `OPENAI_API_KEY` is empty and AI repair and AI code fill are off, so no
paid API call is ever made. Tests that cover the AI features use a local stand-in for the model.

### Scripts

| Script | Purpose |
|--------|---------|
| `scripts/quality_gate.py` | Runs every check that CI runs and stops at the first failure. |
| `scripts/verify_contracts.py` | Checks that every dashboard API call matches a real backend route in the OpenAPI schema. |
| `scripts/validate_m*.py` | End-to-end checks of each milestone against a running backend. |
| `scripts/benchmark.py` | Times planning and generation, and reports peak memory and output sizes. |
| `scripts/benchmark_genesis.py` | Generated app quality benchmark (specs A to D, build checks, `npm run build`). |
| `scripts/test_determinism.py` | Compiles one spec twice in empty folders and checks that every file, the workspace hash and the bundle hash match. |
| `scripts/smoke_test_genesis.py` | Signs in to a running backend and checks the main endpoints; `--generate` also compiles a small project. |

## Test suites

1. **Pytest, engine** (`genesis_engine/tests/`): planning and rule validation
   (`test_planning.py`), generated app structure (`test_generated_app.py`), build verification
   and repair (`test_verification.py`), AI code fill with a stand-in model (`test_code_fill.py`)
   and bundle packaging (`test_packager.py`).
2. **Pytest, backend** (`backend/tests/`):
   - `test_phase11_2.py`: path validation, event bus and compiler orchestration.
   - `test_mutations.py`: injects broken specs and tampered reports and checks each is rejected.
   - `test_compiler_service.py`: a failed run is recorded in the project's trace.
   - `test_project_api.py`: the project read endpoints the dashboard uses (auth, project detail,
     graphs, workspace tree, file preview, artifact and bundle download).
3. **Vitest and React Testing Library, dashboard** (`frontend/tests/`): components, the API
   client, data hooks, view model adapters and the run pages.
4. **Playwright, end to end** (`frontend/e2e/workflow.spec.ts`): sign in, compile, open the latest
   run, check the report, architecture, workspace and artifacts pages, and download the bundle.
   Set `GENESIS_E2E_USER` and `GENESIS_E2E_PASSWORD` for the account to sign in with.
   CI runs this test in its own job on every pull request.

## Contract testing

`scripts/verify_contracts.py` reads the FastAPI OpenAPI schema and the dashboard API clients
(`frontend/src/app/dashboard/lib/genesis-api.ts` and the plan review client) and fails if the
dashboard calls a path the backend does not serve. CI runs it after the backend tests.

## Benchmarking

`scripts/benchmark.py` runs the compiler on a small CRM spec and writes a JSON report with
per-stage timing, peak memory (via `tracemalloc`), workspace size and deployment bundle size.
Use it to spot performance regressions between releases. See [BenchmarkReport.md](BenchmarkReport.md).

## Continuous integration

`.github/workflows/ci.yml` runs on every pull request and every push to `main`, in three jobs:

| Job | Steps |
|---|---|
| Python (3.11) | Engine tests, backend tests, contract check, determinism check, end-to-end generation (`validate_m37.py` against a backend it starts), AI code fill against a local stand-in model (`validate_m41.py`) |
| Dashboard (Node 20) | `npm ci`, lint, type check, unit tests, production build |
| Dashboard end to end | Starts the backend, installs Chromium and runs the Playwright test, which starts the dashboard itself. Build verification is off in this job, and the backend log and Playwright report are kept when it fails. |

Merge a pull request only when all three jobs pass.

## Running part of a suite

```bash
python -m pytest -q genesis_engine/tests/test_planning.py          # one engine file
cd backend && python -m pytest -q tests/test_project_api.py -k bundle  # backend tests matching a name
cd frontend && npx vitest run tests/notifications.test.ts         # one dashboard file
cd frontend && npm run test:watch                                 # dashboard tests on every save
```

## Writing tests

- **Engine:** build a `ProjectSpecification` in the test and run the planner or the orchestrator against pytest's `tmp_path`, so nothing is written to the real `workspace/`.
- **Backend:** use the `async_client` fixture in `backend/tests/conftest.py` (an in-memory SQLite database replaces Postgres), and follow `test_project_api.py` for signing in and pointing the API at a temporary workspace.
- **Dashboard:** render components with React Testing Library and mock the API module, as the existing tests in `frontend/tests/` do.
- **Models:** never call a real model. Inject a stand-in agent (see `genesis_engine/tests/test_code_fill.py`) or point `OPENAI_BASE_URL` at a local stand-in (see `scripts/validate_m41.py`).
- Each bug fix gets a test that fails without the fix.
