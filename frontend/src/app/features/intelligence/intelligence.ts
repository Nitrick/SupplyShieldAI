
import { Component, OnDestroy, OnInit, inject, signal, computed } from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { Router, RouterLink } from '@angular/router';
import { Observable, of } from 'rxjs';
import { catchError, finalize } from 'rxjs/operators';

import { IntelligenceService } from '../../core/services/intelligence';
import {
  GdeltEvent,
  GdeltArticle,
  GdeltIncident,
  GdeltIncidentDetail,
  ArticleRelevance,
  ArticleRelevanceStatus,
  IncidentSummary,
  GdeltPipelineSummary,
  GdeltPipelineActionResult,
  GdeltLiveSourceStatus
} from '../../core/models/intelligence.models';
import { OverlayStateService } from '../../core/services/overlay-state';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';

type IntelligenceTab = 'events' | 'articles' | 'relevance' | 'incidents';
type GdeltPipelineAction =
  | 'live'
  | 'ingest'
  | 'classify'
  | 'assess'
  | 'fetch'
  | 'analyze'
  | 'analyze-targeted'
  | 'extract'
  | 'extract-batch';

type PipelineDrawerMode = 'operation' | 'live';

interface PipelineResultFact {
  label: string;
  value: string;
}

@Component({
  selector: 'app-intelligence',
  standalone: true,
  imports: [CommonModule, DatePipe, RouterLink, OperatorBrief],
  templateUrl: './intelligence.html',
  styleUrl: './intelligence.scss',
})
export class Intelligence implements OnInit, OnDestroy {
  private readonly service = inject(IntelligenceService);
  private readonly router = inject(Router);
  private readonly overlayState = inject(OverlayStateService);
  private readonly overlayOwner = 'intelligence-incident-detail';
  private readonly pipelineOverlayOwner = 'intelligence-pipeline-result';
  private listRequestSequence = 0;
  private detailRequestSequence = 0;

  protected readonly activeTab = signal<IntelligenceTab>('events');
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly lastUpdated = signal<Date | null>(null);

