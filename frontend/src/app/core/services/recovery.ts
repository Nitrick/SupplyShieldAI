import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { AgentRunRequest, RecoveryEvaluationResponse } from '../models/agentic.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({ providedIn: 'root' })
export class RecoveryService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${API_BASE_URL}/recovery`;

  evaluate(scenario: AgentRunRequest['scenario']): Observable<RecoveryEvaluationResponse> {
    return this.http.post<RecoveryEvaluationResponse>(`${this.baseUrl}/evaluate`, scenario);
  }
}
