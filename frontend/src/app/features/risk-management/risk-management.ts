import {
  Component,
  OnInit,
  computed,
  inject,
  signal
} from '@angular/core';

import { DatePipe, JsonPipe, NgClass } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';

import {
  AssessmentStatus,
  AssessmentStatusFilter,
  IncidentRiskAssessment,
  IncidentRiskAssessmentDetail,
  RunIncidentRiskAssessmentRequest,
  RunIncidentRiskAssessmentResponse
} from '../../core/models/incident-risk-assessment.models';

import {
  IncidentRiskAssessmentService
} from '../../core/services/incident-risk-assessments';

import { IncidentRiskService } from '../../core/services/incident-risks';

@Component({
  selector: 'app-risk-management',
  standalone: true,
  imports: [DatePipe, JsonPipe],
  templateUrl: './risk-management.html',
  styleUrl: './risk-management.scss'
})
export class RiskManagement implements OnInit {
  private readonly service = inject(IncidentRiskAssessmentService);
  private readonly summaryService = inject(IncidentRiskService);

  protected readonly loadingList = signal(true);
  protected readonly loadingDetail = signal(false);
  protected readonly listError = signal(false);
  protected readonly detailError = signal(false);

  protected readonly assessments =
    signal<IncidentRiskAssessment[]>([]);

  protected readonly selectedAssessment =
    signal<IncidentRiskAssessmentDetail | null>(null);

  protected readonly selectedAssessmentId = signal<string | null>(null);

  protected readonly selectedStatus =
    signal<AssessmentStatusFilter>('ALL');

  protected readonly totalReturned = signal(0);

  protected readonly reviewRequiredCount = computed(
    () => this.assessments().filter(
      item => item.assessment_status === 'REVIEW_REQUIRED'
    ).length
  );

  protected readonly evidenceCount = computed(
    () => this.selectedAssessment()?.evidence?.length ?? 0
  );

  // Assessment execution state.
  protected readonly runFormOpen = signal(false);
  protected readonly runConfirmationOpen = signal(false);
  protected readonly runningAssessment = signal(false);
  protected readonly runError = signal<string | null>(null);

  protected readonly runResult =
    signal<RunIncidentRiskAssessmentResponse | null>(null);

  protected readonly pageSize = signal(100);
  protected readonly maxIncidents = signal<number | null>(null);
  protected readonly asOf = signal('');
  protected readonly maxInventoryAgeDays = signal<number | null>(null);

  ngOnInit(): void {
    this.loadAssessments();
  }

  protected loadAssessments(): void {
    this.loadingList.set(true);
    this.listError.set(false);

    const filter = this.selectedStatus();
    const status: AssessmentStatus | null =
      filter === 'ALL' ? null : filter;

    this.service.getAssessments(status).subscribe({
      next: response => {
        const records = response.assessments ?? [];

        this.assessments.set(records);
        this.totalReturned.set(response.total_returned ?? records.length);
        this.loadingList.set(false);

        const currentId = this.selectedAssessmentId();

        if (currentId && records.some(
          item => item.assessment_id === currentId
        )) {
          this.loadAssessment(currentId);
        } else if (records.length > 0) {
          this.loadAssessment(records[0].assessment_id);
        } else {
          this.selectedAssessmentId.set(null);
          this.selectedAssessment.set(null);
        }
      },
      error: () => {
        this.assessments.set([]);
        this.totalReturned.set(0);
        this.loadingList.set(false);
        this.listError.set(true);
      }
    });
  }

  protected onStatusChange(value: string): void {
    this.selectedStatus.set(value as AssessmentStatusFilter);
    this.selectedAssessmentId.set(null);
    this.selectedAssessment.set(null);
    this.loadAssessments();
  }

  protected loadAssessment(assessmentId: string): void {
    this.selectedAssessmentId.set(assessmentId);
    this.loadingDetail.set(true);
    this.detailError.set(false);
    this.selectedAssessment.set(null);

    this.service.getAssessment(assessmentId).subscribe({
      next: result => {
        this.selectedAssessment.set(result);
        this.loadingDetail.set(false);
      },
      error: () => {
        this.loadingDetail.set(false);
        this.detailError.set(true);
      }
    });
  }

