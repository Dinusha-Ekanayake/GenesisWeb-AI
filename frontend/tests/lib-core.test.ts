import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cn } from "../src/lib/utils";
import { getToken, removeToken, setToken, TOKEN_KEY } from "../src/app/dashboard/lib/api-client";
import { APIError, GenesisAPI } from "../src/app/dashboard/lib/genesis-api";
import {
  BAD_CREDENTIALS_MESSAGE,
  NETWORK_ERROR_MESSAGE,
  loginWithCredentials,
} from "../src/lib/auth/login";
import {
  describeFailedRule,
  describeRuleTrace,
  isRuleValidationPassing,
  ruleOutcome,
} from "../src/lib/genesis/status";
import { toRunSummaryViewModel, toRunViewModel } from "../src/lib/genesis/adapters";

function jsonResponse(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(body),
  } as unknown as Response;
}

function envelope(data: unknown) {
  return { success: true, data, error: null, timestamp: "", request_id: "" };
}

describe("cn", () => {
  it("joins classes and lets later Tailwind classes win", () => {
    expect(cn("px-2 text-sm", false && "hidden", "px-4")).toBe("text-sm px-4");
  });
});

describe("token storage", () => {
  beforeEach(() => window.localStorage.clear());

  it("stores, reads and removes the token under genesis_token", () => {
    expect(getToken()).toBeNull();
    setToken("abc");
    expect(window.localStorage.getItem(TOKEN_KEY)).toBe("abc");
    expect(getToken()).toBe("abc");
    removeToken();
    expect(getToken()).toBeNull();
  });
});

describe("GenesisAPI requests", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("sends the bearer token when one is stored", async () => {
    setToken("tok-1");
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(envelope([])));
    global.fetch = fetchMock;

    await GenesisAPI.getProjects();

    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer tok-1");
  });

  it("encodes the file path and project id for file previews", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(envelope({ content: "hi" })));
    global.fetch = fetchMock;

    const file = await GenesisAPI.getProjectFile("crm_app", "frontend/app/page.tsx");

    expect(file.content).toBe("hi");
    expect(fetchMock.mock.calls[0][0]).toMatch(
      /\/genesis\/projects\/crm_app\/file\?path=frontend%2Fapp%2Fpage\.tsx$/,
    );
  });

  it("returns null for an empty manifest", async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(envelope({})));
    await expect(GenesisAPI.getProjectManifest("p1")).resolves.toBeNull();
  });

  it("keeps the HTTP status and backend detail on errors", async () => {
    global.fetch = vi
      .fn()
      .mockResolvedValue(jsonResponse({ detail: "Binary files cannot be previewed" }, 415));

    const error = await GenesisAPI.getProjectFile("p1", "logo.png").catch((e) => e);

    expect(error).toBeInstanceOf(APIError);
    expect(error).toMatchObject({ status: 415, message: "Binary files cannot be previewed" });
  });

  it("uses the first validation message from a 422 answer", async () => {
    global.fetch = vi
      .fn()
      .mockResolvedValue(jsonResponse({ detail: [{ msg: "field required" }] }, 422));

    await expect(GenesisAPI.validateSpec({})).rejects.toMatchObject({
      status: 422,
      message: "field required",
    });
  });

  it("reports a network failure as status 0", async () => {
    global.fetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(GenesisAPI.getProjects()).rejects.toMatchObject({ status: 0 });
  });

  it("treats success false in the envelope as an error", async () => {
    global.fetch = vi
      .fn()
      .mockResolvedValue(jsonResponse({ success: false, data: null, error: "Spec invalid" }));
    await expect(GenesisAPI.validateSpec({})).rejects.toMatchObject({ message: "Spec invalid" });
  });
});

