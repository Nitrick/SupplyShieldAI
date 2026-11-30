import { CommonModule, Location } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import {
  AgentApprovalDecision,
  AgentDecisionCase,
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
  deletePending = false;
  deleting = false;
  scenarioPrefilled = false;
  decisionContext: AgentRunRequest['decision_context'] | null = null;
  lastUpdated: Date | string | null = null;

  get canDecide(): boolean {
    return this.auth.hasRole('ADMIN', 'DOMAIN_EXPERT');
  }

  get canDelete(): boolean {
    return this.auth.hasRole('ADMIN');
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
        this.deletePending = false;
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
    this.deletePending = false;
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
    if (this.deciding || this.deleting) {
      return;
    }

    this.runDrawerOpen = false;
    this.detailLoading = false;
    this.detailError = '';
    this.run = null;
    this.deletePending = false;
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

  requestDelete(): void {
    if (!this.run || !this.canDelete || this.deleting) {
      return;
    }

    this.errorMessage = '';
    this.deletePending = true;
  }

  cancelDelete(): void {
    if (!this.deleting) {
      this.deletePending = false;
    }
  }

  removeRun(): void {
    if (!this.run || !this.canDelete || this.deleting) {
      return;
    }

    const runId = this.run.run_id;
    this.deleting = true;
    this.errorMessage = '';

    this.agenticService.deleteRun(runId).subscribe({
      next: () => {
        this.recentRuns = this.recentRuns.filter(item => item.run_id !== runId);
        this.deleting = false;
        this.deletePending = false;
        this.runDrawerOpen = false;
        this.run = null;
        this.approvalComment = '';
        this.overlayState.unlock(this.overlayOwner);
        this.noticeMessage = 'Proposal removed from Agentic trace history. Source evidence was not deleted.';
        this.lastUpdated = new Date();
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.deleting = false;
        this.deletePending = false;
        this.errorMessage = error?.error?.detail || 'Unable to remove the selected proposal.';
        this.changeDetector.markForCheck();
      }
    });
  }

  decisionCaseSources(decisionCase: AgentDecisionCase): Array<{
    label: string;
    status: string;
    detail: string;
    linked: boolean;
  }> {
    const supplierStatus = decisionCase.supplier_evidence_status.toUpperCase();
    const supplierLinked = supplierStatus === 'AVAILABLE';

    return [
      {
        label: 'GDELT intelligence',
        status: decisionCase.intelligence_linked ? 'LINKED' : 'UNLINKED',
        detail: decisionCase.intelligence_linked
          ? 'A validated incident is persisted and carried into this trace.'
          : 'No validated GDELT incident was supplied from Global Intelligence.',
        linked: decisionCase.intelligence_linked,
      },
      {
        label: 'Operational assessment',
        status: decisionCase.operational_assessment_linked ? 'LINKED' : 'UNLINKED',
        detail: decisionCase.operational_assessment_linked
          ? 'Risk Management has persisted the incident-to-asset assessment.'
          : 'No persisted incident-to-operations assessment is attached.',
        linked: decisionCase.operational_assessment_linked,
      },
      {
        label: 'Supplier evidence (RAG)',
        status: supplierStatus,
        detail: supplierLinked
          ? `${decisionCase.supplier_documents_identified} supplier document(s) supported the deterministic evaluation.`
          : 'Indexed supplier evidence is missing, incomplete, or still needs review.',
        linked: supplierLinked,
      },
    ];
  }

  decisionCaseStatus(run: AgentRun): string {
    return run.decision_case?.status ?? 'REVIEW_REQUIRED';
  }

  canApprove(run: AgentRun): boolean {
    return Boolean(
      this.canDecide
      && run.status === 'WAITING_FOR_APPROVAL'
      && (!run.decision_case || run.decision_case.status === 'READY_FOR_HUMAN_REVIEW')
    );
  }

  approvalHeading(run: AgentRun): string {
    const status = this.decisionCaseStatus(run);
    if (status === 'READY_FOR_HUMAN_REVIEW') {
      return 'HUMAN REVIEW REQUIRED';
    }
    if (status === 'BLOCKED' || status === 'UNLINKED') {
      return 'ACTION REQUIRED BEFORE APPROVAL';
    }
    return 'UPSTREAM REVIEW REQUIRED';
  }

  approvalExplanation(run: AgentRun): string {
    const status = this.decisionCaseStatus(run);
    if (status === 'READY_FOR_HUMAN_REVIEW') {
      return 'Review the linked intelligence, operational assessment, supplier constraints, and source references. Your comment records why the business decision was made; no external action is executed.';
    }
    if (status === 'BLOCKED') {
      return 'Approval is disabled because required evidence is missing or has coverage warnings. You may reject the proposal or remove this trace, then correct the source data and prepare a new case.';
    }
    if (status === 'UNLINKED') {
      return 'This is a supplier-evidence-only trace. Start from a validated Global Intelligence incident and Risk Management assessment before treating it as a combined business decision.';
    }
    return 'The proposal is waiting for the upstream incident and operational review to be confirmed before approval is available.';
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
