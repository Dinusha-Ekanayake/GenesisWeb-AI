import type { ProposedPlan } from "./types";

export type PlanListField = "entities" | "pages" | "components";

const PROJECT_ID_PATTERN = /^[a-zA-Z0-9_-]+$/;

export function isValidProjectId(value: string): boolean {
  return PROJECT_ID_PATTERN.test(value);
}

/** Turns free text into a backend-safe project id ("Acme CRM!" -> "acme_crm"). */
export function toProjectId(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 60);
}

/** Adds a trimmed value unless the list already has it (case-insensitive). */
export function addItem(list: string[], value: string): string[] {
  const clean = value.trim().replace(/\s+/g, " ");
  if (!clean) return list;
  if (list.some((item) => item.toLowerCase() === clean.toLowerCase())) return list;
  return [...list, clean];
}

export function removeItem(list: string[], value: string): string[] {
  return list.filter((item) => item !== value);
}

/**
 * Applies a list edit to the plan. Removing an entity also drops its field
 * definitions so the generator doesn't see a definition for a missing entity.
 */
export function updatePlanList(plan: ProposedPlan, field: PlanListField, next: string[]): ProposedPlan {
  const updated: ProposedPlan = { ...plan, [field]: next };
  if (field === "entities") {
    const keep = new Set(next.map((e) => e.toLowerCase()));
    updated.entity_definitions = (plan.entity_definitions ?? []).filter((d) => keep.has(d.name.toLowerCase()));
  }
  return updated;
}

/** Problems that would make the backend reject the plan, in plain words. */
export function planProblems(plan: ProposedPlan): string[] {
  const problems: string[] = [];
  if (!plan.name.trim()) problems.push("Give the app a name.");
  if (!isValidProjectId(plan.project_id)) problems.push("The project id can only use letters, numbers, - and _.");
  if (plan.pages.length === 0) problems.push("Add at least one page.");
  return problems;
}

export function fieldsFor(plan: ProposedPlan, entity: string): string[] {
  const def = (plan.entity_definitions ?? []).find((d) => d.name.toLowerCase() === entity.toLowerCase());
  return def ? def.fields.map((f) => `${f.name}${f.required ? "" : "?"}: ${f.type}`) : [];
}
