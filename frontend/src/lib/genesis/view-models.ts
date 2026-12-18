import type {
  DeploymentManifest,
  ExecutionTrace,
  PlanningReport,
  ProjectData,
  ProjectSpecification,
} from "@/app/dashboard/types/genesis";

/**
 * The backend keeps one compiled workspace per project and no separate run history,
 * so the dashboard shows each project as its own latest run. Every view model records
 * that with this source tag instead of inventing run ids.
 */
export type RunSource = "backend-project-as-latest-run";

export const LATEST_RUN_SOURCE: RunSource = "backend-project-as-latest-run";

/** A file the backend lists for a project (artifacts and exports). */
export interface BackendArtifactFile {
  path: string;
  type?: string;
  size_bytes?: number;
}

/** Project data as the detail endpoint returns it, including the optional extras. */
export interface ProjectDetailData extends ProjectData {
  backendWorkspaceId?: string;
  graphs?: Record<string, unknown>;
  /** Older name for graphs; accepted so either payload shape works. */
  architecture_graphs?: Record<string, unknown>;
  workspace_files?: string[];
  artifact_files?: BackendArtifactFile[];
}

/** What the backend data for a run actually contains. */
export interface RunCapabilities {
  hasExplicitRunHistory: boolean;
  hasPlanningReport: boolean;
  hasArchitectureGraphs: boolean;
  hasWorkspaceFiles: boolean;
  hasArtifactManifest: boolean;
  hasCompilationTrace: boolean;
}

export interface RunSummaryViewModel {
  id: string;
  backendProjectId: string;
  projectId: string;
  projectName: string;
  status: string;
  createdAt?: string;
  source: RunSource;
  capabilities: RunCapabilities;
  backendWorkspaceId?: string;
}

export interface ArtifactFileViewModel {
  name: string;
  path: string;
  type?: string;
  sizeBytes?: number;
  backendProjectId: string;
  backendWorkspaceId?: string;
}

export interface ArtifactBundleViewModel {
  manifest?: DeploymentManifest;
  workspaceHash?: string;
  deploymentHash?: string;
  files: ArtifactFileViewModel[];
}

export interface RunViewModel extends RunSummaryViewModel {
  durationMs?: number;
  specification?: ProjectSpecification;
  planningReport?: PlanningReport;
  architectureGraphs?: Record<string, unknown>;
  compilationTrace?: ExecutionTrace[];
  artifactBundle?: ArtifactBundleViewModel;
}

export interface ProjectViewModel {
  id: string;
  backendProjectId: string;
  name: string;
  description?: string;
  lastRun?: RunSummaryViewModel;
  runs: RunSummaryViewModel[];
}
