
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { API_BASE_URL } from '../config/api-config';
import { ResearchChatResponse } from '../models/research.models';

@Injectable({
  providedIn: 'root'
})
export class ResearchCopilotService {
  private readonly http = inject(HttpClient);

  private readonly endpoint = `${API_BASE_URL}/research/chat`;

  chat(
    message: string,
    history: { role: 'user' | 'assistant'; content: string }[],
    useUploadedData: boolean,
    usePublicResearch: boolean
  ): Observable<ResearchChatResponse> {

    return this.http.post<ResearchChatResponse>(
      this.endpoint,
      {
        message,
        history,
        use_uploaded_data: useUploadedData,
        use_public_research: usePublicResearch
      }
    );
  }
}
