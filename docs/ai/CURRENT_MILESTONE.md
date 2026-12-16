# Current Milestone

Status: complete — Milestone 40 (Repository Hygiene and Release Readiness).

## Completed Milestones

- M1: Design system foundation
- M1.1: Validation tooling stabilization
- M1.2: Build/test baseline fixed
- M1.3: .gitignore hygiene
- M1.5: Frontend adapter
- M2: App shell and navigation architecture
- M3: Route architecture
- M3.1: Route/shell QA
- M4: Compiler Experience
- M5.1: Run Overview
- M5.2: Planning Report Surface
- M5.3: Architecture Graph Surface
- M5.4: Workspace Surface
- M5.5: Artifacts Surface
- M5.6: Run Detail Visual QA and Consistency Pass
- M6: Dashboard / Product Home Redesign
- M7: Command Palette and Keyboard Shortcuts
- M8: Search Route / Global Search Surface
- M9: Settings / Preferences Surface
- M10: Telemetry Surface
- M11: Final Route QA and Production Readiness Pass
- M12: Backend-Connected Manual Smoke Test Support
- M13: Login / Auth UX Integration
- M14: Auth Guard / Unauthorized Redirect
- M15: Auth Expiry / 401 Handling
- M16: Authenticated End-to-End Smoke Test Runner
- M17: Real Compiler Generate Smoke Test
- M18: Generated App Quality Benchmark
- M19: Genesis Engine Product Direction Reset and Target Architecture Plan
- M20: Persist Manifest, Architecture Graphs, and Planning Report
- M21: Separate Pages and Components in Compiler IR
- M22: Planning-First Architecture and Tech Stack Proposal
- M23: Approval-Gated Plan Validation and Generate Flow
- M24: Generated App Package Configs and Build-Ready Skeleton
- M25: Rich App Spec v2 and Approved Plan Compiler Mapping
- M26: FastAPI Entity, Schema, and CRUD Generator Foundation
- M27: Entity Field Inference and Rich Schema Generator
- M28: Planned API Route Consumption and API Graph Alignment
- M29: SQLAlchemy Model and SQLite Persistence Foundation
- M30: Frontend API Integration Foundation
- M31: Full CRUD Frontend UI Foundation
- M32: Multi-Field Entity Forms
- M33: Generator Architecture Refactor
- M34: Generated App UI Styling Foundation
- M35: Runnable Generated App Shell
- M36: Generated Backend Test Suite
- M37: Build Verification and Repair Loop
- M38: Dashboard Plan Review Flow
- M39: Generated App Benchmark v2
- M40: Repository Hygiene and Release Readiness

## Current Validation Baseline

Engine (from repo root, Python 3.11 venv with `backend/requirements-dev.txt`):

```bash
python -m pytest -q genesis_engine/tests        # 27 tests
(cd backend && python -m pytest -q)             # 15 platform backend tests
python scripts/validate_m35.py                  # needs backend on :8000
python scripts/validate_m36.py
python scripts/validate_m37.py
python scripts/validate_m38.py                  # also runs the plan review vitest suite
python scripts/benchmark_genesis.py --frontend-build   # M39 benchmark, 4 specs
```

Platform frontend (from `frontend/`): `npm run lint`, `npm run build`, `npm test`. The `src/lib` and `src/app/dashboard/lib` folders were never committed because of an old `lib/` ignore rule. M40 fixed the rule (`/lib/`), but the folders still have to be added from a machine that has them. Until then 20 of 24 test files fail and `npm run build` cannot resolve `@/lib`. `tests/plan-review.test.tsx` passes without them.

Expected baseline (M40): engine tests 27 pass; backend tests 15 pass; validate_m26 to validate_m38 PASS; approve_plan_genesis, smoke_test_genesis --generate and benchmark_genesis --frontend-build PASS.

CI (`.github/workflows/ci.yml`) runs on pull requests and pushes to main: engine tests, backend tests, validate_m37 against a live backend, frontend lint and the plan review tests. The full vitest suite and `npm run build` run only once `frontend/src/lib` is in the repository. CI never calls a paid model.

Build verification settings:
- `GENESIS_VERIFY_BUILD=0` turns the checks off (manifest says UNVERIFIED)
- `GENESIS_VERIFY_FRONTEND=1` adds `npm install && npm run build` of the generated frontend
- `GENESIS_REPAIR_WITH_LLM=1` together with `OPENAI_API_KEY` enables the LLM repair agent (off by default, costs API credit)

Files changed in M39:
- `scripts/benchmark_genesis.py`: spec D (CRM with entity definitions), per-app timings and size, verification checks, `--frontend-build`, `--json-out`
- `docs/GeneratedAppBenchmark.md`, `docs/benchmarks/generated_app_benchmark_v2.json` (new); `docs/BenchmarkReport.md` links to them

