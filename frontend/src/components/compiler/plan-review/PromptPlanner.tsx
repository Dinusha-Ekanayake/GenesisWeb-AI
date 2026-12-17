"use client";

import { useState } from "react";
import Link from "next/link";
import { AlertTriangle, ExternalLink, Loader2, Sparkles, XCircle } from "lucide-react";
import { ListEditor } from "./ListEditor";
import { CodeFillSummary } from "./CodeFillSummary";
import { VerificationSummary, buildStatusHeadline } from "./VerificationSummary";
import { approveAndGenerate, getVerification, proposePlan } from "./planApi";
import { fieldsFor, planProblems, toProjectId, updatePlanList } from "./planEdits";
import type { BuildVerification, GenerationResult, ProposedPlan } from "./types";

type Stage = "prompt" | "proposing" | "review" | "generating" | "done";

const EXAMPLE_PROMPT =
  "A CRM for a small sales team to track customers, deals and follow-up tasks, with a dashboard.";

const inputClass =
  "w-full rounded-sm border border-border bg-surface-base px-2 py-1.5 text-sm text-foreground placeholder:text-[color:var(--text-tertiary)] disabled:opacity-50";

const primaryButton =
  "inline-flex items-center justify-center gap-1.5 rounded-sm bg-accent px-3 py-2 text-sm font-medium text-accent-foreground shadow-sm hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-50";

const secondaryButton =
  "inline-flex items-center justify-center gap-1.5 rounded-sm border border-border bg-surface-base px-3 py-2 text-sm font-medium text-foreground hover:bg-surface-hover disabled:opacity-50";

