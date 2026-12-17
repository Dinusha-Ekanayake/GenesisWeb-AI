import type { BuildVerification, GenerationResult, ProposeResponse, ProposedPlan } from "./types";

// Same conventions as the dashboard's API client: base URL from
// NEXT_PUBLIC_API_URL, bearer token in localStorage under "genesis_token",
// and the backend's { success, data, error } envelope.
const TOKEN_KEY = "genesis_token";

export function apiBase(): string {
  return (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1").replace(/\/$/, "");
}

export class PlanApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "PlanApiError";
    this.status = status;
  }
}

function errorMessage(body: unknown, status: number): string {
  if (body && typeof body === "object") {
    const b = body as Record<string, unknown>;
    const detail = b.detail ?? (b.error as Record<string, unknown> | undefined)?.message ?? b.error;
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail) && detail.length) return JSON.stringify(detail);
  }
  return `Request failed with HTTP ${status}`;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = typeof window !== "undefined" ? window.localStorage.getItem(TOKEN_KEY) : null;
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${apiBase()}${path}`, { ...init, headers: { ...headers, ...(init.headers as Record<string, string> | undefined) } });
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (response.status === 401) {
    window.localStorage.removeItem(TOKEN_KEY);
    if (window.location.pathname !== "/login") window.location.replace("/login");
    throw new PlanApiError("Your session has expired. Please sign in again.", 401);
  }
  if (!response.ok) throw new PlanApiError(errorMessage(body, response.status), response.status);

  const envelope = body as { success?: boolean; data?: T; error?: unknown } | null;
  if (envelope && envelope.success === false) throw new PlanApiError(errorMessage(envelope, response.status), response.status);
  return (envelope?.data ?? null) as T;
}

export function proposePlan(prompt: string, projectId?: string): Promise<ProposeResponse> {
  return request<ProposeResponse>("/genesis/propose", {
    method: "POST",
    body: JSON.stringify({
      prompt,
      ...(projectId ? { project_id: projectId } : {}),
      preferences: { frontend: "nextjs", backend: "fastapi" },
    }),
  });
}

// aiCodeFill asks the server's language model to write the placeholder pages and
// components. It uses the OpenAI key on the server and each run costs money, so
// the dashboard always sends an explicit choice and it is off unless ticked.
export function approveAndGenerate(plan: ProposedPlan, notes = "", aiCodeFill = false): Promise<GenerationResult> {
  return request<GenerationResult>("/genesis/approve-and-generate", {
    method: "POST",
    body: JSON.stringify({
      plan,
      approval: { approved: true, approved_by: "dashboard", notes },
      options: { ai_code_fill: aiCodeFill },
    }),
  });
}

export function getVerification(projectId: string): Promise<BuildVerification | null> {
  return request<BuildVerification | null>(`/genesis/projects/${encodeURIComponent(projectId)}/verification`);
}
