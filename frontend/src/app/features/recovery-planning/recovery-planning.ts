import { CommonModule, Location } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';

import {
  AgentRunRequest,
  RecoveryEvaluationResponse,
  SupplierRecoveryResult
} from '../../core/models/agentic.models';
import { RecoveryService } from '../../core/services/recovery';
import { OverlayStateService } from '../../core/services/overlay-state';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';

@Component({
  selector: 'app-recovery-planning',
  imports: [CommonModule, FormsModule, RouterLink, OperatorBrief],
  templateUrl: './recovery-planning.html',
  styleUrl: './recovery-planning.scss',
})
export class RecoveryPlanning implements OnDestroy {
  private readonly recoveryService = inject(RecoveryService);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly overlayState = inject(OverlayStateService);
  private readonly overlayOwner = 'recovery-planning';

  scenario: AgentRunRequest['scenario'] = {
    material_name: 'Industrial Steel',
    requested_quantity: 150,
    unit: 'kg',
    destination_region: 'India',
    required_by_days: 6
  };
  evaluation: RecoveryEvaluationResponse | null = null;
  loading = false;
  errorMessage = '';
  evaluatedAt = '';
  selectedSupplier: SupplierRecoveryResult | null = null;
  supplierDrawerOpen = false;
  riskContext: AgentRunRequest['decision_context'] | null = null;

  get operatorState(): {
    state: 'loading' | 'ready' | 'attention' | 'unavailable';
    label: string;
    detail: string;
    nextAction: string;
    hint: string;
  } {
    if (this.loading) {
      return {
        state: 'loading',
        label: 'Evaluating',
        detail: 'The API is applying deterministic policy checks to indexed supplier evidence.',
        nextAction: 'Keep this page open',
        hint: 'The result will appear when the backend finishes and no external action is executed.'
      };
    }

    if (this.errorMessage) {
      return {
        state: 'unavailable',
        label: 'Evaluation blocked',
        detail: this.errorMessage,
        nextAction: 'Resolve the evidence or API issue',
        hint: 'Confirm that supplier sources are indexed before retrying the evaluation.'
      };
    }

    if (!this.evaluation) {
      return {
        state: 'ready',
        label: 'Ready',
        detail: 'A recovery scenario is prepared but has not been evaluated yet.',
        nextAction: 'Evaluate recovery options',
        hint: 'The evaluation compares explicit constraints against indexed supplier evidence.'
      };
    }

    const coverageWarnings = this.evaluation.evidence_coverage?.warnings ?? [];

    return {
      state: coverageWarnings.length ? 'attention' : 'ready',
      label: coverageWarnings.length ? 'Coverage attention' : 'Evidence checked',
      detail: `${this.evaluation.suppliers_evaluated} supplier${this.evaluation.suppliers_evaluated === 1 ? '' : 's'} evaluated against the current scenario.`,
      nextAction: this.evaluation.results.length ? 'Inspect a supplier decision' : 'Review evidence coverage',
      hint: coverageWarnings.length
        ? 'Coverage warnings must be resolved before treating a recovery option as dependable.'
        : 'Open a supplier result to see the standard and expedited constraint evidence.',
    };
  }

  evaluate(): void {
    this.loading = true;
    this.errorMessage = '';
    this.recoveryService.evaluate({ ...this.scenario }).subscribe({
      next: response => {
        this.evaluation = response;
        this.evaluatedAt = response.evaluated_at;
        this.loading = false;
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.loading = false;
        this.errorMessage = error?.error?.detail ?? 'Recovery evaluation is unavailable.';
        this.changeDetector.markForCheck();
      }
    });
  }

  openInAgenticControlCentre(): void {
    void this.router.navigate(['/agentic-control-centre'], {
      state: {
        recoveryScenario: { ...this.scenario },
        decisionContext: this.riskContext ? { ...this.riskContext } : undefined
      }
    });
  }

  statusClass(value: string): string {
    return value.toLowerCase().replaceAll('_', '-');
  }

  referencesCount(mode: { constraints: Array<{ references: unknown[] }> }): number {
    return mode.constraints.reduce((total, constraint) => total + constraint.references.length, 0);
  }

  openSupplier(supplier: SupplierRecoveryResult): void {
    this.selectedSupplier = supplier;
    this.supplierDrawerOpen = true;
    this.overlayState.lock(this.overlayOwner);
  }

  closeSupplier(): void {
    this.supplierDrawerOpen = false;
    this.selectedSupplier = null;
    this.overlayState.unlock(this.overlayOwner);
  }

  trackSupplier(_index: number, supplier: SupplierRecoveryResult): string {
    return supplier.supplier_id;
  }

  ngOnDestroy(): void {
    this.overlayState.unlock(this.overlayOwner);
  }

  constructor() {
    const state = this.location.getState() as {
      riskContext?: AgentRunRequest['decision_context'];
    };

    this.riskContext = state?.riskContext ?? null;
  }
}