  protected openRunForm(): void {
    this.runError.set(null);
    this.runConfirmationOpen.set(false);
    this.runFormOpen.set(true);
  }

  protected cancelRunForm(): void {
    if (this.runningAssessment()) {
      return;
    }

    this.runFormOpen.set(false);
    this.runConfirmationOpen.set(false);
    this.runError.set(null);
  }

  protected updatePageSize(value: string): void {
    this.pageSize.set(Number(value));
  }

  protected updateMaxIncidents(value: string): void {
    this.maxIncidents.set(value.trim() === '' ? null : Number(value));
  }

  protected updateAsOf(value: string): void {
    this.asOf.set(value);
  }

  protected updateMaxInventoryAge(value: string): void {
    this.maxInventoryAgeDays.set(
      value.trim() === '' ? null : Number(value)
    );
  }

  protected prepareRunConfirmation(): void {
    this.runError.set(null);

    const pageSize = this.pageSize();
    const maxIncidents = this.maxIncidents();
    const maxAge = this.maxInventoryAgeDays();

    if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > 500) {
      this.runError.set('Page size must be an integer between 1 and 500.');
      return;
    }

    if (
      maxIncidents !== null &&
      (!Number.isInteger(maxIncidents) || maxIncidents < 0)
    ) {
      this.runError.set('Maximum incidents must be zero or a positive integer.');
      return;
    }

    if (
      maxAge !== null &&
      (!Number.isInteger(maxAge) || maxAge < 0)
    ) {
      this.runError.set('Maximum inventory age must be zero or a positive integer.');
      return;
    }

    // Freshness is only meaningful when both policy inputs are explicit.
    if ((this.asOf().trim() === '') !== (maxAge === null)) {
      this.runError.set(
        'To apply an inventory freshness policy, provide both the reference date/time and maximum inventory age. Otherwise leave both unset.'
      );
      return;
    }

    this.runConfirmationOpen.set(true);
  }

  protected confirmAndRunAssessment(): void {
    if (this.runningAssessment()) {
      return;
    }

    const request: RunIncidentRiskAssessmentRequest = {
      page_size: this.pageSize()
    };

    const maxIncidents = this.maxIncidents();

    if (maxIncidents !== null) {
      request.max_incidents = maxIncidents;
    }

    if (this.asOf().trim() !== '') {
      const parsedDate = new Date(this.asOf());

      if (Number.isNaN(parsedDate.getTime())) {
        this.runError.set('The reference date/time is invalid.');
        this.runConfirmationOpen.set(false);
        return;
      }

      request.as_of = parsedDate.toISOString();
      request.max_inventory_age_days = this.maxInventoryAgeDays()!;
    }

    this.runningAssessment.set(true);
    this.runError.set(null);
    this.runResult.set(null);

    this.service.runAssessments(request).subscribe({
      next: result => {
        this.runResult.set(result);
        this.runningAssessment.set(false);
        this.runFormOpen.set(false);
        this.runConfirmationOpen.set(false);

        // Refresh persisted assessment records and dashboard summary.
        this.loadAssessments();
        this.summaryService.notifySummaryRefresh();
      },
      error: (error: HttpErrorResponse) => {
        this.runningAssessment.set(false);
        this.runConfirmationOpen.set(false);
        this.runError.set(this.extractRunError(error));
      }
    });
  }

  protected dismissRunResult(): void {
    this.runResult.set(null);
  }

  private extractRunError(error: HttpErrorResponse): string {
    const detail = error.error?.detail;

    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }

    if (error.status === 0) {
      return 'Unable to reach the backend API. Confirm that the backend is running and accessible.';
    }

    if (error.status === 400) {
      return 'The backend rejected the assessment request. Review the supplied parameters.';
    }

    if (error.status === 500) {
      return 'The backend encountered an error while running the assessment. Check backend logs for details.';
    }

    return `Assessment execution failed (HTTP ${error.status}).`;
  }

  protected statusLabel(status: string): string {
    return status.replaceAll('_', ' ');
  }

  protected formatNumber(value: number): string {
    return value.toLocaleString('en-IN');
  }
}