import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  AgentApprovalDecision,
  AgentRun,
  AgentRunRequest
} from '../models/agentic.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({
  providedIn: 'root'
})
export class AgenticService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${API_BASE_URL}/agentic`;

  startRun(request: AgentRunRequest): Observable<AgentRun> {
    return this.http.post<AgentRun>(`${this.baseUrl}/runs`, request);
  }

  listRuns(): Observable<AgentRun[]> {
    return this.http.get<AgentRun[]>(`${this.baseUrl}/runs`);
  }

  getRun(runId: string): Observable<AgentRun> {
    return this.http.get<AgentRun>(`${this.baseUrl}/runs/${runId}`);
  }

  deleteRun(runId: string): Observable<{ deleted: boolean; run_id: string }> {
    return this.http.delete<{ deleted: boolean; run_id: string }>(
      `${this.baseUrl}/runs/${runId}`
    );
  }

  decideRun(
    runId: string,
    decision: AgentApprovalDecision,
    comment: string
  ): Observable<AgentRun> {
    return this.http.post<AgentRun>(
      `${this.baseUrl}/runs/${runId}/approval`,
      { decision, comment }
    );
  }
}
