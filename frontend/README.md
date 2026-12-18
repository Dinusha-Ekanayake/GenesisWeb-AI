# GenesisWeb AI: Dashboard

The Next.js 14 app people use to plan, generate and inspect apps. It talks only to the [platform API](../backend/README.md). A walk-through of every screen is in the [Dashboard guide](../docs/DashboardGuide.md).

## Run it

With Node.js 20 and the backend running on port 8000:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000 and sign in as `developer` / `devpassword`.

The dashboard needs one setting, the API base address including `/api/v1`. It defaults to `http://127.0.0.1:8000/api/v1`; to change it, create `frontend/.env.local`:

```bash
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001/api/v1
```

Next.js reads `NEXT_PUBLIC_*` values when the dev server starts or the app is built, so restart or rebuild after changing it.

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Development server with hot reload on port 3000 |
| `npm run build` | Production build (standalone output, used by the Docker image) |
| `npm start` | Serve the production build |
| `npm run lint` | ESLint (Next.js rules) |
| `npm run typecheck` | TypeScript check without emitting files |
| `npm test` | Vitest unit tests, once |
| `npm run test:watch` | Vitest in watch mode |
| `npm run test:e2e` | Playwright end-to-end test (starts the dev server; needs the backend) |

## Layout

| Path | Contents |
|---|---|
| `src/app/login/` | Sign-in page |
| `src/app/(app)/` | Signed-in screens inside the app shell: projects, runs and their five run pages, compiler and prompt planner, telemetry, search, settings, team |
| `src/app/dashboard/` | Dashboard home, the API client and React Query hooks (`lib/`), and the spec editor, graph inspector and other panels (`components/`) |
| `src/components/layout/` | App shell: global rail, header, breadcrumbs, context and right panels |
| `src/components/compiler/` | Compiler workspace and the prompt plan review (`plan-review/`) |
| `src/components/run/` | The run overview and its report, architecture, workspace and artifacts pages |
| `src/components/notifications/` | Notification Center bell and its data hook |
| `src/components/commands/` | Command palette and its command list |
| `src/components/ui/` | Shared buttons, cards, badges, inputs and loading states |
| `src/lib/` | API base address (`config.ts`), sign-in (`auth/`), notifications store, view-model adapters (`genesis/`) |
| `tests/` | Vitest and React Testing Library tests |
| `e2e/` | Playwright test |

## How it calls the API

- The sign-in page posts to `/auth/token` and keeps the token in local storage (`genesis_token`). `AuthGuard` sends visitors without a token to `/login`.
- Data is fetched through the hooks in `src/app/dashboard/lib/hooks.ts`, which wrap `genesis-api.ts` with React Query for caching, loading and error states.
- API responses are turned into view models by `src/lib/genesis/adapters.ts`, so screens do not depend on the raw response shape.
- Live run status comes from the server-sent event stream `/genesis/events`.
- `python scripts/verify_contracts.py` (from the repository root) checks that every path the dashboard calls exists in the backend.

## Docker

`frontend/Dockerfile` builds a standalone production image. Pass the API address as a build argument, because it is fixed at build time:

```bash
docker build --build-arg NEXT_PUBLIC_API_URL=https://api.example.com/api/v1 -t genesisweb-dashboard frontend
```

See [Deployment](../docs/Deployment.md) for the full stack.
