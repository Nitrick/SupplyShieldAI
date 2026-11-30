
import { CommonModule } from '@angular/common';
import {
  ChangeDetectorRef,
  Component,
  inject
} from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ResearchCopilotService } from '../../core/services/research-copilot';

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

    if (!message || this.loading) {
      return;
    }

    if (!this.useUploadedData && !this.usePublicResearch) {
      this.error = 'Select at least one research source.';
      return;
    }

    this.error = '';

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
      this.usePublicResearch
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
          ?? 'Research request failed. Check your saved AI provider configuration and API access.';

        this.loading = false;
        this.cdr.markForCheck();
      }
    });
  }

  clearConversation(): void {
    if (this.loading) {
      return;
    }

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
