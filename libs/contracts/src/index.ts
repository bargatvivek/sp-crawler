export type DocumentAction = 'index' | 'delete';
export type DocumentSource = 'sharepoint' | 'user_upload';

export interface CrawlMessage {
  doc_id: string;
  site_id: string;
  path_id: string;
  action: DocumentAction;
  priority: number;
  source: DocumentSource;
  etag: string;
  ctag: string;
  last_modified: string;
  size_bytes: number;
  mime_type: string;
  name: string;
  web_url: string;
  parent_path: string;
  list_id: string;
  staging_path: string;
  uploader: string;
  enqueued_at: string;
  retry_count: number;
}

export type DocumentStatus =
  | 'DISCOVERED'
  | 'QUEUED'
  | 'DOWNLOADING'
  | 'DOWNLOAD_FAILED'
  | 'PARSING'
  | 'PARSE_FAILED'
  | 'CHUNKING'
  | 'INDEXING'
  | 'INDEX_FAILED'
  | 'COMPLETED'
  | 'FAILED_PERMANENT'
  | 'DELETED';

export interface WatchedPath {
  path_id: string;
  path_type: 'document_library' | 'list_people' | 'list_projects' | 'list_generic' | 'folder';
  site_id: string;
  drive_id?: string;
  list_id?: string;
  folder_path?: string;
  crawl_interval_minutes: number;
  max_concurrent_docs: number;
  include_extensions: string;
  exclude_folders: string;
  delta_token: string;
  enabled: boolean;
}