export function PromptPlanner() {
  const [stage, setStage] = useState<Stage>("prompt");
  const [prompt, setPrompt] = useState("");
  const [projectName, setProjectName] = useState("");
  const [plan, setPlan] = useState<ProposedPlan | null>(null);
  const [result, setResult] = useState<GenerationResult | null>(null);
  const [verification, setVerification] = useState<BuildVerification | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [aiCodeFill, setAiCodeFill] = useState(false);

  const busy = stage === "proposing" || stage === "generating";
  const problems = plan ? planProblems(plan) : [];

  const handlePropose = async () => {
    setError(null);
    setStage("proposing");
    try {
      const projectId = projectName.trim() ? toProjectId(projectName) : undefined;
      const response = await proposePlan(prompt.trim(), projectId || undefined);
      setPlan(response.plan);
      setStage("review");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not propose a plan.");
      setStage("prompt");
    }
  };

  const handleApprove = async () => {
    if (!plan || problems.length) return;
    setError(null);
    setStage("generating");
    try {
      const generated = await approveAndGenerate(plan, "Approved from the dashboard plan review.", aiCodeFill);
      setResult(generated);
      try {
        setVerification(await getVerification(generated.project_id));
      } catch {
        setVerification(null);
      }
      setStage("done");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Generation failed.");
      setStage("review");
    }
  };

  const startOver = () => {
    setStage("prompt");
    setPlan(null);
    setResult(null);
    setVerification(null);
    setError(null);
    setAiCodeFill(false);
  };

  const edit = (changes: Partial<ProposedPlan>) => plan && setPlan({ ...plan, ...changes });

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-1 border-b border-border pb-5">
        <p className="text-xs font-semibold uppercase text-[color:var(--text-tertiary)]">Compiler</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-normal text-foreground">Start from a prompt</h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-[color:var(--text-secondary)]">
          Describe the app you want. Genesis proposes a plan you can edit, and nothing is generated until you
          approve it. Every generated app is compiled and tested before it is packaged.
        </p>
        <Link href="/compiler" className="mt-1 text-xs font-medium text-[color:var(--text-secondary)] underline">
          Write a specification by hand instead
        </Link>
      </header>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-[color:var(--error)] bg-surface-raised px-4 py-3 text-sm text-[color:var(--error)]">
          <XCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {(stage === "prompt" || stage === "proposing") && (
        <section className="flex max-w-3xl flex-col gap-3 rounded-lg border border-border bg-surface-raised p-4" aria-label="Describe your app">
          <label htmlFor="planner-prompt" className="text-sm font-semibold text-foreground">
            What should the app do?
          </label>
          <textarea
            id="planner-prompt"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            rows={5}
            placeholder={EXAMPLE_PROMPT}
            disabled={busy}
            className={inputClass}
          />
          <label htmlFor="planner-project" className="text-sm font-semibold text-foreground">
            Project name <span className="font-normal text-[color:var(--text-tertiary)]">(optional)</span>
          </label>
          <input
            id="planner-project"
            value={projectName}
            onChange={(e) => setProjectName(e.target.value)}
            placeholder="acme_crm"
            disabled={busy}
            className={inputClass}
          />
          <div>
            <button type="button" onClick={handlePropose} disabled={busy || !prompt.trim()} className={primaryButton}>
              {stage === "proposing" ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Sparkles className="h-4 w-4" aria-hidden="true" />
              )}
              {stage === "proposing" ? "Proposing a plan..." : "Propose a plan"}
            </button>
          </div>
        </section>
      )}

      {plan && (stage === "review" || stage === "generating") && (
        <section className="flex flex-col gap-5 rounded-lg border border-border bg-surface-raised p-4" aria-label="Review the plan">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-foreground">Review the plan</h2>
            <span className="text-xs text-[color:var(--text-tertiary)]">
              {plan.generation_method === "llm" ? "Proposed by the planning model" : "Proposed from a built-in blueprint"}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="plan-name" className="text-sm font-semibold text-foreground">App name</label>
              <input id="plan-name" value={plan.name} onChange={(e) => edit({ name: e.target.value })} disabled={busy} className={inputClass} />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="plan-project-id" className="text-sm font-semibold text-foreground">Project id</label>
              <input
                id="plan-project-id"
                value={plan.project_id}
                onChange={(e) => edit({ project_id: e.target.value.trim() })}
                disabled={busy}
                className={`${inputClass} font-mono`}
              />
            </div>
            <div className="flex flex-col gap-1 md:col-span-2">
              <label htmlFor="plan-description" className="text-sm font-semibold text-foreground">Description</label>
              <textarea
                id="plan-description"
                value={plan.description}
                onChange={(e) => edit({ description: e.target.value })}
                rows={2}
                disabled={busy}
                className={inputClass}
              />
            </div>
          </div>

          <ListEditor
            label="Data entities"
            hint="Each entity gets a database table, API and pages"
            items={plan.entities}
            placeholder="Add an entity, e.g. Invoice"
            onChange={(next) => setPlan(updatePlanList(plan, "entities", next))}
            describe={(entity) => fieldsFor(plan, entity)}
            disabled={busy}
          />
          <ListEditor
            label="Pages"
            items={plan.pages}
            placeholder="Add a page, e.g. Reports"
            onChange={(next) => setPlan(updatePlanList(plan, "pages", next))}
            disabled={busy}
          />
          <ListEditor
            label="Components"
            items={plan.components}
            placeholder="Add a component, e.g. StatsCard"
            onChange={(next) => setPlan(updatePlanList(plan, "components", next))}
            disabled={busy}
          />

          {(plan.assumptions?.length > 0 || plan.warnings?.length > 0) && (
            <div className="flex flex-col gap-1 text-xs text-[color:var(--text-secondary)]">
              {plan.warnings?.map((w) => (
                <p key={`w-${w}`} className="flex items-start gap-1.5">
                  <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
                  {w}
                </p>
              ))}
              {plan.assumptions?.map((a) => (
                <p key={`a-${a}`}>Assumption: {a}</p>
              ))}
            </div>
          )}

          {problems.length > 0 && (
            <ul className="list-disc pl-5 text-sm text-[color:var(--error)]" aria-label="Plan problems">
              {problems.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          )}

          <label className="flex items-start gap-2 text-sm text-foreground">
            <input
              type="checkbox"
              checked={aiCodeFill}
              onChange={(e) => setAiCodeFill(e.target.checked)}
              disabled={busy}
              className="mt-1"
            />
            <span>
              Let AI write the placeholder pages and components
              <span className="block text-xs text-[color:var(--text-tertiary)]">
                Uses the OpenAI key on the server. Each run makes one paid call per placeholder file (12 at most).
                Unsafe code is rejected, and if the AI code breaks the build the placeholders are put back.
              </span>
            </span>
          </label>

          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={handleApprove} disabled={busy || problems.length > 0} className={primaryButton}>
              {stage === "generating" && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
              {stage === "generating" ? "Generating and testing..." : "Approve and generate"}
            </button>
            <button type="button" onClick={startOver} disabled={busy} className={secondaryButton}>
              Start over
            </button>
          </div>
        </section>
      )}

      {stage === "done" && result && (
        <section className="flex flex-col gap-4 rounded-lg border border-border bg-surface-raised p-4" aria-label="Generation result">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold text-foreground">{buildStatusHeadline(result.manifest?.build_status)}</h2>
              <p className="text-sm text-[color:var(--text-secondary)]">
                Project <code className="font-mono text-xs">{result.project_id}</code>, build status{" "}
                <code className="font-mono text-xs">{result.manifest?.build_status ?? "unknown"}</code>
              </p>
            </div>
            <div className="flex gap-2">
              <Link href={`/projects/${result.project_id}/runs/${result.project_id}`} className={secondaryButton}>
                Open the run
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </Link>
              <button type="button" onClick={startOver} className={secondaryButton}>
                Plan another app
              </button>
            </div>
          </div>
          <CodeFillSummary codeFill={result.code_fill} />
          <VerificationSummary verification={verification} />
        </section>
      )}
    </div>
  );
}
