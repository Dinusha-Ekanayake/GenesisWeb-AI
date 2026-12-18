"""API tests for the project read endpoints the dashboard uses."""
import json

import pytest

from app.api import genesis_controller


PROJECT_ID = "sample_app_001"


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A fake generated project in a temporary workspace root."""
    root = tmp_path / "workspace"
    project = root / PROJECT_ID
    (project / "artifacts").mkdir(parents=True)
    (project / "exports").mkdir()
    (project / "frontend" / "app").mkdir(parents=True)
    (project / "frontend" / "node_modules" / "react").mkdir(parents=True)
    (project / "backend").mkdir()

    (project / "spec.json").write_text(json.dumps({
        "project_id": PROJECT_ID, "name": "Sample App", "description": "d", "pages": [], "components": [],
    }))
    (project / "execution_trace.json").write_text(json.dumps({"events": [
        {"timestamp": "2026-12-18T10:00:00Z", "phase": "planning", "step": "start", "status": "started"},
        {"timestamp": "2026-12-18T10:00:05Z", "phase": "pipeline", "step": "done", "status": "completed"},
    ]}))
    (project / "artifacts" / "planning_report.json").write_text(json.dumps({"rule_validation_status": "PASS"}))
    (project / "artifacts" / "deployment_manifest.json").write_text(json.dumps({"deployment_hash": "abc"}))
    (project / "artifacts" / "page_graph.json").write_text(json.dumps({"nodes": [{"id": "Home"}]}))
    (project / "exports" / "deployment_bundle.zip").write_bytes(b"PK\x03\x04zip")
    (project / "frontend" / "app" / "page.tsx").write_text("export default function Page() { return null; }\n")
    (project / "frontend" / "node_modules" / "react" / "index.js").write_text("module.exports = {};\n")
    (project / "backend" / ".env").write_text("SECRET=1\n")
    (project / "backend" / "main.py").write_text("print('hi')\n")
    (project / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00binary")

    monkeypatch.setattr(genesis_controller, "WORKSPACE_ROOT", str(root))
    return project


@pytest.fixture
async def auth_headers(async_client):
    response = await async_client.post(
        "/api/v1/auth/token", data={"username": "developer", "password": "devpassword"}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def test_project_endpoints_require_a_token(async_client, workspace):
    response = await async_client.get(f"/api/v1/genesis/projects/{PROJECT_ID}")
    assert response.status_code == 401


async def test_wrong_password_is_refused(async_client):
    response = await async_client.post(
        "/api/v1/auth/token", data={"username": "developer", "password": "wrong"}
    )
    assert response.status_code == 401


async def test_project_list_reads_status_and_spec(async_client, workspace, auth_headers):
    response = await async_client.get("/api/v1/genesis/projects", headers=auth_headers)
    assert response.status_code == 200
    projects = response.json()["data"]
    assert [p["id"] for p in projects] == [PROJECT_ID]
    assert projects[0]["status"] == "SUCCESS"
    assert projects[0]["spec"]["name"] == "Sample App"
    assert projects[0]["created_at"] == "2026-12-18T10:00:00Z"


async def test_project_detail_includes_graphs_files_and_artifacts(async_client, workspace, auth_headers):
    response = await async_client.get(f"/api/v1/genesis/projects/{PROJECT_ID}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]

    assert data["graphs"] == {"page_graph": {"nodes": [{"id": "Home"}]}}
    assert data["planning_report"]["rule_validation_status"] == "PASS"

    files = data["workspace_files"]
    assert "frontend/app/page.tsx" in files
    assert "backend/main.py" in files
    assert not any("node_modules" in f for f in files)
    assert "backend/.env" not in files

    artifacts = {a["path"]: a for a in data["artifact_files"]}
    assert artifacts["deployment_bundle.zip"]["type"] == "zip"
    assert artifacts["deployment_bundle.zip"]["size_bytes"] == len(b"PK\x03\x04zip")
    assert "artifacts/page_graph.json" in artifacts
    assert artifacts["artifacts/planning_report.json"]["type"] == "json"


async def test_project_detail_without_graphs_reports_none(async_client, workspace, auth_headers):
    (workspace / "artifacts" / "page_graph.json").unlink()
    response = await async_client.get(f"/api/v1/genesis/projects/{PROJECT_ID}", headers=auth_headers)
    assert response.json()["data"]["graphs"] is None


async def test_unknown_project_is_404(async_client, workspace, auth_headers):
    response = await async_client.get("/api/v1/genesis/projects/missing_project", headers=auth_headers)
    assert response.status_code == 404


async def test_invalid_project_id_is_refused(async_client, workspace, auth_headers):
    response = await async_client.get("/api/v1/genesis/projects/bad.id/status", headers=auth_headers)
    assert response.status_code in (403, 404)


async def test_status_telemetry_manifest_and_graphs(async_client, workspace, auth_headers):
    base = f"/api/v1/genesis/projects/{PROJECT_ID}"
    status = (await async_client.get(f"{base}/status", headers=auth_headers)).json()["data"]
    assert status["status"] == "SUCCESS"

    trace = (await async_client.get(f"{base}/telemetry", headers=auth_headers)).json()["data"]
    assert len(trace) == 2
    assert trace[-1]["event"] == "pipeline done completed"

    manifest = (await async_client.get(f"{base}/manifest", headers=auth_headers)).json()["data"]
    assert manifest == {"deployment_hash": "abc"}

    graphs = (await async_client.get(f"{base}/graphs", headers=auth_headers)).json()["data"]
    assert list(graphs) == ["page_graph"]


async def test_workspace_tree_hides_blocked_names(async_client, workspace, auth_headers):
    response = await async_client.get(f"/api/v1/genesis/projects/{PROJECT_ID}/workspace", headers=auth_headers)
    tree = response.json()["data"]
    names = {item["name"] for item in tree}
    assert {"frontend", "backend", "artifacts"} <= names

    frontend = next(item for item in tree if item["name"] == "frontend")
    assert "node_modules" not in {child["name"] for child in frontend["children"]}
    backend = next(item for item in tree if item["name"] == "backend")
    assert ".env" not in {child["name"] for child in backend["children"]}


async def test_file_preview_reads_text_and_refuses_secrets_and_binaries(async_client, workspace, auth_headers):
    base = f"/api/v1/genesis/projects/{PROJECT_ID}/file"
    ok = await async_client.get(base, params={"path": "frontend/app/page.tsx"}, headers=auth_headers)
    assert ok.status_code == 200
    assert "export default function Page" in ok.json()["data"]["content"]

    secret = await async_client.get(base, params={"path": "backend/.env"}, headers=auth_headers)
    assert secret.status_code == 403

    traversal = await async_client.get(base, params={"path": "../../etc/passwd"}, headers=auth_headers)
    assert traversal.status_code == 403

    binary = await async_client.get(base, params={"path": "logo.png"}, headers=auth_headers)
    assert binary.status_code == 415


async def test_artifact_download(async_client, workspace, auth_headers):
    base = f"/api/v1/genesis/projects/{PROJECT_ID}/artifacts"
    bundle = await async_client.get(f"{base}/deployment_bundle.zip", headers=auth_headers)
    assert bundle.status_code == 200
    assert bundle.content == b"PK\x03\x04zip"

    report = await async_client.get(f"{base}/planning_report.json", headers=auth_headers)
    assert report.status_code == 200
    assert report.json() == {"rule_validation_status": "PASS"}

    missing = await async_client.get(f"{base}/nothing.json", headers=auth_headers)
    assert missing.status_code == 404

    unauthenticated = await async_client.get(f"{base}/deployment_bundle.zip")
    assert unauthenticated.status_code == 401


async def test_bundle_is_served_from_the_packager_dist_folder(async_client, workspace, auth_headers):
    """The packager writes dist/{id}/deployment_bundle.zip beside the workspace folder."""
    (workspace / "exports" / "deployment_bundle.zip").unlink()
    dist_dir = workspace.parent.parent / "dist" / PROJECT_ID
    dist_dir.mkdir(parents=True)
    (dist_dir / "deployment_bundle.zip").write_bytes(b"PK\x03\x04dist")

    detail = await async_client.get(f"/api/v1/genesis/projects/{PROJECT_ID}", headers=auth_headers)
    artifacts = {a["path"]: a for a in detail.json()["data"]["artifact_files"]}
    assert artifacts["deployment_bundle.zip"]["size_bytes"] == len(b"PK\x03\x04dist")

    bundle = await async_client.get(
        f"/api/v1/genesis/projects/{PROJECT_ID}/artifacts/deployment_bundle.zip", headers=auth_headers
    )
    assert bundle.status_code == 200
    assert bundle.content == b"PK\x03\x04dist"


async def test_missing_bundle_is_not_listed(async_client, workspace, auth_headers):
    (workspace / "exports" / "deployment_bundle.zip").unlink()
    detail = await async_client.get(f"/api/v1/genesis/projects/{PROJECT_ID}", headers=auth_headers)
    paths = [a["path"] for a in detail.json()["data"]["artifact_files"]]
    assert "deployment_bundle.zip" not in paths
    bundle = await async_client.get(
        f"/api/v1/genesis/projects/{PROJECT_ID}/artifacts/deployment_bundle.zip", headers=auth_headers
    )
    assert bundle.status_code == 404


async def test_removed_parse_placeholder_is_gone(async_client, auth_headers):
    response = await async_client.post("/api/v1/genesis/parse", params={"prompt": "x"}, headers=auth_headers)
    assert response.status_code in (404, 405)
