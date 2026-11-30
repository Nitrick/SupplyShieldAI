
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_BASE_URL } from '../config/api-config';
import { ResearchChatResponse } from '../models/research.models';

export type AIProvider = 'workspace' | 'openrouter' | 'openai' | 'anthropic';

export interface AIProviderConfig {
  provider: AIProvider;
  apiKey?: string;
  model?: string;
}

export interface SavedAIProviderConfig {
  provider: AIProvider;
  model: string;
  has_api_key: boolean;
  masked_api_key: string | null;
  updated_at: string | null;
}

@Injectable({ providedIn: 'root' })
export class ResearchCopilotService {
  private readonly http = inject(HttpClient);
  private readonly endpoint = `${API_BASE_URL}/research/chat`;
  private readonly providerConfigEndpoint = `${API_BASE_URL}/ai/provider-config`;

  getProviderConfig(): Observable<SavedAIProviderConfig> {
    return this.http.get<SavedAIProviderConfig>(
      this.providerConfigEndpoint
    );
  }

  chat(
    message: string,
    history: { role: 'user' | 'assistant'; content: string }[],
    useUploadedData: boolean,
    usePublicResearch: boolean,
    aiConfig: AIProviderConfig = { provider: 'workspace' }
  ): Observable<ResearchChatResponse> {
    return this.http.post<ResearchChatResponse>(this.endpoint, {
      message,
      history,
      use_uploaded_data: useUploadedData,
      use_public_research: usePublicResearch,
      provider: aiConfig.provider,
      api_key: aiConfig.apiKey || null,
      model: aiConfig.model || null
    });
  }
}
