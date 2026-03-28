import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';

import { ApiClientService } from '../../core/api-client.service';
import { UploadResult } from '../../core/models';

@Component({
  selector: 'sp-upload',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <section>
      <h2>User Upload</h2>
      <p>Upload documents directly to the shared crawl topic.</p>

      <div class="form-grid">
        <label>
          Uploader Email
          <input type="email" [(ngModel)]="uploader" placeholder="user@company.com" />
        </label>
        <label>
          Files
          <input type="file" multiple (change)="onFilesSelected($event)" />
        </label>
      </div>

      <button type="button" (click)="submit()" [disabled]="isSubmitting || selectedFiles.length === 0">
        {{ isSubmitting ? 'Uploading...' : 'Upload' }}
      </button>

      <p *ngIf="errorMessage" class="error">{{ errorMessage }}</p>

      <table *ngIf="results.length > 0">
        <thead>
          <tr>
            <th>Document ID</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          <tr *ngFor="let item of results">
            <td>{{ item.doc_id }}</td>
            <td>{{ item.status }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  `
})
export class UploadComponent {
  private readonly api = inject(ApiClientService);
  uploader = '';
  selectedFiles: File[] = [];
  results: UploadResult[] = [];
  isSubmitting = false;
  errorMessage = '';

  onFilesSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const files = input.files;
    this.selectedFiles = files ? Array.from(files) : [];
  }

  submit(): void {
    if (this.selectedFiles.length === 0 || this.isSubmitting) {
      return;
    }
    this.errorMessage = '';
    this.isSubmitting = true;
    this.api.uploadFiles(this.selectedFiles, this.uploader).subscribe({
      next: (response: UploadResult[]) => {
        this.results = response;
        this.isSubmitting = false;
      },
      error: (error: unknown) => {
        this.errorMessage = `Upload failed: ${this.describeError(error)}`;
        this.isSubmitting = false;
      }
    });
  }

  private describeError(error: unknown): string {
    if (error instanceof HttpErrorResponse) {
      const payload = error.error;
      if (typeof payload === 'string' && payload.trim().length > 0) {
        return `HTTP ${error.status}: ${payload}`;
      }
      if (payload && typeof payload === 'object' && 'detail' in payload) {
        return `HTTP ${error.status}: ${String((payload as { detail: unknown }).detail)}`;
      }
      return `HTTP ${error.status}${error.statusText ? ` ${error.statusText}` : ''}`;
    }
    return String(error);
  }
}
