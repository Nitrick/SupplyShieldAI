
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  DashboardSummary,
  RiskSummary,
  GdeltSummary,
  IncidentSummary
} from '../models/dashboard.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({
  providedIn: 'root'
})
export class DashboardService {
  private readonly http = inject(HttpClient);

  private readonly baseUrl = API_BASE_URL;

  getDashboardSummary(): Observable<DashboardSummary> {
    return this.http.get<DashboardSummary>(
      `${this.baseUrl}/dashboard/summary`
    );
  }

  getRisks(): Observable<RiskSummary> {
    return this.http.get<RiskSummary>(
      `${this.baseUrl}/risks`
    );
  }

  getGdeltSummary(): Observable<GdeltSummary> {
    return this.http.get<GdeltSummary>(
      `${this.baseUrl}/gdelt/summary`
    );
  }

  getIncidentSummary(): Observable<IncidentSummary> {
    return this.http.get<IncidentSummary>(
      `${this.baseUrl}/gdelt/incidents/summary`
    );
  }
}
