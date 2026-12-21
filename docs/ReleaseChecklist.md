# Release Checklist

Work through this list on the `main` commit you intend to tag. Every item must pass; do not skip a check to make a release. The current state of the release is in [Release notes and freeze](ReleaseFreeze.md).

## 1. Automated checks

- [ ] CI is green on the commit (both the Python and the Dashboard jobs).
- [ ] `python scripts/quality_gate.py` passes locally, offline. It runs the engine and backend tests, the contract check, the determinism check, and the dashboard lint, type check, unit tests and production build.
- [ ] `python scripts/validate_m37.py` passes against a running backend (end-to-end generation).
- [ ] `python scripts/validate_m41.py` passes (AI code fill against a local stand-in model, no paid calls).
- [ ] `python scripts/benchmark.py` passes, and its timings are in line with [BenchmarkReport.md](BenchmarkReport.md).
- [ ] The CI job "Dashboard end-to-end (browser)" passed on the release commit. Locally: `python scripts/quality_gate.py --e2e` with the backend and dashboard running.

## 2. Manual checks

- [ ] Sign in to the dashboard as `developer`, propose a plan from a prompt, approve it, and confirm the run shows `SUCCESS`.
- [ ] Open the run's planning report, architecture, workspace and artifacts pages, and download the bundle.
- [ ] Unzip the bundle and start the generated app with its own README's instructions.
- [ ] Sign in as `viewer` and confirm that generating is refused and downloading works.
- [ ] `docker compose up --build` starts all three services and `GET /health` returns `{"status":"ok"}`.

## 3. Code and security

- [ ] No secrets, keys or `.env` files are committed (`git ls-files | grep -i "\.env"` lists only `.env.example`).
- [ ] Every model-based feature is off by default, and no test or check calls a paid model.
- [ ] Every API route that reads or writes files validates the project id and path with `PathValidator`.
- [ ] New routes have a permission check and appear in the [API reference](API.md).
- [ ] No placeholder code (`NotImplementedError`, `pass`-only functions, test-only environment switches) in production modules.

## 4. Documentation

- [ ] README, [Configuration](Configuration.md), [API reference](API.md) and [Deployment](Deployment.md) match the code: routes, settings, defaults and ports.
- [ ] [MILESTONES.md](project/MILESTONES.md) and [DEVELOPMENT_LOG.md](project/DEVELOPMENT_LOG.md) describe the release.
- [ ] Version numbers in `backend/main.py`, `frontend/package.json` and [ReleaseFreeze.md](ReleaseFreeze.md) agree.

## 5. Tag

```bash
git checkout main && git pull
git tag -a v1.0.0 -m "GenesisWeb AI 1.0.0"
git push origin v1.0.0
```
