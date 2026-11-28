import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { forkJoin } from 'rxjs';

import {
  OperationalInventory,
  OperationalShipment,
  OperationalSupplier,
  OperationalSummary,
} from '../../core/models/operational.models';
import { OperationalService } from '../../core/services/operational';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';

@Component({
  selector: 'app-operational-supply-chain',
  standalone: true,
  imports: [CommonModule, OperatorBrief],
  templateUrl: './operational-supply-chain.html',
  styleUrl: './operational-supply-chain.scss',
})
export class OperationalSupplyChain {
  private readonly service = inject(OperationalService);
  private readonly changeDetector = inject(ChangeDetectorRef);

  summary: OperationalSummary | null = null;
  suppliers: OperationalSupplier[] = [];
  inventory: OperationalInventory[] = [];
  shipments: OperationalShipment[] = [];
  loading = false;
  errorMessage = '';
  lastUpdated: Date | null = null;

  get operatorState(): {
    state: 'loading' | 'ready' | 'attention' | 'unavailable';
    label: string;
    detail: string;
    nextAction: string;
    hint: string;
  } {
    if (this.loading && !this.summary) {
      return {
        state: 'loading',
        label: 'Loading operational model',
        detail: 'Reading the local supplier, inventory, shipment, production, and risk records.',
        nextAction: 'Wait for the model snapshot',
        hint: 'The page will show freshness and validation status before data is used for decisions.',
      };
    }

    if (this.errorMessage && !this.summary) {
      return {
        state: 'unavailable',
        label: 'Operational model unavailable',
        detail: this.errorMessage,
        nextAction: 'Resolve the data or API issue',
        hint: 'Do not treat an unavailable model as an empty supply chain.',
      };
    }

    if (!this.summary) {
      return {
        state: 'attention',
        label: 'No operational snapshot',
        detail: 'No operational dataset has been loaded yet.',
        nextAction: 'Refresh the operational model',
        hint: 'A valid snapshot is required before exposure or recovery decisions.',
      };
    }

    if (this.summary.validation.status === 'INVALID') {
      return {
        state: 'unavailable',
        label: 'Validation failed',
        detail: `${this.summary.validation.errors.length} operational data error(s) must be resolved.`,
        nextAction: 'Correct the source dataset',
        hint: 'Broken references and duplicate IDs are not silently repaired.',
      };
    }

    const attention = this.summary.source.freshness_status !== 'FRESH'
      || this.summary.inventory.low_stock_positions > 0
      || this.summary.shipments.delayed > 0;

    return {
      state: attention ? 'attention' : 'ready',
      label: attention ? 'Operational attention' : 'Operational model ready',
      detail: `${this.summary.counts['suppliers'] ?? 0} suppliers · ${this.summary.inventory.positions} inventory positions · ${this.summary.shipments.total} shipments tracked.`,
      nextAction: attention ? 'Review freshness and exposed constraints' : 'Use the model in risk assessment',
      hint: this.summary.source.freshness_status === 'STALE'
        ? 'This local sample is stale; it is useful for workflow verification, not live business decisions.'
        : 'Operational facts remain separate from external signals and deterministic decisions.',
    };
  }

  constructor() {
    this.load();
  }

  load(refresh = false): void {
    this.loading = true;
    this.errorMessage = '';

    forkJoin({
      summary: this.service.summary(refresh),
      suppliers: this.service.suppliers(),
      inventory: this.service.inventory(),
      shipments: this.service.shipments(),
    }).subscribe({
      next: response => {
        this.summary = response.summary;
        this.suppliers = response.suppliers.suppliers;
        this.inventory = response.inventory.inventory;
        this.shipments = response.shipments.shipments;
        this.loading = false;
        this.lastUpdated = new Date();
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.loading = false;
        this.errorMessage = error?.error?.detail ?? 'Unable to load the operational supply-chain model.';
        this.changeDetector.markForCheck();
      },
    });
  }

  statusClass(value: string | undefined): string {
    return (value ?? 'unknown').toLowerCase().replaceAll('_', '-');
  }

}
