
import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  ResearchCopilotService,
  AIProvider,
  AIProviderConfig
} from '../../core/services/research-copilot';
import {
  ResearchMessage,
  ResearchSource
} from '../../core/models/research.models';

@Component({
  selector: 'app-research-copilot',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './research-copilot.html',
  styleUrl: './research-copilot.scss'
})
export class ResearchCopilot {
  private readonly service = inject(ResearchCopilotService);
  private readonly cdr = inject(ChangeDetectorRef);

  draft = '';
  messages: ResearchMessage[] = [];
  loading = false;
  error = '';
  useUploadedData = true;
  usePublicResearch = true;
  lastModel = '';

  provider: AIProvider = 'workspace';
  apiKey = '';
  model = '';

  readonly providers = [
    { value: 'workspace', label: 'Workspace default — OpenRouter' },
    { value: 'openrouter', label: 'OpenRouter — personal key' },
    { value: 'openai', label: 'OpenAI' },
    { value: 'anthropic', label: 'Anthropic Claude' }
  ];

  constructor() {
    this.restoreAISettings();
  }

  get requiresApiKey(): boolean {
    return this.provider !== 'workspace';
  }

  get providerLabel(): string {
    return this.providers.find(
      item => item.value === this.provider
    )?.label ?? 'Workspace default';
  }

  private restoreAISettings(): void {
    try {
      const saved = sessionStorage.getItem('supplyshield_ai_settings');

      if (!saved) return;

      const settings = JSON.parse(saved);

      if (
        ['workspace', 'openrouter', 'openai', 'anthropic']
          .includes(settings.provider)
      ) {
        this.provider = settings.provider;
      }

      this.apiKey = settings.apiKey ?? '';
      this.model = settings.model ?? '';
    } catch {
      this.provider = 'workspace';
      this.apiKey = '';
      this.model = '';
    }
  }

  saveAISettings(): void {
    try {
      sessionStorage.setItem(
        'supplyshield_ai_settings',
        JSON.stringify({
          provider: this.provider,
          apiKey: this.apiKey,
          model: this.model
        })
      );
    } catch {
      this.error = 'Unable to save AI settings in this browser session.';
    }
  }

  updateProvider(): void {
    this.error = '';
    this.saveAISettings();
  }

  private getAIConfig(): AIProviderConfig {
    return {
      provider: this.provider,
      apiKey: this.requiresApiKey ? this.apiKey.trim() : undefined,
      model: this.model.trim() || undefined
    };
  }

  readonly suggestions = [
    'Summarise the key risks evidenced in my uploaded documents.',
    'What public developments could affect our supplier network?',
    'Compare internal supplier evidence with recent public intelligence.',
    'Identify evidence gaps and propose follow-up research.'
  ];

  askSuggestion(question: string): void {
    this.draft = question;
    this.send();
  }

  send(): void {
    const message = this.draft.trim();

    if (!message || this.loading) return;

    if (!this.useUploadedData && !this.usePublicResearch) {
      this.error = 'Select at least one research source.';
      return;
    }

    if (this.requiresApiKey && !this.apiKey.trim()) {
      this.error = 'Enter an API key for the selected provider.';
      return;
    }

    this.error = '';
    this.saveAISettings();

    this.messages.push({
      role: 'user',
      content: message,
      timestamp: new Date()
    });

    this.draft = '';
    this.loading = true;

    const history = this.messages
      .slice(0, -1)
      .slice(-12)
      .map(item => ({
        role: item.role,
        content: item.content
      }));

    this.service.chat(
      message,
      history,
      this.useUploadedData,
      this.usePublicResearch,
      this.getAIConfig()
    ).subscribe({
      next: response => {
        this.messages.push({
          role: 'assistant',
          content: response.answer,
          sources: response.sources ?? [],
          timestamp: new Date()
        });

        this.lastModel = response.model;
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: err => {
        this.error = err?.error?.detail
          ?? 'Research request failed. Check your provider configuration and API access.';

        this.loading = false;
        this.cdr.markForCheck();
      }
    });
  }

  clearConversation(): void {
    if (this.loading) return;

    this.messages = [];
    this.error = '';
    this.lastModel = '';
  }

  trackSource(index: number, source: ResearchSource): string {
    return `${source.source_type}-${source.url ?? source.filename ?? source.title}-${index}`;
  }

  sourceLabel(source: ResearchSource): string {
    if (source.source_type === 'uploaded_document') {
      return `${source.filename ?? source.title}${source.page_number ? ` · page ${source.page_number}` : ''}`;
    }

    return source.title;
  }
}
