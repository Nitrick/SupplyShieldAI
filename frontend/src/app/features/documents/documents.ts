import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';

import {
  DocumentSearchResult,
  DocumentSummary,
  IndexReconciliationResponse
} from '../../core/models/document.models';
import { DocumentsService } from '../../core/services/documents';
import { OverlayStateService } from '../../core/services/overlay-state';
import { OperatorBrief } from '../../shared/operator-brief/operator-brief';

@Component({
  selector: 'app-documents',
  imports: [CommonModule, FormsModule, OperatorBrief],
  templateUrl: './documents.html',
  styleUrl: './documents.scss',
})
export class Documents implements OnDestroy {
  private readonly documentsService = inject(DocumentsService);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly overlayState = inject(OverlayStateService);
  private readonly overlayOwner = 'knowledge-documents';

  documents: DocumentSummary[] = [];
  searchResults: DocumentSearchResult[] = [];
  reconciliation: IndexReconciliationResponse | null = null;
  selectedDocument: DocumentSummary | null = null;
  searchQuery = '';
  selectedFile: File | null = null;
  loading = true;
  loadError = '';
  lastUpdated: Date | null = null;
  searching = false;
  actionDocumentId = '';
  actionType: 'upload' | 'chunk' | 'index' | 'inspect' | '' = '';
  toastMessage = '';
  toastKind: 'success' | 'error' | 'info' = 'success';
  reconciliationLoading = false;
  reconciliationError = '';
  reconciliationDrawerOpen = false;
  private toastTimer: ReturnType<typeof setTimeout> | undefined;

  constructor() {
    this.loadDocuments();
  }

  loadDocuments(): void {
    this.loading = true;
    this.loadError = '';
    this.documentsService.list().subscribe({
      next: response => {
        this.documents = response.documents;
        this.loading = false;
        this.lastUpdated = new Date();
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.loading = false;
        this.loadError = this.detail(error, 'Unable to load the knowledge base.');
        this.showToast(this.loadError, 'error');
        this.changeDetector.markForCheck();
      }
    });
  }

  get indexedCount(): number {
    return this.documents.filter(document => document.index_status === 'INDEXED').length;
  }

