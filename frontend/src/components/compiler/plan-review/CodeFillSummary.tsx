"use client";

import { CheckCircle2, MinusCircle, XCircle } from "lucide-react";
import type { CodeFillResult } from "./types";

const HEADLINES: Record<CodeFillResult["status"], string> = {
  applied: "AI wrote the placeholder pages and components",
  partial: "AI wrote some of the placeholder files",
  failed: "AI code fill wrote nothing, so the placeholders were kept",
  rolled_back: "AI code broke the build, so the placeholders were put back",
  skipped: "AI code fill did not run",
  no_targets: "There were no placeholder files to fill",
};

export function codeFillHeadline(status: CodeFillResult["status"]): string {
  return HEADLINES[status] ?? "AI code fill";
}

export function CodeFillSummary({ codeFill }: { codeFill: CodeFillResult | null | undefined }) {
  if (!codeFill) return null;
  const ok = codeFill.status === "applied" || codeFill.status === "partial";
  const Icon = codeFill.status === "applied" ? CheckCircle2 : ok ? MinusCircle : XCircle;
  return (
    <div className="flex flex-col gap-2 rounded-md border border-border bg-surface-base p-3" aria-label="AI code fill">
      <p className="flex items-center gap-2 text-sm font-semibold text-foreground">
        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
        {codeFillHeadline(codeFill.status)}
        {codeFill.model && (
          <span className="font-mono text-xs font-normal text-[color:var(--text-tertiary)]">{codeFill.model}</span>
        )}
      </p>
      {codeFill.note && <p className="text-xs text-[color:var(--text-secondary)]">{codeFill.note}</p>}
      {codeFill.files_written.length > 0 && (
        <ul className="list-disc pl-5 font-mono text-xs text-foreground" aria-label="Files written">
          {codeFill.files_written.map((path) => (
            <li key={path}>{path}</li>
          ))}
        </ul>
      )}
      {codeFill.files_rejected.length > 0 && (
        <ul className="list-disc pl-5 text-xs text-[color:var(--text-secondary)]" aria-label="Files kept as placeholders">
          {codeFill.files_rejected.map((file) => (
            <li key={file.path}>
              <span className="font-mono">{file.path}</span>: {file.reason}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