describe("loginWithCredentials", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("posts form data and returns the access token", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ access_token: "jwt-1", token_type: "bearer" }));
    global.fetch = fetchMock;

    await expect(loginWithCredentials("developer", "devpassword")).resolves.toBe("jwt-1");

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toMatch(/\/auth\/token$/);
    expect(init.method).toBe("POST");
    expect(String(init.body)).toBe("username=developer&password=devpassword");
  });

  it("explains wrong credentials", async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ detail: "nope" }, 401));
    await expect(loginWithCredentials("a", "b")).rejects.toThrow(BAD_CREDENTIALS_MESSAGE);
  });

  it("explains an unreachable backend", async () => {
    global.fetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(loginWithCredentials("a", "b")).rejects.toThrow(NETWORK_ERROR_MESSAGE);
  });

  it("fails clearly when the server sends no token", async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({}));
    await expect(loginWithCredentials("a", "b")).rejects.toThrow(/no token/);
  });
});

describe("planning report status helpers", () => {
  it("treats the engine's PASS as passing", () => {
    expect(isRuleValidationPassing("PASS")).toBe(true);
    expect(isRuleValidationPassing("SUCCESS")).toBe(true);
    expect(isRuleValidationPassing("FAIL")).toBe(false);
    expect(isRuleValidationPassing(undefined)).toBe(false);
  });

  it("maps engine severities to outcomes", () => {
    expect(ruleOutcome("INFO")).toBe("PASS");
    expect(ruleOutcome("ERROR")).toBe("FAIL");
    expect(ruleOutcome("WARNING")).toBe("WARN");
    expect(ruleOutcome("PASS")).toBe("PASS");
  });

  it("describes failed rules of either shape", () => {
    expect(describeFailedRule("R1 broke")).toBe("R1 broke");
    expect(
      describeFailedRule({
        rule_id: "API_001",
        severity: "ERROR",
        message: "Endpoint has no entity",
        affected_nodes: ["GET /x"],
      }),
    ).toBe("API_001: Endpoint has no entity (GET /x)");
  });

  it("describes a trace entry without a message", () => {
    expect(
      describeRuleTrace({ rule_id: "R", status: "INFO", affected_nodes: ["a", "b"], execution_time_ms: 3 }),
    ).toBe("Affected: a, b · 3 ms");
    expect(describeRuleTrace({ rule_id: "R", status: "PASS", message: "ok" })).toBe("ok");
  });
});

describe("adapter edge cases", () => {
  const base = { id: "p", title: "P", status: "SUCCESS", created_at: "2026-12-01T00:00:00Z" };

  it("accepts graphs under the older architecture_graphs name", () => {
    const run = toRunViewModel({ ...base, architecture_graphs: { page_graph: {} } });
    expect(run.architectureGraphs).toEqual({ page_graph: {} });
    expect(run.capabilities.hasArchitectureGraphs).toBe(true);
  });

  it("builds an artifact bundle from files alone", () => {
    const run = toRunViewModel({
      ...base,
      artifact_files: [{ path: "artifacts\\planning_report.json", type: "json", size_bytes: 10 }],
    });
    expect(run.artifactBundle?.manifest).toBeUndefined();
    expect(run.artifactBundle?.files[0]).toMatchObject({ name: "planning_report.json", sizeBytes: 10 });
  });

  it("carries the workspace id on run summaries", () => {
    expect(toRunSummaryViewModel({ ...base, backendWorkspaceId: "w1" }).backendWorkspaceId).toBe("w1");
  });
});

describe("downloadArtifact", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
  });

  it("fetches with the token and saves the file from a blob", async () => {
    const { downloadArtifact } = await import("../src/app/dashboard/lib/genesis-api");
    setToken("tok-9");
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      blob: () => Promise.resolve(new Blob(["zip"])),
    } as unknown as Response);
    global.fetch = fetchMock;
    const createUrl = vi.fn().mockReturnValue("blob:1");
    const revokeUrl = vi.fn();
    Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: revokeUrl });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    await downloadArtifact("crm app", "deployment_bundle.zip");

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toMatch(/\/genesis\/projects\/crm%20app\/artifacts\/deployment_bundle\.zip$/);
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer tok-9");
    expect(click).toHaveBeenCalled();
    expect(revokeUrl).toHaveBeenCalledWith("blob:1");
  });

  it("reports a missing artifact", async () => {
    const { downloadArtifact } = await import("../src/app/dashboard/lib/genesis-api");
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ detail: "Artifact not found" }, 404));
    await expect(downloadArtifact("p", "x.json")).rejects.toMatchObject({
      status: 404,
      message: "Artifact not found",
    });
  });
});
