import json
import zipfile

from genesis_engine.deployment.packager import Packager


def _make_project(root, lock_pid: int, trace_time: str):
    project = root / "workspace" / "pkg_app"
    (project / "backend").mkdir(parents=True)
    (project / "backend" / "main.py").write_text("print('hello')\r\n")
    (project / "README.md").write_text("# App\n")
    (project / ".compiler_lock").write_text(json.dumps({"pid": lock_pid}))
    (project / "execution_trace.json").write_text(json.dumps({"last_updated": trace_time}))
    (project / "backend" / "__pycache__").mkdir()
    (project / "backend" / "__pycache__" / "main.cpython-311.pyc").write_bytes(b"\x00\x01")
    return root / "workspace"


def test_bundle_leaves_out_run_records(tmp_path):
    workspace = _make_project(tmp_path, lock_pid=1, trace_time="2026-01-01T00:00:00")
    Packager(str(workspace)).bundle("pkg_app", {"graph_integrity_score": 100})

    zip_path = tmp_path / "dist" / "pkg_app" / "deployment_bundle.zip"
    with zipfile.ZipFile(zip_path) as bundle:
        names = sorted(bundle.namelist())
        main_py = bundle.read("backend/main.py")

    assert names == ["README.md", "backend/main.py"]
    assert main_py == b"print('hello')\n"  # line endings normalised


def test_bundle_hash_does_not_depend_on_run_records(tmp_path):
    first = _make_project(tmp_path / "a", lock_pid=111, trace_time="2026-01-01T00:00:00")
    second = _make_project(tmp_path / "b", lock_pid=222, trace_time="2026-06-30T12:34:56")

    manifest1 = Packager(str(first)).bundle("pkg_app", {"graph_integrity_score": 100})
    manifest2 = Packager(str(second)).bundle("pkg_app", {"graph_integrity_score": 100})

    assert manifest1.deployment_hash == manifest2.deployment_hash
    assert manifest1.workspace_hash == manifest2.workspace_hash
    assert manifest1.build_status == "UNVERIFIED"
