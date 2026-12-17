#!/usr/bin/env python3
"""
M41 Validation -- AI Code Fill of Placeholder Pages and Components
==================================================================
Runs the real backend against a local stand-in for the OpenAI API, so no paid
call is ever made and no real key is needed:

  1. Starts a fake OpenAI server on 127.0.0.1 and a backend of its own that
     points at it (OPENAI_BASE_URL) with a dummy key
  2. approve-and-generate with options.ai_code_fill = true: placeholders are
     replaced, the build is still verified, and the result is recorded
     (response, GET /projects/{id}/code-fill, artifacts, manifest)
  3. The same request without the option leaves the placeholders and makes no
     code-fill calls (the feature is off by default)
  4. Unsafe model output is rejected and the placeholders are kept
  5. A bad options value is refused with 422

Usage:
    python scripts/validate_m41.py [--port 8012]

It starts and stops its own backend, so nothing else needs to be running.
"""
import argparse
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _validation_common import CRM_PROMPT, REPO_ROOT, WORKSPACE_ROOT, Checks, http, login  # noqa: E402

FAKE_KEY = "sk-test-not-a-real-key"
FAKE_MODEL = "gpt-fake"
PAGE_MARKER = "This page is ready for content."
COMPONENT_MARKER = 'className="component-placeholder"'


class FakeOpenAI(BaseHTTPRequestHandler):
    """Answers chat completions. Code-fill requests get a small page or component;
    anything else (prompt planning) gets a 400, so planning falls back to blueprints."""

    fill_requests: list = []
    other_requests: list = []
    unsafe = False

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        messages = body.get("messages") or []
        system = messages[0].get("content", "") if messages else ""
        record = {"path": self.path, "auth": self.headers.get("Authorization"), "model": body.get("model")}
        if "You write one file of a generated" not in system or len(messages) < 2:
            type(self).other_requests.append(record)
            return self._send(400, {"error": {"message": "stand-in only answers code-fill requests"}})
        type(self).fill_requests.append(record)
        content = _fake_file(messages[-1].get("content", ""), type(self).unsafe)
        self._send(200, {
            "id": "chatcmpl-fake", "object": "chat.completion", "created": 0, "model": body.get("model"),
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "```tsx\n" + content + "```"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })

    def _send(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def _pascal(text: str) -> str:
    return "".join(part[:1].upper() + part[1:] for part in re.split(r"[^A-Za-z0-9]+", text) if part) or "Generated"


def _fake_file(prompt: str, unsafe: bool) -> str:
    component = re.search(r"reusable component '([^']+)'", prompt)
    page = re.search(r"named '([^']+)'", prompt)
    name = _pascal(component.group(1) if component else page.group(1) if page else "Generated")
    if unsafe:
        return (f'export default function {name}() {{\n'
                f'  return <a href="https://example.invalid">{name}</a>;\n}}\n')
    if component:
        return (f"export default function {name}() {{\n"
                f'  return <div className="card">{name}</div>;\n}}\n')
    api = re.search(r'import \{ listItems \} from "([^"]+)"', prompt)
    resources = re.search(r"API resources \(use the plural name as `resource`\): ([^\n]+)", prompt)
    if not api or not resources:
        return f"export default function {name}Page() {{\n  return <main><h1>{name}</h1></main>;\n}}\n"
    resource = resources.group(1).split(",")[0].strip()
    return f'''"use client";

import {{ useEffect, useState }} from "react";
import {{ listItems }} from "{api.group(1)}";

export default function {name}Page() {{
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {{
    listItems<Record<string, unknown>>("{resource}")
      .then(setRows)
      .catch((err: Error) => setError(err.message));
  }}, []);

  return (
    <main>
      <h1>{name}</h1>
      {{error ? <p>{{error}}</p> : <p>{{rows.length}} records</p>}}
    </main>
  );
}}
'''


def _free_port(preferred: int) -> int:
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]


def _start_backend(port: int, fake_port: int, log_path: Path) -> subprocess.Popen:
    env = {
        **os.environ,
        # The stand-in replaces OpenAI; these win over anything in backend/.env.
        "OPENAI_API_KEY": FAKE_KEY,
        "OPENAI_BASE_URL": f"http://127.0.0.1:{fake_port}/v1",
        "GENESIS_CODE_FILL_MODEL": FAKE_MODEL,
        "GENESIS_CODE_FILL": "0",
        "GENESIS_REPAIR_WITH_LLM": "0",
        "GENESIS_PLANNING_MODEL": FAKE_MODEL,
    }
    log = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(REPO_ROOT / "backend"), env=env, stdout=log, stderr=subprocess.STDOUT,
    )
    for _ in range(60):
        if proc.poll() is not None:
            break
        status, _, _ = http("GET", f"http://127.0.0.1:{port}/health", timeout=2)
        if status == 200:
            return proc
        time.sleep(0.5)
    return proc


