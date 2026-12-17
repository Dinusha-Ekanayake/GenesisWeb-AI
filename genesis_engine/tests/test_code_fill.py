"""AI code fill of placeholder pages and components (M41).

No test here spends API credit: agents are scripted, and the OpenAI agent is
pointed at a local stand-in server that speaks the chat completions protocol.
"""
import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from genesis_engine.codefill import (
    CodeFillStep,
    OpenAICodeFillAgent,
    build_code_fill_agent_from_env,
    check_fill,
    find_targets,
)
from genesis_engine.codefill.fill import build_user_prompt, build_context
from genesis_engine.core.orchestrator import ExecutionOrchestrator
from genesis_engine.models.spec import ProjectSpecification
from genesis_engine.verification import CheckStatus, VerificationCheck, VerificationResult

GOOD_PAGE = '''"use client"
import { useEffect, useState } from "react"
import { listItems } from "../../lib/api"
import type { Book } from "../../lib/types"

export default function DashboardPage() {
  const [books, setBooks] = useState<Book[]>([])
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    listItems<Book>("books").then(setBooks).catch((e) => setError(String(e)))
  }, [])
  return (
    <div className="page-container">
      <h1 className="page-title">Dashboard</h1>
      {error ? <p className="error-banner">{error}</p> : <p>{books.length} books on the shelf</p>}
    </div>
  )
}
'''

GOOD_COMPONENT = '''export default function Navbar() {
  return (
    <nav className="app-nav">
      <span className="app-brand">Shelf</span>
    </nav>
  )
}
'''


def _spec(project_id: str) -> ProjectSpecification:
    return ProjectSpecification(
        project_id=project_id,
        name="Shelf",
        description="Keep track of books.",
        pages=["Dashboard", "Books"],
        components=["Navbar"],
        entities=["Book"],
    )


class ScriptedAgent:
    name = "scripted"
    model = "test-model"

    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def write(self, task):
        self.calls.append(task)
        answer = self.answers.get(task.kind)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    root = tmp_path_factory.mktemp("fill") / "workspace"
    root.mkdir()
    spec = _spec("shelf_fill")
    ExecutionOrchestrator(str(root)).run_full_pipeline(spec, code_fill=False)
    return root / spec.project_id


@pytest.fixture
def project(generated, tmp_path):
    dest = tmp_path / "project"
    shutil.copytree(generated, dest, ignore=shutil.ignore_patterns("artifacts"))
    return dest


def test_targets_are_only_placeholders(project):
    paths = [t.path for t in find_targets(project)]
    assert paths == ["frontend/app/dashboard/page.tsx", "frontend/components/Navbar.tsx"]
    page = find_targets(project)[0]
    assert (page.kind, page.name, page.route) == ("page", "Dashboard", "/dashboard")


def test_fill_writes_safe_files(project):
    agent = ScriptedAgent({"page": GOOD_PAGE, "component": "```tsx\n" + GOOD_COMPONENT + "```"})
    result, originals = CodeFillStep(agent).run(project, _spec("shelf_fill"))
    assert result.status == "applied", result
    assert result.files_written == ["frontend/app/dashboard/page.tsx", "frontend/components/Navbar.tsx"]
    assert (project / "frontend/app/dashboard/page.tsx").read_text() == GOOD_PAGE
    assert (project / "frontend/components/Navbar.tsx").read_text() == GOOD_COMPONENT
    assert set(originals) == set(result.files_written)
    # the model is told what the app can use
    ctx = agent.calls[0].context
    assert "listItems" in ctx["api_functions"] and "books" in ctx["api_resources"]
    assert "page-container" in ctx["css_classes"]


@pytest.mark.parametrize("bad, reason", [
    (GOOD_PAGE.replace('"../../lib/api"', '"axios"'), "does not include"),
    (GOOD_PAGE.replace("<h1", "<div dangerouslySetInnerHTML={{__html: 'x'}} /><h1"), "dangerouslySetInnerHTML"),
    (GOOD_PAGE.replace("Dashboard</h1>", "Dashboard</h1><img src=\"https://evil.example/x.png\" />"), "web address"),
    (GOOD_PAGE.replace('"use client"\n', ""), "use client"),
    (GOOD_PAGE.replace('"../../lib/api"', '"../../lib/secrets"'), "does not exist"),
    (GOOD_PAGE.replace('"../../lib/api"', '"../../../backend/app/main"'), "outside"),
    (GOOD_PAGE.rstrip()[:-1], "Unclosed"),
    ("const x = 1\n", "default"),
    ("", "no code"),
    (GOOD_PAGE.replace("{books.length} books on the shelf", "This page is ready for content."), "placeholder"),
])
def test_unsafe_output_is_rejected(project, bad, reason):
    problem = check_fill(project, "frontend/app/dashboard/page.tsx", bad, "page")
    assert problem and reason in problem


def test_rejected_and_failed_calls_keep_placeholders(project):
    before = (project / "frontend/app/dashboard/page.tsx").read_text()
    agent = ScriptedAgent({"page": GOOD_PAGE.replace('"../../lib/api"', '"axios"'),
                           "component": RuntimeError("rate limited")})
    result, originals = CodeFillStep(agent).run(project)
    assert result.status == "failed"
    assert {r.path for r in result.files_rejected} == {"frontend/app/dashboard/page.tsx",
                                                       "frontend/components/Navbar.tsx"}
    assert "rate limited" in result.files_rejected[1].reason
    assert originals == {}
    assert (project / "frontend/app/dashboard/page.tsx").read_text() == before


def test_partial_fill(project):
    agent = ScriptedAgent({"page": GOOD_PAGE, "component": ""})
    result, _ = CodeFillStep(agent).run(project)
    assert result.status == "partial"
    assert result.files_written == ["frontend/app/dashboard/page.tsx"]


