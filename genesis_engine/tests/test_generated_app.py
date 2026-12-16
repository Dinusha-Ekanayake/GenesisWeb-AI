"""End-to-end generator tests: run the full pipeline into a temp workspace and inspect the app."""
import json
import subprocess
import sys

import pytest

from genesis_engine.core.orchestrator import ExecutionOrchestrator
from genesis_engine.models.spec import ProjectSpecification


def _crm_spec(project_id: str = "crm_test_app") -> ProjectSpecification:
    return ProjectSpecification(
        project_id=project_id,
        name="Acme CRM",
        description="Track customers and deals for the Acme sales team.",
        app_type="crm",
        pages=["Dashboard", "Customers", "Deals", "Team", "Settings"],
        components=["Navbar", "StatsCard"],
        entities=["Customer", "Deal", "Team"],
        architecture_summary="FastAPI + SQLite backend with a Next.js frontend.",
    )


@pytest.fixture(scope="module")
def crm_app(tmp_path_factory):
    root = tmp_path_factory.mktemp("genesis") / "workspace"
    root.mkdir()
    spec = _crm_spec()
    manifest = ExecutionOrchestrator(str(root)).run_full_pipeline(spec)
    return root / spec.project_id, manifest


def _read(app_dir, rel):
    return (app_dir / rel).read_text(encoding="utf-8")


def test_layout_uses_app_name_and_links_every_section(crm_app):
    app_dir, _ = crm_app
    layout = _read(app_dir, "frontend/app/layout.tsx")
    assert 'title: "Acme CRM"' in layout
    assert "import Link from 'next/link'" in layout
    for href in ("/customers", "/deals", "/teams", "/dashboard", "/settings"):
        assert f'href: "{href}"' in layout


def test_home_page_lists_sections(crm_app):
    app_dir, _ = crm_app
    home = _read(app_dir, "frontend/app/page.tsx")
    assert '{"Acme CRM"}' in home
    assert 'href: "/customers"' in home and "card-grid" in home


def test_static_page_shadowed_by_entity_is_not_generated(crm_app):
    app_dir, _ = crm_app
    assert (app_dir / "frontend/app/teams/page.tsx").exists()
    assert not (app_dir / "frontend/app/team/page.tsx").exists()


def test_backend_reads_env_and_enables_cors(crm_app):
    app_dir, _ = crm_app
    assert 'os.getenv("DATABASE_URL"' in _read(app_dir, "backend/app/database.py")
    main = _read(app_dir, "backend/app/main.py")
    assert "CORSMiddleware" in main and 'FastAPI(title="Acme CRM")' in main


def test_readme_and_docker_templates(crm_app):
    app_dir, _ = crm_app
    readme = _read(app_dir, "README.md")
    assert readme.startswith("# Acme CRM")
    assert "/api/v1/customers/" in readme and "pytest" in readme
    assert "RUN npm run build" in _read(app_dir, "Dockerfile.frontend")
    assert '"8010:8000"' in _read(app_dir, "docker-compose.yml")


def test_generated_backend_test_suite_passes(crm_app, tmp_path):
    app_dir, _ = crm_app
    pytest.importorskip("httpx")
    import shutil
    backend = tmp_path / "backend"
    shutil.copytree(app_dir / "backend", backend)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=backend, capture_output=True, text=True, timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert not (backend / "genesis_app.db").exists()


def test_generation_is_deterministic(tmp_path):
    outputs = []
    for run in ("a", "b"):
        root = tmp_path / run / "workspace"
        root.mkdir(parents=True)
        ExecutionOrchestrator(str(root)).run_full_pipeline(_crm_spec("det_app"))
        app_dir = root / "det_app"
        outputs.append({
            p.relative_to(app_dir).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(app_dir.rglob("*"))
            if p.is_file() and p.parts[len(app_dir.parts)] in {"frontend", "backend"}
        })
    assert outputs[0] == outputs[1]
    assert json.dumps(sorted(outputs[0])) == json.dumps(sorted(outputs[1]))
