export type AgentRunStatus =
  | 'RUNNING'
  | 'WAITING_FOR_APPROVAL'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED';

export type AgentApprovalDecision = 'APPROVE' | 'REJECT';

export interface AgentRunRequest {
  goal: string;
  scenario: {
    material_name: string;
    requested_quantity: number;
    unit: string;
    destination_region: string;
    required_by_days: number;
  };
  decision_context?: AgentDecisionContext;
}

export interface AgentDecisionContext {
  incident_id?: string;
  assessment_id?: string;
  correlation_id?: string;
  entity_type?: string;
  entity_id?: string;
  entity_name?: string;
  correlation_match_type?: string;
  correlation_strength?: string;
  correlation_explanation?: string;
  correlation_evidence_count?: number;
  assessment_status?: string;
  exposure_level?: string;
  risk_severity?: string;
}

export interface EvidenceReference {
  document_id: string;
  chunk_id: string;
  filename: string;
  field_name: string;
  source_text: string;
  page_number: number | null;
  retrieval_distance: number | null;
}

export interface AgentStep {
  step_id: string;
  kind: string;
  status: AgentRunStatus;
  summary: string;
  started_at: string;
  completed_at: string | null;
  evidence_references: EvidenceReference[];
}

export interface AgentApproval {
  decision: AgentApprovalDecision;
  comment: string;
}

export interface ConstraintEvaluation {
  constraint_name: string;
  status: string;
  actual_value: unknown;
  required_value: unknown;
  explanation: string;
  required_action: string | null;
  references: EvidenceReference[];
}

export interface DeliveryModeEvaluation {
  mode: string;
  outcome: string;
  lead_time_days: number | null;
  constraints: ConstraintEvaluation[];
  required_confirmations: string[];
  missing_information: string[];
  summary: string;
}

export interface SupplierRecoveryResult {
  supplier_id: string;
  supplier_name: string;
  standard: DeliveryModeEvaluation;
  expedited: DeliveryModeEvaluation;
}

export interface RecoveryEvaluationResponse {
  scenario: AgentRunRequest['scenario'];
  evidence_coverage: {
    indexed_documents_total: number;
    indexed_documents_scanned: number;
    supplier_documents_identified: number;
    documents_without_chunks: number;
    unreadable_documents: Array<{
      document_id: string;
      chunk_id: string | null;
      reason: string;
    }>;
    all_indexed_documents_scanned: boolean;
    invalid_supplier_documents: Array<{
      document_id: string;
      reason: string;
    }>;
    warnings: string[];
  } | null;
  evaluated_at: string;
  policy_version: string | null;
  suppliers_evaluated: number;
  results: SupplierRecoveryResult[];
}

export interface AgentRun {
  run_id: string;
  goal: string;
  scenario: AgentRunRequest['scenario'];
  decision_context?: AgentDecisionContext | null;
  status: AgentRunStatus;
  created_at: string;
  updated_at: string;
  steps: AgentStep[];
  recovery_evaluation: RecoveryEvaluationResponse | null;
  recommendations: string[];
  approval_required: boolean;
  approval: AgentApproval | null;
}
