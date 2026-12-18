import type { FailedRule, RuleExecutionTrace } from "@/app/dashboard/types/genesis";

const PASSING_RULE_STATUSES = new Set(["PASS", "PASSED", "SUCCESS"]);

/** True when a planning report's rule validation passed, whatever word the backend used. */
export function isRuleValidationPassing(status: string | null | undefined): boolean {
  return PASSING_RULE_STATUSES.has((status ?? "").toUpperCase());
}

export type RuleOutcome = "PASS" | "FAIL" | "WARN";

/** Maps engine severities (INFO, WARNING, ERROR) and older words onto PASS, WARN or FAIL. */
export function ruleOutcome(status: RuleExecutionTrace["status"] | null | undefined): RuleOutcome {
  const value = (status ?? "").toUpperCase();
  if (value === "PASS" || value === "PASSED" || value === "INFO" || value === "SUCCESS") return "PASS";
  if (value === "FAIL" || value === "FAILED" || value === "ERROR") return "FAIL";
  return "WARN";
}

/** A one-line description of a failed rule, whichever shape the backend sent. */
export function describeFailedRule(rule: string | FailedRule): string {
  if (typeof rule === "string") return rule;
  const nodes = rule.affected_nodes?.length ? ` (${rule.affected_nodes.join(", ")})` : "";
  return `${rule.rule_id}: ${rule.message}${nodes}`;
}

/** The text shown under a rule trace entry when the backend sent no message. */
export function describeRuleTrace(entry: RuleExecutionTrace): string {
  if (entry.message) return entry.message;
  const parts: string[] = [];
  if (entry.affected_nodes?.length) parts.push(`Affected: ${entry.affected_nodes.join(", ")}`);
  if (typeof entry.execution_time_ms === "number") parts.push(`${entry.execution_time_ms} ms`);
  return parts.join(" · ");
}
