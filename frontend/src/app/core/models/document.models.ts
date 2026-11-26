export interface DocumentSummary {
  document_id: string;
  filename: string;
  file_type: string;
  content_type: string | null;
  file_size: number;
  page_count: number | null;
  extraction_status: string;
  index_status: string;
  created_at: string;
}

export interface DocumentListResponse {
  documentCount: number;
  documents: DocumentSummary[];
}

export interface DocumentSearchResult {
  chunk_id: string;
  document_id: string;
  filename: string;
  chunk_index: number;
  page_number: number | null;
  content: string;
  distance: number | null;
  similarity: number | null;
}

export interface DocumentSearchResponse {
  query: string;
  result_count: number;
  results: DocumentSearchResult[];
}

export interface DocumentActionResponse {
  document_id: string;
  filename?: string;
  index_status?: string;
  indexed_chunks?: number;
  chunkCount?: number;
}

export interface IndexReconciliationResponse {
  document_id: string;
  filename?: string;
  index_status: string;
  status: 'CONSISTENT' | 'DRIFT_DETECTED';
  sqlite_chunk_count: number;
  vector_chunk_count: number;
  missing_vector_ids: string[];
  orphan_vector_ids: string[];
}
