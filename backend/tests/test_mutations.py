"""Mutation tests: feed the engine broken or tampered input and check it refuses it."""
import os

import pytest
from pydantic import ValidationError

from genesis_engine.core.orchestrator import ExecutionOrchestrator
from genesis_engine.models.spec import ProjectSpecification
from genesis_engine.utils.hash_utils import compute_deterministic_workspace_hash


BASE_SPEC = {
    "project_id": "mutation_test_project",
    "name": "Mutation Test",
    "description": "A project for mutation testing",
    "pages": ["Home", "Users"],
    "components": ["UserTable"],
}


@pytest.fixture
def orchestrator(tmp_path, monkeypatch):
    # Generated-app verification runs pytest/npm on the output; it is not under test here.
    monkeypatch.setenv("GENESIS_VERIFY_BUILD", "0")
    return ExecutionOrchestrator(str(tmp_path))


def test_mutation_missing_project_id():
    spec = dict(BASE_SPEC)
    del spec["project_id"]
    with pytest.raises(ValidationError):
        ProjectSpecification(**spec)


def test_mutation_missing_name():
    spec = dict(BASE_SPEC)
    del spec["name"]
    with pytest.raises(ValidationError):
        ProjectSpecification(**spec)


def test_mutation_duplicate_pages_rejected(orchestrator):
    spec = ProjectSpecification(**{**BASE_SPEC, "pages": ["Home", "Home"]})
    with pytest.raises(Exception, match="Duplicate"):
        orchestrator.validate_spec(spec)


def test_valid_spec_passes_validation(orchestrator):
    report = orchestrator.validate_spec(ProjectSpecification(**BASE_SPEC))
    assert report.graph_integrity_score > 0


def test_mutation_tampered_workspace_rejected(orchestrator, tmp_path):
    """Editing a generated file after hashing must stop packaging."""
    spec = ProjectSpecification(**BASE_SPEC)
    orchestrator.run_full_pipeline(spec)

    project_dir = tmp_path / spec.project_id
    report = {"project_id": spec.project_id,
              "workspace_hash": compute_deterministic_workspace_hash(project_dir)}

    target = next(p for p in (project_dir / "backend").rglob("*.py"))
    target.write_text(target.read_text(encoding="utf-8") + "\n# tampered\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="CompilerTamperError"):
        orchestrator.build_orchestrator.execute_build(spec.project_id, report)


def test_mutation_missing_workspace_rejected(orchestrator):
    with pytest.raises(FileNotFoundError):
        orchestrator.build_orchestrator.execute_build("never_generated", {})
