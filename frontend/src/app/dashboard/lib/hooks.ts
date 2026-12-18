"use client";

import { useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { API_BASE_URL } from "@/lib/config";
import { getToken } from "./api-client";
import { GenesisAPI } from "./genesis-api";

export const queryKeys = {
  projects: ["projects"] as const,
  project: (id: string) => ["project", id] as const,
  status: (id: string) => ["project", id, "status"] as const,
  telemetry: (id: string) => ["project", id, "telemetry"] as const,
  manifest: (id: string) => ["project", id, "manifest"] as const,
  graphs: (id: string) => ["project", id, "graphs"] as const,
  workspace: (id: string) => ["project", id, "workspace"] as const,
  file: (id: string, path: string) => ["project", id, "file", path] as const,
};

/** Retries network failures, but not 4xx answers, which won't change on retry. */
function retryUnlessClientError(failureCount: number, error: unknown): boolean {
  const status = (error as { status?: number } | null)?.status;
  if (typeof status === "number" && status >= 400 && status < 500) return false;
  return failureCount < 2;
}

export function useProjects() {
  return useQuery({
    queryKey: queryKeys.projects,
    queryFn: () => GenesisAPI.getProjects(),
    retry: retryUnlessClientError,
  });
}

export function useProject(projectId: string | null | undefined) {
  return useQuery({
    queryKey: queryKeys.project(projectId ?? ""),
    queryFn: () => GenesisAPI.getProject(projectId as string),
    enabled: Boolean(projectId),
    retry: retryUnlessClientError,
  });
}

export function useProjectStatus(projectId: string | null | undefined) {
  return useQuery({
    queryKey: queryKeys.status(projectId ?? ""),
    queryFn: () => GenesisAPI.getProjectStatus(projectId as string),
    enabled: Boolean(projectId),
    retry: retryUnlessClientError,
  });
}

export function useProjectTelemetry(projectId: string | null | undefined) {
  return useQuery({
    queryKey: queryKeys.telemetry(projectId ?? ""),
    queryFn: () => GenesisAPI.getProjectTelemetry(projectId as string),
    enabled: Boolean(projectId),
    retry: retryUnlessClientError,
  });
}

export function useProjectManifest(projectId: string | null | undefined) {
  return useQuery({
    queryKey: queryKeys.manifest(projectId ?? ""),
    queryFn: () => GenesisAPI.getProjectManifest(projectId as string),
    enabled: Boolean(projectId),
    retry: retryUnlessClientError,
  });
}

export function useProjectGraphs(projectId: string | null | undefined) {
  return useQuery({
    queryKey: queryKeys.graphs(projectId ?? ""),
    queryFn: () => GenesisAPI.getProjectGraphs(projectId as string),
    enabled: Boolean(projectId),
    retry: retryUnlessClientError,
  });
}

export function useProjectWorkspace(projectId: string | null | undefined) {
  return useQuery({
    queryKey: queryKeys.workspace(projectId ?? ""),
    queryFn: () => GenesisAPI.getProjectWorkspace(projectId as string),
    enabled: Boolean(projectId),
    retry: retryUnlessClientError,
  });
}

export function useProjectFile(projectId: string | null | undefined, path: string | null | undefined) {
  return useQuery({
    queryKey: queryKeys.file(projectId ?? "", path ?? ""),
    queryFn: () => GenesisAPI.getProjectFile(projectId as string, path as string),
    enabled: Boolean(projectId && path),
    retry: retryUnlessClientError,
  });
}

/**
 * Listens to the backend's live telemetry stream for one project and refreshes that
 * project's cached data when an event arrives. Pass null to stay disconnected.
 */
export function useSSE(projectId: string | null | undefined) {
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!projectId || typeof window === "undefined" || typeof EventSource === "undefined") return;
    const token = getToken();
    if (!token) return;

    const params = new URLSearchParams({ project_id: projectId, token });
    const source = new EventSource(`${API_BASE_URL}/genesis/events?${params.toString()}`);

    source.onmessage = (message: MessageEvent<string>) => {
      try {
        const event = JSON.parse(message.data) as { phase?: string };
        if (event.phase === "Heartbeat") return;
      } catch {
        return;
      }
      queryClient.invalidateQueries({ queryKey: queryKeys.project(projectId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.projects });
    };

    return () => source.close();
  }, [projectId, queryClient]);
}
