import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  AgentApprovalDecision,
  AgentRun,
  AgentRunRequest
} from '../models/agentic.models';

@Injectable({
  providedIn: 'root'
})
export class AgenticService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'http://127.0.0.1:8000/api/agentic';

  startRun(request: AgentRunRequest): Observable<AgentRun> {
    return this.http.post<AgentRun>(`${this.baseUrl}/runs`, request);
  }

  listRuns(): Observable<AgentRun[]> {
    return this.http.get<AgentRun[]>(`${this.baseUrl}/runs`);
  }

  getRun(runId: string): Observable<AgentRun> {
    return this.http.get<AgentRun>(`${this.baseUrl}/runs/${runId}`);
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
