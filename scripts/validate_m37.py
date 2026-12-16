#!/usr/bin/env python3
"""
M37 Validation -- Build Verification and Repair Loop
====================================================
Checks that every generation is built and tested before it is packaged, and
that the result is reported honestly:

  1. Backend health and authentication
  2. Generate verified_crm_app_001 through propose -> approve-and-generate
  3. Manifest build_status comes from the checks (SUCCESS), not a hardcoded value
  4. GET /projects/{id}/verification returns the four checks; the generated tests ran and passed
  5. planning_report.json and build_verification.json carry the same result
  6. Verification ran on a scratch copy: no database or bytecode left in the workspace
  7. Unknown projects return 404 from the verification endpoint
  8. Repair loop (local, scripted agent, no API calls): a broken file is fixed and
     re-verified; unsafe edits (tests, new files, paths outside the project) are
     rejected and a failed repair is rolled back

Usage:
    python scripts/validate_m37.py [--backend-url http://127.0.0.1:8000]

The backend must run in an environment with pytest and httpx<0.28 installed
(see backend/requirements.txt), otherwise backend_tests is reported as SKIPPED.
"""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _validation_common import (  # noqa: E402
    CRM_PROMPT, REPO_ROOT, WORKSPACE_ROOT, Checks, http, login,
    propose_and_generate, require_backend,
)

PROJECT_ID = "verified_crm_app_001"
EXPECTED_CHECKS = {"backend_compile", "backend_tests", "frontend_syntax", "frontend_build"}


class _ScriptedFixer:
    name = "scripted-fixer"

    def __init__(self, path: str, content: str):
        self.path, self.content = path, content

    def propose(self, result, files):
        return {self.path: self.content} if self.path in files else {}


class _UnsafeAgent:
    name = "scripted-unsafe"

    def propose(self, result, files):
        return {
            "backend/tests/test_api.py": "def test_ok():\n    assert True\n",
            "backend/app/injected.py": "x = 1\n",
            "../escaped.py": "x = 1\n",
        }


def _repair_demo(checks: Checks, app_dir: Path) -> None:
    sys.path.insert(0, str(REPO_ROOT))
    from genesis_engine.verification import BuildVerifier, CheckStatus, RepairLoop

    verifier = BuildVerifier(run_frontend_build=False)
    with tempfile.TemporaryDirectory(prefix="m37_repair_") as tmp:
        project = Path(tmp) / "project"
        shutil.copytree(app_dir, project, ignore=shutil.ignore_patterns("artifacts", "__pycache__", "*.db"))
        target = "backend/app/schemas.py"
        original = (project / target).read_text(encoding="utf-8")
        (project / target).write_text(original + "\ndef broken(:\n", encoding="utf-8")

        broken = verifier.verify(project)
        checks.check(broken.status == CheckStatus.FAILED, "broken schemas.py fails verification",
                     ", ".join(f"{c.name}={c.status.value}" for c in broken.checks))
        compile_check = next(c for c in broken.checks if c.name == "backend_compile")
        checks.check(target in compile_check.files, "failure points at the broken file", str(compile_check.files))

        fixed = RepairLoop(verifier, _ScriptedFixer(target, original), max_attempts=2).run(project, broken)
        checks.check(fixed.status == CheckStatus.PASSED and fixed.repaired,
                     "repair loop fixes the file and re-verifies", fixed.note or "")
        checks.check(len(fixed.repairs) == 1 and fixed.repairs[0].files_changed == [target],
                     "repair attempt is recorded", json.dumps([r.model_dump(mode="json") for r in fixed.repairs]))

        (project / target).write_text(original + "\ndef broken(:\n", encoding="utf-8")
        tests_before = (project / "backend/tests/test_api.py").read_text(encoding="utf-8")
        unsafe = RepairLoop(verifier, _UnsafeAgent(), max_attempts=2).run(project, verifier.verify(project))
        rejected = set(unsafe.repairs[0].rejected_files) if unsafe.repairs else set()
        checks.check(unsafe.status == CheckStatus.FAILED and not unsafe.repaired,
                     "unsafe repair does not count as a fix")
        checks.check({"backend/tests/test_api.py", "backend/app/injected.py", "../escaped.py"} <= rejected,
                     "edits to tests, new files and outside paths are rejected", str(sorted(rejected)))
        checks.check((project / "backend/tests/test_api.py").read_text(encoding="utf-8") == tests_before
                     and not (project / "backend/app/injected.py").exists()
                     and not (project.parent / "escaped.py").exists(),
                     "nothing outside the allowed files was written")


