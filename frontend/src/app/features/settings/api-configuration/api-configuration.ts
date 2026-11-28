
import { CommonModule } from '@angular/common';
import {
  ChangeDetectorRef,
  Component,
  inject,
  OnInit
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { finalize } from 'rxjs/operators';

type AIProvider = 'workspace' | 'openrouter' | 'openai' | 'anthropic';

interface ProviderConfig {
  provider: AIProvider;
  model: string;
  has_api_key: boolean;
  masked_api_key: string | null;
  updated_at: string | null;
}

interface ProviderConfigRequest {
  provider: AIProvider;
  model: string;
  api_key?: string;
}

interface ConnectionTestResponse {
  success: boolean;
  message: string;
  provider: AIProvider;
  model: string;
}

@Component({
  selector: 'app-api-configuration',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './api-configuration.html',
  styleUrl: './api-configuration.scss'
})
export class ApiConfiguration implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly cdr = inject(ChangeDetectorRef);

  private readonly baseUrl = '/api/ai/provider-config';

  provider: AIProvider = 'workspace';
  model = 'openai/gpt-4o-mini';
  apiKey = '';

  hasApiKey = false;
  maskedApiKey: string | null = null;

  loading = false;
  testing = false;
  saving = false;

  error = '';
  success = '';
  connectionMessage = '';

  readonly providers = [
    {
      value: 'workspace',
      label: 'Workspace',
      description: 'Use the platform-managed OpenRouter configuration.'
    },
    {
      value: 'openrouter',
      label: 'OpenRouter',
      description: 'Connect using your personal OpenRouter API key.'
    },
    {
      value: 'openai',
      label: 'OpenAI',
      description: 'Connect directly to the OpenAI API.'
    },
    {
      value: 'anthropic',
      label: 'Anthropic',
      description: 'Connect directly to the Anthropic API.'
    }
  ];

  ngOnInit(): void {
    console.log('[API Config] Component initialized');
    this.loadConfiguration();
  }

  get requiresApiKey(): boolean {
    return this.provider !== 'workspace';
  }

  get providerDescription(): string {
    return this.providers.find(
      item => item.value === this.provider
    )?.description ?? '';
  }

  loadConfiguration(): void {
    console.log('[API Config] Loading started');

    this.loading = true;
    this.error = '';
    this.cdr.detectChanges();

    this.http.get<ProviderConfig>(this.baseUrl)
      .pipe(
        finalize(() => {
          this.loading = false;
          this.cdr.detectChanges();

          console.log(
            '[API Config] Final loading state:',
            this.loading
          );
        })
      )
      .subscribe({
        next: config => {
          console.log('[API Config] Configuration received');

          this.provider = config.provider;
          this.model = config.model;
          this.hasApiKey = config.has_api_key;
          this.maskedApiKey = config.masked_api_key;
          this.apiKey = '';

          this.cdr.detectChanges();
        },
        error: err => {
          console.error('[API Config] Loading failed:', err);

          this.error = err?.error?.detail
            ?? 'Unable to load your AI provider configuration.';

          this.cdr.detectChanges();
        }
      });
  }

  onProviderChange(): void {
    this.apiKey = '';
    this.hasApiKey = false;
    this.maskedApiKey = null;
    this.connectionMessage = '';
    this.error = '';
    this.success = '';

    if (this.provider === 'workspace') {
      this.model = 'openai/gpt-4o-mini';
    } else if (!this.model || this.model === 'openai/gpt-4o-mini') {
      this.model = this.defaultModel(this.provider);
    }
  }

  private defaultModel(provider: AIProvider): string {
    switch (provider) {
      case 'openai':
        return 'gpt-4o-mini';

      case 'anthropic':
        return 'claude-3-5-sonnet-latest';

      case 'openrouter':
        return 'openai/gpt-4o-mini';

      default:
        return 'openai/gpt-4o-mini';
    }
  }

  testConnection(): void {
    console.log('[API Config] Test Connection clicked');

    this.error = '';
    this.success = '';
    this.connectionMessage = '';

    if (this.requiresApiKey && !this.apiKey.trim() && !this.hasApiKey) {
      this.error = 'Enter your API key before testing the connection.';
      return;
    }

    if (!this.model.trim()) {
      this.error = 'Enter a model identifier.';
      return;
    }

    this.testing = true;

    const payload: ProviderConfigRequest = {
      provider: this.provider,
      model: this.model.trim()
    };

    if (this.apiKey.trim()) {
      payload.api_key = this.apiKey.trim();
    }

    this.http.post<ConnectionTestResponse>(
      `${this.baseUrl}/test`,
      payload
    )
      .pipe(
        finalize(() => {
          this.testing = false;
          this.cdr.detectChanges();
        })
      )
      .subscribe({
        next: response => {
          console.log('[API Config] Connection test completed');

          this.connectionMessage = response.message;
          this.cdr.detectChanges();
        },
        error: err => {
          console.error('[API Config] Connection test failed:', err);

          this.error = err?.error?.detail
            ?? 'Connection test failed. Check your provider settings.';

          this.cdr.detectChanges();
        }
      });
  }

  saveConfiguration(): void {
    console.log('[API Config] Save button clicked');

    this.error = '';
    this.success = '';

    if (this.requiresApiKey && !this.apiKey.trim() && !this.hasApiKey) {
      console.warn('[API Config] Save blocked: API key missing');

      this.error = 'An API key is required for the selected provider.';
      this.cdr.detectChanges();
      return;
    }

    if (!this.model.trim()) {
      console.warn('[API Config] Save blocked: model missing');

      this.error = 'Enter a model identifier.';
      this.cdr.detectChanges();
      return;
    }

    this.saving = true;
    this.cdr.detectChanges();

    const payload: ProviderConfigRequest = {
      provider: this.provider,
      model: this.model.trim()
    };

    if (this.apiKey.trim()) {
      payload.api_key = this.apiKey.trim();
    }

    console.log('[API Config] Sending save request', {
      provider: payload.provider,
      model: payload.model,
      hasApiKey: Boolean(payload.api_key)
    });

    this.http.put<ProviderConfig>(this.baseUrl, payload)
      .pipe(
        finalize(() => {
          this.saving = false;
          this.cdr.detectChanges();

          console.log('[API Config] Save request finalized');
        })
      )
      .subscribe({
        next: config => {
          console.log('[API Config] Save successful');

          this.provider = config.provider;
          this.model = config.model;
          this.hasApiKey = config.has_api_key;
          this.maskedApiKey = config.masked_api_key;
          this.apiKey = '';

          this.success = 'Your AI provider configuration has been saved.';

          this.cdr.detectChanges();
        },
        error: err => {
          console.error('[API Config] Save failed:', err);

          this.error = err?.error?.detail
            ?? 'Unable to save your configuration.';

          this.cdr.detectChanges();
        }
      });
  }
}