  protected readonly events = signal<GdeltEvent[]>([]);
  protected readonly articles = signal<GdeltArticle[]>([]);
  protected readonly relevanceArticles = signal<ArticleRelevance[]>([]);
  protected readonly incidents = signal<GdeltIncident[]>([]);
  protected readonly incidentSummary = signal<IncidentSummary | null>(null);
  protected readonly pipelineSummary = signal<GdeltPipelineSummary | null>(null);
  protected readonly liveStatus = signal<GdeltLiveSourceStatus | null>(null);
  protected readonly pipelineLoading = signal(false);
  protected readonly pipelineAction = signal<GdeltPipelineAction | null>(null);
  protected readonly pipelineError = signal<string | null>(null);
  protected readonly pipelineResult = signal<GdeltPipelineActionResult | null>(null);
  protected readonly lastPipelineAction = signal<GdeltPipelineAction | null>(null);
  protected readonly pipelineDrawerMode = signal<PipelineDrawerMode>('operation');
  protected readonly pipelineDrawerOpen = signal(false);
  protected readonly fetchLimit = signal(25);
  protected readonly retryFailedFetches = signal(false);
  protected readonly analysisLimit = signal(100);
  protected readonly targetedArticleIds = signal('');
  protected readonly extractionArticleId = signal('');
  protected readonly extractionLimit = signal(50);
  protected readonly selectedIncident = signal<GdeltIncidentDetail | null>(null);
  protected readonly incidentDrawerOpen = signal(false);
  protected readonly incidentDetailLoading = signal(false);
  protected readonly incidentDetailError = signal<string | null>(null);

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
        detail: 'Reading the selected stream from the configured backend GDELT dataset.',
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
      label: 'Stored dataset',
      detail: `${this.total().toLocaleString('en-IN')} stored ${streamLabel} available in the current query.`,
      nextAction: this.activeTab() === 'events' ? 'Investigate a signal' : 'Inspect the active records',
      hint: 'Use the stream tabs to move from collection to relevance, then to incident review.'
    };
  });

  ngOnInit(): void {
    this.loadTab('events');
    this.loadIncidentSummary();
    this.loadPipelineSummary();
    this.loadLiveStatus();
  }

  protected loadPipelineSummary(): void {
    this.pipelineLoading.set(true);
    this.pipelineError.set(null);

    this.service.getPipelineSummary().subscribe({
      next: result => {
        this.pipelineSummary.set(result);
        this.liveStatus.set(result.live ?? null);
        this.pipelineLoading.set(false);
      },
      error: () => {
        this.pipelineSummary.set(null);
        this.pipelineLoading.set(false);
        this.pipelineError.set(
          'The persisted GDELT pipeline status could not be loaded. The read-only records may still be available below.'
        );
      }
    });
  }

  protected runPipelineAction(action: GdeltPipelineAction): void {
    if (this.pipelineAction()) {
      return;
    }

    this.pipelineError.set(null);
    this.pipelineResult.set(null);

    let request: Observable<GdeltPipelineActionResult>;

    switch (action) {
      case 'live':
        request = this.service.ingestLive();
        break;
      case 'ingest':
        request = this.service.ingest();
        break;
      case 'classify':
        request = this.service.classify();
        break;
      case 'assess':
        request = this.service.assess();
        break;
      case 'fetch':
        request = this.service.fetchArticles(
          this.normalizedLimit(this.fetchLimit(), 1, 100, 25),
          this.retryFailedFetches()
        );
        break;
      case 'analyze':
        request = this.service.analyzeArticles(
          this.normalizedLimit(this.analysisLimit(), 1, 500, 100)
        );
        break;
      case 'analyze-targeted': {
        const articleIds = this.parseArticleIds(this.targetedArticleIds());
        if (!articleIds.length) {
          this.pipelineError.set('Enter one or more valid article IDs for targeted context analysis.');
          return;
        }
        request = this.service.analyzeTargetedArticles(articleIds);
        break;
      }
      case 'extract': {
        const articleId = Number(this.extractionArticleId().trim());
        if (!Number.isInteger(articleId) || articleId < 1) {
          this.pipelineError.set('Enter one valid article ID for single-article incident extraction.');
          return;
        }
        request = this.service.extractIncident(articleId);
        break;
      }
      case 'extract-batch':
        request = this.service.extractIncidentBatch(
          this.normalizedLimit(this.extractionLimit(), 1, 100, 50)
        );
        break;
    }

    this.pipelineAction.set(action);

    request.subscribe({
      next: result => {
        this.pipelineAction.set(null);
        this.pipelineResult.set(result);
        this.lastPipelineAction.set(action);
        this.lastUpdated.set(new Date());
        this.loadPipelineSummary();
        this.loadLiveStatus();
        this.loadIncidentSummary();
        this.loadTab();
        this.openPipelineResult();
      },
      error: error => {
        this.pipelineAction.set(null);
        this.pipelineError.set(
          error?.error?.detail ||
          `The ${this.pipelineActionLabel(action).toLowerCase()} operation failed. Check the API logs for the stage-specific error.`
        );
      }
    });
  }

  protected pipelineActionLabel(action: GdeltPipelineAction): string {
    const labels: Record<GdeltPipelineAction, string> = {
      ingest: 'Ingest dataset',
      live: 'Sync live GDELT export',
      classify: 'Classify events',
      assess: 'Assess relevance',
      fetch: 'Fetch article content',
      analyze: 'Analyze article context',
      'analyze-targeted': 'Analyze selected articles',
      extract: 'Extract one incident',
      'extract-batch': 'Extract incident batch'
    };

    return labels[action];
  }

  protected pipelineDrawerTitle(): string {
    if (this.pipelineDrawerMode() === 'operation' && this.lastPipelineAction()) {
      return `${this.pipelineActionLabel(this.lastPipelineAction()!)} completed`;
    }

    const latest = this.liveStatus()?.latest_run;
    return latest?.export_timestamp
      ? `Live source snapshot ${latest.export_timestamp}`
      : 'Live source snapshot';
  }

  protected pipelineDrawerSubtitle(): string {
    if (this.pipelineDrawerMode() === 'operation') {
      return 'The completed stage is shown with its business meaning and the backend response is available as technical detail.';
    }

    return 'The persisted GDELT export that downstream pipeline stages use as their auditable source snapshot.';
  }

  protected pipelineOperationSummary(): string {
    const facts = this.pipelineResultFacts();
    if (!facts.length) {
      return 'Completed; the pipeline summary and active records were refreshed.';
    }

    return facts
      .slice(0, 2)
      .map(fact => `${fact.label}: ${fact.value}`)
      .join(' · ');
  }

  protected pipelineResultFacts(): PipelineResultFact[] {
    const result = this.pipelineResult();
    if (!result) {
      return [];
    }

    const record = result as Record<string, unknown>;
    const preferredKeys = [
      'status',
      'inserted_events',
      'new_events',
      'duplicate_events',
      'malformed_rows',
      'processed',
      'classified',
      'assessed',
      'fetched',
      'analyzed',
      'created',
      'created_incidents',
      'incident_count',
      'total',
      'eligible',
      'failed'
    ];
    const facts: PipelineResultFact[] = [];
    const seen = new Set<string>();

    for (const key of preferredKeys) {
      if (!Object.prototype.hasOwnProperty.call(record, key) || seen.has(key)) {
        continue;
      }

      const value = record[key];
      if (this.isSimplePipelineValue(value)) {
        facts.push({ label: this.humanizePipelineKey(key), value: this.formatPipelineValue(value) });
        seen.add(key);
      }
    }

    if (facts.length < 4) {
      for (const [key, value] of Object.entries(record)) {
        if (seen.has(key) || key === 'message' || !this.isSimplePipelineValue(value)) {
          continue;
        }

        facts.push({ label: this.humanizePipelineKey(key), value: this.formatPipelineValue(value) });
        seen.add(key);
        if (facts.length === 4) {
          break;
        }
      }
    }

    if (!facts.length) {
      const message = record['message'];
      facts.push({
        label: 'Outcome',
        value: typeof message === 'string' && message.trim() ? message : 'Completed response received'
      });
    }

    return facts;
  }

  protected pipelineResultExplanation(): string {
    switch (this.lastPipelineAction()) {
      case 'live':
        return 'Downloaded and persisted one current GDELT 2.0 export. The local snapshot is the auditable input for the later classification, article, context, and incident stages.';
      case 'ingest':
        return 'Loaded the configured stored snapshot into the event register. This stage makes records available; it does not classify events or create incidents.';
      case 'classify':
        return 'Applied deterministic event rules so potential signals, review candidates, and irrelevant records can be handled separately downstream.';
      case 'assess':
        return 'Created article-level relevance assessments. Relevance is an investigation signal, not proof of operational risk or supplier impact.';
      case 'fetch':
        return 'Retrieved source article text for eligible records. Fetched content becomes the input to quality and context analysis.';
      case 'analyze':
      case 'analyze-targeted':
        return 'Evaluated fetched article context using the configured quality and context rules. Only eligible analyzed context can proceed to incident extraction.';
      case 'extract':
      case 'extract-batch':
        return 'Converted eligible analyzed article context into persisted incident evidence for Risk Management. The extracted record still needs operational evidence before it is treated as a confirmed disruption.';
      default:
        return 'The selected pipeline stage completed and its downstream views were refreshed.';
    }
  }

  protected openPipelineResult(): void {
    this.pipelineDrawerMode.set('operation');
    this.pipelineDrawerOpen.set(true);
    this.overlayState.lock(this.pipelineOverlayOwner);
  }

  protected openLiveSnapshot(): void {
    this.pipelineDrawerMode.set('live');
    this.pipelineDrawerOpen.set(true);
    this.overlayState.lock(this.pipelineOverlayOwner);
  }

  protected closePipelineResult(): void {
    this.pipelineDrawerOpen.set(false);
    this.overlayState.unlock(this.pipelineOverlayOwner);
  }

  private isSimplePipelineValue(value: unknown): value is string | number | boolean {
    return typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean';
  }

  private formatPipelineValue(value: string | number | boolean): string {
    if (typeof value === 'number') {
      return value.toLocaleString('en-IN');
    }

    return typeof value === 'boolean' ? (value ? 'Yes' : 'No') : value;
  }

  private humanizePipelineKey(key: string): string {
    return key
      .replaceAll('_', ' ')
      .replace(/\b\w/g, character => character.toUpperCase());
  }

  /**
   * API rows can legitimately contain null status values before a downstream
   * pipeline stage has run. Keep the table and detail drawer resilient while
   * still presenting the stored enum in a readable form.
   */
  protected formatLabel(value: string | null | undefined): string {
    return value ? value.replaceAll('_', ' ') : 'Not recorded';
  }

  protected pipelineCount(
    section: keyof GdeltPipelineSummary,
    key: string
  ): number {
    const sectionValue = this.pipelineSummary()?.[section];
    const value = sectionValue && typeof sectionValue === 'object'
      ? (sectionValue as Record<string, unknown>)[key]
      : undefined;
    return typeof value === 'number' ? value : 0;
  }

  protected pipelineStatusCount(
    section: keyof GdeltPipelineSummary,
    status: string
  ): number {
    const sectionValue = this.pipelineSummary()?.[section];
    const rows = sectionValue && typeof sectionValue === 'object'
      ? (sectionValue as Record<string, unknown>)['by_status']
      : undefined;

    if (!Array.isArray(rows)) {
      return 0;
    }

    const row = rows.find(item => {
      if (!item || typeof item !== 'object') {
        return false;
      }

      const record = item as Record<string, unknown>;
      return String(record['status'] ?? record['quality_status'] ?? record['context_status'] ?? '') === status;
    });

    if (!row || typeof row !== 'object') {
      return 0;
    }

    const total = (row as Record<string, unknown>)['total'];
    return typeof total === 'number' ? total : 0;
  }

  protected pipelineSourceLabel(): string {
    const latest = this.liveStatus()?.latest_run;
    if (latest?.status === 'COMPLETED') {
      return `Live GDELT 2.0 export ${latest.export_timestamp ?? 'available'} was persisted locally; the stages below operate on that auditable snapshot.`;
    }

    return this.pipelineSummary()
      ? 'Live GDELT source is configured; use Sync live export to create a local, auditable snapshot before processing it.'
      : 'Pipeline status unavailable';
  }

  protected loadLiveStatus(): void {
    this.service.getLiveStatus().subscribe({
      next: result => this.liveStatus.set(result),
      error: () => this.liveStatus.set(null)
    });
  }

  private parseArticleIds(value: string): number[] {
    return [...new Set(
      value
        .split(',')
        .map(item => Number(item.trim()))
        .filter(item => Number.isInteger(item) && item > 0)
    )];
  }

  private normalizedLimit(value: number, minimum: number, maximum: number, fallback: number): number {
    return Number.isInteger(value) && value >= minimum && value <= maximum
      ? value
      : fallback;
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
    const requestSequence = ++this.listRequestSequence;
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
          },
          requestSequence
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
          },
          requestSequence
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
          },
          requestSequence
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
            this.incidents.set(result.incidents);
          },
          requestSequence
        );
        break;
    }
  }

  private loadRequest<T>(
    request: Observable<T>,
    onSuccess: (result: T) => void,
    requestSequence: number
  ): void {
    request.pipe(
      catchError(() => {
        if (requestSequence === this.listRequestSequence) {
          this.error.set(
            'Unable to load this intelligence data. Please try again.'
          );
        }
        return of(null);
      }),
      finalize(() => {
        if (requestSequence === this.listRequestSequence) {
          this.loading.set(false);
        }
      })
    ).subscribe(result => {
      if (result !== null && requestSequence === this.listRequestSequence) {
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

  protected inspectIncident(incident: GdeltIncident): void {
    const requestSequence = ++this.detailRequestSequence;
    this.selectedIncident.set(null);
    this.incidentDetailError.set(null);
    this.incidentDetailLoading.set(true);
    this.incidentDrawerOpen.set(true);
    this.overlayState.lock(this.overlayOwner);

    this.service.getIncident(incident.incident_id).subscribe({
      next: result => {
        if (requestSequence !== this.detailRequestSequence) {
          return;
        }
        this.selectedIncident.set(result);
        this.incidentDetailLoading.set(false);
      },
      error: () => {
        if (requestSequence !== this.detailRequestSequence) {
          return;
        }
        this.incidentDetailError.set(
          'Unable to load the incident details. Refresh the incident list and try again.'
        );
        this.incidentDetailLoading.set(false);
      }
    });
  }

  protected closeIncident(): void {
    this.detailRequestSequence += 1;
    this.incidentDrawerOpen.set(false);
    this.incidentDetailLoading.set(false);
    this.incidentDetailError.set(null);
    this.selectedIncident.set(null);
    this.overlayState.unlock(this.overlayOwner);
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

  protected openRiskManagement(incidentId: string): void {
    this.closeIncident();
    void this.router.navigate(['/risk-management'], {
      state: { incidentId }
    });
  }

  ngOnDestroy(): void {
    this.listRequestSequence += 1;
    this.detailRequestSequence += 1;
    this.overlayState.unlock(this.overlayOwner);
    this.overlayState.unlock(this.pipelineOverlayOwner);
  }
}
