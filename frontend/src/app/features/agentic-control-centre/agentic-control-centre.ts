import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';

import {
  AgentApprovalDecision,
  AgentRun,
  AgentRunRequest
} from '../../core/models/agentic.models';
import { AgenticService } from '../../core/services/agentic';

@Component({
  selector: 'app-agentic-control-centre',
  imports: [CommonModule, FormsModule],
  templateUrl: './agentic-control-centre.html',
  styleUrl: './agentic-control-centre.scss'
})
export class AgenticControlCentre {
  private readonly agenticService = inject(AgenticService);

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
  deciding = false;
  errorMessage = '';
  noticeMessage = '';

  constructor() {
    this.loadRecentRuns();
  }

  loadRecentRuns(): void {
    this.agenticService.listRuns().subscribe({
      next: runs => {
        this.recentRuns = runs;
      },
      error: () => {
        this.recentRuns = [];
      }
    });
  }

  startRun(): void {
    this.loading = true;
    this.errorMessage = '';
    this.noticeMessage = '';

    this.agenticService.startRun({
      goal: this.goal,
      scenario: { ...this.scenario }
    }).subscribe({
      next: run => {
        this.run = run;
        this.recentRuns = [run, ...this.recentRuns.filter(item => item.run_id !== run.run_id)];
        this.loading = false;
        this.noticeMessage = 'Proposal prepared and paused for human approval.';
      },
      error: error => {
        this.loading = false;
        this.errorMessage = error?.error?.detail || 'Unable to prepare the proposal.';
      }
    });
  }

  openRun(runId: string): void {
    this.errorMessage = '';
    this.agenticService.getRun(runId).subscribe({
      next: run => {
        this.run = run;
        this.approvalComment = '';
      },
      error: () => {
        this.errorMessage = 'Unable to load the selected agent trace.';
      }
    });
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
      },
      error: error => {
        this.deciding = false;
        this.errorMessage = error?.error?.detail || 'Unable to record the decision.';
      }
    });
  }

  statusClass(status: string): string {
    return status.toLowerCase().replaceAll('_', '-');
  }
}
