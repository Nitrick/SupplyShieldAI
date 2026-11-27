import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  GdeltArticleQualityDetailResponse,
  GdeltQualityListResponse
} from '../models/gdelt-content-quality.models';
import { API_BASE_URL } from '../config/api-config';
@Injectable({
  providedIn: 'root'
})
export class GdeltContentQualityService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${API_BASE_URL}/gdelt`;
  getAssessments(
    limit: number,
    offset: number,
    qualityStatus: string,
    qualityVersion: string
  ): Observable<GdeltQualityListResponse> {
    let params = new HttpParams()
      .set('limit', limit)
      .set('offset', offset);
    if (qualityStatus) {
      params = params.set('quality_status', qualityStatus);
    }
    if (qualityVersion) {
      params = params.set('quality_version', qualityVersion);
    }
    return this.http.get<GdeltQualityListResponse>(
      `${this.baseUrl}/articles/quality`,
      { params }
    );
  }
  getArticleQuality(
    articleId: number
  ): Observable<GdeltArticleQualityDetailResponse> {
    return this.http.get<GdeltArticleQualityDetailResponse>(
      `${this.baseUrl}/articles/${articleId}/quality`
    );
  }
}