Files changed in M40:
- Root `README.md`, `.env.example`, `.dockerignore`, `.github/workflows/ci.yml` (new)
- `.gitignore`: `lib/`, `lib64/` and `public/` anchored to the root; scratch-script rules anchored; `.dockerignore` no longer ignored
- Removed root scratch scripts (`install_deps_temp.py`, `run_e2e_compiler.py`, `run_langgraph_e2e.py`, `test_import.py`, `test_phase7_e2e.py`, `test_phase9.py`, `test_phase10.py`); they remain in git history
- `backend/Dockerfile` builds from the repo root so the image contains `genesis_engine/`; `docker-compose.yml` updated to match, with a workspace volume
- `frontend/Dockerfile` uses `npm ci` and takes `NEXT_PUBLIC_API_URL` as a build argument; `next.config.mjs` sets `output: "standalone"`; `frontend/public/` added
- `backend/app/db/session.py` reads `SQLALCHEMY_DATABASE_URL` / `DATABASE_URL`, SQL logging only with `SQL_ECHO=1`; `backend/main.py` reads `ALLOWED_ORIGINS`
- `backend/requirements-dev.txt` (new); `backend/tests/conftest.py` disposes the test engine; `test_mutations.py` rewritten against the real engine API; `test_phase11_2.py` updated

## Stopping Point

M35 to M40 finish the planned scope: a prompt becomes a reviewed plan, the plan becomes a runnable full-stack app with its own tests, and every build is verified before it is packaged.

Possible next milestones, each to be agreed with the owner first:
- Commit the missing `frontend/src/lib` folders and turn on the full frontend CI.
- Sign-in for generated apps.
- Relations between generated entities.
- Placing generated components on their pages.
- Model-based code fill (needs a paid API key).

## Prior Milestone Engine Changes (M31)

Engine/frontend files changed in M31 (1 modified file):
- `genesis_engine/plugins/implementations/nextjs_plugin.py` — `_generate_entity_page_code()` rewritten: added `updateItem`/`deleteItem` imports; added `editingId`/`editingValue` state; rewrote `handleSubmit` to branch on edit vs create; added `handleDelete`; updated form to dual-mode input with Save/Cancel; added Edit/Delete buttons per table row with `<th>actions</th>` column.

Scripts created in M31:
- `scripts/validate_m31.py` (new) — 11-section CRUD validation runner.

## Prior Milestone Engine Changes (M30)

Engine/frontend files changed in M30 (1 rewritten file):
- `genesis_engine/plugins/implementations/nextjs_plugin.py` — added `_pluralize()`, `_ts_type()` helpers; added `_generate_api_lib_code()` (generic typed fetch functions); added `_generate_types_code(entities)` (TypeScript interfaces per entity); added `_generate_entity_page_code(table, plural)` (`"use client"` pages with `useEffect`/`useState` list + create form); extended `_generate_config_files()` with `frontend/.env.example`; updated `generate()` to dispatch on `context.database_graph.tables` for entity vs no-entity path; entity routes take priority over page-graph routes (collision dedup).

Scripts created in M30:
- `scripts/validate_m30.py` (new) — 44-check validation runner.

## Prior Milestone Engine Changes (M29)

Engine/backend files changed in M29 (1 rewritten file):
- `genesis_engine/plugins/implementations/fastapi_plugin.py` — replaced in-memory `storage.py` generation with real SQLAlchemy + SQLite persistence: added `_sa_type()`, `_generate_database_code()` (engine/SessionLocal/Base/get_db), `_generate_models_code()` (one SQLAlchemy model per entity); updated `_generate_schemas_code()` for `ConfigDict(from_attributes=True)`; rewrote `_generate_router_code()` for SQLAlchemy `Session = Depends(get_db)` CRUD; updated `_generate_entity_main_code()` to call `Base.metadata.create_all(bind=engine)`; deleted `_generate_storage_code()`.

Scripts changed in M29:
- `scripts/validate_m29.py` (new) — 45-check validation runner: file tree, py_compile, content checks, live CRUD on port 8010, restart-persistence check, `genesis_app.db` existence check.
- `scripts/validate_m26.py`, `scripts/validate_m27.py` (modified) — required-file/content checks updated to verify `database.py`/`models.py` instead of `storage.py`.

## Prior Milestone Engine Changes (M28)

Engine/backend files changed in M28 (2 modified files):
- `genesis_engine/pipeline/planners/api_planner.py` — rewrote `plan()` with three-priority dispatch: entity CRUD (5 routes/entity) → api_routes parse → page-derived fallback; added `_pluralize()`, `_entity_crud_endpoints()`, `_api_routes_endpoints()`, `_page_derived_endpoints()`
- `genesis_engine/plugins/implementations/fastapi_plugin.py` — fixed `_generate_minimal_backend()` function name derivation (path-based identifiers, not `endpoint.name`) to avoid invalid Python identifiers from parsed api_routes

Scripts added in M28:
- `scripts/validate_m28.py` — M28 validation runner (covers entity CRUD alignment, backward compat, api_routes parse; all checks PASS)

## Prior Milestone Engine Changes (M27)

Engine/backend files changed in M27 (5 modified files):
- `genesis_engine/models/planning.py` — added `EntityFieldDef`, `EntityDefinition`; added `entity_definitions` to `ProposedApplicationPlan`
- `genesis_engine/models/spec.py` — added `entity_definitions: List[Dict[str, Any]]`
- `genesis_engine/core/planning_engine.py` — added field inference tables and `_infer_attributes()`; updated `_convert_spec_to_ir()` to populate entity attributes via inference or explicit definitions
- `genesis_engine/plugins/implementations/fastapi_plugin.py` — added `_py_type()` helper; rewrote `_generate_schemas_code()` for field-aware Pydantic schema generation
- `backend/app/api/genesis_controller.py` — pass `entity_definitions` from plan to spec
