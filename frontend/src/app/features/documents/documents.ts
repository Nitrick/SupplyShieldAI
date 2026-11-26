import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';

import {
  DocumentSearchResult,
  DocumentSummary,
  IndexReconciliationResponse
} from '../../core/models/document.models';
import { DocumentsService } from '../../core/services/documents';

@Component({
  selector: 'app-documents',
  imports: [CommonModule, FormsModule],
  templateUrl: './documents.html',
  styleUrl: './documents.scss',
})
export class Documents {
  private readonly documentsService = inject(DocumentsService);

  documents: DocumentSummary[] = [];
  searchResults: DocumentSearchResult[] = [];
  reconciliation: IndexReconciliationResponse | null = null;
  searchQuery = '';
  selectedFile: File | null = null;
  loading = false;
  searching = false;
  actionDocumentId = '';
  errorMessage = '';
  noticeMessage = '';

  constructor() {
    this.loadDocuments();
  }

  loadDocuments(): void {
    this.loading = true;
    this.errorMessage = '';
    this.documentsService.list().subscribe({
      next: response => {
        this.documents = response.documents;
        this.loading = false;
      },
      error: error => {
        this.loading = false;
        this.errorMessage = this.detail(error, 'Unable to load the knowledge base.');
      }
    });
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile = input.files?.[0] ?? null;
  }

  upload(): void {
    if (!this.selectedFile) {
      this.errorMessage = 'Choose a PDF, DOCX, TXT, or Markdown file first.';
      return;
    }

    this.actionDocumentId = 'upload';
    this.errorMessage = '';
    this.documentsService.upload(this.selectedFile).subscribe({
      next: response => {
        this.noticeMessage = response.message;
        this.selectedFile = null;
        this.actionDocumentId = '';
        this.loadDocuments();
      },
      error: error => {
        this.actionDocumentId = '';
        this.errorMessage = this.detail(error, 'Upload failed.');
      }
    });
  }

  search(): void {
    if (!this.searchQuery.trim()) {
      this.searchResults = [];
      return;
    }

    this.searching = true;
    this.errorMessage = '';
    this.documentsService.search(this.searchQuery.trim()).subscribe({
      next: response => {
        this.searchResults = response.results;
        this.searching = false;
      },
      error: error => {
        this.searching = false;
        this.errorMessage = this.detail(error, 'Search failed. Confirm that at least one document is indexed.');
      }
    });
  }

  process(document: DocumentSummary, action: 'chunk' | 'index'): void {
    this.actionDocumentId = document.document_id;
    this.errorMessage = '';
    const request = action === 'chunk'
      ? this.documentsService.chunk(document.document_id)
      : this.documentsService.index(document.document_id);

    request.subscribe({
      next: () => {
        this.noticeMessage = action === 'chunk'
          ? `${document.filename} was chunked. Index it when ready.`
          : `${document.filename} is indexed and available for evidence retrieval.`;
        this.actionDocumentId = '';
        this.loadDocuments();
      },
      error: error => {
        this.actionDocumentId = '';
        this.errorMessage = this.detail(error, `Unable to ${action} the document.`);
      }
    });
  }

  inspectIndex(document: DocumentSummary): void {
    this.actionDocumentId = document.document_id;
    this.documentsService.reconcile(document.document_id).subscribe({
      next: report => {
        this.reconciliation = report;
        this.actionDocumentId = '';
      },
      error: error => {
        this.actionDocumentId = '';
        this.errorMessage = this.detail(error, 'Unable to inspect index consistency.');
      }
    });
  }

  formatBytes(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  private detail(error: { error?: { detail?: string } }, fallback: string): string {
    return error?.error?.detail ?? fallback;
  }
}
