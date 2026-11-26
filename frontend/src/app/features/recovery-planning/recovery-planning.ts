import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { AgentRunRequest, RecoveryEvaluationResponse } from '../../core/models/agentic.models';
import { RecoveryService } from '../../core/services/recovery';

@Component({
  selector: 'app-recovery-planning',
  imports: [CommonModule, FormsModule],
  templateUrl: './recovery-planning.html',
  styleUrl: './recovery-planning.scss',
})
export class RecoveryPlanning {
  private readonly recoveryService = inject(RecoveryService);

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

  evaluate(): void {
    this.loading = true;
    this.errorMessage = '';
    this.recoveryService.evaluate({ ...this.scenario }).subscribe({
      next: response => {
        this.evaluation = response;
        this.evaluatedAt = response.evaluated_at;
        this.loading = false;
      },
      error: error => {
        this.loading = false;
        this.errorMessage = error?.error?.detail ?? 'Recovery evaluation is unavailable.';
      }
    });
  }

  statusClass(value: string): string {
    return value.toLowerCase().replaceAll('_', '-');
  }

  referencesCount(mode: { constraints: Array<{ references: unknown[] }> }): number {
    return mode.constraints.reduce((total, constraint) => total + constraint.references.length, 0);
  }
}
