#!/usr/bin/env python3
"""
M38 Validation -- Dashboard Plan Review Flow
============================================
The dashboard's "Start from a prompt" page (/compiler/prompt) proposes a plan,
lets the user edit it, then approves and generates. This script drives the same
API calls the page makes, with the same edits, and checks the outcome:

  1. Backend health and authentication
  2. POST /genesis/propose returns an editable plan that needs approval
  3. Generation is refused without approval (no workspace created)
  4. The plan is edited like the UI does: rename, remove an entity (and its
     field definitions), add an entity, add a page, repeat an existing page
  5. POST /genesis/approve-and-generate accepts the edited plan
  6. The generated app reflects the edits (routers, pages, navigation)
  7. GET /projects/{id}/verification returns the checks the page shows
  8. Frontend files for the page exist and its unit tests pass (vitest)

Usage:
    python scripts/validate_m38.py [--backend-url http://127.0.0.1:8000] [--skip-vitest]
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _validation_common import (  # noqa: E402
    CRM_PROMPT, REPO_ROOT, WORKSPACE_ROOT, Checks, find_npm, http, login, require_backend, run, tail,
)

PROJECT_ID = "reviewed_crm_app_001"
FRONTEND = REPO_ROOT / "frontend"


def main() -> None:
    parser = argparse.ArgumentParser(description="M38 plan review flow validation")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--api-prefix", default="/api/v1")
    parser.add_argument("--username", default="developer")
    parser.add_argument("--password", default="devpassword")
    parser.add_argument("--skip-vitest", action="store_true")
    args = parser.parse_args()

    checks = Checks()
    base = args.backend_url.rstrip("/")
    api = f"{base}{args.api_prefix}"
    print("\nM38 Validation -- Dashboard Plan Review Flow\n" + "=" * 60)

    print("\n1. Backend health and authentication")
    require_backend(checks, base)
    auth = login(checks, api, args.username, args.password)
    if not auth:
        checks.finish("M38")

    ws = WORKSPACE_ROOT / PROJECT_ID
    shutil.rmtree(ws, ignore_errors=True)

    print("\n2. Propose")
    status, body, _ = http("POST", f"{api}/genesis/propose", headers=auth, data=json.dumps({
        "prompt": CRM_PROMPT, "project_id": PROJECT_ID,
        "preferences": {"frontend": "nextjs", "backend": "fastapi"},
    }).encode(), timeout=120)
    data = (body or {}).get("data") or {}
    plan = data.get("plan")
    checks.check(status == 200 and bool(plan), "POST /genesis/propose", f"HTTP {status}")
    if not plan:
        checks.finish("M38")
    checks.check(data.get("editable") is True and data.get("requires_approval_before_generation") is True,
                 "plan is editable and needs approval")
    checks.check(not ws.exists(), "proposing writes no workspace")
    checks.check(len(plan.get("entities", [])) >= 2, "plan has entities to edit", str(plan.get("entities")))

    print("\n3. Approval required")
    status, _, _ = http("POST", f"{api}/genesis/approve-and-generate", headers=auth, data=json.dumps({
        "plan": plan, "approval": {"approved": False},
    }).encode())
    checks.check(status == 400 and not ws.exists(), "unapproved plan is refused", f"HTTP {status}")

    print("\n4. Edit the plan like the page does")
    removed = plan["entities"][-1]
    plan["name"] = "Reviewed CRM"
    plan["entities"] = [e for e in plan["entities"] if e != removed] + ["Invoice"]
    plan["entity_definitions"] = [d for d in plan.get("entity_definitions", []) if d["name"] != removed]
    already = plan["pages"][0]
    plan["pages"] = plan["pages"] + ["Billing", f" {already.lower()} "]
    checks.ok("edited plan", f"removed {removed}, added Invoice, a Billing page and a repeat of {already}")

    print("\n5. Approve and generate")
    status, body, _ = http("POST", f"{api}/genesis/approve-and-generate", headers=auth, data=json.dumps({
        "plan": plan,
        "approval": {"approved": True, "approved_by": "dashboard", "notes": "Approved from the dashboard plan review."},
    }).encode(), timeout=600)
    result = (body or {}).get("data") or {}
    manifest = result.get("manifest") or {}
    checks.check(status == 200 and result.get("project_id") == PROJECT_ID, "POST /genesis/approve-and-generate",
                 f"HTTP {status}")
    checks.check(manifest.get("build_status") == "SUCCESS", "build_status SUCCESS", str(manifest.get("build_status")))

    print("\n6. Generated app reflects the edits")
    sys.path.insert(0, str(REPO_ROOT))
    from genesis_engine.plugins.implementations.fastapi_generators.models_generator import pluralize
    routers = ws / "backend/app/routers"
    checks.check((routers / f"{pluralize('Invoice')}.py").exists(), "Invoice router generated")
    checks.check(not (routers / f"{pluralize(removed)}.py").exists(), f"{removed} router not generated")
    approved = json.loads((ws / "artifacts/approved_plan.json").read_text(encoding="utf-8"))
    layout = (ws / "frontend/app/layout.tsx").read_text(encoding="utf-8")
    checks.check('"Reviewed CRM"' in layout, "renamed app in layout")
    checks.check('href: "/billing"' in layout and (ws / "frontend/app/billing/page.tsx").exists(),
                 "added Billing page and nav link")
    checks.check(approved["pages"].count(already) == 1 and len(approved["pages"]) == len(plan["pages"]) - 1,
                 "repeated page was merged instead of failing", str(approved["pages"]))
    checks.check("Invoice" in json.dumps(approved), "approved_plan.json stores the edited plan")

    print("\n7. Verification shown on the page")
    status, body, _ = http("GET", f"{api}/genesis/projects/{PROJECT_ID}/verification", headers=auth)
    verification = (body or {}).get("data") or {}
    checks.check(status == 200 and verification.get("status") == "PASSED", "verification PASSED",
                 f"HTTP {status}, {verification.get('status')}")
    tests = next((c for c in verification.get("checks", []) if c["name"] == "backend_tests"), {})
    checks.check("passed" in tests.get("detail", ""), "generated tests ran for the edited plan", tests.get("detail", ""))

    print("\n8. Frontend page and unit tests")
    for rel in ("src/app/(app)/compiler/prompt/page.tsx",
                "src/components/compiler/plan-review/PromptPlanner.tsx",
                "src/components/compiler/plan-review/planApi.ts",
                "tests/plan-review.test.tsx"):
        checks.check((FRONTEND / rel).exists(), f"frontend/{rel} exists")
    if args.skip_vitest:
        checks.ok("vitest skipped (--skip-vitest)")
    elif not (FRONTEND / "node_modules").exists():
        checks.fail("vitest", "run `npm ci` in frontend/ first, or pass --skip-vitest")
    else:
        rc, out = run([find_npm(), "exec", "--", "vitest", "run", "tests/plan-review.test.tsx"], FRONTEND, timeout=300)
        summary = next((line for line in out.splitlines() if "Tests" in line), "")
        checks.check(rc == 0, "plan review unit tests pass", summary.strip() if rc == 0 else tail(out, 25))

    checks.finish("M38")


if __name__ == "__main__":
    main()
