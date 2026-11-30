import { CommonModule, Location } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import {
  AgentApprovalDecision,
  AgentRun,
  AgentRunRequest
} from '../../core/models/agentic.models';
import { AgenticService } from '../../core/services/agentic';
import { AuthService } from '../../core/services/auth';
import { OverlayStateService } from '../../core/services/overlay-state';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';

@Component({
  selector: 'app-agentic-control-centre',
  imports: [CommonModule, FormsModule, RouterLink, OperatorBrief],
  templateUrl: './agentic-control-centre.html',
  styleUrl: './agentic-control-centre.scss'
})
export class AgenticControlCentre implements OnDestroy {
  private readonly agenticService = inject(AgenticService);
  protected readonly auth = inject(AuthService);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly location = inject(Location);
  private readonly overlayState = inject(OverlayStateService);
  private readonly overlayOwner = 'agentic-control-centre';

  goal = 'Prepare an evidence-backed recovery proposal.';
  scenario: AgentRunRequest['scenario'] = {
    material_name: 'Industrial Steel',
    requested_quantity: 150,
    unit: 'kg',
    destination_region: 'India',
    required_by_days: 6
  };
  approvalComment = '';
  run: AgentRun | null = null;
  recentRuns: AgentRun[] = [];
  loading = false;
  historyLoading = false;
  historyError = false;
  detailLoading = false;
  deciding = false;
  errorMessage = '';
  detailError = '';
  noticeMessage = '';
  runDrawerOpen = false;
  scenarioPrefilled = false;
  decisionContext: AgentRunRequest['decision_context'] | null = null;
  lastUpdated: Date | string | null = null;

  get canDecide(): boolean {
    return this.auth.hasRole('ADMIN', 'DOMAIN_EXPERT');
  }

  get operatorState(): {
    state: 'loading' | 'ready' | 'attention' | 'unavailable';
    label: string;
    detail: string;
    nextAction: string;
    hint: string;
  } {
    if (this.historyLoading && !this.recentRuns.length) {
      return {
        state: 'loading',
        label: 'Refreshing',
        detail: 'Reading the controlled-run history from the live governance API.',
        nextAction: 'Wait for the trace history to load',
        hint: 'A proposal can be prepared once the current run state is known.'
      };
    }

    if ((this.historyError || this.errorMessage) && !this.run) {
      return {
        state: 'unavailable',
        label: 'Action blocked',
        detail: this.errorMessage || 'The controlled-run history could not be loaded from the API.',
        nextAction: 'Resolve the API error',
        hint: 'No approval or external action is possible while the trace service is unavailable.'
      };
    }

    const waiting = this.recentRuns.filter(item => item.status === 'WAITING_FOR_APPROVAL').length;
    if (waiting > 0) {
      return {
        state: 'attention',
        label: 'Human review',
        detail: `${waiting} proposal${waiting === 1 ? '' : 's'} waiting for an explicit human decision.`,
        nextAction: 'Review the pending proposal',
        hint: 'Open the trace, inspect evidence, and record an approval or rejection comment.'
      };
    }

    return {
      state: 'ready',
      label: 'Guarded',
      detail: 'The agent can prepare evidence-backed proposals, but it cannot execute supplier or purchasing actions.',
      nextAction: 'Prepare a controlled proposal',
      hint: 'Every run pauses for human review and leaves a traceable decision record.'
    };
  }

  constructor() {
    this.prefillScenarioFromRecoveryPlanning();
    this.loadRecentRuns();
  }

  private prefillScenarioFromRecoveryPlanning(): void {
    const state = this.location.getState() as {
      recoveryScenario?: Partial<AgentRunRequest['scenario']>;
      decisionContext?: AgentRunRequest['decision_context'];
    };
    const carriedScenario = state?.recoveryScenario;
    this.decisionContext = state?.decisionContext ?? null;
    this.scenarioPrefilled = Boolean(carriedScenario);

    if (!carriedScenario) {
      return;
    }

    const quantity = this.parseScenarioNumber(carriedScenario.requested_quantity);
    const days = this.parseScenarioNumber(carriedScenario.required_by_days);

    this.scenario = {
      material_name: typeof carriedScenario.material_name === 'string'
        ? carriedScenario.material_name.trim() || this.scenario.material_name
        : this.scenario.material_name,
      requested_quantity: quantity !== null && quantity > 0
        ? quantity
        : this.scenario.requested_quantity,
      unit: typeof carriedScenario.unit === 'string'
        ? carriedScenario.unit.trim() || this.scenario.unit
        : this.scenario.unit,
      destination_region: typeof carriedScenario.destination_region === 'string'
        ? carriedScenario.destination_region.trim() || this.scenario.destination_region
        : this.scenario.destination_region,
      required_by_days: days !== null
        ? days
        : this.scenario.required_by_days
    };
  }

