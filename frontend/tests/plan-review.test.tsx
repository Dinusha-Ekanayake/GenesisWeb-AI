import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PromptPlanner } from "../src/components/compiler/plan-review/PromptPlanner";
import { VerificationSummary, buildStatusHeadline } from "../src/components/compiler/plan-review/VerificationSummary";
import { CodeFillSummary } from "../src/components/compiler/plan-review/CodeFillSummary";
import {
  addItem,
  planProblems,
  toProjectId,
  updatePlanList,
} from "../src/components/compiler/plan-review/planEdits";
import { proposePlan } from "../src/components/compiler/plan-review/planApi";
import type { BuildVerification, ProposedPlan } from "../src/components/compiler/plan-review/types";

vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: any) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

const plan: ProposedPlan = {
  project_id: "acme_crm",
  name: "Acme CRM",
  description: "Track customers and deals.",
  app_type: "crm",
  target_users: "Sales team",
  pages: ["Dashboard", "Customers"],
  components: ["Navbar"],
  entities: ["Customer", "Deal"],
  api_routes: [],
  assumptions: ["Single tenant"],
  warnings: [],
  entity_definitions: [
    { name: "Customer", fields: [{ name: "name", type: "string", required: true }] },
    { name: "Deal", fields: [{ name: "amount", type: "float", required: false }] },
  ],
  architecture_summary: "",
  generation_method: "deterministic_fallback",
  technology_stack: { frontend: { framework: "nextjs" } },
};

const verification: BuildVerification = {
  status: "PASSED",
  repaired: false,
  repairs: [],
  checks: [
    { name: "backend_compile", status: "PASSED", detail: "15 Python files compiled." },
    { name: "backend_tests", status: "PASSED", detail: "19 passed in 0.3s" },
    { name: "frontend_syntax", status: "PASSED", detail: "19 TSX files checked." },
    { name: "frontend_build", status: "SKIPPED", detail: "Set GENESIS_VERIFY_FRONTEND=1 to run npm run build." },
  ],
};

function envelope(data: unknown, ok = true, status = 200) {
  return { ok, status, json: () => Promise.resolve(ok ? { success: true, data, error: null } : data) };
}

describe("plan edit helpers", () => {
  it("adds trimmed items without case-insensitive duplicates", () => {
    expect(addItem(["Customer"], "  invoice ")).toEqual(["Customer", "invoice"]);
    expect(addItem(["Customer"], "customer")).toEqual(["Customer"]);
    expect(addItem(["Customer"], "   ")).toEqual(["Customer"]);
  });

  it("drops field definitions of removed entities", () => {
    const next = updatePlanList(plan, "entities", ["Customer"]);
    expect(next.entities).toEqual(["Customer"]);
    expect(next.entity_definitions.map((d) => d.name)).toEqual(["Customer"]);
    expect(plan.entities).toEqual(["Customer", "Deal"]);
  });

  it("reports problems the backend would reject", () => {
    expect(planProblems(plan)).toEqual([]);
    expect(planProblems({ ...plan, name: " ", project_id: "bad id!", pages: [] })).toHaveLength(3);
  });

  it("makes safe project ids", () => {
    expect(toProjectId("  Acme CRM! v2 ")).toBe("acme_crm_v2");
  });

  it("maps build status to a plain headline", () => {
    expect(buildStatusHeadline("SUCCESS")).toBe("Built and tested");
    expect(buildStatusHeadline("FAILED")).toMatch(/failed/);
    expect(buildStatusHeadline("UNVERIFIED")).toMatch(/without build checks/);
  });
});