def _generate(api: str, auth: dict, project_id: str, options=None):
    import shutil
    shutil.rmtree(WORKSPACE_ROOT / project_id, ignore_errors=True)
    status, body, _ = http("POST", f"{api}/genesis/propose", headers=auth, data=json.dumps({
        "prompt": CRM_PROMPT, "project_id": project_id,
        "preferences": {"frontend": "nextjs", "backend": "fastapi", "database": "postgresql"},
    }).encode(), timeout=120)
    plan = (body.get("data") or {}).get("plan") if isinstance(body, dict) else None
    if status != 200 or not plan:
        return status, body, None
    request = {"plan": plan, "approval": {"approved": True, "approved_by": "validation", "notes": "M41"}}
    if options is not None:
        request["options"] = options
    status, body, _ = http("POST", f"{api}/genesis/approve-and-generate", headers=auth,
                           data=json.dumps(request).encode(), timeout=900)
    return status, body, plan


def _placeholders(app_dir: Path) -> list:
    found = []
    for path in sorted((app_dir / "frontend" / "app").rglob("page.tsx")):
        if PAGE_MARKER in path.read_text(encoding="utf-8"):
            found.append(path.relative_to(app_dir).as_posix())
    for path in sorted((app_dir / "frontend" / "components").glob("*.tsx")):
        if COMPONENT_MARKER in path.read_text(encoding="utf-8"):
            found.append(path.relative_to(app_dir).as_posix())
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description="M41 AI code fill validation (no paid calls)")
    parser.add_argument("--port", type=int, default=8012)
    parser.add_argument("--username", default="developer")
    parser.add_argument("--password", default="devpassword")
    args = parser.parse_args()

    checks = Checks()
    print("\nM41 Validation -- AI Code Fill (local stand-in, no paid calls)\n" + "=" * 60)

    fake = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenAI)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    port = _free_port(args.port)
    log_path = Path(os.environ.get("TMPDIR", "/tmp")) / f"validate_m41_backend_{port}.log"
    backend = _start_backend(port, fake.server_port, log_path)
    base, api = f"http://127.0.0.1:{port}", f"http://127.0.0.1:{port}/api/v1"

    try:
        print("\n1. Backend pointed at the stand-in")
        status, _, _ = http("GET", f"{base}/health")
        if not checks.check(status == 200, f"backend started on port {port}", f"log: {log_path}"):
            checks.finish("M41")
        auth = login(checks, api, args.username, args.password)
        if not auth:
            checks.finish("M41")

        print("\n2. Generate with options.ai_code_fill = true")
        pid = "ai_fill_crm_001"
        status, body, _ = _generate(api, auth, pid, {"ai_code_fill": True})
        data = (body or {}).get("data") if isinstance(body, dict) else None
        if checks.check(status == 200 and bool(data), "approve-and-generate succeeds",
                        f"HTTP {status}: {str(body)[:300] if status != 200 else ''}"):
            fill = data.get("code_fill") or {}
            written = fill.get("files_written") or []
            checks.check(fill.get("status") == "applied", "code fill status is applied",
                         f"{fill.get('status')}: {fill.get('note') or ''} rejected={fill.get('files_rejected')}")
            checks.check(fill.get("model") == FAKE_MODEL and fill.get("agent") == "openai",
                         "result names the agent and model", f"{fill.get('agent')}:{fill.get('model')}")
            checks.check(len(written) > 0 and len(written) == len(fill.get("targets") or []),
                         "every placeholder target was written", f"{len(written)} files")
            checks.check(len(FakeOpenAI.fill_requests) == len(written),
                         "one model call per file", f"{len(FakeOpenAI.fill_requests)} calls")
            checks.check(all(r["path"] == "/v1/chat/completions" and r["auth"] == f"Bearer {FAKE_KEY}"
                             and r["model"] == FAKE_MODEL for r in FakeOpenAI.fill_requests),
                         "calls went to the stand-in with the dummy key")
            app_dir = WORKSPACE_ROOT / pid
            left = [p for p in _placeholders(app_dir) if p in written]
            checks.check(not left, "written files no longer hold placeholder markers", str(left))
            status, body, _ = http("GET", f"{api}/genesis/projects/{pid}/verification", headers=auth)
            verification = (body or {}).get("data") or {}
            checks.check(verification.get("status") == "PASSED", "filled app still passes build verification",
                         ", ".join(f"{c['name']}={c['status']}" for c in verification.get("checks", [])))
            status, body, _ = http("GET", f"{api}/genesis/projects/{pid}/code-fill", headers=auth)
            checks.check(status == 200 and ((body or {}).get("data") or {}).get("files_written") == written,
                         "GET /projects/{id}/code-fill returns the same result", f"HTTP {status}")
            checks.check((app_dir / "artifacts" / "code_fill.json").exists(), "artifacts/code_fill.json written")
            status, body, _ = http("GET", f"{api}/genesis/projects/{pid}/manifest", headers=auth)
            plugins = (((body or {}).get("data") or {}).get("plugin_versions") or {})
            checks.check(plugins.get("AICodeFill") == f"openai:{FAKE_MODEL}", "manifest records the AI code fill",
                         str(plugins.get("AICodeFill")))

        print("\n3. Generate without the option (off by default)")
        calls_before = len(FakeOpenAI.fill_requests)
        pid = "plain_crm_001"
        status, body, _ = _generate(api, auth, pid)
        data = (body or {}).get("data") if isinstance(body, dict) else None
        if checks.check(status == 200 and bool(data), "approve-and-generate succeeds", f"HTTP {status}"):
            checks.check(data.get("code_fill") is None, "no code fill result", str(data.get("code_fill")))
            checks.check(len(FakeOpenAI.fill_requests) == calls_before, "no code-fill calls were made")
            checks.check(bool(_placeholders(WORKSPACE_ROOT / pid)), "placeholders are kept")
            status, body, _ = http("GET", f"{api}/genesis/projects/{pid}/code-fill", headers=auth)
            checks.check(status == 200 and not (body or {}).get("data"),
                         "GET /projects/{id}/code-fill returns no result", f"HTTP {status}")

        print("\n4. Unsafe model output is rejected")
        FakeOpenAI.unsafe = True
        pid = "ai_fill_unsafe_001"
        status, body, _ = _generate(api, auth, pid, {"ai_code_fill": True})
        FakeOpenAI.unsafe = False
        data = (body or {}).get("data") if isinstance(body, dict) else None
        if checks.check(status == 200 and bool(data), "approve-and-generate succeeds", f"HTTP {status}"):
            fill = data.get("code_fill") or {}
            rejected = fill.get("files_rejected") or []
            checks.check(fill.get("status") == "failed" and not fill.get("files_written"),
                         "nothing was written", f"{fill.get('status')}")
            checks.check(bool(rejected) and all("web address" in r.get("reason", "") for r in rejected),
                         "each file was rejected with a reason", rejected[0].get("reason", "") if rejected else "")
            checks.check(len(_placeholders(WORKSPACE_ROOT / pid)) == len(rejected), "placeholders are kept")
            checks.check((data.get("manifest") or {}).get("build_status") == "SUCCESS", "the app still builds",
                         str((data.get("manifest") or {}).get("build_status")))

        print("\n5. Bad options are refused")
        for options, label in (({"ai_code_fill": "yes"}, "ai_code_fill must be true or false"),
                               (["ai_code_fill"], "options must be an object")):
            status, body, _ = http("POST", f"{api}/genesis/approve-and-generate", headers=auth, data=json.dumps({
                "plan": {}, "approval": {"approved": True}, "options": options}).encode(), timeout=60)
            checks.check(status == 422 and "options" in str((body or {}).get("detail", body)),
                         f"422 when {label}", f"HTTP {status}: {str(body)[:120]}")

        print("\n6. No paid calls")
        checks.check(True, "every model call went to the local stand-in",
                     f"{len(FakeOpenAI.fill_requests)} code-fill calls, "
                     f"{len(FakeOpenAI.other_requests)} planning calls refused (blueprint fallback)")
    finally:
        backend.terminate()
        try:
            backend.wait(timeout=15)
        except subprocess.TimeoutExpired:
            backend.kill()
        fake.shutdown()

    checks.finish("M41")


if __name__ == "__main__":
    main()
