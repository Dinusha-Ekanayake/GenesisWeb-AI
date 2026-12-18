# Security

This page describes how the Platform API protects sign-in, permissions, files and
paid model calls, and what to change before running it anywhere other than your own machine.

## Sign-in

- `POST /api/v1/auth/token` checks the password against a bcrypt hash and returns a JWT signed with HS256.
- The token holds the username (`sub`), the user's permissions, an issuer and an audience. It expires after 8 days by default (`ACCESS_TOKEN_EXPIRE_MINUTES`).
- Every endpoint except `/health` and the token endpoint needs a valid token. Regular endpoints read it from the `Authorization: Bearer` header. The live event stream reads it from the `token` query parameter, because browsers cannot add headers to an `EventSource`.
- The dashboard keeps the token in `localStorage` under `genesis_token`. Any 401 clears it and returns to the sign-in page.

## Users and permissions

Access is checked per permission, not per role name. Each route declares the one it needs with `RequirePermission`.

| Permission | Allows |
|---|---|
| `compile` | `propose`, `plan`, `generate`, `approve-and-generate` |
| `validate` | `validate` |
| `deploy` | `deploy/{project_id}` |
| `read_workspace` | Every project read endpoint and the event stream |
| `download_artifacts` | Artifact and bundle downloads |
| `manage_projects`, `manage_users` | Reserved for administration features |

The built-in users come from `backend/app/security/static_repository.py`:

| User | Password | Permissions |
|---|---|---|
| `admin` (`ADMIN_BOOTSTRAP_USERNAME`) | `ADMIN_BOOTSTRAP_PASSWORD`, default `admin` | All |
| `developer` | `devpassword` | All except `manage_users` |
| `viewer` | `viewpassword` | `read_workspace`, `download_artifacts` |

These accounts are for local use. The `UserRepository` interface (`backend/app/security/repository.py`) is the place to plug in a real user store.

## File access

All workspace reads go through `PathValidator` (`backend/app/security/path_validator.py`):

- Project ids must match `^[a-zA-Z0-9_-]+$` and artifact names `^[a-zA-Z0-9_.-]+$`, which rules out `..` and slashes.
- Every resolved path must stay inside its root (`workspace/` or `dist/`), including after following symlinks.
- Hidden files and folders are refused, as are `.env`, `.git`, `node_modules`, `__pycache__`, `.pytest_cache`, `.next` and the compiler lock.
- File previews are limited to 2 MB of text; binary files are refused with 415.
- The workspace file list skips dependency, build and cache folders and stops at 2,000 entries.

## Generated code

- Generated Python and TSX are syntax-checked before they are written.
- Build verification compiles the backend and runs its tests in a scratch copy, never in the live workspace.
- Packaging re-hashes the workspace and refuses to build a bundle if anything changed after generation.

## Paid model calls

Model calls cost money on the owner's provider account, so each one is opt-in:

| Feature | Needs |
|---|---|
| Prompt planning with a model | `OPENAI_API_KEY` (otherwise built-in blueprints are used) |
| AI code fill | The key and either `GENESIS_CODE_FILL=1` or `options.ai_code_fill: true` for one run |
| Model repair of a failing build | The key and `GENESIS_REPAIR_WITH_LLM=1` |

AI code fill output is checked file by file before it is written. A file is rejected if it does not parse or export a default component, imports anything other than React, Next.js and the app's own `lib` and `components` files, or contains web addresses, environment variables, browser storage, `eval`, `dangerouslySetInnerHTML` or script tags. If the filled files break the frontend checks, all of them are put back.

Tests and CI never call a paid API: the key is blank in CI, and the tests that cover model features point the client at a local stand-in through `OPENAI_BASE_URL`.

## Request handling

- Blocking file and compiler work runs in worker threads (`FileSystemService`, `CompilerService`), so one long compile does not stall other requests.
- CORS allows only the origins in `ALLOWED_ORIGINS` (default `http://localhost:3000,http://127.0.0.1:3000`).

## Before exposing the API

1. Set `SECRET_KEY` to a long random value. The default in `config.py` is public.
2. Set `ADMIN_BOOTSTRAP_PASSWORD`, and remove or replace the `developer` and `viewer` accounts.
3. Set `ALLOWED_ORIGINS` to the dashboard's real address.
4. Serve the API and dashboard over HTTPS, because tokens travel in headers and, for the event stream, in the URL.
5. Keep `OPENAI_API_KEY` in the environment or `backend/.env`, never in the repository. `.env` files are ignored by git.
6. Put a reverse proxy with request size limits and rate limiting in front of the API.

## Reporting a problem

Report security issues privately to the repository owner rather than in a public issue.