  private parseScenarioNumber(value: number | undefined): number | null {
    if (value === undefined || !Number.isFinite(value)) {
      return null;
    }

    return value >= 0 ? value : null;
  }

  loadRecentRuns(): void {
    this.historyLoading = true;
    this.historyError = false;
    this.agenticService.listRuns().subscribe({
      next: runs => {
        this.recentRuns = runs;
        this.historyLoading = false;
        this.lastUpdated = new Date();
        this.changeDetector.markForCheck();
      },
      error: () => {
        this.recentRuns = [];
        this.historyLoading = false;
        this.historyError = true;
        this.changeDetector.markForCheck();
      }
    });
  }

  startRun(): void {
    this.loading = true;
    this.errorMessage = '';
    this.noticeMessage = '';

    this.agenticService.startRun({
      goal: this.goal,
      scenario: { ...this.scenario },
      decision_context: this.decisionContext ?? undefined
    }).subscribe({
      next: run => {
        this.run = run;
        this.runDrawerOpen = true;
        this.historyError = false;
        this.detailLoading = false;
        this.detailError = '';
        this.overlayState.lock(this.overlayOwner);
        this.recentRuns = [run, ...this.recentRuns.filter(item => item.run_id !== run.run_id)];
        this.loading = false;
        this.noticeMessage = 'Proposal prepared and paused for human approval.';
        this.lastUpdated = new Date();
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.loading = false;
        this.errorMessage = error?.error?.detail || 'Unable to prepare the proposal.';
        this.changeDetector.markForCheck();
      }
    });
  }

  openRun(runId: string): void {
    this.errorMessage = '';
    this.detailError = '';
    this.run = null;
    this.runDrawerOpen = true;
    this.detailLoading = true;
    this.overlayState.lock(this.overlayOwner);
    this.agenticService.getRun(runId).subscribe({
      next: run => {
        this.run = run;
        this.approvalComment = '';
        this.detailLoading = false;
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.detailLoading = false;
        this.detailError = error?.error?.detail || 'Unable to load the selected agent trace.';
        this.changeDetector.markForCheck();
      }
    });
  }

  closeRun(): void {
    if (this.deciding) {
      return;
    }

    this.runDrawerOpen = false;
    this.detailLoading = false;
    this.detailError = '';
    this.run = null;
    this.approvalComment = '';
    this.overlayState.unlock(this.overlayOwner);
  }

  decide(decision: AgentApprovalDecision): void {
    if (!this.run || !this.approvalComment.trim()) {
      this.errorMessage = 'Add a human-review comment before deciding.';
      return;
    }

    this.deciding = true;
    this.errorMessage = '';

    this.agenticService.decideRun(
      this.run.run_id,
      decision,
      this.approvalComment.trim()
    ).subscribe({
      next: run => {
        this.run = run;
        this.recentRuns = this.recentRuns.map(item => item.run_id === run.run_id ? run : item);
        this.deciding = false;
        this.noticeMessage = decision === 'APPROVE'
          ? 'Approval recorded. No external action was executed.'
          : 'Rejection recorded. The proposal was cancelled.';
        this.lastUpdated = new Date();
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.deciding = false;
        this.errorMessage = error?.error?.detail || 'Unable to record the decision.';
        this.changeDetector.markForCheck();
      }
    });
  }

  statusClass(status: string): string {
    return status.toLowerCase().replaceAll('_', '-');
  }

  trackRun(_index: number, item: AgentRun): string {
    return item.run_id;
  }

  trackStep(_index: number, item: AgentRun['steps'][number]): string {
    return item.step_id;
  }

  trackSupplierResult(_index: number, item: NonNullable<AgentRun['recovery_evaluation']>['results'][number]): string {
    return item.supplier_id;
  }

  formatEvidenceValue(value: unknown): string {
    if (value === null || value === undefined || value === '') {
      return 'Not evidenced';
    }

    if (typeof value === 'object') {
      return JSON.stringify(value);
    }

    return String(value);
  }

  formatContextValue(value: unknown): string {
    if (value === null || value === undefined || value === '') {
      return 'Not recorded';
    }

    if (typeof value === 'object') {
      return JSON.stringify(value);
    }

    return String(value);
  }

  ngOnDestroy(): void {
    this.overlayState.unlock(this.overlayOwner);
  }
}
