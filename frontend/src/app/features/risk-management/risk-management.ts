import {
  Component,
  OnDestroy,
  OnInit,
  computed,
  inject,
  signal
} from '@angular/core';

import { CommonModule, DatePipe, JsonPipe, Location } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Router, RouterLink } from '@angular/router';

import {
  AssessmentStatus,
  AssessmentStatusFilter,
  IncidentRiskAssessment,
  IncidentRiskAssessmentDetail,
  RunIncidentRiskAssessmentRequest,
  RunIncidentRiskAssessmentResponse
} from '../../core/models/incident-risk-assessment.models';
import { IncidentSummary } from '../../core/models/intelligence.models';

import {
  IncidentRiskAssessmentService
} from '../../core/services/incident-risk-assessments';

import { IncidentRiskService } from '../../core/services/incident-risks';
import { IntelligenceService } from '../../core/services/intelligence';
import { OverlayStateService } from '../../core/services/overlay-state';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';

@Component({
  selector: 'app-risk-management',
  standalone: true,
  imports: [CommonModule, DatePipe, JsonPipe, RouterLink, OperatorBrief],
  templateUrl: './risk-management.html',
  styleUrl: './risk-management.scss'
})
export class RiskManagement implements OnInit, OnDestroy {
  private readonly service = inject(IncidentRiskAssessmentService);
  private readonly summaryService = inject(IncidentRiskService);
  private readonly intelligenceService = inject(IntelligenceService);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private readonly overlayState = inject(OverlayStateService);
  private readonly overlayOwner = 'risk-management-detail';

  protected readonly loadingList = signal(true);
  protected readonly loadingDetail = signal(false);
  protected readonly listError = signal(false);
  protected readonly detailError = signal(false);
  protected readonly lastUpdated = signal<Date | null>(null);

  protected readonly assessments =
    signal<IncidentRiskAssessment[]>([]);

  protected readonly selectedAssessment =
    signal<IncidentRiskAssessmentDetail | null>(null);

  protected readonly selectedAssessmentId = signal<string | null>(null);
  protected readonly detailDrawerOpen = signal(false);

  protected readonly selectedStatus =
    signal<AssessmentStatusFilter>('ALL');
  protected readonly incidentFilter = signal<string | null>(null);

  protected readonly totalReturned = signal(0);
  protected readonly gdeltIncidentSummary = signal<IncidentSummary | null>(null);

  protected readonly reviewRequiredCount = computed(
    () => this.assessments().filter(
      item => item.assessment_status === 'REVIEW_REQUIRED'
    ).length
  );