def test_pipeline_without_request_is_unchanged(tmp_path, monkeypatch):
    monkeypatch.delenv("GENESIS_CODE_FILL", raising=False)
    agent = ScriptedAgent({"page": GOOD_PAGE, "component": GOOD_COMPONENT})
    orch = ExecutionOrchestrator(str(tmp_path), code_fill_agent=agent)
    orch.run_full_pipeline(_spec("plain"))
    assert agent.calls == []
    report = json.loads((tmp_path / "plain/artifacts/planning_report.json").read_text())
    assert report["code_fill"] is None
    assert not (tmp_path / "plain/artifacts/code_fill.json").exists()


def test_pipeline_with_fill_is_verified_and_recorded(tmp_path):
    agent = ScriptedAgent({"page": GOOD_PAGE, "component": GOOD_COMPONENT})
    orch = ExecutionOrchestrator(str(tmp_path), code_fill_agent=agent)
    manifest = orch.run_full_pipeline(_spec("filled"), code_fill=True)
    app = tmp_path / "filled"
    assert (app / "frontend/app/dashboard/page.tsx").read_text() == GOOD_PAGE
    fill = json.loads((app / "artifacts/code_fill.json").read_text())
    assert fill["status"] == "applied" and len(fill["files_written"]) == 2
    report = json.loads((app / "artifacts/planning_report.json").read_text())
    assert report["code_fill"]["status"] == "applied"
    assert report["build_verification"]["status"] != "FAILED"
    assert manifest.plugin_versions["AICodeFill"] == "scripted:test-model"


class FailingFrontendVerifier:
    """Fails the frontend check while a model-written file is present."""

    def __init__(self):
        self.calls = 0

    def verify(self, project_dir):
        self.calls += 1
        filled = "books on the shelf" in (project_dir / "frontend/app/dashboard/page.tsx").read_text()
        status = CheckStatus.FAILED if filled else CheckStatus.PASSED
        return VerificationResult(status=status, checks=[
            VerificationCheck(name="frontend_build", status=status, detail="stub")])


def test_fill_that_breaks_the_build_is_rolled_back(tmp_path):
    agent = ScriptedAgent({"page": GOOD_PAGE, "component": GOOD_COMPONENT})
    verifier = FailingFrontendVerifier()
    orch = ExecutionOrchestrator(str(tmp_path), build_verifier=verifier, code_fill_agent=agent)
    manifest = orch.run_full_pipeline(_spec("rollback"), code_fill=True)
    app = tmp_path / "rollback"
    assert "This page is ready for content." in (app / "frontend/app/dashboard/page.tsx").read_text()
    assert 'className="component-placeholder"' in (app / "frontend/components/Navbar.tsx").read_text()
    fill = json.loads((app / "artifacts/code_fill.json").read_text())
    assert fill["status"] == "rolled_back" and fill["files_written"] == []
    assert verifier.calls == 2
    assert manifest.build_status == "SUCCESS"
    assert "AICodeFill" not in manifest.plugin_versions


def test_requested_without_key_is_skipped(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    agent, reason = build_code_fill_agent_from_env()
    assert agent is None and "OPENAI_API_KEY" in reason
    ExecutionOrchestrator(str(tmp_path)).run_full_pipeline(_spec("nokey"), code_fill=True)
    fill = json.loads((tmp_path / "nokey/artifacts/code_fill.json").read_text())
    assert fill["status"] == "skipped"
    assert "This page is ready for content." in (tmp_path / "nokey/frontend/app/dashboard/page.tsx").read_text()


def test_env_flag_requests_fill(tmp_path, monkeypatch):
    monkeypatch.setenv("GENESIS_CODE_FILL", "1")
    agent = ScriptedAgent({"page": GOOD_PAGE, "component": GOOD_COMPONENT})
    ExecutionOrchestrator(str(tmp_path), code_fill_agent=agent).run_full_pipeline(_spec("envflag"))
    assert len(agent.calls) == 2


class _FakeOpenAI(BaseHTTPRequestHandler):
    requests = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        prompt = body["messages"][-1]["content"]
        content = GOOD_COMPONENT if "reusable component" in prompt else GOOD_PAGE
        payload = json.dumps({
            "id": "chatcmpl-test", "object": "chat.completion", "created": 0, "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "```tsx\n" + content + "```"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


@pytest.fixture
def fake_openai(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), _FakeOpenAI)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    _FakeOpenAI.requests = []
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-real-key")
    monkeypatch.setenv("OPENAI_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("GENESIS_CODE_FILL_MODEL", "gpt-test")
    yield _FakeOpenAI.requests
    server.shutdown()


def test_openai_agent_end_to_end_with_local_stand_in(project, fake_openai):
    agent, reason = build_code_fill_agent_from_env()
    assert isinstance(agent, OpenAICodeFillAgent), reason
    result, _ = CodeFillStep(agent).run(project, _spec("shelf_fill"))
    assert result.status == "applied", result
    assert result.model == "gpt-test"
    assert len(fake_openai) == 2
    first = fake_openai[0]
    assert first["path"] == "/v1/chat/completions"
    assert first["auth"] == "Bearer sk-test-not-a-real-key"
    assert first["body"]["model"] == "gpt-test"
    assert first["body"]["messages"][0]["role"] == "system"
    assert "/dashboard" in first["body"]["messages"][1]["content"]


def test_prompt_gives_correct_relative_imports(project):
    task = find_targets(project)[0]
    task.context = build_context(project, _spec("shelf_fill"))
    prompt = build_user_prompt(task)
    assert 'from "../../lib/api"' in prompt
    assert 'import from "../../lib/types"' in prompt
