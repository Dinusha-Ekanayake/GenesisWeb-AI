# API Reference

The Platform API is a FastAPI service. When it is running, the interactive reference is at
`http://127.0.0.1:8000/docs` (Swagger UI) and the schema at `/openapi.json`.

- **Base URL:** `http://127.0.0.1:8000/api/v1` (set the dashboard's `NEXT_PUBLIC_API_URL` to this)
- **Auth:** bearer token from `POST /auth/token`, sent as `Authorization: Bearer <token>`
- **Content type:** JSON for request bodies, except the token request (form encoded)

## Response envelope

Every `/genesis/*` endpoint except artifact downloads and the event stream returns:

```json
{
  "success": true,
  "data": { },
  "error": null,
  "timestamp": "2026-12-18T10:00:00.000000",
  "request_id": "0b8d2c1e-..."
}
```

Errors use FastAPI's standard body, `{"detail": "..."}`, with these status codes:

| Code | Meaning |
|---|---|
| 400 | A plan sent for generation is not approved, or the workspace changed after generation so packaging was refused (tamper check) |
| 401 | Missing, expired or invalid token, or wrong username or password |
| 403 | The user lacks the permission, the project id has characters other than letters, numbers, `-` and `_`, or the path is outside the workspace or hidden |
| 404 | Project, artifact or file not found |
| 415 | File preview asked for a binary file |
| 422 | Request body invalid (missing fields, unsupported stack, bad options) |
| 500 | Unexpected error; the `detail` holds the message |

## Authentication

### `POST /auth/token`

Form fields `username` and `password`. Returns a JWT valid for 8 days by default (`access_token_expire_minutes` in `backend/app/core/config.py`).

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/token \
  -d "username=developer&password=devpassword"
# {"access_token": "eyJ...", "token_type": "bearer"}
```

The token carries the user's permissions. Each endpoint below names the one it needs; see [Security.md](Security.md) for which built-in user has which.

## Planning and generation

### `POST /genesis/propose` (compile)

Turns a prompt into an editable plan. Writes nothing to disk.

```json
{ "prompt": "A CRM for a small sales team with customers and deals", "preferences": {}, "project_id": "sales_crm_001" }
```

`project_id` is optional (a `plan_xxxxxxxx` id is made). With `OPENAI_API_KEY` set the plan comes from one model call (`GENESIS_PLANNING_MODEL`, temperature 0); without it, from a built-in blueprint. Response `data`:

```json
{ "plan": { "project_id": "...", "name": "...", "pages": [], "components": [], "entities": [],
            "entity_definitions": [{"name": "Customer", "fields": [{"name": "email", "type": "string", "required": true}]}],
            "technology_stack": { }, "generation_method": "llm | deterministic_fallback", "warnings": [] },
  "editable": true,
  "requires_approval_before_generation": true }
```

### `POST /genesis/approve-and-generate` (compile)

Generates an app from a reviewed plan.

```json
{
  "plan": { "...the plan from /propose, edited..." },
  "approval": { "approved": true, "approved_by": "dashboard", "notes": "Looks good" },
  "options": { "ai_code_fill": false }
}
```

Nothing is written when the request is rejected: 400 when `approval.approved` is not `true`, 403 for an invalid project id, and 422 when the plan has no name or pages, the stack names a framework other than `nextjs` and `fastapi`, or `options` / `options.ai_code_fill` has the wrong type. Repeated page, component and entity names are merged. `ai_code_fill: true` asks a model to write the placeholder pages and components; it needs `OPENAI_API_KEY` and costs credit, and without a key the run succeeds with the fill recorded as skipped.

Response `data`: `status`, `project_id`, `manifest` (deployment manifest), `approved_plan_summary` and `code_fill` (or `null`).

### `POST /genesis/generate` (compile)

Compiles a `ProjectSpecification` directly, without the plan step:

```json
{
  "project_id": "task_board_001",
  "name": "Task Board",
  "description": "A team task board",
  "pages": ["Dashboard", "Tasks", "Settings"],
  "components": ["Navbar", "TaskCard"],
  "entities": ["Task"],
  "entity_definitions": [{ "name": "Task", "fields": [{ "name": "title", "type": "string" }, { "name": "done", "type": "boolean" }] }]
}
```

`project_id` must match `^[a-zA-Z0-9_-]+$`. Response `data`: `{"status": "SUCCESS", "manifest": {...}}`.

### `POST /genesis/validate` (validate) and `POST /genesis/plan` (compile)

Both take a `ProjectSpecification` and run planning and rule validation only. `/validate` returns `{"status": "SUCCESS", "score": 100}`; `/plan` returns the full planning report under `report`.

### `POST /genesis/deploy/{project_id}` (deploy)

Re-packages an already generated project from its stored planning report. Returns 404 if the project was never compiled and 400 if the workspace changed since generation.

## Projects

All of these need the `read_workspace` permission.

| Endpoint | `data` |
|---|---|
| `GET /genesis/projects` | List of project summaries: `id`, `title`, `status` (`SUCCESS`, `FAILED`, `RUNNING`, `IDLE`), `created_at` |
| `GET /genesis/projects/{id}` | Full record: summary fields plus `spec`, `planning_report`, `deployment_manifest`, `execution_trace`, `graphs`, `workspace_files` (up to 2,000 paths, dependency and cache folders skipped) and `artifact_files` (`path`, `type`, `size_bytes`) |
| `GET /genesis/projects/{id}/status` | `id`, `status`, `created_at` |
| `GET /genesis/projects/{id}/telemetry` | Execution trace entries: `timestamp`, `event`, `details` |
| `GET /genesis/projects/{id}/manifest` | Deployment manifest, or `{}` before packaging |
| `GET /genesis/projects/{id}/verification` | Build check results, or `null` if verification did not run |
| `GET /genesis/projects/{id}/code-fill` | AI code fill result, or empty when the run did not ask for it |
| `GET /genesis/projects/{id}/graphs` | The six architecture graphs keyed by name |
| `GET /genesis/projects/{id}/workspace` | File tree of the generated app |
| `GET /genesis/projects/{id}/file?path=frontend/app/page.tsx` | `{"content": "..."}`. Text files up to 2 MB; hidden files, `.env`, `node_modules` and paths outside the project are refused (403), binary files return 415 |

## Artifacts

### `GET /genesis/projects/{id}/artifacts/{name}` (download_artifacts)

Downloads a file. `name` is either `deployment_bundle.zip` (served from `dist/{id}/`) or a file in `workspace/{id}/artifacts/`, such as `planning_report.json`. Names must match `^[a-zA-Z0-9_.-]+$`.

```bash
curl -sf -H "Authorization: Bearer $TOKEN" -o app.zip \
  http://127.0.0.1:8000/api/v1/genesis/projects/task_board_001/artifacts/deployment_bundle.zip
```

## Live events

### `GET /genesis/events?project_id={id}&token={token}` (read_workspace)

Server-Sent Events. Browsers cannot set headers on `EventSource`, so the token goes in the query string. `project_id=*` (the default) streams every project. Each message is one JSON event:

```json
{"event_id": "...", "project_id": "task_board_001", "phase": "pipeline", "step": "generation", "status": "started", "timestamp": "2026-12-18T10:00:01.123", "timestamp_ms": 1797584401123}
```

A run ends with `phase: "pipeline"` and `status: "completed"` (with `deployment_hash`) or `status: "failed"` (with `error`). A `phase: "Heartbeat"` message is sent after 20 seconds without events.

```bash
curl -N "http://127.0.0.1:8000/api/v1/genesis/events?project_id=*&token=$TOKEN"
```

## Health

`GET /health` returns `{"status": "ok"}` with no sign-in. Use it for container health checks.