describe("plan API client", () => {
  beforeEach(() => window.localStorage.setItem("genesis_token", "tok-123"));
  afterEach(() => {
    window.localStorage.clear();
    vi.unstubAllGlobals();
  });

  it("sends the prompt with the bearer token", async () => {
    const fetchMock = vi.fn().mockResolvedValue(envelope({ plan, editable: true, requires_approval_before_generation: true }));
    vi.stubGlobal("fetch", fetchMock);
    const result = await proposePlan("A CRM", "acme_crm");
    expect(result.plan.name).toBe("Acme CRM");
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/genesis\/propose$/);
    expect(init.headers.Authorization).toBe("Bearer tok-123");
    expect(JSON.parse(init.body)).toMatchObject({ prompt: "A CRM", project_id: "acme_crm" });
  });

  it("surfaces the backend's error detail", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(envelope({ detail: "Field 'prompt' is required" }, false, 422)));
    await expect(proposePlan("x")).rejects.toThrow("Field 'prompt' is required");
  });

  it("clears the token and goes to /login on 401", async () => {
    const replace = vi.fn();
    vi.stubGlobal("location", { pathname: "/compiler/prompt", replace });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(envelope({ detail: "expired" }, false, 401)));
    await expect(proposePlan("x")).rejects.toMatchObject({ status: 401 });
    expect(window.localStorage.getItem("genesis_token")).toBeNull();
    expect(replace).toHaveBeenCalledWith("/login");
  });
});

describe("VerificationSummary", () => {
  it("lists every check with its detail", () => {
    render(<VerificationSummary verification={verification} />);
    expect(screen.getByText("Generated backend tests")).toBeInTheDocument();
    expect(screen.getByText(/19 passed/)).toBeInTheDocument();
    expect(screen.getAllByLabelText("passed")).toHaveLength(3);
    expect(screen.getByLabelText("skipped")).toBeInTheDocument();
  });

  it("shows the failure log and repair outcome", () => {
    render(
      <VerificationSummary
        verification={{
          ...verification,
          status: "FAILED",
          checks: [{ name: "backend_tests", status: "FAILED", detail: "1 failed", log: "AssertionError: boom" }],
          repairs: [{ attempt: 1, agent: "openai", files_changed: [], rejected_files: [], status_after: "FAILED", note: "" }],
        }}
      />,
    );
    expect(screen.getByText("AssertionError: boom")).toBeInTheDocument();
    expect(screen.getByText(/did not fix the build/)).toBeInTheDocument();
  });

  it("says when checks did not run", () => {
    render(<VerificationSummary verification={null} />);
    expect(screen.getByText(/did not run/)).toBeInTheDocument();
  });
});

describe("CodeFillSummary", () => {
  it("explains a rollback and renders nothing without a result", () => {
    const { container, rerender } = render(<CodeFillSummary codeFill={null} />);
    expect(container).toBeEmptyDOMElement();
    rerender(
      <CodeFillSummary
        codeFill={{
          status: "rolled_back",
          targets: ["frontend/app/dashboard/page.tsx"],
          files_written: [],
          files_rejected: [],
          note: "The filled pages failed frontend_syntax, so the placeholders were restored.",
        }}
      />,
    );
    expect(screen.getByText(/placeholders were put back/)).toBeInTheDocument();
    expect(screen.getByText(/failed frontend_syntax/)).toBeInTheDocument();
  });
});

