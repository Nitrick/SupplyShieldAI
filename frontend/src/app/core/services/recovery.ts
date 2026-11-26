import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { AgentRunRequest, RecoveryEvaluationResponse } from '../models/agentic.models';

@Injectable({ providedIn: 'root' })
export class RecoveryService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'http://127.0.0.1:8000/api/recovery';

  evaluate(scenario: AgentRunRequest['scenario']): Observable<RecoveryEvaluationResponse> {
    return this.http.post<RecoveryEvaluationResponse>(`${this.baseUrl}/evaluate`, scenario);
  }
}