  get pendingCount(): number {
    return this.documents.filter(document => document.index_status !== 'INDEXED').length;
  }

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
        detail: 'Reading the source register and index state from the live RAG API.',
        nextAction: 'Wait for the register to load',
        hint: 'Document actions stay disabled until the current source state is known.',
        actionLabel: '',
        actionRoute: null
      };
    }

    if (this.loadError && !this.documents.length) {
      return {
        state: 'unavailable',
        label: 'Unavailable',
        detail: 'The knowledge-base register could not be loaded from the API.',
        nextAction: 'Retry the source register',
        hint: 'Do not infer that the database is empty until the request succeeds.',
        actionLabel: '',
        actionRoute: null
      };
    }

    if (!this.documents.length) {
      return {
        state: 'attention',
        label: 'Setup required',
        detail: 'No supplier evidence source is registered yet.',
        nextAction: 'Upload the first supplier document',
        hint: 'After upload, Chunk creates authoritative text segments and Index creates retrieval vectors.',
        actionLabel: '',
        actionRoute: null
      };
    }

    if (this.pendingCount > 0) {
      return {
        state: 'attention',
        label: 'Index attention',
        detail: `${this.indexedCount} indexed source${this.indexedCount === 1 ? '' : 's'} · ${this.pendingCount} source${this.pendingCount === 1 ? '' : 's'} still need lifecycle action.`,
        nextAction: 'Chunk and index pending sources',
        hint: 'Inspect each source after indexing to confirm SQLite chunks and ChromaDB vectors agree.',
        actionLabel: 'Open supplier readiness',
        actionRoute: '/supplier-intelligence'
      };
    }

    return {
      state: 'ready',
      label: 'Retrieval ready',
      detail: `${this.indexedCount} indexed source${this.indexedCount === 1 ? '' : 's'} are available to supplier intelligence and recovery evaluation.`,
      nextAction: 'Search or inspect evidence',
      hint: 'Use retrieval search for a phrase, or inspect a source to validate its index consistency.',
      actionLabel: 'Open supplier readiness',
      actionRoute: '/supplier-intelligence'
    };
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile = input.files?.[0] ?? null;
  }

  upload(): void {
    if (!this.selectedFile) {
      this.showToast('Choose a PDF, DOCX, TXT, or Markdown file first.', 'error');
      return;
    }

    this.actionDocumentId = 'upload';
    this.actionType = 'upload';
    this.showToast(`Uploading ${this.selectedFile.name}…`, 'info', 7000);
    this.documentsService.upload(this.selectedFile).subscribe({
      next: response => {
        this.showToast(response.message, 'success');
        this.selectedFile = null;
        this.actionDocumentId = '';
        this.actionType = '';
        this.loadDocuments();
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.actionDocumentId = '';
        this.actionType = '';
        this.showToast(this.detail(error, 'Upload failed.'), 'error');
        this.changeDetector.markForCheck();
      }
    });
  }

  search(): void {
    if (!this.searchQuery.trim()) {
      this.searchResults = [];
      this.showToast('Enter a search phrase to query indexed evidence.', 'info');
      return;
    }

    this.searching = true;
    this.showToast(`Searching indexed evidence for “${this.searchQuery.trim()}”…`, 'info', 7000);
    this.documentsService.search(this.searchQuery.trim()).subscribe({
      next: response => {
        this.searchResults = response.results;
        this.searching = false;
        this.showToast(
          response.result_count
            ? `${response.result_count} evidence chunk${response.result_count === 1 ? '' : 's'} found.`
            : 'No matching indexed evidence was returned.',
          response.result_count ? 'success' : 'info'
        );
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.searching = false;
        this.showToast(this.detail(error, 'Search failed. Confirm that at least one document is indexed.'), 'error');
        this.changeDetector.markForCheck();
      }
    });
  }

  process(document: DocumentSummary, action: 'chunk' | 'index'): void {
    this.actionDocumentId = document.document_id;
    this.actionType = action;
    this.showToast(
      action === 'chunk'
        ? `Chunking ${document.filename} into authoritative text segments…`
        : `Indexing ${document.filename}: generating embeddings and synchronizing ChromaDB…`,
      'info',
      10000
    );
    const request = action === 'chunk'
      ? this.documentsService.chunk(document.document_id)
      : this.documentsService.index(document.document_id);

    request.subscribe({
      next: () => {
        this.showToast(
          action === 'chunk'
            ? `${document.filename} was chunked. Run Index when you are ready to create embeddings.`
            : `${document.filename} is indexed and available for evidence retrieval.`,
          'success',
          7000
        );
        this.actionDocumentId = '';
        this.actionType = '';
        this.loadDocuments();
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.actionDocumentId = '';
        this.actionType = '';
        this.showToast(this.detail(error, `Unable to ${action} the document.`), 'error');
        this.changeDetector.markForCheck();
      }
    });
  }

  inspectIndex(document: DocumentSummary): void {
    this.selectedDocument = document;
    this.actionDocumentId = document.document_id;
    this.reconciliation = null;
    this.reconciliationError = '';
    this.reconciliationLoading = true;
    this.reconciliationDrawerOpen = true;
    this.actionType = 'inspect';
    this.overlayState.lock(this.overlayOwner);
    this.showToast(`Loading the index report for ${document.filename}…`, 'info', 7000);
    this.documentsService.reconcile(document.document_id).subscribe({
      next: report => {
        this.reconciliation = report;
        this.reconciliationLoading = false;
        this.actionDocumentId = '';
        this.actionType = '';
        this.changeDetector.markForCheck();
      },
      error: error => {
        this.reconciliationLoading = false;
        this.reconciliationError = this.detail(error, 'Unable to inspect index consistency.');
        this.actionDocumentId = '';
        this.actionType = '';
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
    if (this.actionType === 'inspect') {
      this.actionDocumentId = '';
      this.actionType = '';
    }
    this.overlayState.unlock(this.overlayOwner);
  }

  ngOnDestroy(): void {
    if (this.toastTimer) {
      clearTimeout(this.toastTimer);
    }
    this.overlayState.unlock(this.overlayOwner);
  }

  dismissToast(): void {
    this.toastMessage = '';
    if (this.toastTimer) {
      clearTimeout(this.toastTimer);
      this.toastTimer = undefined;
    }
    this.changeDetector.markForCheck();
  }

  formatBytes(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  private detail(error: { error?: { detail?: string } }, fallback: string): string {
    return error?.error?.detail ?? fallback;
  }

  private showToast(message: string, kind: 'success' | 'error' | 'info', duration = 4800): void {
    if (this.toastTimer) {
      clearTimeout(this.toastTimer);
    }
    this.toastMessage = message;
    this.toastKind = kind;
    this.changeDetector.markForCheck();
    this.toastTimer = setTimeout(() => {
      this.toastMessage = '';
      this.toastTimer = undefined;
      this.changeDetector.markForCheck();
    }, duration);
  }
}
