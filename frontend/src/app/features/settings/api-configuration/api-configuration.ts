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

type ConfiguredProvider =
  | 'workspace'
  | 'openrouter'
  | 'openai'
  | 'anthropic'
  | 'gemini'
  | 'ollama'
  | 'custom';

type ProviderProtocol =
  | 'openai_compatible'
  | 'anthropic_messages'
  | 'gemini_generate_content';

interface ProviderConfig {
  provider: string;
  provider_name: string;
  protocol: ProviderProtocol;
  model: string;
  endpoint_url: string | null;
  has_api_key: boolean;
  masked_api_key: string | null;
  updated_at: string | null;
}

interface ProviderConfigRequest {
  provider: string;
  provider_name?: string;
  protocol: ProviderProtocol;
  model: string;
  endpoint_url?: string;
  api_key?: string;
}

interface ConnectionTestResponse {
  success: boolean;
  message: string;
  provider: string;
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

  provider: ConfiguredProvider = 'workspace';
  providerName = 'Workspace OpenRouter';
  protocol: ProviderProtocol = 'openai_compatible';
  model = 'openai/gpt-4o-mini';
  endpointUrl = '';
  apiKey = '';

  hasApiKey = false;
  maskedApiKey: string | null = null;

  loading = false;
  testing = false;
  saving = false;

  error = '';
  success = '';
  connectionMessage = '';

  readonly providers: Array<{
    value: ConfiguredProvider;
    label: string;
    description: string;
  }> = [
    {
      value: 'workspace',
      label: 'Workspace OpenRouter',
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
      description: 'Connect directly to the Anthropic Messages API.'
    },
    {
      value: 'gemini',
      label: 'Google Gemini',
      description: 'Connect using the Gemini Generate Content API.'
    },
    {
      value: 'ollama',
      label: 'Ollama / local model',
      description: 'Connect to a local or self-hosted OpenAI-compatible model.'
    },
    {
      value: 'custom',
      label: 'Custom provider',
      description: 'Add any provider with its endpoint and API protocol.'
    }
  ];

  readonly protocols: Array<{
    value: ProviderProtocol;
    label: string;
    description: string;
  }> = [
    {
      value: 'openai_compatible',
      label: 'OpenAI-compatible chat',
      description: 'Used by OpenRouter, OpenAI, Ollama and many hosted APIs.'
    },
    {
      value: 'anthropic_messages',
      label: 'Anthropic Messages',
      description: 'Anthropic-style /v1/messages request and response format.'
    },
    {
      value: 'gemini_generate_content',
      label: 'Gemini Generate Content',
      description: 'Google Gemini contents/candidates request and response format.'
    }
  ];

  ngOnInit(): void {
    this.loadConfiguration();
  }

  get requiresApiKey(): boolean {
    return this.provider !== 'workspace';
  }

  get apiKeyRequired(): boolean {
    return ['openrouter', 'openai', 'anthropic', 'gemini']
      .includes(this.provider);
  }

  get isCustomProvider(): boolean {
    return this.provider === 'custom';
  }

  get providerDescription(): string {
    if (this.isCustomProvider) {
      return 'Use a provider name, endpoint, model and compatible protocol of your choice.';
    }

    return this.providers.find(
      item => item.value === this.provider
    )?.description ?? '';
  }

  get protocolDescription(): string {
    return this.protocols.find(
      item => item.value === this.protocol
    )?.description ?? '';
  }

