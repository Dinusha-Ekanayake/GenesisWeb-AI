"""Build verification and repair loop (M37)."""
import json
import shutil

import pytest

from genesis_engine.core.orchestrator import ExecutionOrchestrator
from genesis_engine.models.spec import ProjectSpecification
from genesis_engine.utils.hash_utils import compute_deterministic_workspace_hash
from genesis_engine.verification import (
    BuildVerifier,
    CheckStatus,
    RepairLoop,
    VerificationCheck,
    VerificationResult,
    build_repair_agent_from_env,
)
from genesis_engine.verification.repair import is_editable

BACKEND_DEPS = ("fastapi", "sqlalchemy", "httpx")


def _spec(project_id: str) -> ProjectSpecification:
    return ProjectSpecification(
        project_id=project_id,
        name="Shelf",
        description="Keep track of books.",
        app_type="inventory",
        pages=["Dashboard", "Books"],
        components=["Navbar"],
        entities=["Book"],
    )


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    root = tmp_path_factory.mktemp("verify") / "workspace"
    root.mkdir()
    spec = _spec("shelf_app")
    manifest = ExecutionOrchestrator(str(root)).run_full_pipeline(spec)
    return root, root / spec.project_id, manifest


@pytest.fixture
def project_copy(generated, tmp_path):
    _, app_dir, _ = generated
    dest = tmp_path / "project"
    shutil.copytree(app_dir, dest, ignore=shutil.ignore_patterns("artifacts"))
    return dest


def _check(result, name):
    return next(c for c in result.checks if c.name == name)


def test_pipeline_records_verification_and_sets_build_status(generated):
    _, app_dir, manifest = generated
    report = json.loads((app_dir / "artifacts/planning_report.json").read_text())
    verification = report["build_verification"]
    assert {c["name"] for c in verification["checks"]} == {
        "backend_compile", "backend_tests", "frontend_syntax", "frontend_build"}
    assert verification["status"] == "PASSED"
    assert manifest.build_status == "SUCCESS"
    assert (app_dir / "artifacts/build_verification.json").is_file()


def test_verification_leaves_workspace_untouched(project_copy):
    before = compute_deterministic_workspace_hash(project_copy)
    result = BuildVerifier(run_frontend_build=False).verify(project_copy)
    assert compute_deterministic_workspace_hash(project_copy) == before
    assert not list(project_copy.rglob("*.db"))
    assert not list(project_copy.rglob("__pycache__"))
    assert _check(result, "backend_compile").status == CheckStatus.PASSED
    assert _check(result, "frontend_syntax").status == CheckStatus.PASSED
    assert _check(result, "frontend_build").status == CheckStatus.SKIPPED


def test_generated_tests_run_when_deps_are_present(project_copy):
    for mod in BACKEND_DEPS:
        pytest.importorskip(mod)
    result = BuildVerifier(run_frontend_build=False).verify(project_copy)
    tests = _check(result, "backend_tests")
    assert tests.status == CheckStatus.PASSED, tests.log
    assert "passed" in tests.detail


def test_broken_python_fails_compile(project_copy):
    (project_copy / "backend/app/models.py").write_text("def broken(:\n", encoding="utf-8")
    result = BuildVerifier(run_frontend_build=False).verify(project_copy)
    compile_check = _check(result, "backend_compile")
    assert result.status == CheckStatus.FAILED
    assert compile_check.status == CheckStatus.FAILED
    assert compile_check.files == ["backend/app/models.py"]
    assert result.manifest_build_status() == "FAILED"


def test_broken_tsx_fails_syntax(project_copy):
    page = project_copy / "frontend/app/books/page.tsx"
    page.write_text(page.read_text(encoding="utf-8") + "\n{", encoding="utf-8")
    result = BuildVerifier(run_frontend_build=False).verify(project_copy)
    syntax = _check(result, "frontend_syntax")
    assert syntax.status == CheckStatus.FAILED
    assert syntax.files == ["frontend/app/books/page.tsx"]


class _FixingAgent:
    name = "fake-fixer"

    def __init__(self, path, content):
        self.path, self.content, self.calls = path, content, 0

    def propose(self, result, files):
        self.calls += 1
        assert self.path in files  # the failing file is handed to the agent
        return {self.path: self.content}


