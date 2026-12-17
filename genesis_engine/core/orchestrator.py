from pathlib import Path
from typing import Dict, Optional, Tuple
from ..core.planning_engine import PlanningEngine
from ..core.generation_engine import GenerationEngine
from ..deployment.build_orchestrator import BuildOrchestrator
from ..telemetry.execution_trace import TelemetryLogger
from ..models.spec import ProjectSpecification
from ..verification import BuildVerifier, RepairLoop, build_repair_agent_from_env, verification_enabled
from ..verification.models import CheckStatus
from ..codefill import (
    CodeFillStep, build_code_fill_agent_from_env, code_fill_requested_by_env, restore_files,
)
from ..codefill.models import CodeFillResult

class ExecutionOrchestrator:
    """
    Central control plane for the Genesis Engine.
    Enforces strict execution ordering and prevents concurrent pipeline execution for the same project.
    """
    
    def __init__(self, workspace_root: str, build_verifier=None, repair_agent=None, max_repair_attempts: int = 2,
                 code_fill_agent=None):
        self.workspace_root = workspace_root
        self.build_verifier = build_verifier or BuildVerifier()
        # The LLM repair agent is opt-in (GENESIS_REPAIR_WITH_LLM=1 plus OPENAI_API_KEY).
        self.repair_agent = repair_agent if repair_agent is not None else build_repair_agent_from_env()
        self.max_repair_attempts = max_repair_attempts
        # AI code fill is off unless a run asks for it; an injected agent is used by tests.
        self.code_fill_agent = code_fill_agent
        self.planning_engine = PlanningEngine(workspace_root)
        self.generation_engine = GenerationEngine(workspace_root)
        self.build_orchestrator = BuildOrchestrator(workspace_root)
        self.telemetry = TelemetryLogger(workspace_root)
        
    def _get_lock(self, project_id: str):
        from ..utils.os_lock import OSFileLock
        lock_path = Path(self.workspace_root) / project_id / ".compiler_lock"
        # Ensure workspace exists before trying to lock
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        return OSFileLock(lock_path)

    def _run_code_fill(self, project_id: str, project_dir: Path, spec: ProjectSpecification,
                       requested: Optional[bool]) -> Tuple[Optional[CodeFillResult], Dict[str, str]]:
        """Runs the AI code fill when this run asks for it. Returns (result or None, originals)."""
        if requested is None:
            requested = code_fill_requested_by_env()
        if not requested:
            return None, {}
        agent, reason = (self.code_fill_agent, "") if self.code_fill_agent is not None \
            else build_code_fill_agent_from_env()
        if agent is None:
            return CodeFillResult(status="skipped", note=reason), {}
        self.telemetry.log_execution_trace(project_id, {"phase": "pipeline", "step": "code_fill", "status": "started"})
        result, originals = CodeFillStep(agent).run(project_dir, spec)
        self.telemetry.log_execution_trace(project_id, {
            "phase": "pipeline", "step": "code_fill", "status": result.status,
            "files_written": len(result.files_written),
        })
        return result, originals

    @staticmethod
    def _fill_broke_build(verification) -> bool:
        """Code fill only writes frontend files, so only a failing frontend check can be its fault."""
        return verification.status == CheckStatus.FAILED and any(
            c.name.startswith("frontend") for c in verification.failed_checks
        )

    def validate_spec(self, spec: ProjectSpecification):
        """Phase 1: Validates the blueprint without generating code."""
        project_id = spec.project_id
        
        with self._get_lock(project_id) as lock:
            self.telemetry.log_execution_trace(project_id, {"phase": "validation", "status": "started"})
            report, _, _, _, _, _, _, _, _ = self.planning_engine.validate_blueprint(spec)
            self.telemetry.log_execution_trace(project_id, {
                "phase": "validation", 
                "status": "completed",
                "score": report.graph_integrity_score
            })
            return report

    def run_full_pipeline(self, spec: ProjectSpecification, require_approval: bool = False,
                          code_fill: Optional[bool] = None):
        """Executes the full pipeline: Plan -> Validate -> Generate -> Package"""
        project_id = spec.project_id
        
        with self._get_lock(project_id) as lock:
            # 1. Validation (Rule Engine)
            self.telemetry.log_execution_trace(project_id, {"phase": "pipeline", "step": "validation", "status": "started"})
            report, f_graph, p_graph, c_graph, a_graph, db_graph, dep_graph, adr, ir = self.planning_engine.validate_blueprint(spec)
            
            # If require_approval is True, we would pause here (handled by LangGraph typically, 
            # but in pure orchestration we just enforce deterministic generation)
            if require_approval:
                # We simply return the report and stop. LangGraph would resume later.
                # Since LangGraph operates over these engines, we just allow the pipeline to proceed if False.
                pass
            
            # 2. Generation Engine
            self.telemetry.log_execution_trace(project_id, {"phase": "pipeline", "step": "generation", "status": "started"})
            
            # Build generation plan
            generation_plan = self.planning_engine.generation_builder.build(
                f_graph, p_graph, c_graph, a_graph, db_graph, dep_graph, adr
            )
            
            # Build rule context
            from ..rules.base import RuleContext
            rule_context = RuleContext(
                feature_graph=f_graph,
                page_graph=p_graph,
                component_graph=c_graph,
                api_graph=a_graph,
                database_graph=db_graph,
                dependency_graph=dep_graph,
                spec=spec,
            )
            
            # Register plugins
            from ..plugins.implementations.fastapi_plugin import FastApiPlugin
            from ..plugins.implementations.nextjs_plugin import NextJsPlugin
            from ..plugins.implementations.project_docs_plugin import ProjectDocsPlugin
            self.generation_engine.register_plugin(FastApiPlugin())
            self.generation_engine.register_plugin(NextJsPlugin())
            self.generation_engine.register_plugin(ProjectDocsPlugin())
            
            # Execute generation
            self.generation_engine.execute(generation_plan, rule_context, project_id)
            
            # 2.4 Build verification (and optional repair) on a scratch copy.
            # Runs before hashing because a repair may rewrite generated files.
            project_dir = Path(self.workspace_root) / project_id

            # 2.3 Optional AI code fill of placeholder pages and components (costs API credit).
            fill_result, fill_originals = self._run_code_fill(project_id, project_dir, spec, code_fill)

            verification = None
            if verification_enabled():
                self.telemetry.log_execution_trace(project_id, {"phase": "pipeline", "step": "verification", "status": "started"})
                verification = self.build_verifier.verify(project_dir)
                if fill_result is not None and fill_originals and self._fill_broke_build(verification):
                    # The model's files broke the frontend: put the placeholders back and check again.
                    restore_files(project_dir, fill_originals)
                    fill_result.status = "rolled_back"
                    fill_result.note = ("The build failed with the AI-written files, so the placeholders were "
                                        "restored. Failing checks: "
                                        + ", ".join(c.name for c in verification.failed_checks))
                    fill_result.files_written = []
                    verification = self.build_verifier.verify(project_dir)
                verification = RepairLoop(
                    self.build_verifier, self.repair_agent, self.max_repair_attempts
                ).run(project_dir, verification)
                self.telemetry.log_execution_trace(project_id, {
                    "phase": "pipeline",
                    "step": "verification",
                    "status": verification.status.value,
                    "repaired": verification.repaired,
                })

            # Compute immediately post-generation workspace hash
            from ..utils.hash_utils import compute_deterministic_workspace_hash
            import json
            post_gen_hash = compute_deterministic_workspace_hash(project_dir)
            
            # Update planning_report with workspace_hash
            report.workspace_hash = post_gen_hash
            if verification is not None:
                report.build_verification = verification.model_dump(mode="json")
            if fill_result is not None:
                report.code_fill = fill_result.model_dump(mode="json")

            # 2.5 Quality Gate Enforcement Removed
            # The compiler must remain independent from CI/CD responsibilities.

            # 3. Deployment Packaging
            # NOTE: execute_build() re-hashes the workspace to detect tampering.
            # Artifact writes must happen AFTER this check to avoid a hash mismatch.
            self.telemetry.log_execution_trace(project_id, {"phase": "pipeline", "step": "deployment", "status": "started"})
            manifest = self.build_orchestrator.execute_build(project_id, report.model_dump(mode="json"))

            # Persist all artifacts to workspace/{id}/artifacts/ for HTTP API reads.
            # Written after execute_build so the tamper-detection hash check is not disturbed.
            artifacts_dir = project_dir / "artifacts"
            artifacts_dir.mkdir(parents=True, exist_ok=True)

            for graph_name, graph in [
                ("feature_graph", f_graph),
                ("page_graph", p_graph),
                ("component_graph", c_graph),
                ("api_graph", a_graph),
                ("database_graph", db_graph),
                ("dependency_graph", dep_graph),
            ]:
                (artifacts_dir / f"{graph_name}.json").write_text(graph.model_dump_json(indent=2))

            (artifacts_dir / "architecture_graphs.json").write_text(json.dumps({
                "feature_graph": f_graph.model_dump(),
                "page_graph": p_graph.model_dump(),
                "component_graph": c_graph.model_dump(),
                "api_graph": a_graph.model_dump(),
                "database_graph": db_graph.model_dump(),
                "dependency_graph": dep_graph.model_dump(),
            }, indent=2))

            (artifacts_dir / "planning_report.json").write_text(report.model_dump_json(indent=2))
            if verification is not None:
                (artifacts_dir / "build_verification.json").write_text(verification.model_dump_json(indent=2))
            if fill_result is not None:
                (artifacts_dir / "code_fill.json").write_text(fill_result.model_dump_json(indent=2))
            (artifacts_dir / "deployment_manifest.json").write_text(manifest.model_dump_json(indent=2))

            self.telemetry.log_execution_trace(project_id, {
                "phase": "pipeline",
                "status": "completed",
                "deployment_hash": manifest.deployment_hash
            })
            return manifest
