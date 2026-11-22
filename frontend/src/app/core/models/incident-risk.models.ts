export type AssessmentStatus =
  | 'ASSESSED'
  | 'EVIDENCE_COLLECTED'
  | 'NO_OPERATIONAL_LINKS'
  | 'PENDING'
  | 'REVIEW_REQUIRED';

export interface IncidentRiskSummary {
  correlation_count: number;
  assessment_count: number;
  evidence_count: number;
  assessment_status_counts: Record<AssessmentStatus, number>;
}