  protected readonly operatorState = computed(() => {
    if (this.loadingList()) {
      return {
        state: 'loading' as const,
        label: 'Refreshing',
        detail: 'Reading persisted incident-to-operation assessments from the live risk API.',
        nextAction: 'Wait for the assessment register to load',
        hint: 'Run assessment writes new persisted results; refresh only reads what is already saved.'
      };
    }

    if (this.listError()) {
      return {
        state: 'unavailable' as const,
        label: 'Unavailable',
        detail: 'The risk assessment register could not be loaded from the API.',
        nextAction: 'Retry the assessment register',
        hint: 'Do not interpret an unavailable register as an absence of risk.'
      };
    }

    if (this.runningAssessment()) {
      return {
        state: 'attention' as const,
        label: 'Assessment running',
        detail: 'The backend is processing persisted incidents and saving evidence-backed assessment results.',
        nextAction: 'Wait for the run to finish',
        hint: 'The run does not fetch new GDELT data or execute supplier actions.'
      };
    }

    if (this.totalReturned() === 0) {
      const incidentCount = this.gdeltIncidentSummary()?.total_incidents ?? 0;
      return {
        state: 'ready' as const,
        label: incidentCount ? 'Ready for assessment' : 'No GDELT incidents',
        detail: incidentCount
          ? `${incidentCount.toLocaleString('en-IN')} validated GDELT incident${incidentCount === 1 ? '' : 's'} await operational correlation.`
          : 'Global Intelligence has not persisted a validated incident, so there is nothing for Risk Management to correlate yet.',
        nextAction: incidentCount ? 'Run an assessment' : 'Extract incidents in Global Intelligence',
        hint: incidentCount
          ? 'Run the assessment, inspect the operational evidence, then carry the linked case into Recovery Planning and Agentic Control Centre.'
          : 'A classified event or relevant article is not automatically a risk record; it must pass content/context and incident-impact gates first.'
      };
    }

    return {
      state: this.reviewRequiredCount() > 0 ? 'attention' as const : 'ready' as const,
      label: this.reviewRequiredCount() > 0 ? 'Review attention' : 'Assessed',
      detail: `${this.totalReturned().toLocaleString('en-IN')} persisted assessment${this.totalReturned() === 1 ? '' : 's'} are available for inspection.`,
      nextAction: this.reviewRequiredCount() > 0 ? 'Inspect review-required records' : 'Inspect an assessment record',
      hint: 'Open a record to trace the incident, matched operational entities, evidence, and review status.'
    };
  });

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
    const state = this.location.getState() as { incidentId?: string };
    if (state?.incidentId?.trim()) {
      this.incidentFilter.set(state.incidentId.trim());
    }
    this.loadAssessments();
    this.loadGdeltIncidentSummary();
  }

  private loadGdeltIncidentSummary(): void {
    this.intelligenceService.getIncidentSummary().subscribe({
      next: summary => this.gdeltIncidentSummary.set(summary),
      error: () => this.gdeltIncidentSummary.set(null)
    });
  }

  protected loadAssessments(): void {
    this.loadingList.set(true);
    this.listError.set(false);

    const filter = this.selectedStatus();
    const status: AssessmentStatus | null =
      filter === 'ALL' ? null : filter;

    this.service.getAssessments(status, 100, 0, this.incidentFilter()).subscribe({
      next: response => {
        const records = response.assessments ?? [];

        this.assessments.set(records);
        this.totalReturned.set(response.total_returned ?? records.length);
        this.loadingList.set(false);
        this.lastUpdated.set(new Date());

        const currentId = this.selectedAssessmentId();

        // The list is useful on its own. Fetch the heavier detail payload only
        // when the drawer is open, avoiding an extra request on every page load.
        if (this.detailDrawerOpen() && currentId && records.some(
          item => item.assessment_id === currentId
        )) {
          this.loadAssessment(currentId);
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
    this.closeAssessment();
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

  protected openAssessment(assessmentId: string): void {
    this.detailDrawerOpen.set(true);
    this.overlayState.lock(this.overlayOwner);
    this.loadAssessment(assessmentId);
  }

  protected closeAssessment(): void {
    this.detailDrawerOpen.set(false);
    this.overlayState.unlock(this.overlayOwner);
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

  protected openRecoveryPlanning(): void {
    const detail = this.selectedAssessment();
    if (!detail) {
      return;
    }

    void this.router.navigate(['/recovery-planning'], {
      state: {
        riskContext: {
          incident_id: detail.incident_id,
          assessment_id: detail.assessment_id,
          correlation_id: detail.correlation_id,
          entity_type: detail.entity_type,
          entity_id: detail.entity_id,
          entity_name: detail.correlation?.matched_attributes?.entity_name || undefined,
          correlation_match_type: detail.correlation?.match_type || undefined,
          correlation_strength: detail.correlation?.match_strength || undefined,
          correlation_explanation: detail.correlation?.matched_attributes?.explanation || undefined,
          correlation_evidence_count: detail.correlation?.matched_attributes?.evidence?.length ?? detail.evidence.length,
          assessment_status: detail.assessment_status,
          exposure_level: detail.exposure_level,
          risk_severity: detail.risk_severity
        }
      }
    });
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

  ngOnDestroy(): void {
    this.overlayState.unlock(this.overlayOwner);
  }
}
