import { DocumentStatus, WatchedPath } from '@sp/contracts';

export interface DocumentRecord {
  doc_id: string;
  status: DocumentStatus;
  name: string;
  updated_at: string;
}

export interface WorkerSummary {
  worker_id: string;
  host: string;
  max_concurrent: number;
  heartbeat_ts: number;
  active: boolean;
}

export interface UploadResult {
  doc_id: string;
  status: string;
}

export interface DeleteResult {
  doc_id: string;
  status: string;
}

export interface RagSearchRequest {
  query: string;
  user_email: string;
  user_groups: string[];
  limit: number;
}

export interface RagCitation {
  chunk_id: string;
  doc_id: string;
  doc_name: string;
  page_number: number;
  text: string;
  web_url: string;
}

export interface RagSearchResponse {
  chunks: RagCitation[];
}

export interface RagAnswerResponse {
  answer: string;
  citations: RagCitation[];
}

export type { WatchedPath, DocumentStatus };
