export interface Document {
  id: string;
  filename: string;
  original_name: string;
  file_type: string;
  file_size: number;
  page_count: number | null;
  upload_date: string;
  status: 'processing' | 'ready' | 'error';
  metadata: Record<string, unknown> | null;
}

export interface DocumentStatus {
  id: string;
  status: string;
  message: string | null;
}

export interface SourceReference {
  source_id: number;
  document_id: string;
  document_name: string;
  page_number: number | string | null;
  chunk_text: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: 'user' | 'assistant';
  content: string;
  sources: SourceReference[] | null;
  created_at: string;
}

export interface ChatSession {
  id: string;
  project_id: string | null;
  created_at: string;
  title: string | null;
  message_count?: number;
  preview?: string | null;
  messages?: ChatMessage[];
  documents?: Document[];
}

export interface Summary {
  id: string;
  document_id: string;
  summary_type: string;
  content: string;
  created_at: string;
}

export interface StreamChunk {
  type: 'content' | 'sources' | 'done' | 'status';
  content?: string;
  sources?: SourceReference[];
  status?: 'searching' | 'generating';
}

export interface SummaryProgress {
  type: 'progress' | 'complete' | 'error';
  stage?: string;
  message?: string;
  progress?: number;
  summary?: string;
  pdf?: string;  // Base64 encoded PDF
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
  document_count: number;
}

export interface ProjectWithDocuments extends Project {
  documents: Document[];
}
