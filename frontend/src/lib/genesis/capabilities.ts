import type { ProjectDetailData, RunCapabilities } from "./view-models";

/** The architecture graphs in a project payload, under either field name. */
export function architectureGraphsOf(project: ProjectDetailData): Record<string, unknown> | undefined {
  return project.graphs ?? project.architecture_graphs ?? undefined;
}

/** Reports which run views have real backend data behind them. */
export function toRunCapabilities(project: ProjectDetailData): RunCapabilities {
  return {
    hasExplicitRunHistory: false,
    hasPlanningReport: project.planning_report != null,
    hasArchitectureGraphs: architectureGraphsOf(project) != null,
    hasWorkspaceFiles: Array.isArray(project.workspace_files),
    hasArtifactManifest: project.deployment_manifest != null,
    hasCompilationTrace: Array.isArray(project.execution_trace),
  };
}
