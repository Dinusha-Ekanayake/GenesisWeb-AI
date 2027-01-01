# Milestones

Status: complete — Milestone 43 (Documentation).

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
- M41: AI code fill of placeholder pages and components
- M42: Full review and completion
- M43: Documentation

## Current Validation Baseline

Engine (from repo root, Python 3.11 venv with `backend/requirements-dev.txt`):

```bash
python scripts/quality_gate.py                  # every check CI runs, in order, offline
python -m pytest -q genesis_engine/tests        # 50 tests
(cd backend && python -m pytest -q)             # 31 platform backend tests
python scripts/verify_contracts.py              # dashboard API calls match backend routes
python scripts/test_determinism.py              # two compiles give identical files and bundle
python scripts/validate_m35.py                  # needs backend on :8000
python scripts/validate_m36.py
python scripts/validate_m37.py
python scripts/validate_m38.py                  # also runs the plan review vitest suite
python scripts/validate_m41.py                  # starts its own backend and a local stand-in for OpenAI
python scripts/benchmark.py                     # compile timing and output sizes
python scripts/benchmark_genesis.py --frontend-build   # M39 benchmark, 4 specs
```

Platform frontend (from `frontend/`): `npm run lint`, `npm run typecheck`, `npm test` (29 files, 300 tests), `npm run build` (21 routes). The Playwright end-to-end test is `npx playwright test` with `GENESIS_E2E_USER` and `GENESIS_E2E_PASSWORD` set and the backend and dashboard running.

Expected baseline (M43): engine tests 50 pass; backend tests 31 pass; contract check and determinism check pass; dashboard lint, typecheck, 300 unit tests and build pass; validate_m35 to validate_m38 and validate_m41 PASS; benchmark.py PASS.

CI (`.github/workflows/ci.yml`) runs on pull requests and pushes to main: engine tests, backend tests, the contract check, the determinism check, validate_m37 against a live backend, validate_m41 against a local stand-in for the model, the dashboard lint, typecheck, full unit test suite and production build, and the Playwright end-to-end test in a browser against a live backend. CI never calls a paid model.

Build verification settings:
- `GENESIS_VERIFY_BUILD=0` turns the checks off (manifest says UNVERIFIED)
- `GENESIS_VERIFY_FRONTEND=1` adds `npm install && npm run build` of the generated frontend
- `GENESIS_REPAIR_WITH_LLM=1` together with `OPENAI_API_KEY` enables the LLM repair agent (off by default, costs API credit)
- `GENESIS_CODE_FILL=1` together with `OPENAI_API_KEY` turns on AI code fill for every run (off by default, costs API credit); `options.ai_code_fill` on approve-and-generate and the dashboard checkbox choose it per run

Files changed in M43:
- Documentation rewritten or added: README, `docs/Architecture.md`, `API.md`, `Security.md`, `DeveloperGuide.md`, `TestingGuide.md`, `ReleaseFreeze.md`, `ReleaseChecklist.md`, `BenchmarkReport.md`, `FrontendAdapterDesign.md`; new `Configuration.md`, `Deployment.md`, `DashboardGuide.md`, `Troubleshooting.md`; new `backend/README.md`, `frontend/README.md`, `genesis_engine/README.md`
- `genesis_engine/deployment/packager.py`: the bundle leaves out the run records (`.compiler_lock`, `execution_trace.json`), so it is byte-identical across runs
- `genesis_engine/tests/test_packager.py` (new)
- `scripts/test_determinism.py` rewritten for the current spec; added to `scripts/quality_gate.py` and CI
- `docker-compose.yml`: `genesis_dist` volume for bundles; build and model settings passed through to the backend

Files changed in M42:
- Dashboard libraries added: `frontend/src/lib/` (utils, config, auth, notifications, `genesis/` adapters, capabilities, status and view models) and `frontend/src/app/dashboard/lib/` (API client, token storage, data hooks)
- Run pages: `runs/[runId]/workspace` and `runs/[runId]/artifacts` (linked from the run overview but missing before)
- `components/notifications/` (new): Notification Center in the global rail
- Planning report and artifacts components read the engine's real report shape and download with the sign-in token
- `backend/app/api/genesis_controller.py`: project detail adds `graphs`, `workspace_files` and `artifact_files`; bundle served from `dist/`; `/parse` stub removed
- `backend/app/services/compiler_service.py`: failed runs recorded in telemetry
- `backend/tests/test_project_api.py`, `backend/tests/test_compiler_service.py` (new); dashboard tests for the libraries, hooks, run routes and notifications (new)
- `scripts/verify_contracts.py`, `scripts/quality_gate.py`, `scripts/benchmark.py`, CI, `.gitignore`
- `docs/ai/` renamed to `docs/project/`; testing, benchmark and adapter docs brought up to date

## Stopping Point

M35 to M41 finish the planned scope: a prompt becomes a reviewed plan, the plan becomes a runnable full-stack app with its own tests, every build is verified before it is packaged, and a model can optionally write the placeholder pages and components. M42 completes the dashboard: its libraries are in the repository, every run page exists, downloads work, the Notification Center is in place, and CI checks the whole dashboard. M43 brings every README and guide up to date with the code and makes the deployment bundle byte-identical across runs.

Possible next milestones, each to be agreed with the owner first:
- Sign-in for generated apps.
- Relations between generated entities.
- Placing generated components on their pages.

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
