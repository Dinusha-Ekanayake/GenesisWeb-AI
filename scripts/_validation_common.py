"""
Shared helpers for the milestone validation runners (validate_m35.py onward).

Each runner talks to a live Genesis backend over HTTP, exactly like the earlier
validate_mNN.py scripts, but reuses these helpers instead of copying them.
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = REPO_ROOT / "workspace"

CRM_PROMPT = (
    "Create a CRM for a sales team with customers, deals, activities, "
    "reports, team roles, and settings."
)


class Checks:
    def __init__(self) -> None:
        self.failures: list = []

    def ok(self, label: str, detail: str = "") -> None:
        print(f"  [PASS] {label}" + (f"  -- {detail}" if detail else ""))

    def fail(self, label: str, detail: str = "") -> None:
        print(f"  [FAIL] {label}" + (f"  -- {detail}" if detail else ""))
        self.failures.append(label)

    def check(self, condition: bool, label: str, detail: str = "") -> bool:
        (self.ok if condition else self.fail)(label, detail)
        return condition

    def finish(self, milestone: str) -> None:
        print()
        print("=" * 60)
        if self.failures:
            print(f"RESULT: FAIL  ({len(self.failures)} {milestone} check(s) failed)")
            for label in self.failures:
                print(f"  - {label}")
            sys.exit(1)
        print(f"RESULT: PASS  (all {milestone} checks passed)")


def http(method, url, *, headers=None, data=None, timeout=180):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else {}), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw), dict(exc.headers)
        except Exception:
            return exc.code, {"detail": raw}, dict(exc.headers)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return None, str(exc), {}


def login(checks: Checks, api: str, username: str, password: str):
    import urllib.parse
    payload = urllib.parse.urlencode({"username": username, "password": password}).encode()
    status, body, _ = http(
        "POST", f"{api}/auth/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"}, data=payload,
    )
    token = body.get("access_token") if isinstance(body, dict) else None
    if not checks.check(status == 200 and bool(token), "POST /auth/token", f"HTTP {status}"):
        return None
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def require_backend(checks: Checks, base: str) -> None:
    status, body, _ = http("GET", f"{base}/health")
    if status != 200:
        checks.fail("GET /health", str(body))
        print("\n  Genesis backend unreachable. Start it with:")
        print("    cd backend && python -m uvicorn main:app --port 8000")
        sys.exit(1)
    checks.ok("GET /health")


def propose_and_generate(checks: Checks, api: str, auth: dict, project_id: str, prompt: str):
    ws = WORKSPACE_ROOT / project_id
    if ws.exists():
        shutil.rmtree(ws, ignore_errors=True)
    status, body, _ = http("POST", f"{api}/genesis/propose", headers=auth, data=json.dumps({
        "prompt": prompt,
        "project_id": project_id,
        "preferences": {"frontend": "nextjs", "backend": "fastapi", "database": "postgresql"},
    }).encode(), timeout=60)
    plan = (body.get("data") or {}).get("plan") if isinstance(body, dict) else None
    if not checks.check(status == 200 and bool(plan), f"POST /genesis/propose ({project_id})", f"HTTP {status}"):
        return None
    status, body, _ = http("POST", f"{api}/genesis/approve-and-generate", headers=auth, data=json.dumps({
        "plan": plan,
        "approval": {"approved": True, "approved_by": "validation", "notes": "automated validation"},
    }).encode(), timeout=600)
    data = body.get("data") if isinstance(body, dict) else None
    if not checks.check(status == 200 and bool(data), f"POST /genesis/approve-and-generate ({project_id})",
                        f"HTTP {status}: {str(body)[:300] if status != 200 else ''}"):
        return None
    return data


def generate_spec(checks: Checks, api: str, auth: dict, spec: dict):
    ws = WORKSPACE_ROOT / spec["project_id"]
    if ws.exists():
        shutil.rmtree(ws, ignore_errors=True)
    status, body, _ = http("POST", f"{api}/genesis/generate", headers=auth,
                           data=json.dumps(spec).encode(), timeout=600)
    data = body.get("data") if isinstance(body, dict) else None
    checks.check(status == 200 and bool(data), f"POST /genesis/generate ({spec['project_id']})", f"HTTP {status}")
    return data


def find_npm() -> str:
    for candidate in ("npm.cmd", "npm"):
        found = shutil.which(candidate)
        if found:
            return found
    return "npm"


def run(cmd, cwd: Path, timeout: int = 600, env=None):
    try:
        result = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                                timeout=timeout, env={**os.environ, **(env or {})})
        return result.returncode, result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        return -1, f"timeout after {timeout}s"
    except FileNotFoundError as exc:
        return -2, str(exc)


def tail(text: str, lines: int = 15) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])
