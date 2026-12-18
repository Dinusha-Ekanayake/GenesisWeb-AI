export interface ProjectSpecification {
  project_id: string;
  name: string;
  description: string;
  pages: string[];
  components: string[];
}

/**
 * One rule evaluation. The engine writes rule_id, status (INFO, WARNING or ERROR),
 * affected_nodes and execution_time_ms; name, message and context are optional extras.
 */
export interface RuleExecutionTrace {
  rule_id: string;
  rule_name?: string;
  status: "PASS" | "FAIL" | "WARN" | "INFO" | "WARNING" | "ERROR" | (string & {});
  message?: string;
  context?: any;
  affected_nodes?: string[];
  execution_time_ms?: number;
}

/** A rule that reported a problem, as the engine records it. */
export interface FailedRule {
  rule_id: string;
  severity: string;
  message: string;
  affected_nodes?: string[];
}

/**
 * Rule coverage. The engine lists graphs no rule covered and rules that never ran;
 * the percentage fields are optional and shown only when present.
 */
export interface RuleCoverageReport {
  missing_graph_rules?: string[];
  untriggered_rules?: string[];
  api_coverage?: number;
  db_coverage?: number;
  ui_coverage?: number;
  overall_score?: number;
}

export interface PlanningReport {
  total_features: number;
  total_pages: number;
  total_apis: number;
  total_entities: number;
  total_components: number;
  dependency_count: number;
  planning_duration_ms: number;
  /** The engine writes PASS or FAIL; older records may say SUCCESS or FAILED. */
  rule_validation_status: "PASS" | "FAIL" | "SUCCESS" | "FAILED" | "PENDING" | (string & {});
  total_errors: number;
  total_warnings: number;
  failed_rules: Array<string | FailedRule>;
  rule_trace: RuleExecutionTrace[];
  graph_integrity_score: number;
  rule_coverage?: RuleCoverageReport;
  graph_hashes: Record<string, string>;
  workspace_hash: string;
  assumptions: string[];
}

export interface DeploymentManifest {
  project_id: string;
  graph_hashes: Record<string, string>;
  rule_engine_score: number;
  plugin_versions: Record<string, string>;
  build_status: string;
  deployment_hash: string;
  workspace_hash: string;
}

export interface ExecutionTrace {
  timestamp: string;
  event: string;
  details: any;
}

export interface ProjectData {
  id: string;
  title: string;
  status: string;
  created_at: string;
  spec?: ProjectSpecification;
  planning_report?: PlanningReport;
  deployment_manifest?: DeploymentManifest;
  execution_trace?: ExecutionTrace[];
}
