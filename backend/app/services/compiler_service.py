from typing import Optional
import asyncio
from genesis_engine.core.orchestrator import ExecutionOrchestrator
from genesis_engine.models.spec import ProjectSpecification


class CompilerService:
    """
    Service layer that mediates between the async FastAPI controller and the
    synchronous deterministic compiler pipeline.

    The compiler pipeline (PlanningEngine → GenerationEngine → BuildOrchestrator)
    is inherently synchronous to preserve deterministic batch execution. This service
    wraps that pipeline in asyncio.to_thread so controllers remain purely async
    without embedding threading concerns directly.
    """

    def __init__(self, orchestrator: ExecutionOrchestrator):
        self._orchestrator = orchestrator

    async def run_pipeline(self, spec: ProjectSpecification, code_fill: Optional[bool] = None):
        """Execute the full compilation pipeline asynchronously.

        code_fill=True asks for AI code fill of placeholder files (needs OPENAI_API_KEY,
        costs API credit); None leaves it to the GENESIS_CODE_FILL setting.
        """
        try:
            return await asyncio.to_thread(self._orchestrator.run_full_pipeline, spec, False, code_fill)
        except Exception as error:
            # Record the failure so the run shows as failed and live listeners
            # (the dashboard notification center) hear about it.
            self._record_failure(spec.project_id, error)
            raise

    def _record_failure(self, project_id: str, error: Exception) -> None:
        try:
            self._orchestrator.telemetry.log_execution_trace(project_id, {
                "phase": "pipeline",
                "status": "failed",
                "error": str(error)[:500] or error.__class__.__name__,
            })
        except Exception:
            # Telemetry must never hide the original error.
            pass

    async def run_deploy(self, project_id: str, planning_report: dict):
        """Execute the deployment packaging pipeline asynchronously."""
        return await asyncio.to_thread(
            self._orchestrator.build_orchestrator.execute_build,
            project_id,
            planning_report,
        )

    async def validate(self, spec: ProjectSpecification):
        """Validate a spec without generating code, asynchronously."""
        return await asyncio.to_thread(self._orchestrator.validate_spec, spec)
