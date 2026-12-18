import { API_BASE_URL } from "@/lib/config";
import type { ProjectDetailData } from "@/lib/genesis/view-models";
import type { DeploymentManifest, ExecutionTrace } from "../types/genesis";
import { getToken, removeToken } from "./api-client";

export const AUTH_EXPIRED_MESSAGE = "Authentication expired. Please sign in again.";

/** An error from the Genesis API that keeps the HTTP status. */
export class APIError extends Error {
  status: number;
  detail?: unknown;

  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.name = "APIError";
    this.status = status;
    this.detail = detail;
  }
}

export interface WorkspaceTreeItem {
  name: string;
  path: string;
  is_dir: boolean;
  children?: WorkspaceTreeItem[];
}

/** The manifest endpoint sends an empty object when there is no manifest yet. */
type ManifestPayload = DeploymentManifest | Record<string, never>;

/** Graph name (for example page_graph) to the graph JSON. */
export type ProjectGraphs = Record<string, unknown>;

export interface ProjectStatus {
  id: string;
  status: string;
  created_at: string;
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return undefined;
  }
}

function errorMessage(status: number, body: unknown): string {
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    const detail = record.detail ?? record.error;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length) {
      const first = detail[0] as { msg?: string };
      if (first?.msg) return first.msg;
    }
  }
  return `Request failed (HTTP ${status}).`;
}

/** Calls the API, adds the bearer token and unwraps the {success, data} envelope. */
export async function fetchWrapper<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  } catch {
    throw new APIError(0, "Unable to reach the server. Check that the backend is running.");
  }

  if (response.status === 401) {
    removeToken();
    if (typeof window !== "undefined" && window.location.pathname !== "/login") {
      window.location.replace("/login");
    }
    throw new APIError(401, AUTH_EXPIRED_MESSAGE);
  }

  const body = await readJson(response);
  if (!response.ok) {
    throw new APIError(response.status, errorMessage(response.status, body), body);
  }

  if (body && typeof body === "object" && "success" in (body as object)) {
    const envelope = body as { success: boolean; data: T; error?: unknown };
    if (!envelope.success) {
      throw new APIError(response.status, errorMessage(response.status, envelope), envelope.error);
    }
    return envelope.data;
  }
  return body as T;
}

/** The download address of one project artifact (needs the bearer token to fetch). */
export function artifactUrl(projectId: string, artifactName: string): string {
  return `${API_BASE_URL}/genesis/projects/${encodeURIComponent(projectId)}/artifacts/${encodeURIComponent(artifactName)}`;
}

/**
 * Downloads an artifact with the stored token and saves it in the browser. A plain link
 * cannot send the Authorization header, so the file is fetched first and saved from a blob.
 */
export async function downloadArtifact(projectId: string, artifactName: string): Promise<void> {
  const headers = new Headers();
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(artifactUrl(projectId, artifactName), { headers });
  } catch {
    throw new APIError(0, "Unable to reach the server. Check that the backend is running.");
  }
  if (response.status === 401) {
    removeToken();
    throw new APIError(401, AUTH_EXPIRED_MESSAGE);
  }
  if (!response.ok) {
    const body = await readJson(response);
    throw new APIError(response.status, errorMessage(response.status, body), body);
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  try {
    const anchor = document.createElement("a");
    anchor.href = objectUrl;
    anchor.download = artifactName;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}


export const GenesisAPI = {
  runCompiler<T = Record<string, unknown>>(spec: unknown): Promise<T> {
    return fetchWrapper<T>("/genesis/generate", { method: "POST", body: JSON.stringify(spec) });
  },

  validateSpec<T = Record<string, unknown>>(spec: unknown): Promise<T> {
    return fetchWrapper<T>("/genesis/validate", { method: "POST", body: JSON.stringify(spec) });
  },

  getProjects(): Promise<ProjectDetailData[]> {
    return fetchWrapper<ProjectDetailData[]>("/genesis/projects", { method: "GET" });
  },

  getProject(projectId: string): Promise<ProjectDetailData> {
    return fetchWrapper<ProjectDetailData>(`/genesis/projects/${encodeURIComponent(projectId)}`, { method: "GET" });
  },

  getProjectStatus(projectId: string): Promise<ProjectStatus> {
    return fetchWrapper<ProjectStatus>(`/genesis/projects/${encodeURIComponent(projectId)}/status`, { method: "GET" });
  },

  getProjectTelemetry(projectId: string): Promise<ExecutionTrace[]> {
    return fetchWrapper<ExecutionTrace[]>(`/genesis/projects/${encodeURIComponent(projectId)}/telemetry`, { method: "GET" });
  },

  async getProjectManifest(projectId: string): Promise<DeploymentManifest | null> {
    const manifest = await fetchWrapper<ManifestPayload>(
      `/genesis/projects/${encodeURIComponent(projectId)}/manifest`,
      { method: "GET" },
    );
    return manifest && Object.keys(manifest).length ? (manifest as DeploymentManifest) : null;
  },

  getProjectGraphs(projectId: string): Promise<ProjectGraphs> {
    return fetchWrapper<ProjectGraphs>(`/genesis/projects/${encodeURIComponent(projectId)}/graphs`, { method: "GET" });
  },

  getProjectWorkspace(projectId: string): Promise<WorkspaceTreeItem[]> {
    return fetchWrapper<WorkspaceTreeItem[]>(`/genesis/projects/${encodeURIComponent(projectId)}/workspace`, { method: "GET" });
  },

  getProjectFile(projectId: string, filePath: string): Promise<{ content: string }> {
    return fetchWrapper<{ content: string }>(
      `/genesis/projects/${encodeURIComponent(projectId)}/file?path=${encodeURIComponent(filePath)}`,
      { method: "GET" },
    );
  },
};
