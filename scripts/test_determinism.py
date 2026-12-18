"""
Determinism check for the Genesis Engine
========================================
Compiles the same specification twice in fresh, empty folders and checks that
the generated files are byte-identical: same workspace hash, same deployment
hash, and the same set of files with the same contents.

Usage:
    python scripts/test_determinism.py

Runs offline. Build verification is left on, so the generated test suite runs
twice; model repair and AI code fill are off, as they are by default.
"""
import hashlib
import os
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

# Never call a paid model from this check.
os.environ["OPENAI_API_KEY"] = ""
os.environ["GENESIS_REPAIR_WITH_LLM"] = "0"
os.environ["GENESIS_CODE_FILL"] = "0"

from genesis_engine.core.orchestrator import ExecutionOrchestrator  # noqa: E402
from genesis_engine.models.spec import ProjectSpecification  # noqa: E402

PROJECT_ID = "determinism_test"

SPEC = {
    "project_id": PROJECT_ID,
    "name": "Determinism Test",
    "description": "A small task tracker used to check that compiles are repeatable.",
    "pages": ["Dashboard", "Tasks", "Settings"],
    "components": ["Navbar", "TaskTable", "StatsCard"],
    "entities": ["Task", "Owner"],
    "entity_definitions": [
        {"name": "Task", "fields": [{"name": "title", "type": "string"}, {"name": "done", "type": "boolean"}]},
        {"name": "Owner", "fields": [{"name": "name", "type": "string"}, {"name": "email", "type": "string"}]},
    ],
}

# Files that record when or by which process a run happened, not what it generated.
RUN_RECORD_FILES = {".compiler_lock", "execution_trace.json"}
SKIPPED_DIRS = {"artifacts", "__pycache__", ".pytest_cache", "node_modules", ".next"}


def file_hashes(project_dir: Path) -> dict:
    """SHA-256 of every generated file, keyed by its path inside the project."""
    hashes = {}
    for path in sorted(project_dir.rglob("*")):
        rel = path.relative_to(project_dir)
        if not path.is_file() or path.name in RUN_RECORD_FILES or path.suffix in {".db", ".pyc"}:
            continue
        if any(part in SKIPPED_DIRS for part in rel.parts):
            continue
        hashes[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def compile_once(label: str) -> tuple:
    with tempfile.TemporaryDirectory(prefix="genesis_determinism_") as tmp:
        workspace_root = Path(tmp) / "workspace"
        workspace_root.mkdir()
        print(f"Running compilation {label}...")
        manifest = ExecutionOrchestrator(str(workspace_root)).run_full_pipeline(
            ProjectSpecification(**SPEC), code_fill=False
        )
        return manifest, file_hashes(workspace_root / PROJECT_ID)


def main() -> int:
    manifest1, files1 = compile_once("1")
    manifest2, files2 = compile_once("2")

    print(f"Run 1  workspace {manifest1.workspace_hash}  deployment {manifest1.deployment_hash}  files {len(files1)}")
    print(f"Run 2  workspace {manifest2.workspace_hash}  deployment {manifest2.deployment_hash}  files {len(files2)}")

    problems = []
    if manifest1.workspace_hash != manifest2.workspace_hash:
        problems.append("workspace hashes differ")
    if manifest1.deployment_hash != manifest2.deployment_hash:
        problems.append("deployment hashes differ")
    if manifest1.graph_hashes != manifest2.graph_hashes:
        problems.append("planning graph hashes differ")
    if set(files1) != set(files2):
        problems.append("different files were generated: " + ", ".join(sorted(set(files1) ^ set(files2))))
    changed = sorted(p for p in set(files1) & set(files2) if files1[p] != files2[p])
    if changed:
        problems.append("files with different contents: " + ", ".join(changed))

    if problems:
        for problem in problems:
            print(f"FAIL: {problem}")
        return 1
    print(f"PASS: both runs produced the same {len(files1)} files and hashes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
