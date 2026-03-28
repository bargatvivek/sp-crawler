import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { forkJoin } from 'rxjs';
import { ApiClientService } from '../../core/api-client.service';

interface WorkerView {
  worker_id: string;
  host: string;
  max_concurrent: number;
  heartbeat_ts: number;
  active: boolean;
}

interface DocumentView {
  doc_id: string;
  status: string;
  name: string;
  updated_at: string;
}

@Component({
  selector: 'sp-status-dashboard',
  standalone: true,
  imports: [CommonModule],
  template: `
    <section>
      <div class="button-row">
        <button type="button" (click)="refresh()">Refresh</button>
      </div>
      <p *ngIf="errorMessage" class="error">{{ errorMessage }}</p>

      <h2>Workers</h2>
      <ul>
        <li *ngFor="let worker of workers">
          {{ worker.worker_id }} | active={{ worker.active }} | max={{ worker.max_concurrent }}
        </li>
      </ul>

      <h2>Recent Documents</h2>
      <table *ngIf="documents.length > 0; else emptyDocs">
        <thead>
          <tr>
            <th>Document ID</th>
            <th>Status</th>
            <th>Name</th>
            <th>Updated</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          <tr *ngFor="let doc of documents">
            <td>{{ doc.doc_id }}</td>
            <td>{{ doc.status }}</td>
            <td>{{ doc.name }}</td>
            <td>{{ doc.updated_at }}</td>
            <td>
              <button type="button" (click)="requestDelete(doc.doc_id)" [disabled]="isDeleting(doc.doc_id)">
                {{ isDeleting(doc.doc_id) ? 'Deleting...' : 'Delete' }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <ng-template #emptyDocs>No documents found.</ng-template>
    </section>
  `
})
export class StatusDashboardComponent implements OnInit {
  private readonly api = inject(ApiClientService);
  workers: WorkerView[] = [];
  documents: DocumentView[] = [];
  errorMessage = '';
  private readonly deleting = new Set<string>();

  ngOnInit(): void {
    this.refresh();
  }

  refresh(): void {
    this.errorMessage = '';
    forkJoin({
      workers: this.api.listWorkers(),
      documents: this.api.listDocumentStatus()
    }).subscribe({
      next: ({ workers, documents }) => {
        this.workers = workers;
        this.documents = documents;
      },
      error: (error: unknown) => {
        this.errorMessage = `Failed to load status: ${String(error)}`;
      }
    });
  }

  requestDelete(docId: string): void {
    if (this.deleting.has(docId)) {
      return;
    }
    this.errorMessage = '';
    this.deleting.add(docId);
    this.api.deleteDocument(docId).subscribe({
      next: () => {
        this.deleting.delete(docId);
        this.refresh();
      },
      error: (error: unknown) => {
        this.deleting.delete(docId);
        this.errorMessage = `Delete failed: ${String(error)}`;
      }
    });
  }

  isDeleting(docId: string): boolean {
    return this.deleting.has(docId);
  }
}
