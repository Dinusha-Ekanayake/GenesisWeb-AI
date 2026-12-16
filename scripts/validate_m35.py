#!/usr/bin/env python3
"""
M35 Validation -- Runnable Generated App Shell
==============================================
Checks that a generated app runs as a whole, not just page by page:

  1. Backend health and authentication
  2. Generate runnable_crm_app_001 (CRM prompt) through propose + approve-and-generate
  3. Frontend shell: layout.tsx uses the app name and links every section; home page exists
  4. No duplicate static page shadows an entity page (e.g. /team next to /teams)
  5. Generated backend: DATABASE_URL from env, CORS middleware, app title
  6. README.md, Docker templates and compose file
  7. Live backend: boots on a free port, answers CORS preflight from http://localhost:3000
  8. npm install + npm run build of the generated frontend (skip with --skip-npm)
  9. No-entity app (direct /generate) still builds a shell with a home page and CORS

Usage:
    python scripts/validate_m35.py [--backend-url http://127.0.0.1:8000] [--skip-npm]
"""
import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _validation_common import (  # noqa: E402
    CRM_PROMPT, WORKSPACE_ROOT, Checks, find_npm, generate_spec, login,
    propose_and_generate, require_backend, run, tail,
)

PROJECT_ID = "runnable_crm_app_001"
NO_ENTITY_ID = "runnable_no_entities_001"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _live_backend_checks(checks: Checks, backend_dir: Path) -> None:
    port = _free_port()
    env = {**os.environ, "DATABASE_URL": "sqlite:///" + (backend_dir / "m35_live.db").as_posix()}
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
        cwd=str(backend_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    try:
        base = f"http://127.0.0.1:{port}"
        up = False
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"{base}/health", timeout=1) as r:
                    up = r.status == 200
                    break
            except Exception:
                time.sleep(0.25)
        if not checks.check(up, "generated backend boots and /health returns 200"):
            return
        req = urllib.request.Request(f"{base}/api/v1/customers/", method="OPTIONS", headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                allow = r.headers.get("access-control-allow-origin")
                checks.check(allow == "http://localhost:3000", "CORS preflight allows http://localhost:3000",
                             f"allow-origin={allow}")
        except Exception as exc:
            checks.fail("CORS preflight allows http://localhost:3000", str(exc))
        checks.check((backend_dir / "m35_live.db").exists(), "DATABASE_URL override is honoured")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        (backend_dir / "m35_live.db").unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="M35 runnable generated app validation")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--api-prefix", default="/api/v1")
    parser.add_argument("--username", default="developer")
    parser.add_argument("--password", default="devpassword")
    parser.add_argument("--skip-npm", action="store_true")
    args = parser.parse_args()

    checks = Checks()
    base = args.backend_url.rstrip("/")
    api = f"{base}{args.api_prefix}"
    print("\nM35 Validation -- Runnable Generated App Shell\n" + "=" * 60)

    print("\n1. Backend health and authentication")
    require_backend(checks, base)
    auth = login(checks, api, args.username, args.password)
    if not auth:
        checks.finish("M35")

    print("\n2. Generate")
    if propose_and_generate(checks, api, auth, PROJECT_ID, CRM_PROMPT) is None:
        checks.finish("M35")
    ws = WORKSPACE_ROOT / PROJECT_ID
    spec_name = __import__("json").loads((ws / "spec.json").read_text(encoding="utf-8"))["name"]

    print("\n3. Frontend shell")
    layout = (ws / "frontend/app/layout.tsx").read_text(encoding="utf-8")
    checks.check("import Link from 'next/link'" in layout, "layout.tsx imports next/link")
    checks.check(f'title: {__import__("json").dumps(spec_name)}' in layout, "layout.tsx title is the app name", spec_name)
    checks.check('className="app-nav"' in layout and "NAV_ITEMS.map" in layout, "layout.tsx renders navigation")
    for slug in ("customers", "deals", "activities", "settings", "reports"):
        checks.check(f'href: "/{slug}"' in layout, f"navigation links /{slug}")
    home = ws / "frontend/app/page.tsx"
    checks.check(home.exists(), "frontend/app/page.tsx (home) exists")
    if home.exists():
        home_src = home.read_text(encoding="utf-8")
        checks.check("card-grid" in home_src and 'href: "/customers"' in home_src, "home page links sections")
    css = (ws / "frontend/app/globals.css").read_text(encoding="utf-8")
    for cls in (".app-header", ".app-nav", ".nav-link", ".card-grid", ".card"):
        checks.check(cls in css, f"globals.css defines {cls}")

    print("\n4. Static pages shadowed by entities")
    checks.check((ws / "frontend/app/teams/page.tsx").exists(), "entity page /teams exists")
    checks.check(not (ws / "frontend/app/team/page.tsx").exists(), "no duplicate static /team page")

    print("\n5. Generated backend wiring")
    database = (ws / "backend/app/database.py").read_text(encoding="utf-8")
    checks.check('os.getenv("DATABASE_URL"' in database, "database.py reads DATABASE_URL")
    main_py = (ws / "backend/app/main.py").read_text(encoding="utf-8")
    checks.check("CORSMiddleware" in main_py and "ALLOWED_ORIGINS" in main_py, "main.py adds configurable CORS")
    checks.check(f'FastAPI(title={__import__("json").dumps(spec_name)})' in main_py, "FastAPI title is the app name")
    env_example = (ws / "backend/.env.example").read_text(encoding="utf-8")
    checks.check("ALLOWED_ORIGINS=" in env_example, "backend/.env.example documents ALLOWED_ORIGINS")

    print("\n6. README and Docker")
    readme = ws / "README.md"
    checks.check(readme.exists(), "README.md exists")
    if readme.exists():
        text = readme.read_text(encoding="utf-8")
        checks.check(text.startswith(f"# {spec_name}"), "README title is the app name")
        checks.check("uvicorn app.main:app" in text and "npm run dev" in text, "README has run instructions")
        checks.check("/api/v1/customers/" in text, "README documents entity endpoints")
    fe_docker = (ws / "Dockerfile.frontend").read_text(encoding="utf-8")
    checks.check("RUN npm run build" in fe_docker and "NEXT_PUBLIC_API_BASE_URL" in fe_docker,
                 "Dockerfile.frontend builds with the API URL")
    be_docker = (ws / "Dockerfile.backend").read_text(encoding="utf-8")
    checks.check("DATABASE_URL=sqlite:////data/" in be_docker, "Dockerfile.backend stores SQLite on /data")
    compose = (ws / "docker-compose.yml").read_text(encoding="utf-8")
    checks.check('"8010:8000"' in compose and "app_data:/data" in compose, "compose maps API to 8010 with a volume")

    print("\n7. Live generated backend")
    _live_backend_checks(checks, ws / "backend")

    print("\n8. Generated frontend build")
    if args.skip_npm:
        print("  (skipped: --skip-npm)")
    else:
        npm = find_npm()
        rc, out = run([npm, "install", "--no-audit", "--no-fund"], ws / "frontend", timeout=600)
        if checks.check(rc == 0, "npm install", f"exit {rc}"):
            rc, out = run([npm, "run", "build"], ws / "frontend", timeout=600)
            checks.check(rc == 0, "npm run build", f"exit {rc}" + ("" if rc == 0 else "\n" + tail(out)))
            checks.check("○ /" in out or "/ " in out, "build output lists the / route")

    print("\n9. No-entity app")
    data = generate_spec(checks, api, auth, {
        "project_id": NO_ENTITY_ID, "name": "Studio Site", "description": "A small studio website.",
        "pages": ["Home", "About", "Contact"], "components": ["Navbar"],
    })
    if data:
        ne = WORKSPACE_ROOT / NO_ENTITY_ID
        checks.check((ne / "frontend/app/page.tsx").exists(), "no-entity app has a home page")
        ne_layout = (ne / "frontend/app/layout.tsx").read_text(encoding="utf-8")
        checks.check('href: "/about"' in ne_layout, "no-entity layout links /about")
        ne_main = (ne / "backend/app/main.py").read_text(encoding="utf-8")
        checks.check("CORSMiddleware" in ne_main and "def health" in ne_main, "no-entity backend has CORS and /health")

    checks.finish("M35")


if __name__ == "__main__":
    main()