class _MaliciousAgent:
    name = "fake-bad"

    def propose(self, result, files):
        return {
            "backend/tests/test_api.py": "def test_ok():\n    assert True\n",
            "../outside.py": "x = 1\n",
            "backend/app/new_file.py": "x = 1\n",
            "backend/app/models.py": "still broken(\n",
        }


def test_repair_loop_fixes_and_reports(project_copy):
    original = (project_copy / "backend/app/models.py").read_text(encoding="utf-8")
    (project_copy / "backend/app/models.py").write_text("def broken(:\n", encoding="utf-8")
    verifier = BuildVerifier(run_frontend_build=False)
    agent = _FixingAgent("backend/app/models.py", original)
    result = RepairLoop(verifier, agent, max_attempts=2).run(project_copy, verifier.verify(project_copy))
    assert result.status != CheckStatus.FAILED
    assert result.repaired is True
    assert agent.calls == 1
    assert result.repairs[0].files_changed == ["backend/app/models.py"]
    assert (project_copy / "backend/app/models.py").read_text(encoding="utf-8") == original


def test_repair_loop_rejects_unsafe_edits_and_rolls_back(project_copy):
    broken = "def broken(:\n"
    tests_before = (project_copy / "backend/tests/test_api.py").read_text(encoding="utf-8")
    (project_copy / "backend/app/models.py").write_text(broken, encoding="utf-8")
    verifier = BuildVerifier(run_frontend_build=False)
    result = RepairLoop(verifier, _MaliciousAgent(), max_attempts=2).run(project_copy, verifier.verify(project_copy))
    assert result.status == CheckStatus.FAILED and result.repaired is False
    rejected = set(result.repairs[0].rejected_files)
    assert {"backend/tests/test_api.py", "../outside.py", "backend/app/new_file.py"} <= rejected
    assert (project_copy / "backend/tests/test_api.py").read_text(encoding="utf-8") == tests_before
    assert not (project_copy / "backend/app/new_file.py").exists()
    assert not (project_copy.parent / "outside.py").exists()
    # the failed repair is rolled back to what generation wrote
    assert (project_copy / "backend/app/models.py").read_text(encoding="utf-8") == broken
    assert len(result.repairs) == 2


def test_repair_loop_without_agent_is_a_no_op(project_copy):
    failed = VerificationResult(status=CheckStatus.FAILED, checks=[
        VerificationCheck(name="backend_compile", status=CheckStatus.FAILED)])
    result = RepairLoop(BuildVerifier(), None).run(project_copy, failed)
    assert result.status == CheckStatus.FAILED and not result.repairs
    assert "No repair agent" in result.note


@pytest.mark.parametrize("path,ok", [
    ("backend/app/main.py", True),
    ("frontend/app/page.tsx", True),
    ("backend/tests/test_api.py", False),
    ("backend/requirements-dev.txt", False),
    ("README.md", False),
    ("backend/../../etc/passwd.py", False),
    ("backend/app/data.db", False),
])
def test_is_editable(path, ok):
    assert is_editable(path) is ok


def test_llm_agent_needs_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-used")
    monkeypatch.delenv("GENESIS_REPAIR_WITH_LLM", raising=False)
    assert build_repair_agent_from_env() is None
    monkeypatch.setenv("GENESIS_REPAIR_WITH_LLM", "1")
    monkeypatch.delenv("OPENAI_API_KEY")
    assert build_repair_agent_from_env() is None


def test_verification_can_be_turned_off(tmp_path, monkeypatch):
    monkeypatch.setenv("GENESIS_VERIFY_BUILD", "0")
    root = tmp_path / "workspace"
    root.mkdir()
    manifest = ExecutionOrchestrator(str(root)).run_full_pipeline(_spec("shelf_unverified"))
    report = json.loads((root / "shelf_unverified/artifacts/planning_report.json").read_text())
    assert report["build_verification"] is None
    assert manifest.build_status == "UNVERIFIED"


def test_failed_verification_marks_manifest_failed(tmp_path):
    class FailingVerifier(BuildVerifier):
        def verify(self, project_dir):
            return VerificationResult(status=CheckStatus.FAILED, checks=[
                VerificationCheck(name="backend_tests", status=CheckStatus.FAILED, detail="1 failed")])

    root = tmp_path / "workspace"
    root.mkdir()
    manifest = ExecutionOrchestrator(str(root), build_verifier=FailingVerifier()).run_full_pipeline(_spec("shelf_failed"))
    assert manifest.build_status == "FAILED"
