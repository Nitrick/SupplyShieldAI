
import {
  Component,
  OnInit,
  inject,
  signal,
  computed
} from '@angular/core';
import { forkJoin, of } from 'rxjs';
import { catchError } from 'rxjs/operators';

import { DashboardService } from '../../core/services/dashboard';

import {
  DashboardSummary,
  RiskSummary,
  GdeltSummary,
  IncidentSummary
} from '../../core/models/dashboard.models';
import { DatePipe } from '@angular/common';
import { IncidentRiskSummaryComponent } from './incident-risk-summary';
@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [DatePipe, IncidentRiskSummaryComponent],
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.scss',
})
export class Dashboard implements OnInit {
  private readonly dashboardService = inject(DashboardService);

  protected readonly loading = signal(true);
  protected readonly lastUpdated = signal<Date | null>(null);

  protected readonly operationalData = signal<DashboardSummary | null>(null);
  protected readonly riskData = signal<RiskSummary | null>(null);
  protected readonly intelligenceData = signal<GdeltSummary | null>(null);
  protected readonly incidentData = signal<IncidentSummary | null>(null);

  protected readonly errors = signal<string[]>([]);

  protected readonly potentialArticles = computed(() =>
    this.intelligenceData()?.relevance.by_status
      .find(x => x.relevance_status === 'POTENTIAL_RELEVANCE')?.total ?? 0
  );

  protected readonly reviewArticles = computed(() =>
    this.intelligenceData()?.relevance.by_status
      .find(x => x.relevance_status === 'INSUFFICIENT_EVIDENCE')?.total ?? 0
  );

  protected readonly irrelevantArticles = computed(() =>
    this.intelligenceData()?.relevance.by_status
      .find(x => x.relevance_status === 'NOT_SUPPLY_CHAIN_RELEVANT')?.total ?? 0
  );

  protected readonly assessedArticles = computed(() =>
    this.intelligenceData()?.relevance.total_assessed_articles ?? 0
  );

  protected readonly inventoryPositions = computed(() =>
    this.operationalData()?.inventorySummary.projectedInventory ?? []
  );

  ngOnInit(): void {
    this.loadDashboard();
  }

  protected loadDashboard(): void {
    this.loading.set(true);
    this.errors.set([]);

    forkJoin({
      operational: this.dashboardService.getDashboardSummary().pipe(
        catchError(() => {
          this.errors.update(items => [...items, 'Operational summary']);
          return of(null);
        })
      ),
      risks: this.dashboardService.getRisks().pipe(
        catchError(() => {
          this.errors.update(items => [...items, 'Risk assessment']);
          return of(null);
        })
      ),
      intelligence: this.dashboardService.getGdeltSummary().pipe(
        catchError(() => {
          this.errors.update(items => [...items, 'Global intelligence']);
          return of(null);
        })
      ),
      incidents: this.dashboardService.getIncidentSummary().pipe(
        catchError(() => {
          this.errors.update(items => [...items, 'Incident summary']);
          return of(null);
        })
      )
    }).subscribe({
      next: result => {
        this.operationalData.set(result.operational);
        this.riskData.set(result.risks);
        this.intelligenceData.set(result.intelligence);
        this.incidentData.set(result.incidents);
        this.lastUpdated.set(new Date());
        this.loading.set(false);
      },
      error: () => {
        this.errors.set(['Unexpected dashboard loading error']);
        this.loading.set(false);
      }
    });
  }

  protected formatNumber(value: number | undefined): string {
    return (value ?? 0).toLocaleString('en-IN');
  }

  protected operationalStatusLabel(value: string | undefined): string {
    if (!value) {
      return 'Unavailable';
    }

    const label = value.replaceAll('_', ' ').toLowerCase();
    return label.charAt(0).toUpperCase() + label.slice(1);
  }

  protected percentage(value: number): number {
    const total = this.assessedArticles();
    return total > 0 ? (value / total) * 100 : 0;
  }
}
