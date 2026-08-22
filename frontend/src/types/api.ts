// API Response Types

export interface CaseSummary {
  id: string;
  transaction_id: string;
  merchant_id: string;
  customer_id: string;
  amount: number;
  currency: string;
  payment_method: string;
  failure_code: string;
  case_type: string;
  status: string;
  timestamp: string;
  created_at: string;
}

export interface CaseDetail extends CaseSummary {
  retry_count_so_far: number;
  customer_payment_history: Record<string, unknown>;
  issuer_bank: string | null;
  checkout_step_where_it_failed: string | null;
  ground_truth_diagnosis: string | null;
  ground_truth_outcome: string | null;
  ground_truth_recoverable_amount: number | null;
  ground_truth_recovery_probability: number | null;
  synthetic_risk_attributes: Record<string, unknown> | null;
  updated_at: string;
}

export interface AgentAnalysisResponse {
  id: string;
  agent_type: string;
  hypothesis: string;
  confidence: number;
  reasoning: string | null;
  evidence_summary: Record<string, unknown> | null;
  processing_time_ms: number | null;
  error: string | null;
  created_at: string;
}

export interface DiagnosisResponse {
  id: string;
  category: string;
  confidence: number;
  convergence_status: string;
  agreeing_agents: string[] | null;
  disagreeing_agents: string[] | null;
  controller_reasoning: string | null;
  requires_quorum: boolean;
  escalated_to_human: boolean;
  created_at: string;
}

export interface PolicyDecisionResponse {
  id: string;
  diagnosis_category: string;
  status: string;
  allowed_actions: string[];
  blocked_actions: string[] | null;
  stopping_rules_triggered: string[] | null;
  requires_quorum: boolean;
  escalation_reason: string | null;
  max_retries: number | null;
  max_contacts: number | null;
  cooldown_hours: number | null;
  created_at: string;
}

export interface QuorumVoteResponse {
  id: string;
  verifier_id: number;
  action_being_verified: string;
  decision: string;
  confidence: number;
  reasoning: string | null;
  concerns: string[] | null;
  created_at: string;
}

export interface QuorumGateResponse {
  id: string;
  action_being_verified: string;
  required_votes: number;
  total_verifiers: number;
  safe_votes: number;
  unsafe_votes: number;
  abstain_votes: number;
  result: string;
  final_reasoning: string | null;
  escalated_to_human: boolean;
  created_at: string;
}

export interface QuorumResponse {
  votes: QuorumVoteResponse[];
  gate: QuorumGateResponse | null;
}

export interface SagaStepResponse {
  id: string;
  step_number: number;
  step_type: string;
  status: string;
  action_details: Record<string, unknown> | null;
  result_details: Record<string, unknown> | null;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface SagaExecutionResponse {
  id: string;
  current_state: string;
  previous_state: string | null;
  total_steps: number;
  completed_steps: number;
  failed_steps: number;
  compensation_steps: number;
  is_terminal: boolean;
  terminal_reason: string | null;
  steps: SagaStepResponse[];
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface EventResponse {
  id: string;
  event_type: string;
  actor: string;
  payload: Record<string, unknown> | null;
  correlation_id: string | null;
  timestamp: string;
}

export interface OutcomeResponse {
  id: string;
  status: string;
  recovered_amount: number;
  recovery_probability_used: number | null;
  simulation_seed: string | null;
  simulation_details: Record<string, unknown> | null;
  attempts_made: unknown[] | null;
  final_failure_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface KPICard {
  total_failed_payments: number;
  total_recovered: number;
  recovery_rate: number;
  diagnosis_accuracy: number;
  auto_resolved: number;
  human_escalations: number;
}

export interface RecentActivityItem {
  id: string;
  case_id: string;
  transaction_id: string;
  event_type: string;
  actor: string;
  timestamp: string;
  summary: string;
}

export interface CaseFeedItem {
  case_id: string;
  transaction_id: string;
  amount: number;
  failure_code: string;
  case_type: string;
  status: string;
  diagnosis: string | null;
  recovery_status: string | null;
  recovered_amount: number;
  timestamp: string;
}

export interface DashboardOverview {
  kpi: KPICard;
  recent_activity: RecentActivityItem[];
  case_feed: CaseFeedItem[];
}

export interface HumanReviewItem {
  case_id: string;
  transaction_id: string;
  amount: number;
  failure_code: string;
  case_type: string;
  status: string;
  review_reason: string;
  diagnosis: string | null;
  convergence_status: string | null;
  quorum_result: string | null;
  created_at: string;
  updated_at: string;
}

export interface HumanReviewQueue {
  items: HumanReviewItem[];
  total: number;
}

export interface MetricsSummary {
  total_cases: number;
  total_failed_amount: number;
  total_recovered_amount: number;
  recovery_rate: number;
  diagnosis_accuracy: number;
  auto_resolved_count: number;
  human_escalation_count: number;
  policy_stopped_count: number;
  quorum_approval_rate: number;
  quorum_rejection_count: number;
  disagreement_count: number;
  human_review_count: number;
  average_recovery_amount: number;
}

export interface MetricsBreakdown {
  recovery_by_diagnosis: Record<string, { count: number; recovered: number; rate: number }>;
  recovery_by_payment_method: Record<string, { count: number; recovered: number; rate: number }>;
  failure_distribution: Record<string, number>;
  ai_agreement_distribution: Record<string, number>;
  outcome_distribution: Record<string, number>;
  quorum_details: { approved: number; rejected: number; pending: number };
  policy_details: { approved: number; stopped: number; escalated: number };
}

export interface DashboardMetrics {
  kpi: KPICard;
  recent_activity: RecentActivityItem[];
  case_feed: CaseFeedItem[];
  breakdowns: MetricsBreakdown;
}

export interface DiagnoseRequest {
  correlation_id?: string;
}

export interface DiagnoseResponse {
  success: boolean;
  status: string;
  message: string;
  diagnosis: DiagnosisResponse | null;
}

export interface RecoverRequest {
  correlation_id?: string;
}

export interface RecoverResponse {
  success: boolean;
  status: string;
  message: string;
  recovered_amount: number | null;
  stopping_rules: string[] | null;
  escalation_reason: string | null;
  quorum_reasoning: string | null;
}

export interface BatchRunRequest {
  case_ids?: string[];
  limit?: number;
  run_id?: string;
}

export interface BatchRunResponse {
  success: boolean;
  run_id: string;
  message: string;
  cases_queued: number;
}

export interface BatchStatusResponse {
  run_id: string;
  status: string;
  total_cases: number;
  processed_cases: number;
  succeeded_cases: number;
  failed_cases: number;
  escalated_cases: number;
  total_recovered: number;
  started_at: string;
  completed_at: string | null;
  current_case_id: string | null;
}

export interface BatchCasesResponse {
  run_id: string;
  cases: Array<{
    case_id: string;
    transaction_id: string;
    amount: number;
    status: string;
    failure_code: string;
  }>;
}

export interface DatasetGenerateRequest {
  size?: number;
  seed?: number;
}

export interface DatasetGenerateResponse {
  success: boolean;
  message: string;
  records_generated: number;
  file_path: string | null;
}

export interface DatasetLoadResponse {
  success: boolean;
  message: string;
  records_loaded: number;
}

export interface DatasetResetResponse {
  success: boolean;
  message: string;
}

export interface DatasetStatsResponse {
  total_cases: number;
  by_case_type: Record<string, number>;
  by_failure_code: Record<string, number>;
  total_amount: number;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
}