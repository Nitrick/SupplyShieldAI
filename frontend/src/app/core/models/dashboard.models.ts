
export interface ProjectedInventory {
  productId: string;
  locationId: string;
  projectedQuantity: number;
}

export interface DashboardSummary {
  project: string;
  operationalStatus: string;
  inventoryPositionCount: number;
  shortageCount: number;
  riskCount: number;
  severityCounts: {
    high: number;
    medium: number;
    low: number;
  };
  demonstrationScenarioAvailable: boolean;
  inventorySummary: {
    shortageCount: number;
    shortageEvents: unknown[];
    projectedInventory: ProjectedInventory[];
  };
}

export interface RiskSummary {
  assessmentCount: number;
  riskCount: number;
  risks: unknown[];
}

export interface GdeltDatabaseSummary {
  total_events: number;
  total_source_articles: number;
  events_with_source_articles: number;
}

export interface GdeltClassificationSummary {
  total_classified_events: number;
  by_status: Array<{
    classification: string;
    total: number;
  }>;
}

export interface GdeltArticleSummary {
  total_articles: number;
  total_events: number;
  articles_with_potential_signals: number;
  articles_needing_review: number;
  articles_with_irrelevant_events: number;
}

export interface GdeltRelevanceSummary {
  total_assessed_articles: number;
  by_status: Array<{
    relevance_status: string;
    total: number;
  }>;
}

export interface GdeltSummary {
  database: GdeltDatabaseSummary;
  classification: GdeltClassificationSummary;
  articles: GdeltArticleSummary;
  relevance: GdeltRelevanceSummary;
}

export interface IncidentSummary {
  total_incidents: number;
  article_links: number;
  evidence_records: number;
  by_type: Record<string, number>;
}
