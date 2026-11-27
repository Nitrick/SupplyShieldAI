import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, Subject } from 'rxjs';

import { IncidentRiskSummary } from '../models/incident-risk.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({
  providedIn: 'root'
})
export class IncidentRiskService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${API_BASE_URL}/incident-risks`;

  private readonly summaryRefreshSubject = new Subject<void>();
  readonly summaryRefresh$ = this.summaryRefreshSubject.asObservable();

  getSummary(): Observable<IncidentRiskSummary> {
    return this.http.get<IncidentRiskSummary>(
      `${this.baseUrl}/summary`
    );
  }

  notifySummaryRefresh(): void {
    this.summaryRefreshSubject.next();
  }
}
