
export interface PaginatedResponse<T> {
  total: number;
  total_returned: number;
  limit: number;
  offset: number;
}

export interface GdeltEvent {
  event_id: string;
  event_date: string;
  date_added: string;
  event_code: string;
  base_code: string;
  root_code: string;
  quad_class: string;
  goldstein_scale: number;
  avg_tone: number;
  actor1_name: string | null;
  actor1_country: string | null;
  actor2_name: string | null;
  actor2_country: string | null;
  action_location: string | null;
  action_country: string | null;
  latitude: number | null;
  longitude: number | null;
  num_mentions: number;
  num_sources: number;
  num_articles: number;
  source_url: string | null;
  dataset_date: string;
  category: string;
  classification: 'POTENTIAL_SIGNAL' | 'NEEDS_REVIEW' | 'IRRELEVANT';
  classification_reason: string;
  classification_rule_version: string;
}

export interface GdeltEventResponse extends PaginatedResponse<GdeltEvent> {
  events: GdeltEvent[];
}

export interface GdeltArticle {
  article_id: number;
  canonical_url: string;
  source_domain: string;
  total_events: number;
  potential_signal_count: number;
  needs_review_count: number;
  irrelevant_count: number;
  earliest_event_date: string;
  latest_event_date: string;
  event_codes: string[];
  action_countries: string[];
  classifications: string[];
  rule_versions: string[];
}

export interface GdeltArticleResponse extends PaginatedResponse<GdeltArticle> {
  classification_filter: string | null;
  articles: GdeltArticle[];
}

export type ArticleRelevanceStatus =
  | 'POTENTIAL_RELEVANCE'
  | 'INSUFFICIENT_EVIDENCE'
  | 'NOT_SUPPLY_CHAIN_RELEVANT';

export interface ArticleRelevance {
  article_id: number;
  canonical_url: string;
  source_domain: string;
  relevance_status: ArticleRelevanceStatus;
  reason: string;
  supporting_event_count: number;
  insufficient_event_count: number;
  out_of_scope_event_count: number;
  evidence_basis: string;
  rule_version: string;
  assessed_at: string;
}

export interface ArticleRelevanceResponse
  extends PaginatedResponse<ArticleRelevance> {
  status_filter: ArticleRelevanceStatus | null;
  articles: ArticleRelevance[];
}

export interface IncidentSummary {
  total_incidents: number;
  article_links: number;
  evidence_records: number;
  by_type: Record<string, number>;
}

export interface GdeltIncident {
  incident_id: string;
  incident_type: string;
  title: string;
  description: string | null;
  event_country: string | null;
  event_location: string | null;
  event_start_date: string | null;
  event_end_date: string | null;
  affected_entities: string[];
  commodities: string[];
  operational_impact: string | null;
  evidence_status: string;
  extraction_method: string;
  extraction_version: string;
  created_at: string;
  updated_at: string;
}

export interface GdeltIncidentDetail extends GdeltIncident {
  source_articles: Array<{
    article_id: number;
    relationship_type: string;
    linked_at: string;
  }>;
  evidence: Array<{
    evidence_id: string;
    article_id: number;
    evidence_type: string;
    evidence_text: string;
    start_offset: number | null;
    end_offset: number | null;
    created_at: string;
  }>;
}

export interface IncidentListResponse {
  total: number;
  limit: number;
  offset: number;
  incidents: GdeltIncident[];
}

export interface GdeltPipelineSummarySection {
  [key: string]: unknown;
}

export interface GdeltPipelineSummary {
  database?: GdeltPipelineSummarySection;
  classification?: GdeltPipelineSummarySection;
  articles?: GdeltPipelineSummarySection;
  relevance?: GdeltPipelineSummarySection;
  article_content?: GdeltPipelineSummarySection;
  content_quality?: GdeltPipelineSummarySection;
  context?: GdeltPipelineSummarySection;
  incident_candidates?: GdeltPipelineSummarySection;
  incidents?: IncidentSummary & GdeltPipelineSummarySection;
  pipeline_versions?: Record<string, string>;
}

export interface GdeltPipelineActionResult {
  [key: string]: unknown;
}
