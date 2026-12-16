#!/usr/bin/env python3
"""
M36 Validation -- Generated Backend Test Suite
==============================================
Checks that every generated backend ships a pytest suite that passes on its own:

  1. Backend health and authentication
  2. Generate tested_crm_app_001 (CRM prompt) and a no-entity app
  3. Test files exist: tests/conftest.py, tests/test_api.py, pytest.ini, requirements-dev.txt
  4. test_api.py covers health plus create/list/get/update/delete and 404s for every entity
  5. pytest passes inside each generated backend (isolated SQLite, no genesis_app.db created)

Usage:
    python scripts/validate_m36.py [--backend-url http://127.0.0.1:8000]

The current Python environment must have the generated backend's requirements
(fastapi, sqlalchemy, pydantic) plus pytest and httpx<0.28 installed.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _validation_common import (  # noqa: E402
    CRM_PROMPT, WORKSPACE_ROOT, Checks, generate_spec, login,
    propose_and_generate, require_backend, run, tail,
)

PROJECT_ID = "tested_crm_app_001"
NO_ENTITY_ID = "tested_no_entities_001"


def _pytest(checks: Checks, backend_dir: Path, label: str) -> None:
    db_file = backend_dir / "genesis_app.db"
    db_file.unlink(missing_ok=True)
    rc, out = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], backend_dir, timeout=300)
    summary = out.strip().splitlines()[-1] if out.strip() else ""
    checks.check(rc == 0, f"pytest passes ({label})", summary if rc == 0 else tail(out, 25))
    checks.check(not db_file.exists(), f"tests did not touch genesis_app.db ({label})")


def main() -> None:
    parser = argparse.ArgumentParser(description="M36 generated backend tests validation")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--api-prefix", default="/api/v1")
    parser.add_argument("--username", default="developer")
    parser.add_argument("--password", default="devpassword")
    args = parser.parse_args()

    checks = Checks()
    base = args.backend_url.rstrip("/")
    api = f"{base}{args.api_prefix}"
    print("\nM36 Validation -- Generated Backend Test Suite\n" + "=" * 60)

    print("\n1. Backend health and authentication")
    require_backend(checks, base)
    auth = login(checks, api, args.username, args.password)
    if not auth:
        checks.finish("M36")

    print("\n2. Generate")
    if propose_and_generate(checks, api, auth, PROJECT_ID, CRM_PROMPT) is None:
        checks.finish("M36")
    generate_spec(checks, api, auth, {
        "project_id": NO_ENTITY_ID, "name": "Studio Site", "description": "A small studio website.",
        "pages": ["Home", "About"], "components": [],
    })

    backend = WORKSPACE_ROOT / PROJECT_ID / "backend"
    print("\n3. Test files")
    for rel in ("tests/__init__.py", "tests/conftest.py", "tests/test_api.py", "pytest.ini", "requirements-dev.txt"):
        checks.check((backend / rel).exists(), f"backend/{rel} exists")
    dev_reqs = (backend / "requirements-dev.txt").read_text(encoding="utf-8")
    checks.check("-r requirements.txt" in dev_reqs and "pytest" in dev_reqs and "httpx" in dev_reqs,
                 "requirements-dev.txt extends requirements.txt with pytest and httpx")
    conftest = (backend / "tests/conftest.py").read_text(encoding="utf-8")
    checks.check('os.environ["DATABASE_URL"]' in conftest, "conftest isolates the database")

    print("\n4. Coverage of generated tests")
    tests = (backend / "tests/test_api.py").read_text(encoding="utf-8")
    checks.check("def test_health(" in tests, "health test present")
    plan = json.loads((WORKSPACE_ROOT / PROJECT_ID / "artifacts/approved_plan.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(WORKSPACE_ROOT.parent))
    from genesis_engine.plugins.implementations.fastapi_generators.models_generator import pluralize
    for entity in plan.get("entities", []):
        plural = pluralize(entity)
        checks.check(f"def test_{plural}_crud_round_trip(" in tests, f"CRUD round trip for {entity}")
        checks.check(f"def test_{plural}_missing_item_returns_404(" in tests, f"404 checks for {entity}")

    print("\n5. Run generated suites")
    _pytest(checks, backend, PROJECT_ID)
    _pytest(checks, WORKSPACE_ROOT / NO_ENTITY_ID / "backend", NO_ENTITY_ID)

    checks.finish("M36")


if __name__ == "__main__":
    main()
