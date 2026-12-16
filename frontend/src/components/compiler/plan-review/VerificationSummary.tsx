"use client";

import { CheckCircle2, MinusCircle, XCircle } from "lucide-react";
import type { BuildVerification, CheckStatus } from "./types";

const CHECK_LABELS: Record<string, string> = {
  backend_compile: "Backend compiles",
  backend_tests: "Generated backend tests",
  frontend_syntax: "Frontend syntax",
  frontend_build: "Frontend build",
};

function StatusIcon({ status }: { status: CheckStatus }) {
  if (status === "PASSED") return <CheckCircle2 className="h-4 w-4 shrink-0 text-success" aria-label="passed" />;
  if (status === "FAILED") return <XCircle className="h-4 w-4 shrink-0 text-[color:var(--error)]" aria-label="failed" />;
  return <MinusCircle className="h-4 w-4 shrink-0 text-[color:var(--text-tertiary)]" aria-label="skipped" />;
}

export function buildStatusHeadline(buildStatus: string | undefined): string {
  switch (buildStatus) {
    case "SUCCESS":
      return "Built and tested";
    case "FAILED":
      return "Generated, but the build checks failed";
    case "UNVERIFIED":
      return "Generated without build checks";
    default:
      return "Generated";
  }
}

export function VerificationSummary({ verification }: { verification: BuildVerification | null }) {
  if (!verification) {
    return (
      <p className="text-sm text-[color:var(--text-secondary)]">
        Build checks did not run for this project.
      </p>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <ul className="flex flex-col gap-1.5" aria-label="Build checks">
        {verification.checks.map((check) => (
          <li key={check.name} className="flex items-start gap-2 text-sm">
            <StatusIcon status={check.status} />
            <div className="min-w-0">
              <span className="font-medium text-foreground">{CHECK_LABELS[check.name] ?? check.name}</span>
              {check.detail && (
                <span className="text-[color:var(--text-secondary)]">: {check.detail}</span>
              )}
              {check.status === "FAILED" && check.log && (
                <pre className="mt-1 max-h-40 overflow-auto rounded-sm bg-surface-base p-2 font-mono text-xs text-[color:var(--text-secondary)]">
                  {check.log}
                </pre>
              )}
            </div>
          </li>
        ))}
      </ul>
      {verification.repairs.length > 0 && (
        <p className="text-xs text-[color:var(--text-secondary)]">
          {verification.repaired
            ? `Fixed automatically after ${verification.repairs.length} repair attempt(s).`
            : `${verification.repairs.length} repair attempt(s) did not fix the build.`}
        </p>
      )}
      {verification.note && !verification.repairs.length && (
        <p className="text-xs text-[color:var(--text-secondary)]">{verification.note}</p>
      )}
    </div>
  );
}
