export type JsonValue =
  | string
  | number
  | boolean
  | null
  | JsonValue[]
  | { [key: string]: JsonValue };

export interface HealthResponse {
  status: string;
}

export interface DatasetSummary {
  row_count: number;
  column_count: number;
  columns: string[];
  data_types: Record<string, string>;
  missing_values: Record<string, number>;
}

export interface DatasetUploadResponse {
  message: string;
  dataset_id: string;
  filename: string;
  file_size_bytes: number;
  summary: DatasetSummary;
}

export interface DatasetDetailsResponse {
  dataset_id: string;
  summary: DatasetSummary;
}

export interface DatasetPreviewResponse {
  dataset_id: string;
  total_rows: number;
  limit: number;
  offset: number;
  returned_rows: number;
  has_more: boolean;
  columns: string[];
  records: Record<string, JsonValue>[];
}

export interface BusinessMetrics {
  total_revenue: number;
  total_profit: number;
  total_orders: number;
  total_units_sold: number;
  average_order_value: number;
  profit_margin: number;
}

export interface MetricsResponse {
  dataset_id: string;
  metrics: BusinessMetrics;
}

export interface RegionalRevenue {
  region: string;
  total_revenue: number;
}

export interface ProductRevenue {
  product: string;
  total_revenue: number;
}

export interface RegionalRevenueResponse {
  dataset_id: string;
  revenue_by_region: RegionalRevenue[];
}

export interface ProductRevenueResponse {
  dataset_id: string;
  revenue_by_product: ProductRevenue[];
}

export interface AnalysisRequest {
  question: string;
  include_examples?: boolean;
  use_knowledge?: boolean;
}

export type KnowledgeStatus =
  | "disabled"
  | "available"
  | "no_matches"
  | "unavailable";

export type CitationStatus =
  | "not_applicable"
  | "resolved"
  | "not_cited"
  | "invalid";

export interface KnowledgeSource {
  source_id: string;
  document_id: string;
  chunk_id: string;
  filename: string;
  page_number: number;
  chunk_index: number;
  score: number;
  excerpt: string;
}

export interface AnalysisKnowledge {
  status: KnowledgeStatus;
  sources: KnowledgeSource[];
  citations: KnowledgeSource[];
  latency_ms: number;
  citation_status: CitationStatus;
}

export interface GenerationMetadata {
  provider: string;
  model: string;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  provider_latency_ms: number;
  generation_latency_ms: number;
  prompt_version: string;
  prompt_strategy: "zero_shot" | "few_shot";
  prompt_characters: number;
  security_signals: string[];
}

export interface SQLExecutionResult {
  columns: string[];
  rows: JsonValue[][];
  row_count: number;
  truncated: boolean;
  execution_time_ms: number;
}

export interface BusinessExplanation {
  summary: string;
  insights: string[];
  limitations: string[];
}

export interface ExplanationResult {
  status: "success" | "empty_results" | "fallback";
  explanation: BusinessExplanation;
  provider: string | null;
  model: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  latency_ms: number;
  partial_results: boolean;
}

interface AnalysisResponseBase {
  dataset_id: string;
  question: string;
  message: string;
  generation_metadata: GenerationMetadata | null;
  total_latency_ms: number;
  knowledge: AnalysisKnowledge;
}

export interface SuccessfulAnalysisResponse
  extends AnalysisResponseBase {
  status: "success";
  sql: string;
  execution: SQLExecutionResult;
  explanation: ExplanationResult;
  generation_metadata: GenerationMetadata;
}

export interface IncompleteAnalysisResponse
  extends AnalysisResponseBase {
  status: "unsupported" | "clarification_required";
  sql: null;
  execution: null;
  explanation: null;
}

export type AnalysisResponse =
  | SuccessfulAnalysisResponse
  | IncompleteAnalysisResponse;