def main() -> None:
    parser = argparse.ArgumentParser(description="M37 build verification validation")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--api-prefix", default="/api/v1")
    parser.add_argument("--username", default="developer")
    parser.add_argument("--password", default="devpassword")
    args = parser.parse_args()

    checks = Checks()
    base = args.backend_url.rstrip("/")
    api = f"{base}{args.api_prefix}"
    print("\nM37 Validation -- Build Verification and Repair Loop\n" + "=" * 60)

    print("\n1. Backend health and authentication")
    require_backend(checks, base)
    auth = login(checks, api, args.username, args.password)
    if not auth:
        checks.finish("M37")

    print("\n2. Generate")
    if propose_and_generate(checks, api, auth, PROJECT_ID, CRM_PROMPT) is None:
        checks.finish("M37")
    app_dir = WORKSPACE_ROOT / PROJECT_ID

    print("\n3. Manifest")
    status, body, _ = http("GET", f"{api}/genesis/projects/{PROJECT_ID}/manifest", headers=auth)
    manifest = (body or {}).get("data") or {}
    checks.check(status == 200 and manifest.get("build_status") == "SUCCESS",
                 "manifest build_status is SUCCESS", f"got {manifest.get('build_status')}")
    checks.check("ProjectDocsGenerator" in (manifest.get("plugin_versions") or {}),
                 "manifest lists the docs generator")

    print("\n4. Verification endpoint")
    status, body, _ = http("GET", f"{api}/genesis/projects/{PROJECT_ID}/verification", headers=auth)
    result = (body or {}).get("data") or {}
    by_name = {c["name"]: c for c in result.get("checks", [])}
    checks.check(status == 200 and result.get("status") == "PASSED", "verification status is PASSED",
                 f"HTTP {status}, status={result.get('status')}")
    checks.check(set(by_name) == EXPECTED_CHECKS, "all four checks reported", str(sorted(by_name)))
    for name in ("backend_compile", "frontend_syntax"):
        checks.check(by_name.get(name, {}).get("status") == "PASSED", f"{name} passed",
                     by_name.get(name, {}).get("detail", ""))
    tests = by_name.get("backend_tests", {})
    checks.check(tests.get("status") == "PASSED" and "passed" in tests.get("detail", ""),
                 "generated pytest suite ran and passed", tests.get("detail", ""))
    fe_build = by_name.get("frontend_build", {})
    checks.check(fe_build.get("status") in {"PASSED", "SKIPPED"}, "frontend_build passed or was skipped on purpose",
                 fe_build.get("detail", ""))

    print("\n5. Report artifacts")
    report = json.loads((app_dir / "artifacts/planning_report.json").read_text(encoding="utf-8"))
    stored = json.loads((app_dir / "artifacts/build_verification.json").read_text(encoding="utf-8"))
    checks.check(report.get("build_verification", {}).get("status") == stored.get("status") == "PASSED",
                 "planning_report and build_verification.json agree")
    status, _, headers = http("GET", f"{api}/genesis/projects/{PROJECT_ID}/artifacts/build_verification.json",
                              headers=auth)
    checks.check(status == 200, "build_verification.json downloadable", f"HTTP {status}")

    print("\n6. Workspace left clean")
    checks.check(not list(app_dir.rglob("*.db")), "no SQLite database in the workspace")
    checks.check(not list(app_dir.rglob("__pycache__")), "no bytecode in the workspace")

    print("\n7. Unknown project")
    status, _, _ = http("GET", f"{api}/genesis/projects/does_not_exist_m37/verification", headers=auth)
    checks.check(status == 404, "unknown project returns 404", f"HTTP {status}")

    print("\n8. Repair loop (local, no API calls)")
    _repair_demo(checks, app_dir)

    checks.finish("M37")


if __name__ == "__main__":
    main()
