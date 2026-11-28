import { Component, OnDestroy, computed, inject, signal } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { GdeltContentQualityService } from '../../core/services/gdelt-content-quality';
import { OverlayStateService } from '../../core/services/overlay-state';
import {
  GdeltArticleQualityAssessment,
  GdeltArticleQualityDetailResponse,
  GdeltQualityStatus
} from '../../core/models/gdelt-content-quality.models';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';
@Component({
  selector: 'app-content-quality',
  standalone: true,
  imports: [DatePipe, DecimalPipe, OperatorBrief],
  templateUrl: './content-quality.html',
  styleUrl: './content-quality.scss'
})
export class ContentQuality implements OnDestroy {
  private readonly service = inject(GdeltContentQualityService);
  private readonly overlayState = inject(OverlayStateService);
  private readonly overlayOwner = 'content-quality';
  readonly pageSize = 10;
  readonly assessments = signal<GdeltArticleQualityAssessment[]>([]);
  readonly total = signal(0);
  readonly totalReturned = signal(0);
  readonly currentRuleVersion = signal('');
  readonly loading = signal(false);
  readonly lastUpdated = signal<Date | null>(null);
  readonly error = signal('');
  readonly qualityStatus = signal('');
  readonly qualityVersionInput = signal('');
  readonly currentPage = signal(0);
  readonly selectedArticleId = signal<number | null>(null);
  readonly detail = signal<GdeltArticleQualityDetailResponse | null>(null);
  readonly detailLoading = signal(false);
  readonly detailError = signal('');
  readonly pageCount = computed(() =>
    Math.max(1, Math.ceil(this.total() / this.pageSize))
  );
  readonly pageNumber = computed(() => this.currentPage() + 1);
  readonly acceptableCount = computed(() =>
    this.assessments().filter(x => x.quality_status === 'ACCEPTABLE').length
  );
  readonly reviewCount = computed(() =>
    this.assessments().filter(x => x.quality_status === 'REVIEW_REQUIRED').length
  );
  readonly lowQualityCount = computed(() =>
    this.assessments().filter(x => x.quality_status === 'LOW_QUALITY_CONTENT').length
  );

  readonly operatorState = computed(() => {
    if (this.loading()) {
      return {
        state: 'loading' as const,
        label: 'Refreshing',
        detail: 'Reading persisted quality assessments and rule metadata from the live API.',
        nextAction: 'Wait for the assessment register to load',
        hint: 'This page reads saved results; it does not recalculate article quality.'
      };
    }

    if (this.error()) {
      return {
        state: 'unavailable' as const,
        label: 'Unavailable',
        detail: this.error(),
        nextAction: 'Retry the quality register',
        hint: 'An empty result is different from a failed data request.'
      };
    }

    if (this.total() === 0) {
      return {
        state: 'attention' as const,
        label: 'No matches',
        detail: 'No persisted quality assessments match the current filters.',
        nextAction: 'Clear filters or refresh the source pipeline',
        hint: 'Quality is an extraction-integrity check; it does not confirm supply-chain relevance.'
      };
    }

    return {
      state: this.reviewCount() > 0 || this.lowQualityCount() > 0 ? 'attention' as const : 'ready' as const,
      label: this.reviewCount() > 0 || this.lowQualityCount() > 0 ? 'Review attention' : 'Quality verified',
      detail: `${this.total().toLocaleString('en-IN')} persisted assessment${this.total() === 1 ? '' : 's'} match the current filters.`,
      nextAction: this.reviewCount() > 0 || this.lowQualityCount() > 0 ? 'Inspect flagged articles' : 'Inspect an assessment record',
      hint: 'Open a record to see the rule version, reason, flags, and assessment history.'
    };
  });
  constructor() {
    this.loadAssessments();
  }
  loadAssessments(): void {
    this.loading.set(true);
    this.error.set('');
    const offset = this.currentPage() * this.pageSize;
    this.service.getAssessments(
      this.pageSize,
      offset,
      this.qualityStatus(),
      this.qualityVersionInput().trim()
    ).subscribe({
      next: response => {
        this.assessments.set(response.assessments ?? []);
        this.total.set(response.total ?? 0);
        this.totalReturned.set(response.total_returned ?? 0);
        this.currentRuleVersion.set(response.current_rule_version ?? '');
        this.lastUpdated.set(new Date());
        this.loading.set(false);
        const selected = this.selectedArticleId();
        if (selected !== null &&
            !response.assessments.some(x => x.article_id === selected)) {
          this.closeDetail();
        }
      },
      error: err => {
        this.error.set(
          err?.error?.detail ??
          err?.message ??
          'Unable to load content quality assessments. Check that the backend is running.'
        );
        this.loading.set(false);
      }
    });
  }
  applyFilters(): void {
    this.currentPage.set(0);
    this.closeDetail();
    this.loadAssessments();
  }
  clearFilters(): void {
    this.qualityStatus.set('');
    this.qualityVersionInput.set('');
    this.currentPage.set(0);
    this.closeDetail();
    this.loadAssessments();
  }
  previousPage(): void {
    if (this.currentPage() <= 0 || this.loading()) {
      return;
    }
    this.currentPage.update(value => value - 1);
    this.closeDetail();
    this.loadAssessments();
  }
  nextPage(): void {
    if (this.currentPage() + 1 >= this.pageCount() || this.loading()) {
      return;
    }
    this.currentPage.update(value => value + 1);
    this.closeDetail();
    this.loadAssessments();
  }
  inspectArticle(articleId: number): void {
    this.overlayState.lock(this.overlayOwner);
    this.selectedArticleId.set(articleId);
    this.detail.set(null);
    this.detailError.set('');
    this.detailLoading.set(true);
    this.service.getArticleQuality(articleId).subscribe({
      next: response => {
        if (this.selectedArticleId() !== articleId) {
          return;
        }
        this.detail.set(response);
        this.detailLoading.set(false);
      },
      error: err => {
        if (this.selectedArticleId() !== articleId) {
          return;
        }
        this.detailError.set(
          err?.error?.detail ??
          err?.message ??
          'Unable to load article quality history.'
        );
        this.detailLoading.set(false);
      }
    });
  }
  closeDetail(): void {
    this.overlayState.unlock(this.overlayOwner);
    this.selectedArticleId.set(null);
    this.detail.set(null);
    this.detailError.set('');
    this.detailLoading.set(false);
  }
  statusClass(status: GdeltQualityStatus | string): string {
    switch (status) {
      case 'ACCEPTABLE':
        return 'status-acceptable';
      case 'REVIEW_REQUIRED':
        return 'status-review';
      case 'LOW_QUALITY_CONTENT':
        return 'status-low';
      default:
        return 'status-neutral';
    }
  }
  formatRatio(value: number | null | undefined): string {
    return value == null ? '—' : `${(value * 100).toFixed(1)}%`;
  }
  openArticle(url: string | null | undefined): void {
    if (!url) {
      return;
    }
    window.open(url, '_blank', 'noopener,noreferrer');
  }
  trackAssessment(
    _index: number,
    item: GdeltArticleQualityAssessment
  ): number {
    return item.article_id;
  }

  ngOnDestroy(): void {
    this.overlayState.unlock(this.overlayOwner);
  }
}
