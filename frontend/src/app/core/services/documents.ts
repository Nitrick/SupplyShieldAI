import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  DocumentActionResponse,
  DocumentListResponse,
  DocumentSearchResponse,
  IndexReconciliationResponse
} from '../models/document.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({ providedIn: 'root' })
export class DocumentsService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${API_BASE_URL}/documents`;

  list(): Observable<DocumentListResponse> {
    return this.http.get<DocumentListResponse>(this.baseUrl);
  }

  search(query: string, topK = 5): Observable<DocumentSearchResponse> {
    return this.http.post<DocumentSearchResponse>(`${this.baseUrl}/search`, {
      query,
      top_k: topK
    });
  }

  upload(file: File): Observable<{ message: string; duplicate: boolean; document: DocumentActionResponse }> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<{ message: string; duplicate: boolean; document: DocumentActionResponse }>(
      `${this.baseUrl}/upload`, formData
    );
  }

  chunk(documentId: string): Observable<DocumentActionResponse> {
    return this.http.post<DocumentActionResponse>(`${this.baseUrl}/${documentId}/chunk`, {});
  }

  index(documentId: string): Observable<DocumentActionResponse> {
    return this.http.post<DocumentActionResponse>(`${this.baseUrl}/${documentId}/index`, {});
  }

  reconcile(documentId: string): Observable<IndexReconciliationResponse> {
    return this.http.get<IndexReconciliationResponse>(`${this.baseUrl}/${documentId}/index/reconciliation`);
  }
}
