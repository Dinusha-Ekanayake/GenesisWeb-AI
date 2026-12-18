# Dashboard Guide

The dashboard is the Next.js app in `frontend/`. It signs in to the platform API, turns a prompt or a specification into a generated app, and lets you inspect every run. This guide walks through each screen.

To start it, see the [Quick start](../README.md#quick-start). It expects the backend at `NEXT_PUBLIC_API_URL` (default `http://127.0.0.1:8000/api/v1`).

## Signing in

Open http://localhost:3000 and sign in with one of the built-in accounts (`developer` / `devpassword` for day-to-day work). The token is kept in the browser's local storage and sent with every request. Pages inside the app redirect to the sign-in page when there is no token. **Sign out** is in the header.

What each account can do is listed in [Security](Security.md#users-and-permissions). A `viewer` sees projects and can download artifacts, but the generate buttons return a permission error.

## Layout

| Area | What it holds |
|---|---|
| Global rail (left edge) | Icons for Projects, Runs, Compiler and Telemetry, the notification bell, and Settings at the bottom |
| Header | Breadcrumbs for the current page, the panel toggles and **Sign out** |
| Context panel | The full navigation list, including Search, Team and Settings. Toggle with `Ctrl + \` |
| Right panel | Supporting details for the current page. Toggle with `Ctrl + P` |

Panel visibility is remembered in the browser and can be reset in **Settings**.

## Generating an app from a prompt

1. Open **Compiler**, then **Or start from a prompt and review the plan first** (`/compiler/prompt`).
2. Describe the app in plain language and, if you like, give a project id. Press **Propose a plan**.
3. Review the proposed plan. You can edit the app name, project id and description, and add, rename or remove data entities, pages and components. Problems such as an empty name or no pages are listed under the form and block approval until fixed.
4. Optional: tick **Let AI write the placeholder pages and components**. This uses the server's OpenAI key and makes one paid call per placeholder file, 12 at most. Leave it unticked for a fully deterministic build.
5. Press **Approve and generate**. Generation, verification and packaging run on the server; the button shows progress.
6. The result, shown on the same screen, gives the build status (`SUCCESS`, `FAILED` or `UNVERIFIED`), the result of each verification check and, when code fill ran, what it wrote or rejected. **Open the run** goes to the run's overview.

Without an API key on the server, the plan comes from built-in blueprints matched to keywords in the prompt. The review step works the same way.

## Compiling a specification

**Compiler** (`/compiler`) also accepts a full JSON specification in the editor on the left:

- **Format** tidies the JSON.
- **Validate** (`Ctrl + S`) plans the specification and runs the rules without generating code, then shows whether it is valid or the error.
- **Run Compiler** (`Ctrl + Enter`) compiles it through the full pipeline.

The status panel on the right follows the run live through the event stream. When the run completes, **View latest known Run** opens it.

## Projects and runs

- **Projects** (`/projects`) lists every project the backend knows, with its latest status. Open one for its details.
- **Runs** (`/runs`) lists the latest run of each project. The backend keeps one run per project (the most recent compile), so a project's run id equals its project id.

Each run (`/projects/{id}/runs/{id}`) has an overview and five pages linked from it:

| Page | What it shows |
|---|---|
| Overview | Status, creation time and duration, the project, workspace and run ids, the specification the run was built from, and links to the other pages |
| Compiler | The stored compilation trace of the run, stage by stage, and a link to start a new compilation |
| Planning report | Integrity score, the result of every rule and any violations, with the nodes they affect |
| Architecture | The six planning graphs (features, pages, components, API, database, dependencies) as interactive diagrams |
| Workspace | A file tree of the generated project with a read-only preview of text files up to 2 MB |
| Artifacts | The planning artifacts and the deployment bundle, each with a download button |

Hidden and build folders (`.env`, `.git`, `node_modules`, `.next` and similar) are not shown in the workspace.

## Telemetry

**Telemetry** (`/telemetry`) sums up all projects: how many exist, how many have planning reports and artifact manifests, and the average planning time.

## Notifications

The bell in the global rail collects a notification whenever a run finishes, saying whether it compiled successfully or failed. A badge shows how many are unread. Open the panel to read them, follow one to its run, or **Mark all read**. The latest 50 are kept in the browser's local storage, so they survive a page reload.

## Search and the command palette

- **Search** (`/search`) finds projects and their latest runs by name, id or status. File contents and traces are not searched.
- The command palette (`Ctrl + K`, or `Cmd + K` on a Mac) lists every screen and the panel toggles. Type part of a name, move with the arrow keys, press Enter to choose and Escape to close.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl / Cmd + K` | Open the command palette |
| `Escape` | Close the command palette |
| `G` then `D` | Go to the dashboard home |
| `G` then `C` | Go to the Compiler |
| `G` then `P` | Go to Projects |
| `G` then `R` | Go to Runs |
| `Ctrl + \` | Show or hide the context panel |
| `Ctrl + P` | Show or hide the right panel |

The same list is in **Settings**.

## Settings

**Settings** (`/settings`) has the colour theme (light, dark or system), the panel preferences with a reset button, and the shortcut reference.

## Not available yet

**Team** (`/team`) is a placeholder: the backend has no team or membership API. Run history is limited to the latest run of each project.