describe("PromptPlanner flow", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("proposes, lets the user edit, then approves and shows the checks", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(envelope({ plan, editable: true, requires_approval_before_generation: true }))
      .mockResolvedValueOnce(
        envelope({ status: "SUCCESS", project_id: "acme_crm", manifest: { project_id: "acme_crm", build_status: "SUCCESS" } }),
      )
      .mockResolvedValueOnce(envelope(verification));
    vi.stubGlobal("fetch", fetchMock);

    render(<PromptPlanner />);
    const proposeButton = screen.getByRole("button", { name: /propose a plan/i });
    expect(proposeButton).toBeDisabled();

    fireEvent.change(screen.getByLabelText("What should the app do?"), { target: { value: "A CRM for my team" } });
    fireEvent.click(proposeButton);

    expect(await screen.findByText("Review the plan")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Acme CRM")).toBeInTheDocument();

    // Remove Deal, add Invoice.
    fireEvent.click(screen.getByRole("button", { name: "Remove Deal" }));
    fireEvent.change(screen.getByRole("textbox", { name: /^Data entities/ }), { target: { value: "Invoice" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to Data entities" }));
    expect(screen.getByText("Invoice")).toBeInTheDocument();
    expect(screen.queryByText("Deal")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /approve and generate/i }));

    expect(await screen.findByText("Built and tested")).toBeInTheDocument();
    expect(screen.getByText("Generated backend tests")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /open the run/i })).toHaveAttribute("href", "/projects/acme_crm/runs/acme_crm");

    const approveBody = JSON.parse(fetchMock.mock.calls[1][1].body);
    expect(approveBody.approval.approved).toBe(true);
    expect(approveBody.options).toEqual({ ai_code_fill: false });
    expect(screen.queryByLabelText("AI code fill")).not.toBeInTheDocument();
    expect(approveBody.plan.entities).toEqual(["Customer", "Invoice"]);
    expect(approveBody.plan.entity_definitions.map((d: any) => d.name)).toEqual(["Customer"]);
    expect(approveBody.plan.technology_stack).toEqual(plan.technology_stack);
    expect(fetchMock.mock.calls[2][0]).toMatch(/\/genesis\/projects\/acme_crm\/verification$/);
  });

  it("sends the AI code fill choice and shows what it wrote", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(envelope({ plan, editable: true, requires_approval_before_generation: true }))
      .mockResolvedValueOnce(
        envelope({
          status: "SUCCESS",
          project_id: "acme_crm",
          manifest: { project_id: "acme_crm", build_status: "SUCCESS" },
          code_fill: {
            status: "partial",
            agent: "openai",
            model: "gpt-4o-mini",
            targets: ["frontend/app/dashboard/page.tsx", "frontend/components/Navbar.tsx"],
            files_written: ["frontend/app/dashboard/page.tsx"],
            files_rejected: [{ path: "frontend/components/Navbar.tsx", reason: "contains a web address" }],
            note: "The model wrote 1 of 2 file(s).",
          },
        }),
      )
      .mockResolvedValueOnce(envelope(verification));
    vi.stubGlobal("fetch", fetchMock);

    render(<PromptPlanner />);
    fireEvent.change(screen.getByLabelText("What should the app do?"), { target: { value: "A CRM" } });
    fireEvent.click(screen.getByRole("button", { name: /propose a plan/i }));
    await screen.findByText("Review the plan");

    const toggle = screen.getByRole("checkbox", { name: /let ai write the placeholder pages/i });
    expect(toggle).not.toBeChecked();
    fireEvent.click(toggle);
    fireEvent.click(screen.getByRole("button", { name: /approve and generate/i }));

    expect(await screen.findByText("AI wrote some of the placeholder files")).toBeInTheDocument();
    expect(JSON.parse(fetchMock.mock.calls[1][1].body).options).toEqual({ ai_code_fill: true });
    expect(screen.getByText("frontend/app/dashboard/page.tsx")).toBeInTheDocument();
    expect(screen.getByText(/contains a web address/)).toBeInTheDocument();
  });

  it("blocks approval while the plan has problems", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(envelope({ plan, editable: true, requires_approval_before_generation: true })));
    render(<PromptPlanner />);
    fireEvent.change(screen.getByLabelText("What should the app do?"), { target: { value: "A CRM" } });
    fireEvent.click(screen.getByRole("button", { name: /propose a plan/i }));
    await screen.findByText("Review the plan");

    fireEvent.change(screen.getByLabelText("App name"), { target: { value: "" } });
    expect(screen.getByText("Give the app a name.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /approve and generate/i })).toBeDisabled();
  });

  it("keeps the plan and shows the error when generation fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(envelope({ plan, editable: true, requires_approval_before_generation: true }))
        .mockResolvedValueOnce(envelope({ detail: "Invalid plan: pages" }, false, 422)),
    );
    render(<PromptPlanner />);
    fireEvent.change(screen.getByLabelText("What should the app do?"), { target: { value: "A CRM" } });
    fireEvent.click(screen.getByRole("button", { name: /propose a plan/i }));
    await screen.findByText("Review the plan");
    fireEvent.click(screen.getByRole("button", { name: /approve and generate/i }));

    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Invalid plan: pages"));
    expect(screen.getByText("Review the plan")).toBeInTheDocument();
  });
});
