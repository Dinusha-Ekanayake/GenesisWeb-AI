import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useProjectFile, useProjects, useSSE } from "../src/app/dashboard/lib/hooks";

function wrapper(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  };
}

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  url: string;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  closed = false;
  constructor(url: string) {
    this.url = url;
    FakeEventSource.instances.push(this);
  }
  close() {
    this.closed = true;
  }
}

describe("dashboard hooks", () => {
  let client: QueryClient;

  beforeEach(() => {
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    window.localStorage.clear();
    FakeEventSource.instances = [];
    vi.stubGlobal("EventSource", FakeEventSource);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    client.clear();
  });

  it("useProjects loads the project list", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ success: true, data: [{ id: "p1" }] }),
    } as unknown as Response);

    const { result } = renderHook(() => useProjects(), { wrapper: wrapper(client) });

    await waitFor(() => expect(result.current.data).toEqual([{ id: "p1" }]));
  });

  it("useProjectFile waits until a path is chosen", () => {
    const fetchMock = vi.fn();
    global.fetch = fetchMock;

    const { result } = renderHook(() => useProjectFile("p1", null), { wrapper: wrapper(client) });

    expect(result.current.fetchStatus).toBe("idle");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("useSSE stays closed without a project or a token", () => {
    renderHook(() => useSSE(null), { wrapper: wrapper(client) });
    renderHook(() => useSSE("p1"), { wrapper: wrapper(client) });
    expect(FakeEventSource.instances).toHaveLength(0);
  });

  it("useSSE refreshes project data on events and ignores heartbeats", () => {
    window.localStorage.setItem("genesis_token", "tok");
    const invalidate = vi.spyOn(client, "invalidateQueries");

    const { unmount } = renderHook(() => useSSE("p1"), { wrapper: wrapper(client) });

    const source = FakeEventSource.instances[0];
    expect(source.url).toContain("/genesis/events?project_id=p1&token=tok");

    source.onmessage?.({ data: JSON.stringify({ phase: "Heartbeat" }) } as MessageEvent<string>);
    expect(invalidate).not.toHaveBeenCalled();

    source.onmessage?.({ data: JSON.stringify({ phase: "planning" }) } as MessageEvent<string>);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ["project", "p1"] });

    unmount();
    expect(source.closed).toBe(true);
  });
});
