import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  OperationalInventory,
  OperationalInventoryListResponse,
  OperationalShipment,
  OperationalShipmentListResponse,
  OperationalSupplier,
  OperationalSupplierListResponse,
  OperationalSummary,
} from '../models/operational.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({ providedIn: 'root' })
export class OperationalService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${API_BASE_URL}/operations`;

  summary(refresh = false): Observable<OperationalSummary> {
    const params = refresh ? new HttpParams().set('refresh', 'true') : undefined;
    return this.http.get<OperationalSummary>(`${this.baseUrl}/summary`, { params });
  }

  suppliers(): Observable<OperationalSupplierListResponse> {
    return this.http.get<OperationalSupplierListResponse>(`${this.baseUrl}/suppliers`);
  }

  inventory(): Observable<OperationalInventoryListResponse> {
    return this.http.get<OperationalInventoryListResponse>(`${this.baseUrl}/inventory`);
  }

  shipments(): Observable<OperationalShipmentListResponse> {
    return this.http.get<OperationalShipmentListResponse>(`${this.baseUrl}/shipments`);
  }
}