  loadConfiguration(): void {
    this.loading = true;
    this.error = '';
    this.cdr.detectChanges();

    this.http.get<ProviderConfig>(this.baseUrl)
      .pipe(
        finalize(() => {
          this.loading = false;
          this.cdr.detectChanges();
        })
      )
      .subscribe({
        next: config => {
          this.applyConfiguration(config);
          this.cdr.detectChanges();
        },
        error: err => {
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
      this.providerName = 'Workspace OpenRouter';
      this.protocol = 'openai_compatible';
      this.model = 'openai/gpt-4o-mini';
      this.endpointUrl = '';
      return;
    }

    if (this.provider === 'custom') {
      this.providerName = '';
      this.protocol = 'openai_compatible';
      this.model = '';
      this.endpointUrl = '';
      return;
    }

    this.providerName = this.providers.find(
      item => item.value === this.provider
    )?.label ?? this.provider;
    this.protocol = this.defaultProtocol(this.provider);
    this.model = this.defaultModel(this.provider);
    this.endpointUrl = '';
  }

  private defaultProtocol(provider: ConfiguredProvider): ProviderProtocol {
    if (provider === 'anthropic') {
      return 'anthropic_messages';
    }

    if (provider === 'gemini') {
      return 'gemini_generate_content';
    }

    return 'openai_compatible';
  }

  private defaultModel(provider: ConfiguredProvider): string {
    switch (provider) {
      case 'openai':
        return 'gpt-4o-mini';
      case 'anthropic':
        return 'claude-3-5-sonnet-latest';
      case 'gemini':
        return 'gemini-2.0-flash';
      case 'ollama':
        return 'llama3.2';
      case 'openrouter':
        return 'openai/gpt-4o-mini';
      default:
        return '';
    }
  }

  private applyConfiguration(config: ProviderConfig): void {
    const knownProvider = this.providers.some(
      item => item.value !== 'custom' && item.value === config.provider
    );

    this.provider = knownProvider
      ? config.provider as ConfiguredProvider
      : 'custom';
    this.providerName = knownProvider
      ? config.provider_name ?? config.provider
      : config.provider_name ?? config.provider;
    this.protocol = config.protocol ?? this.defaultProtocol(this.provider);
    this.model = config.model;
    this.endpointUrl = config.endpoint_url ?? '';
    this.hasApiKey = config.has_api_key;
    this.maskedApiKey = config.masked_api_key;
    this.apiKey = '';
  }

  private buildPayload(): ProviderConfigRequest | null {
    if (this.isCustomProvider && !this.providerName.trim()) {
      this.error = 'Enter a name for the custom provider.';
      return null;
    }

    if (this.isCustomProvider && !this.endpointUrl.trim()) {
      this.error = 'Enter the endpoint URL for the custom provider.';
      return null;
    }

    if (this.apiKeyRequired
      && !this.apiKey.trim()
      && !this.hasApiKey) {
      this.error = 'An API key is required for the selected provider.';
      return null;
    }

    if (!this.model.trim()) {
      this.error = 'Enter a model identifier.';
      return null;
    }

    const payload: ProviderConfigRequest = {
      provider: this.isCustomProvider
        ? this.providerName.trim()
        : this.provider,
      protocol: this.protocol,
      model: this.model.trim()
    };

    if (this.isCustomProvider) {
      payload.provider_name = this.providerName.trim();
    }

    if (this.endpointUrl.trim()) {
      payload.endpoint_url = this.endpointUrl.trim();
    }

    if (this.apiKey.trim()) {
      payload.api_key = this.apiKey.trim();
    }

    return payload;
  }

  private providerLabel(): string {
    return this.isCustomProvider
      ? this.providerName || 'Custom provider'
      : this.providers.find(item => item.value === this.provider)?.label
        ?? this.provider;
  }

  testConnection(): void {
    this.error = '';
    this.success = '';
    this.connectionMessage = '';

    const payload = this.buildPayload();
    if (!payload) {
      this.cdr.detectChanges();
      return;
    }

    this.testing = true;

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
          this.connectionMessage = `${response.message} ${this.providerLabel()} is ready for ${response.model}.`;
          this.cdr.detectChanges();
        },
        error: err => {
          this.error = err?.error?.detail
            ?? 'Connection test failed. Check your provider settings.';
          this.cdr.detectChanges();
        }
      });
  }

  saveConfiguration(): void {
    this.error = '';
    this.success = '';

    const payload = this.buildPayload();
    if (!payload) {
      this.cdr.detectChanges();
      return;
    }

    this.saving = true;
    this.cdr.detectChanges();

    this.http.put<ProviderConfig>(this.baseUrl, payload)
      .pipe(
        finalize(() => {
          this.saving = false;
          this.cdr.detectChanges();
        })
      )
      .subscribe({
        next: config => {
          this.applyConfiguration(config);
          this.success = 'Your AI provider configuration has been saved for this user.';
          this.cdr.detectChanges();
        },
        error: err => {
          this.error = err?.error?.detail
            ?? 'Unable to save your configuration.';
          this.cdr.detectChanges();
        }
      });
  }
}
