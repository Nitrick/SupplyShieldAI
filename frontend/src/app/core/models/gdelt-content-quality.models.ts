export type GdeltQualityStatus =
  | 'ACCEPTABLE'
  | 'REVIEW_REQUIRED'
  | 'LOW_QUALITY_CONTENT';
export interface GdeltArticleQualityAssessment {
  article_id: number;
  title?: string | null;
  canonical_url?: string | null;
  source_domain?: string | null;
  fetch_status?: string | null;
  fetched_at?: string | null;
  content_hash: string;
  quality_version: string;
  quality_status: GdeltQualityStatus;
  assessed_at: string;
  reason?: string | null;
  word_count?: number | null;
  unique_word_ratio?: number | null;
  title_match_ratio?: number | null;
  title_matches?: string[];
  paywall_matches?: string[];
  quality_flags?: string[];
  boilerplate_matches?: string[];
  duplicate_sentence_ratio?: number | null;
  rule_version?: string | null;
}
export interface GdeltQualityListResponse {
  total: number;
  total_returned: number;
  limit: number;
  offset: number;
  assessments: GdeltArticleQualityAssessment[];
  filters: {
    quality_status: string | null;
    quality_version: string | null;
  };
  current_rule_version: string;
}
export interface GdeltArticleQualityDetailResponse {
  article_id: number;
  total_assessments: number;
  current_rule_version: string;
  latest_assessment: GdeltArticleQualityAssessment | null;
  assessments: GdeltArticleQualityAssessment[];
}