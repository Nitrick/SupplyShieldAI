import {
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { IncidentRiskService } from '../../core/services/incident-risks';
import { IncidentRiskSummary } from '../../core/models/incident-risk.models';

@Component({
  selector: 'app-incident-risk-summary',
  standalone: true,
  templateUrl: './incident-risk-summary.html',
  styleUrl: './incident-risk-summary.scss'
})
export class IncidentRiskSummaryComponent implements OnInit {
  private readonly service = inject(IncidentRiskService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly loading = signal(true);
  protected readonly summary = signal<IncidentRiskSummary | null>(null);
  protected readonly error = signal(false);

  protected readonly statusRows = computed(() => {
    const counts = this.summary()?.assessment_status_counts;

    if (!counts) {
      return [];
    }

    return [
      {
        status: 'ASSESSED',
        label: 'Assessed',
        count: counts.ASSESSED
      },
      {
        status: 'EVIDENCE_COLLECTED',
        label: 'Evidence collected',
        count: counts.EVIDENCE_COLLECTED
      },
      {
        status: 'NO_OPERATIONAL_LINKS',
        label: 'No operational links',
        count: counts.NO_OPERATIONAL_LINKS
      },
      {
        status: 'PENDING',
        label: 'Pending',
        count: counts.PENDING
      },
      {
        status: 'REVIEW_REQUIRED',
        label: 'Review required',
        count: counts.REVIEW_REQUIRED
      }
    ];
  });

  ngOnInit(): void {
    this.loadSummary();
    this.service.summaryRefresh$
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.loadSummary());
  }

  protected loadSummary(): void {
    this.loading.set(true);
    this.error.set(false);

    this.service.getSummary().subscribe({
      next: result => {
        this.summary.set(result);
        this.loading.set(false);
      },
      error: () => {
        this.summary.set(null);
        this.error.set(true);
        this.loading.set(false);
      }
    });
  }

  protected formatNumber(value: number | undefined): string {
    return (value ?? 0).toLocaleString('en-IN');
  }
}