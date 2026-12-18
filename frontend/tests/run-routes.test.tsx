import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import fs from "node:fs";
import path from "node:path";
import RunWorkspacePage from "../src/app/(app)/projects/[id]/runs/[runId]/workspace/page";
import RunArtifactsPage from "../src/app/(app)/projects/[id]/runs/[runId]/artifacts/page";

vi.mock("../src/components/routes/RunRouteScaffold", () => ({
  RunRouteScaffold: ({ surface, projectId, runId }: { surface: string; projectId: string; runId: string }) => (
    <div data-testid="scaffold">{`${surface}:${projectId}:${runId}`}</div>
  ),
}));

const params = { id: "crm_app", runId: "crm_app" };

describe("run surface routes", () => {
  it("the workspace route renders the workspace surface", () => {
    render(<RunWorkspacePage params={params} />);
    expect(screen.getByTestId("scaffold")).toHaveTextContent("workspace:crm_app:crm_app");
  });

  it("the artifacts route renders the artifacts surface", () => {
    render(<RunArtifactsPage params={params} />);
    expect(screen.getByTestId("scaffold")).toHaveTextContent("artifacts:crm_app:crm_app");
  });

  it("every surface the run overview links to has a route", () => {
    const overview = fs.readFileSync(path.resolve(__dirname, "../src/components/run/RunOverview.tsx"), "utf8");
    const paths = Array.from(overview.matchAll(/path: "([a-z-]+)"/g), (m) => m[1]);
    expect(paths.length).toBeGreaterThan(0);
    const runDir = path.resolve(__dirname, "../src/app/(app)/projects/[id]/runs/[runId]");
    for (const surface of paths) {
      expect(fs.existsSync(path.join(runDir, surface, "page.tsx")), surface).toBe(true);
    }
  });
});
