import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  AssessmentStatus,
  IncidentRiskAssessmentDetail,
  IncidentRiskAssessmentListResponse,
  RunIncidentRiskAssessmentRequest,
  RunIncidentRiskAssessmentResponse
} from '../models/incident-risk-assessment.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({
  providedIn: 'root'
})
export class IncidentRiskAssessmentService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl =
    `${API_BASE_URL}/incident-risks`;

  getAssessments(
    status: AssessmentStatus | null = null,
    limit = 100,
    offset = 0,
    incidentId: string | null = null
  ): Observable<IncidentRiskAssessmentListResponse> {
    let params = new HttpParams()
      .set('limit', limit)
      .set('offset', offset);

    if (status) {
      params = params.set('assessment_status', status);
    }

    if (incidentId) {
      params = params.set('incident_id', incidentId);
    }

    return this.http.get<IncidentRiskAssessmentListResponse>(
      `${this.baseUrl}/assessments`,
      { params }
    );
  }

  getAssessment(
    assessmentId: string
  ): Observable<IncidentRiskAssessmentDetail> {
    return this.http.get<IncidentRiskAssessmentDetail>(
      `${this.baseUrl}/assessments/${encodeURIComponent(assessmentId)}`
    );
  }

  runAssessments(
    request: RunIncidentRiskAssessmentRequest
  ): Observable<RunIncidentRiskAssessmentResponse> {
    return this.http.post<RunIncidentRiskAssessmentResponse>(
      `${this.baseUrl}/assessments/run`,
      request
    );
  }
}
