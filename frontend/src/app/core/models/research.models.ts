export interface ResearchSource {
  source_type: 'uploaded_document' | 'public_research' | string;
  title: string;
  url?: string | null;
  filename?: string | null;
  page_number?: number | null;
  excerpt: string;
}

export interface ResearchMessage {
  role: 'user' | 'assistant';
  content: string;
  sources?: ResearchSource[];
  timestamp: Date;
}

export interface ResearchChatResponse {
  answer: string;
  sources: ResearchSource[];
  research_status: Record<string, string>;
  model: string;
}
