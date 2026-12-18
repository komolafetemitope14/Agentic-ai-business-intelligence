import type { JsonValue } from "@/types/api";

export type AgentExecutionMode =
  | "local"
  | "mcp";

export type AgentStatus =
  | "success"
  | "partial"
  | "clarification_required"
  | "unsupported"
  | "error";

export interface AgentAnalysisRequest {
  objective: string;
  allow_external_ai: boolean;
  allow_ai_analysis: boolean;
  use_knowledge: boolean;
  execution_mode: AgentExecutionMode;
}

export interface AgentStep {
  tool_name: string;
  arguments: Record<string, JsonValue>;
}

export interface AgentPlan {
  objective: string;
  steps: AgentStep[];
}

export interface PlanningMetadata {
  provider: string;
  model: string;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  prompt_version: string;
  prompt_characters: number;
  latency_ms: number;
}

export interface AgentPlanningResult {
  status:
    | "ready"
    | "clarification_required"
    | "unsupported";

  message: string;
  plan: AgentPlan | null;
  metadata: PlanningMetadata;
}

export interface ToolExecutionResult {
  tool_name: string;

  status:
    | "success"
    | "clarification_required"
    | "unsupported"
    | "error";

  message: string;

  data: Record<string, JsonValue> | null;

  error_code: string | null;
  latency_ms: number;
}

export interface AgentRunResult {
  plan: AgentPlan;
  status: AgentStatus;
  message: string;
  results: ToolExecutionResult[];
  planned_steps: number;
  executed_steps: number;
  successful_steps: number;
  latency_ms: number;
}

export interface ReportFinding {
  source_step: number;
  tool_name: string;
  headline: string;
  detail: string;
}

export interface ReportRecommendation {
  source_step: number;
  recommendation: string;
}

export interface AgentReport {
  status:
    | "complete"
    | "partial"
    | "unavailable";

  title: string;
  objective: string;
  executive_summary: string;
  findings: ReportFinding[];
  recommendations: ReportRecommendation[];
  limitations: string[];
}

export interface AgentAnalysisResponse {
  dataset_id: string;
  objective: string;
  status: AgentStatus;
  message: string;

  execution_mode: AgentExecutionMode;

  planning: AgentPlanningResult;
  workflow: AgentRunResult | null;
  report: AgentReport | null;

  total_latency_ms: number;
}
