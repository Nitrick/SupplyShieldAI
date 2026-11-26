import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';

import { DocumentSummary, IndexReconciliationResponse } from '../../core/models/document.models';
import { DocumentsService } from '../../core/services/documents';

@Component({
  selector: 'app-supplier-intelligence',
  imports: [CommonModule],
  templateUrl: './supplier-intelligence.html',
  styleUrl: './supplier-intelligence.scss',
})
export class SupplierIntelligence {
  private readonly documentsService = inject(DocumentsService);

  documents: DocumentSummary[] = [];
  reconciliation: IndexReconciliationResponse | null = null;
  loading = false;
  errorMessage = '';

  constructor() {
    this.loadDocuments();
  }

  loadDocuments(): void {
    this.loading = true;
    this.documentsService.list().subscribe({
      next: response => {
        this.documents = response.documents;
        this.loading = false;
      },
      error: () => {
        this.loading = false;
        this.errorMessage = 'Unable to load supplier evidence sources.';
      }
    });
  }

  inspect(document: DocumentSummary): void {
    this.documentsService.reconcile(document.document_id).subscribe({
      next: report => this.reconciliation = report,
      error: () => this.errorMessage = 'Unable to reconcile the selected source.'
    });
  }

  get indexedCount(): number {
    return this.documents.filter(document => document.index_status === 'INDEXED').length;
  }

  get pendingCount(): number {
    return this.documents.filter(document => document.index_status !== 'INDEXED').length;
  }
}
