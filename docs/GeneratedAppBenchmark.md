# Generated App Quality Benchmark v2

Run on 2026-12-16 after Milestones 35 to 38, with
`python scripts/benchmark_genesis.py --frontend-build`. Raw numbers are in
[`benchmarks/generated_app_benchmark_v2.json`](benchmarks/generated_app_benchmark_v2.json).
The M18 baseline is described in `docs/project/DEVELOPMENT_LOG.md` (Milestone 18).

## Specs

| Spec | What it asks for | Same as M18 |
|---|---|---|
| A | Personal portfolio: 5 pages, 5 components | yes |
| B | Task management dashboard: 7 pages, 7 components | yes |
| C | SaaS CRM: 9 pages, 9 components | yes |
| D | The C CRM with a data model: Customer, Deal and Activity entities with typed fields | new in v2 |

A to C contain only page and component names, exactly as in M18, so the two
runs can be compared. D shows the path that produces working CRUD today:
entities in the spec, or in a plan approved from the dashboard.

## Results

| | A | B | C | D |
|---|---|---|---|---|
| Generate time (incl. build checks) | 1.2 s | 1.3 s | 1.3 s | 1.6 s |
| Code files (.py, .ts, .tsx, .css) | 19 | 23 | 27 | 26 |
| Lines of code | 531 | 581 | 631 | 1137 |
| Pages that call the backend | 0 | 0 | 0 | 3 |
| Engine build checks | PASSED | PASSED | PASSED | PASSED |
| Generated backend tests | 11 passed | 15 passed | 19 passed | 10 passed |
| `npm install && npm run build` | PASSED | PASSED | PASSED | PASSED |
| Manifest `build_status` | SUCCESS | SUCCESS | SUCCESS | SUCCESS |

## Score (0 to 5 per criterion, same rubric as M18)

| Criterion | M18 (A, B, C) | v2 A, B, C | v2 D |
|---|---|---|---|
| 1. Pages and routes | 3 | 4 | 4 |
| 2. Component structure | 1 | 2 | 2 |
| 3. Backend and API structure | 1 | 2 | 4 |
| 4. Styling and layout | 0 | 3 | 3 |
| 5. Build and run readiness | 2 | 5 | 5 |
| 6. Real functionality vs placeholder | 0 | 1 | 3 |
| 7. Completeness against the prompt | 1 | 1 | 2 |
| **Total** | **8/35** | **18/35** | **23/35** |

### Why these scores

1. **Pages and routes (3 → 4).** Every page has its own route, there is a home page and a shared layout with header navigation, and components are separate modules instead of routes. Static pages are still empty shells.
2. **Component structure (1 → 2).** Components are importable default exports under `components/`, but they render a labelled placeholder and pages don't use them yet.
3. **Backend (1 → 2 for A to C, 4 for D).** All apps have `/health`, CORS and a pytest suite. Without entities the endpoints still return placeholder messages. With entities, D gets SQLAlchemy models, Pydantic schemas and full CRUD routers with 404 handling and required-field validation, covered by generated tests. Relations between entities and auth are not generated.
4. **Styling (0 → 3).** A shared CSS design system: header, navigation, cards, tables, forms, buttons and empty states. No per-app theming.
5. **Build and run (2 → 5).** Every generated app compiles, passes its own tests and builds with `npm run build`; README, `.env.example` files and Docker files are generated, and the manifest reports the result of the checks.
6. **Functionality (0 → 1 for A to C, 3 for D).** Navigation works everywhere. D's Customers, Deals and Activities pages create, list, edit and delete records stored in SQLite. Dashboard, settings and description-level features (pipeline stages, timelines, charts) are still placeholders.
7. **Completeness (1 → 1 for A to C, 2 for D).** Names match the spec and D honours the data model, but the free-text description is still not turned into page content.

## What still holds the score back

- Page and component bodies come from templates; the description is not used. This is the old roadmap's "LLM-assisted code fill" step. It needs a paid model API, so it was left out of this round. Milestone 41 has since added it as an optional step (AI code fill, off by default); this benchmark measures the deterministic output only.
- No authentication or relations between entities in generated apps.
- Components are generated but not placed on pages.

## Reproducing

```bash
cd backend && python -m uvicorn main:app --port 8000      # in one terminal
python scripts/benchmark_genesis.py --frontend-build --json-out benchmark.json
```

The npm build needs network access the first time (about 20 seconds per app afterwards).
