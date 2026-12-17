// Shapes returned by the Genesis backend for the prompt -> plan -> approve flow.
// They mirror genesis_engine/models/planning.py and genesis_engine/verification/models.py.

export interface EntityFieldDef {
  name: string;
  type: string;
  required: boolean;
}

export interface EntityDefinition {
  name: string;
  fields: EntityFieldDef[];
}

export interface ProposedPlan {
  project_id: string;
  name: string;
  description: string;
  app_type: string;
  target_users: string;
  pages: string[];
  components: string[];
  entities: string[];
  api_routes: string[];
  assumptions: string[];
  warnings: string[];
  entity_definitions: EntityDefinition[];
  architecture_summary: string;
  generation_method: string;
  // The backend accepts the rest of the plan (technology stack, auth, roles...)
  // unchanged, so it is carried through as-is.
  [key: string]: unknown;
}

export interface ProposeResponse {
  plan: ProposedPlan;
  editable: boolean;
  requires_approval_before_generation: boolean;
}

export type CheckStatus = "PASSED" | "FAILED" | "SKIPPED";

export interface VerificationCheck {
  name: string;
  status: CheckStatus;
  detail: string;
  log?: string;
  files?: string[];
  duration_ms?: number;
}

export interface RepairAttempt {
  attempt: number;
  agent: string;
  files_changed: string[];
  rejected_files: string[];
  status_after: CheckStatus;
  note: string;
}

export interface BuildVerification {
  status: CheckStatus;
  checks: VerificationCheck[];
  repairs: RepairAttempt[];
  repaired: boolean;
  note?: string | null;
}

export type CodeFillStatus = "skipped" | "applied" | "partial" | "failed" | "rolled_back" | "no_targets";

export interface CodeFillResult {
  status: CodeFillStatus;
  agent?: string | null;
  model?: string | null;
  targets: string[];
  files_written: string[];
  files_rejected: { path: string; reason: string }[];
  note?: string | null;
}

export interface GenerationResult {
  status: string;
  project_id: string;
  manifest: { project_id: string; build_status: string; [key: string]: unknown } | null;
  approved_plan_summary?: Record<string, unknown>;
  code_fill?: CodeFillResult | null;
}
