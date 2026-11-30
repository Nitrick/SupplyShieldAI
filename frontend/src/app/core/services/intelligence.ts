
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  GdeltEventResponse,
  GdeltArticleResponse,
  ArticleRelevanceResponse,
  IncidentListResponse,
  IncidentSummary,
  GdeltIncidentDetail,
  ArticleRelevanceStatus,
  GdeltPipelineSummary,
  GdeltPipelineActionResult,
  GdeltLiveSourceStatus
} from '../models/intelligence.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({
  providedIn: 'root'
})
export class IntelligenceService {
  private readonly http = inject(HttpClient);

  private readonly baseUrl = `${API_BASE_URL}/gdelt`;

  getEvents(filters: {
    limit?: number;
    offset?: number;
    eventCode?: string;
    actionCountry?: string;
    classification?: string;
    fromDate?: string;
    toDate?: string;
  } = {}): Observable<GdeltEventResponse> {
    let params = new HttpParams();

    if (filters.limit !== undefined) {
      params = params.set('limit', filters.limit);
    }

    if (filters.offset !== undefined) {
      params = params.set('offset', filters.offset);
    }

    if (filters.eventCode) {
      params = params.set('event_code', filters.eventCode);
    }

    if (filters.actionCountry) {
      params = params.set('action_country', filters.actionCountry);
    }

    if (filters.classification) {
      params = params.set('classification', filters.classification);
    }

    if (filters.fromDate) {
      params = params.set('from_date', filters.fromDate);
    }

    if (filters.toDate) {
      params = params.set('to_date', filters.toDate);
    }

    return this.http.get<GdeltEventResponse>(
      `${this.baseUrl}/events`,
      { params }
    );
  }

  getArticles(filters: {
    limit?: number;
    offset?: number;
    classification?: string;
  } = {}): Observable<GdeltArticleResponse> {
    let params = new HttpParams();

    if (filters.limit !== undefined) {
      params = params.set('limit', filters.limit);
    }

    if (filters.offset !== undefined) {
      params = params.set('offset', filters.offset);
    }

    if (filters.classification) {
      params = params.set('classification', filters.classification);
    }

    return this.http.get<GdeltArticleResponse>(
      `${this.baseUrl}/articles`,
      { params }
    );
  }

  getRelevance(filters: {
    limit?: number;
    offset?: number;
    status?: ArticleRelevanceStatus;
  } = {}): Observable<ArticleRelevanceResponse> {
    let params = new HttpParams();

    if (filters.limit !== undefined) {
      params = params.set('limit', filters.limit);
    }

    if (filters.offset !== undefined) {
      params = params.set('offset', filters.offset);
    }

    if (filters.status) {
      params = params.set('status', filters.status);
    }

    return this.http.get<ArticleRelevanceResponse>(
      `${this.baseUrl}/relevance`,
      { params }
    );
  }

  getIncidentSummary(): Observable<IncidentSummary> {
    return this.http.get<IncidentSummary>(
      `${this.baseUrl}/incidents/summary`
    );
  }

  getIncidents(filters: {
    limit?: number;
    offset?: number;
    incidentType?: string;
    eventCountry?: string;
  } = {}): Observable<IncidentListResponse> {
    let params = new HttpParams();

    if (filters.limit !== undefined) {
      params = params.set('limit', filters.limit);
    }

    if (filters.offset !== undefined) {
      params = params.set('offset', filters.offset);
    }

    if (filters.incidentType) {
      params = params.set('incident_type', filters.incidentType);
    }

    if (filters.eventCountry) {
      params = params.set('event_country', filters.eventCountry);
    }

    return this.http.get<IncidentListResponse>(
      `${this.baseUrl}/incidents`,
      { params }
    );
  }

  getIncident(incidentId: string): Observable<GdeltIncidentDetail> {
    return this.http.get<GdeltIncidentDetail>(
      `${this.baseUrl}/incidents/${encodeURIComponent(incidentId)}`
    );
  }

  getPipelineSummary(): Observable<GdeltPipelineSummary> {
    return this.http.get<GdeltPipelineSummary>(
      `${this.baseUrl}/pipeline/summary`
    );
  }

  getLiveStatus(): Observable<GdeltLiveSourceStatus> {
    return this.http.get<GdeltLiveSourceStatus>(
      `${this.baseUrl}/live/status`
    );
  }

  ingestLive(): Observable<GdeltPipelineActionResult> {
    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/live/ingest`,
      {}
    );
  }

  ingest(): Observable<GdeltPipelineActionResult> {
    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/ingest`,
      {}
    );
  }

  classify(): Observable<GdeltPipelineActionResult> {
    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/classify`,
      {}
    );
  }

  assess(): Observable<GdeltPipelineActionResult> {
    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/assess`,
      {}
    );
  }

  fetchArticles(limit: number, retryFailed: boolean): Observable<GdeltPipelineActionResult> {
    const params = new HttpParams()
      .set('limit', limit)
      .set('retry_failed', retryFailed);

    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/articles/fetch`,
      {},
      { params }
    );
  }

  analyzeArticles(limit: number): Observable<GdeltPipelineActionResult> {
    const params = new HttpParams().set('limit', limit);

    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/articles/analyze`,
      {},
      { params }
    );
  }

  analyzeTargetedArticles(articleIds: number[]): Observable<GdeltPipelineActionResult> {
    let params = new HttpParams();

    for (const articleId of articleIds) {
      params = params.append('article_ids', articleId);
    }

    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/articles/analyze/targeted`,
      {},
      { params }
    );
  }

  extractIncident(articleId: number): Observable<GdeltPipelineActionResult> {
    const params = new HttpParams().set('article_id', articleId);

    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/incidents/extract`,
      {},
      { params }
    );
  }

  extractIncidentBatch(limit: number): Observable<GdeltPipelineActionResult> {
    const params = new HttpParams().set('limit', limit);

    return this.http.post<GdeltPipelineActionResult>(
      `${this.baseUrl}/incidents/extract/batch`,
      {},
      { params }
    );
  }
}
