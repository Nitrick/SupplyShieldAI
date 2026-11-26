import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, inject } from '@angular/core';

import { DocumentSummary, IndexReconciliationResponse } from '../../core/models/document.models';
import { DocumentsService } from '../../core/services/documents';
import { OverlayStateService } from '../../core/services/overlay-state';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';

@Component({
  selector: 'app-supplier-intelligence',
  imports: [CommonModule, OperatorBrief],
  templateUrl: './supplier-intelligence.html',
  styleUrl: './supplier-intelligence.scss',
})
export class SupplierIntelligence implements OnDestroy {
  private readonly documentsService = inject(DocumentsService);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly overlayState = inject(OverlayStateService);
  private readonly overlayOwner = 'supplier-intelligence';

  documents: DocumentSummary[] = [];
  reconciliation: IndexReconciliationResponse | null = null;
  loading = false;
  errorMessage = '';
  lastUpdated: Date | null = null;
  selectedDocument: DocumentSummary | null = null;
  reconciliationLoading = false;
  reconciliationError = '';
  reconciliationDrawerOpen = false;

  get operatorState(): {
    state: 'loading' | 'ready' | 'attention' | 'unavailable';
    label: string;
    detail: string;
    nextAction: string;
    hint: string;
    actionLabel?: string;
    actionRoute?: string | null;
  } {
    if (this.loading && !this.lastUpdated) {
      return {
        state: 'loading',
        label: 'Refreshing',
        detail: 'Reading registered supplier sources and their index readiness from the live RAG API.',
        nextAction: 'Wait for source health to load',
        hint: 'This page shows evidence readiness; it does not create or repair an index.',
        actionLabel: '',
        actionRoute: null
      };
    }

    if (this.errorMessage && !this.documents.length) {
      return {
        state: 'unavailable',
        label: 'Unavailable',
        detail: this.errorMessage,
        nextAction: 'Retry source health',
        hint: 'Do not treat a failed request as zero supplier evidence.',
        actionLabel: '',
        actionRoute: null
      };
    }

    if (!this.documents.length) {
      return {
        state: 'attention',
        label: 'No supplier sources',
        detail: 'No registered document is currently available to deterministic recovery evaluation.',
        nextAction: 'Add sources in Knowledge & Documents',
        hint: 'Upload, chunk, index, and inspect a document before relying on recovery results.',
        actionLabel: 'Open knowledge base',
        actionRoute: '/documents'
      };
    }

    return {
      state: this.pendingCount > 0 ? 'attention' : 'ready',
      label: this.pendingCount > 0 ? 'Index attention' : 'Evidence ready',
      detail: `${this.indexedCount} indexed source${this.indexedCount === 1 ? '' : 's'} · ${this.pendingCount} source${this.pendingCount === 1 ? '' : 's'} need${this.pendingCount === 1 ? 's' : ''} attention.`,
      nextAction: this.pendingCount > 0 ? 'Resolve pending source indexes' : 'Inspect source consistency',
      hint: 'A source is ready only when its persisted chunks and vector records are consistent.',
      actionLabel: this.pendingCount > 0 ? 'Resolve in knowledge base' : 'Open recovery planning',
      actionRoute: this.pendingCount > 0 ? '/documents' : '/recovery-planning'
    };
  }

  constructor() {
    this.loadDocuments();
  }

  loadDocuments(): void {
    this.loading = true;
    this.documentsService.list().subscribe({
      next: response => {
        this.documents = response.documents;
        this.loading = false;
        this.errorMessage = '';
        this.lastUpdated = new Date();
        this.changeDetector.markForCheck();
      },
      error: () => {
        this.loading = false;
        this.errorMessage = 'Unable to load supplier evidence sources.';
        this.changeDetector.markForCheck();
      }
    });
  }

  inspect(document: DocumentSummary): void {
    this.selectedDocument = document;
    this.reconciliation = null;
    this.reconciliationError = '';
    this.reconciliationLoading = true;
    this.reconciliationDrawerOpen = true;
    this.overlayState.lock(this.overlayOwner);
    this.documentsService.reconcile(document.document_id).subscribe({
      next: report => {
        this.reconciliation = report;
        this.reconciliationLoading = false;
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.reconciliationLoading = false;
        this.reconciliationError = error?.error?.detail || 'Unable to reconcile the selected source.';
        this.changeDetector.markForCheck();
      }
    });
  }

  closeReconciliation(): void {
    this.reconciliationDrawerOpen = false;
    this.selectedDocument = null;
    this.reconciliation = null;
    this.reconciliationError = '';
    this.reconciliationLoading = false;
    this.overlayState.unlock(this.overlayOwner);
  }

  get indexedCount(): number {
    return this.documents.filter(document => document.index_status === 'INDEXED').length;
  }

  get pendingCount(): number {
    return this.documents.filter(document => document.index_status !== 'INDEXED').length;
  }

  ngOnDestroy(): void {
    this.overlayState.unlock(this.overlayOwner);
  }
}
