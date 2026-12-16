"""
Generates a pytest suite for the generated FastAPI backend.

The suite runs against an isolated SQLite database (DATABASE_URL is pointed at a
temporary file before the app is imported), so it never touches genesis_app.db.
"""
import re
from typing import Dict, List

from ....models.outputs import FileArtifact
from ...validators.python_validator import PythonValidator
from .models_generator import pluralize

REQUIREMENTS_DEV = """-r requirements.txt
pytest>=8.0.0
httpx>=0.27.0,<0.28
"""

CONFTEST = '''import os
import sys
import tempfile
from pathlib import Path

# Point the app at a throwaway SQLite file BEFORE app.database is imported.
_TEST_DB_DIR = Path(tempfile.mkdtemp(prefix="genesis_app_tests_"))
os.environ["DATABASE_URL"] = "sqlite:///" + (_TEST_DB_DIR / "test.db").as_posix()

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client
'''

PYTEST_INI = """[pytest]
testpaths = tests
"""


def _sample_value(field_name: str, raw_type: str, variant: int):
    base = raw_type.rstrip("?")
    if base == "integer":
        return 1 + variant
    if base == "number":
        return 10.5 + variant
    if base == "boolean":
        return variant % 2 == 0
    label = field_name.replace("_", " ")
    if "email" in field_name:
        return f"sample{variant}@example.com"
    return f"Sample {label} {variant}"


def _payload(columns: Dict[str, str], variant: int) -> Dict:
    effective = columns if columns else {"name": "string"}
    return {name: _sample_value(name, raw, variant) for name, raw in effective.items()}


def _entity_test_code(table) -> str:
    name = table.name
    plural = pluralize(name)
    columns = table.columns or {}
    create_payload = _payload(columns, 1)
    update_payload = _payload(columns, 2)
    fn = re.sub(r"[^a-z0-9_]", "_", plural)
    lines = [
        f"def test_{fn}_crud_round_trip(client):",
        f"    create_payload = {create_payload!r}",
        f"    update_payload = {update_payload!r}",
        "",
        f'    created = client.post("/api/v1/{plural}/", json=create_payload)',
        "    assert created.status_code == 201, created.text",
        "    body = created.json()",
        '    item_id = body["id"]',
        "    for key, value in create_payload.items():",
        "        assert body[key] == value",
        "",
        f'    listed = client.get("/api/v1/{plural}/")',
        "    assert listed.status_code == 200",
        '    assert any(row["id"] == item_id for row in listed.json())',
        "",
        f'    fetched = client.get(f"/api/v1/{plural}/{{item_id}}")',
        "    assert fetched.status_code == 200",
        '    assert fetched.json()["id"] == item_id',
        "",
        f'    updated = client.put(f"/api/v1/{plural}/{{item_id}}", json=update_payload)',
        "    assert updated.status_code == 200, updated.text",
        "    for key, value in update_payload.items():",
        "        assert updated.json()[key] == value",
        "",
        f'    deleted = client.delete(f"/api/v1/{plural}/{{item_id}}")',
        "    assert deleted.status_code == 204",
        f'    assert client.get(f"/api/v1/{plural}/{{item_id}}").status_code == 404',
        "",
        "",
        f"def test_{fn}_missing_item_returns_404(client):",
        f'    assert client.get("/api/v1/{plural}/999999").status_code == 404',
        f'    assert client.put("/api/v1/{plural}/999999", json={create_payload!r}).status_code == 404',
        f'    assert client.delete("/api/v1/{plural}/999999").status_code == 404',
        "",
        "",
    ]
    required = [k for k, v in columns.items() if not v.endswith("?")]
    if required:
        lines += [
            f"def test_{fn}_rejects_missing_required_fields(client):",
            f'    assert client.post("/api/v1/{plural}/", json={{}}).status_code == 422',
            "",
            "",
        ]
    return "\n".join(lines)


def _validated(path: str, code: str) -> FileArtifact:
    is_valid, err = PythonValidator.validate(code, path)
    if not is_valid:
        raise ValueError(f"Generation Error (FastApiMinimalGenerator): {err}")
    return FileArtifact(path=path, content=code)


def _support_files() -> List[FileArtifact]:
    return [
        FileArtifact(path="backend/requirements-dev.txt", content=REQUIREMENTS_DEV),
        FileArtifact(path="backend/pytest.ini", content=PYTEST_INI),
        FileArtifact(path="backend/tests/__init__.py", content=""),
        _validated("backend/tests/conftest.py", CONFTEST),
    ]


def generate_entity_tests(entities) -> List[FileArtifact]:
    parts = [
        '"""Generated API tests: health check plus a CRUD round trip for every entity."""',
        "",
        "",
        "def test_health(client):",
        '    response = client.get("/health")',
        "    assert response.status_code == 200",
        '    assert response.json() == {"status": "ok"}',
        "",
        "",
    ]
    for table in entities:
        parts.append(_entity_test_code(table))
    code = "\n".join(parts).rstrip() + "\n"
    return _support_files() + [_validated("backend/tests/test_api.py", code)]


def generate_minimal_tests(api_graph) -> List[FileArtifact]:
    parts = [
        '"""Generated API tests: health check plus a smoke call for every planned endpoint."""',
        "import pytest",
        "",
        "",
        "def test_health(client):",
        '    response = client.get("/health")',
        "    assert response.status_code == 200",
        "",
        "",
    ]
    cases = []
    seen = set()
    for endpoint in api_graph.endpoints:
        method = endpoint.method.lower()
        if method not in {"get", "post", "put", "patch", "delete"}:
            continue
        path = re.sub(r"\{[^}]+\}", "1", endpoint.path)
        key = (method, path)
        if key in seen:
            continue
        seen.add(key)
        cases.append(key)
    if cases:
        parts += [
            f"ENDPOINTS = {cases!r}",
            "",
            "",
            '@pytest.mark.parametrize("method,path", ENDPOINTS)',
            "def test_planned_endpoint_responds(client, method, path):",
            "    response = client.request(method.upper(), path)",
            "    assert response.status_code == 200, response.text",
            "",
        ]
    code = "\n".join(parts).rstrip() + "\n"
    return _support_files() + [_validated("backend/tests/test_api.py", code)]
