# Testing Guide

## Quality gates (command line only, not runtime)

The quality gates run in CI (`.github/workflows/ci.yml`) and from the command line. They are
separate from the runtime compiler: the compiler pipeline never runs any of these scripts.

Run every gate CI runs, in the same order, with:

```bash
python scripts/quality_gate.py          # engine tests, backend tests, contract check, dashboard lint, typecheck, tests, build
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
| `scripts/test_determinism.py` | Shows the compiler produces identical output across two independent runs. |

## Test suites

1. **Pytest, engine** (`genesis_engine/tests/`): planning and rule validation, generated app
   structure, build verification and repair, and AI code fill (with a stand-in model).
2. **Pytest, backend** (`backend/tests/`):
   - `test_phase11_2.py`: path validation, event bus and compiler orchestration.
   - `test_mutations.py`: injects broken specs and tampered reports and checks each is rejected.
   - `test_project_api.py`: the project read endpoints the dashboard uses (auth, project detail,
     graphs, workspace tree, file preview, artifact and bundle download).
3. **Vitest and React Testing Library, dashboard** (`frontend/tests/`): components, the API
   client, data hooks, view model adapters and the run pages.
4. **Playwright, end to end** (`frontend/e2e/workflow.spec.ts`): sign in, compile, open the latest
   run, check the report, architecture, workspace and artifacts pages, and download the bundle.
   Set `GENESIS_E2E_USER` and `GENESIS_E2E_PASSWORD` for the account to sign in with.

## Contract testing

`scripts/verify_contracts.py` reads the FastAPI OpenAPI schema and the dashboard API clients
(`frontend/src/app/dashboard/lib/genesis-api.ts` and the plan review client) and fails if the
dashboard calls a path the backend does not serve. CI runs it after the backend tests.

## Benchmarking

`scripts/benchmark.py` runs the compiler on a small CRM spec and writes a JSON report with
per-stage timing, peak memory (via `tracemalloc`), workspace size and deployment bundle size.
Use it to spot performance regressions between releases. See [BenchmarkReport.md](BenchmarkReport.md).
