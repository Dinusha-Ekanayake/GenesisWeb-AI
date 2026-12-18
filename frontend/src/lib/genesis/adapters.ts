import { architectureGraphsOf, toRunCapabilities } from "./capabilities";
import {
  LATEST_RUN_SOURCE,
  type ArtifactBundleViewModel,
  type ArtifactFileViewModel,
  type BackendArtifactFile,
  type ProjectDetailData,
  type ProjectViewModel,
  type RunSummaryViewModel,
  type RunViewModel,
} from "./view-models";

function displayName(project: ProjectDetailData): string {
  return project.spec?.name || project.title || project.id;
}

function basename(path: string): string {
  const parts = path.split(/[\\/]/).filter(Boolean);
  return parts.length ? parts[parts.length - 1] : path;
}

function toArtifactFile(project: ProjectDetailData, file: BackendArtifactFile): ArtifactFileViewModel {
  return {
    name: basename(file.path),
    path: file.path,
    type: file.type,
    sizeBytes: file.size_bytes,
    backendProjectId: project.id,
    backendWorkspaceId: project.backendWorkspaceId,
  };
}

function toArtifactBundle(project: ProjectDetailData): ArtifactBundleViewModel | undefined {
  const manifest = project.deployment_manifest ?? undefined;
  const files = (project.artifact_files ?? []).map((file) => toArtifactFile(project, file));
  if (!manifest && files.length === 0) return undefined;
  return {
    manifest,
    workspaceHash: manifest?.workspace_hash,
    deploymentHash: manifest?.deployment_hash,
    files,
  };
}

/** The short form of a run, used in lists. */
export function toRunSummaryViewModel(project: ProjectDetailData): RunSummaryViewModel {
  return {
    id: project.id,
    backendProjectId: project.id,
    projectId: project.id,
    projectName: displayName(project),
    status: project.status,
    createdAt: project.created_at,
    source: LATEST_RUN_SOURCE,
    capabilities: toRunCapabilities(project),
    backendWorkspaceId: project.backendWorkspaceId,
  };
}

/** The full run view, with every field the backend actually returned and nothing invented. */
export function toRunViewModel(project: ProjectDetailData): RunViewModel {
  return {
    ...toRunSummaryViewModel(project),
    durationMs: project.planning_report?.planning_duration_ms,
    specification: project.spec ?? undefined,
    planningReport: project.planning_report ?? undefined,
    architectureGraphs: architectureGraphsOf(project),
    compilationTrace: project.execution_trace ?? undefined,
    artifactBundle: toArtifactBundle(project),
  };
}

/** A project with its single latest run. */
export function toProjectViewModel(project: ProjectDetailData): ProjectViewModel {
  const run = toRunSummaryViewModel(project);
  return {
    id: project.id,
    backendProjectId: project.id,
    name: displayName(project),
    description: project.spec?.description,
    lastRun: run,
    runs: [run],
  };
}
