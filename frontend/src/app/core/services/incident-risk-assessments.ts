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

@Injectable({
  providedIn: 'root'
})
export class IncidentRiskAssessmentService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl =
    'http://127.0.0.1:8000/api/incident-risks';

  getAssessments(
    status: AssessmentStatus | null = null,
    limit = 100,
    offset = 0
  ): Observable<IncidentRiskAssessmentListResponse> {
    let params = new HttpParams()
      .set('limit', limit)
      .set('offset', offset);

    if (status) {
      params = params.set('assessment_status', status);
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