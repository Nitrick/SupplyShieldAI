export type AssessmentStatus =
  | 'ASSESSED'
  | 'PENDING'
  | 'REVIEW_REQUIRED'
  | 'EVIDENCE_COLLECTED'
  | 'NO_OPERATIONAL_LINKS';

export type AssessmentStatusFilter = AssessmentStatus | 'ALL';

export interface IncidentRiskAssessment {
  assessment_id: string;
  incident_id: string;
  correlation_id: string | null;
  entity_type: string;
  entity_id: string;
  incident_status: string;
  correlation_status: string;
  assessment_status: AssessmentStatus;
  exposure_level: string;
  risk_severity: string;
  assessment_version: string;
  assessment_reason: string;
  assessed_at: string;
}

export interface RiskAssessmentEvidence {
  evidence_id: string;
  assessment_id: string;
  evidence_source: string;
  source_reference_id: string;
  evidence_type: string;
  evidence_details: Record<string, unknown>;
  created_at: string;
}

export interface IncidentRiskCorrelation {
  correlation_id: string;
  incident_id: string;
  entity_type: string;
  entity_id: string;
  match_type: string;
  match_strength: string;
  matching_rule_version: string;
  matched_attributes: {
    entity_name?: string;
    incident_status?: string;
    correlation_status?: string;
    effective_assessment_correlation_status?: string;
    ambiguous?: boolean;
    matching_rule_version?: string;
    explanation?: string;
    evidence?: Array<Record<string, unknown>>;
  };
  created_at: string;
}

export interface IncidentRiskAssessmentDetail
  extends IncidentRiskAssessment {
  correlation: IncidentRiskCorrelation | null;
  evidence: RiskAssessmentEvidence[];
}

export interface IncidentRiskAssessmentListResponse {
  total_returned: number;
  limit: number;
  offset: number;
  filters: {
    incident_id: string | null;
    entity_type: string | null;
    entity_id: string | null;
    risk_severity: string | null;
    assessment_status: AssessmentStatus | null;
  };
  assessments: IncidentRiskAssessment[];
}
export interface RunIncidentRiskAssessmentRequest {
  page_size: number;
  max_incidents?: number;
  as_of?: string;
  max_inventory_age_days?: number;
}

export interface RunIncidentRiskAssessmentItem {
  assessment_id: string;
  correlation_id: string;
  entity_type: string;
  entity_id: string;
  entity_name: string | null;
  correlation_status: string;
  assessment_status: AssessmentStatus;
  evidence_count: number;
  exposure_level: string;
  risk_severity: string;
}

export interface RunIncidentRiskIncidentResult {
  incident_id: string;
  candidate_count: number;
  assessments: RunIncidentRiskAssessmentItem[];
  result: string;
}

export interface RunIncidentRiskAssessmentResponse {
  status: string;
  incidents_available: number;
  incidents_scanned: number;
  incidents_with_candidates: number;
  unmatched_incidents: number;
  candidate_count: number;
  matched_entities: number;
  review_required_entities: number;
  assessments_saved: number;
  evidence_records_saved: number;
  review_required_assessments: number;
  no_operational_links: number;
  results: RunIncidentRiskIncidentResult[];
}
