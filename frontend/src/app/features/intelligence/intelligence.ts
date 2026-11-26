
import { Component, OnInit, inject, signal, computed } from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { Observable, of } from 'rxjs';
import { catchError, finalize } from 'rxjs/operators';

import { IntelligenceService } from '../../core/services/intelligence';
import {
  GdeltEvent,
  GdeltArticle,
  ArticleRelevance,
  ArticleRelevanceStatus,
  IncidentSummary
} from '../../core/models/intelligence.models';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';

type IntelligenceTab = 'events' | 'articles' | 'relevance' | 'incidents';

@Component({
  selector: 'app-intelligence',
  standalone: true,
  imports: [CommonModule, DatePipe, OperatorBrief],
  templateUrl: './intelligence.html',
  styleUrl: './intelligence.scss',
})
export class Intelligence implements OnInit {
  private readonly service = inject(IntelligenceService);

  protected readonly activeTab = signal<IntelligenceTab>('events');
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly lastUpdated = signal<Date | null>(null);

  protected readonly events = signal<GdeltEvent[]>([]);
  protected readonly articles = signal<GdeltArticle[]>([]);
  protected readonly relevanceArticles = signal<ArticleRelevance[]>([]);
  protected readonly incidentSummary = signal<IncidentSummary | null>(null);

  protected readonly total = signal(0);
  protected readonly pageSize = 10;
  protected readonly offset = signal(0);

  protected readonly eventClassification = signal('');
  protected readonly eventCountry = signal('');
  protected readonly eventCode = signal('');

  protected readonly articleClassification = signal('');
  protected readonly relevanceStatus = signal('');

  protected readonly totalPages = computed(() =>
    Math.max(1, Math.ceil(this.total() / this.pageSize))
  );

  protected readonly geographicCoverage = computed(() => {
    const counts = new Map<string, number>();

    for (const event of this.events()) {
      const country = event.action_country?.trim().toUpperCase();
      if (country) {
        counts.set(country, (counts.get(country) ?? 0) + 1);
      }
    }

    return [...counts.entries()]
      .map(([country, count]) => ({ country, count }))
      .sort((left, right) => right.count - left.count)
      .slice(0, 6);
  });

  protected readonly geographicMaximum = computed(() =>
    Math.max(1, ...this.geographicCoverage().map(item => item.count))
  );

  protected readonly coordinateCount = computed(() =>
    this.events().filter(event => event.latitude !== null && event.longitude !== null).length
  );

  protected readonly currentPage = computed(() =>
    Math.floor(this.offset() / this.pageSize) + 1
  );

  protected readonly operatorState = computed(() => {
    if (this.loading()) {
      return {
        state: 'loading' as const,
        label: 'Refreshing',
        detail: 'Reading the selected intelligence stream from the live GDELT API.',
        nextAction: 'Wait for the current page to load',
        hint: 'Filters and pagination apply to the active stream only.'
      };
    }

    if (this.error()) {
      return {
        state: 'unavailable' as const,
        label: 'Unavailable',
        detail: this.error()!,
        nextAction: 'Retry the active stream',
        hint: 'Do not treat an empty table as zero events until the API request succeeds.'
      };
    }

    if (this.total() === 0) {
      return {
        state: 'attention' as const,
        label: 'No records',
        detail: 'The active intelligence stream returned no records for the current filters.',
        nextAction: 'Broaden the filters or change stream',
        hint: 'Potential relevance is an investigation signal, not a confirmed operational risk.'
      };
    }

    const streamLabel = this.activeTab() === 'events'
      ? 'events'
      : this.activeTab() === 'articles'
        ? 'source articles'
        : this.activeTab() === 'relevance'
          ? 'relevance assessments'
          : 'incidents';

    return {
      state: 'ready' as const,
      label: 'Live stream',
      detail: `${this.total().toLocaleString('en-IN')} ${streamLabel} available in the current query.`,
      nextAction: this.activeTab() === 'events' ? 'Investigate a signal' : 'Inspect the active records',
      hint: 'Use the stream tabs to move from collection to relevance, then to incident review.'
    };
  });

  ngOnInit(): void {
    this.loadTab('events');
    this.loadIncidentSummary();
  }

  protected selectTab(tab: IntelligenceTab): void {
    if (this.activeTab() === tab) {
      return;
    }

    this.activeTab.set(tab);
    this.offset.set(0);
    this.error.set(null);
    this.loadTab(tab);
  }


  protected loadTab(tab: IntelligenceTab = this.activeTab()): void {
    this.loading.set(true);
    this.error.set(null);

    const offset = this.offset();
    const limit = this.pageSize;

    switch (tab) {
      case 'events':
        this.loadRequest(
          this.service.getEvents({
            limit,
            offset,
            classification: this.eventClassification() || undefined,
            actionCountry: this.eventCountry().trim().toUpperCase() || undefined,
            eventCode: this.eventCode().trim() || undefined
          }),
          result => {
            this.total.set(result.total);
            this.events.set(result.events);
          }
        );
        break;

      case 'articles':
        this.loadRequest(
          this.service.getArticles({
            limit,
            offset,
            classification: this.articleClassification() || undefined
          }),
          result => {
            this.total.set(result.total);
            this.articles.set(result.articles);
          }
        );
        break;

      case 'relevance':
        this.loadRequest(
          this.service.getRelevance({
            limit,
            offset,
            status: (this.relevanceStatus() || undefined) as
              ArticleRelevanceStatus | undefined
          }),
          result => {
            this.total.set(result.total);
            this.relevanceArticles.set(result.articles);
          }
        );
        break;

      case 'incidents':
        this.loadRequest(
          this.service.getIncidents({
            limit,
            offset
          }),
          result => {
            this.total.set(result.total);
          }
        );
        break;
    }
  }

  private loadRequest<T>(
    request: Observable<T>,
    onSuccess: (result: T) => void
  ): void {
    request.pipe(
      catchError(() => {
        this.error.set(
          'Unable to load this intelligence data. Please try again.'
        );
        return of(null);
      }),
      finalize(() => this.loading.set(false))
    ).subscribe(result => {
      if (result !== null) {
        onSuccess(result);
        this.lastUpdated.set(new Date());
      }
    });
  }


  protected loadIncidentSummary(): void {
    this.service.getIncidentSummary().subscribe({
      next: result => this.incidentSummary.set(result),
      error: () => this.incidentSummary.set(null)
    });
  }

  protected applyFilters(): void {
    this.offset.set(0);
    this.loadTab();
  }

  protected clearFilters(): void {
    this.eventClassification.set('');
    this.eventCountry.set('');
    this.eventCode.set('');
    this.articleClassification.set('');
    this.relevanceStatus.set('');
    this.offset.set(0);
    this.loadTab();
  }

  protected changePage(direction: number): void {
    const nextOffset = this.offset() + direction * this.pageSize;

    if (nextOffset < 0 || nextOffset >= this.total()) {
      return;
    }

    this.offset.set(nextOffset);
    this.loadTab();
  }

  protected formatDate(value: string): string {
    if (!value || value.length !== 8) {
      return value || '—';
    }

    return `${value.substring(0, 4)}-${value.substring(4, 6)}-${value.substring(6, 8)}`;
  }

  protected openSource(url: string | null): void {
    if (!url) {
      return;
    }

    window.open(url, '_blank', 'noopener,noreferrer');
  }
}
