import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import {
  DeleteResult,
  DocumentRecord,
  RagAnswerResponse,
  RagSearchRequest,
  RagSearchResponse,
  UploadResult,
  WatchedPath,
  WorkerSummary
} from './models';

@Injectable({ providedIn: 'root' })
export class ApiClientService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = '/api';

  listWatchedPaths(): Observable<WatchedPath[]> {
    return this.http.get<WatchedPath[]>(`${this.apiBase}/paths`);
  }

  createWatchedPath(payload: WatchedPath): Observable<WatchedPath> {
    return this.http.post<WatchedPath>(`${this.apiBase}/paths`, payload);
  }

  listDocumentStatus(): Observable<DocumentRecord[]> {
    return this.http.get<DocumentRecord[]>(`${this.apiBase}/status/documents`);
  }

  listWorkers(): Observable<WorkerSummary[]> {
    return this.http.get<WorkerSummary[]>(`${this.apiBase}/status/workers`);
  }

  deleteDocument(docId: string): Observable<DeleteResult> {
    return this.http.delete<DeleteResult>(`${this.apiBase}/documents/${encodeURIComponent(docId)}`);
  }

  uploadFiles(files: File[], uploader: string): Observable<UploadResult[]> {
    const form = new FormData();
    for (const file of files) {
      form.append('files', file);
    }
    form.append('uploader', uploader);
    return this.http.post<UploadResult[]>(`${this.apiBase}/upload`, form);
  }

  ragSearch(payload: RagSearchRequest): Observable<RagSearchResponse> {
    return this.http.post<RagSearchResponse>(`${this.apiBase}/rag/search`, payload);
  }

  ragAnswer(payload: RagSearchRequest): Observable<RagAnswerResponse> {
    return this.http.post<RagAnswerResponse>(`${this.apiBase}/rag/answer`, payload);
  }
}
