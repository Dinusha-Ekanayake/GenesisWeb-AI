"""CompilerService records failed runs so the dashboard can show and announce them."""
import json

import pytest

from app.services.compiler_service import CompilerService
from genesis_engine.models.spec import ProjectSpecification
from genesis_engine.telemetry.events import TelemetryEventBus
from genesis_engine.telemetry.execution_trace import TelemetryLogger


class _FailingOrchestrator:
    def __init__(self, workspace_root, error):
        self.telemetry = TelemetryLogger(str(workspace_root))
        self._error = error

    def run_full_pipeline(self, spec, require_approval=False, code_fill=None):
        raise self._error


def _spec(project_id="broken_app_001"):
    return ProjectSpecification(project_id=project_id, name="Broken App", description="d")


async def test_failed_run_is_recorded_and_published(tmp_path):
    service = CompilerService(_FailingOrchestrator(tmp_path, RuntimeError("Rule engine rejected the plan")))
    subscriber = TelemetryEventBus.subscribe("*", queue_size=10)
    try:
        with pytest.raises(RuntimeError, match="Rule engine rejected the plan"):
            await service.run_pipeline(_spec())

        trace = json.loads((tmp_path / "broken_app_001" / "execution_trace.json").read_text())
        last = trace["events"][-1]
        assert last["phase"] == "pipeline"
        assert last["status"] == "failed"
        assert last["error"] == "Rule engine rejected the plan"

        published = subscriber.get(timeout=1)
        assert published["project_id"] == "broken_app_001"
        assert published["status"] == "failed"
    finally:
        TelemetryEventBus.unsubscribe("*", subscriber)


async def test_original_error_survives_a_telemetry_failure(tmp_path):
    class _BrokenTelemetry:
        def log_execution_trace(self, project_id, data):
            raise OSError("disk full")

    orchestrator = _FailingOrchestrator(tmp_path, ValueError("bad spec"))
    orchestrator.telemetry = _BrokenTelemetry()
    with pytest.raises(ValueError, match="bad spec"):
        await CompilerService(orchestrator).run_pipeline(_spec())
