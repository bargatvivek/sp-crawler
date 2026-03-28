import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ApiClientService } from '../../core/api-client.service';
import { RagAnswerResponse, RagCitation, RagSearchRequest } from '../../core/models';

@Component({
  selector: 'sp-rag-search',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <section>
      <h2>RAG Search</h2>
      <p>Query indexed documents and view citation-backed results.</p>

      <div class="form-grid">
        <label>
          Query
          <textarea rows="3" [(ngModel)]="query" placeholder="Ask a question about indexed documents"></textarea>
        </label>
        <label>
          User Email
          <input type="email" [(ngModel)]="userEmail" placeholder="user@company.com" />
        </label>
        <label>
          Groups (comma-separated)
          <input type="text" [(ngModel)]="groupsCsv" placeholder="group-legal,group-finance" />
        </label>
        <label>
          Limit
          <input type="number" min="1" max="50" [(ngModel)]="limit" />
        </label>
      </div>

      <div class="button-row">
        <button type="button" (click)="searchOnly()" [disabled]="isLoading">Search</button>
        <button type="button" (click)="ask()" [disabled]="isLoading">Ask with Citations</button>
      </div>

      <p *ngIf="errorMessage" class="error">{{ errorMessage }}</p>

      <article *ngIf="answerText" class="answer">
        <h3>Answer</h3>
        <pre>{{ answerText }}</pre>
      </article>

      <h3 *ngIf="citations.length > 0">Citations</h3>
      <ol *ngIf="citations.length > 0" class="citation-list">
        <li *ngFor="let item of citations; let i = index">
          <p>
            <strong>[C{{ i + 1 }}]</strong>
            {{ item.doc_name }} · page {{ item.page_number }}
            <a *ngIf="item.web_url" [href]="item.web_url" target="_blank" rel="noreferrer">open</a>
          </p>
          <p class="snippet">{{ item.text }}</p>
        </li>
      </ol>
    </section>
  `
})
export class RagSearchComponent {
  private readonly api = inject(ApiClientService);

  query = '';
  userEmail = '';
  groupsCsv = '';
  limit = 20;
  isLoading = false;
  errorMessage = '';
  answerText = '';
  citations: RagCitation[] = [];

  searchOnly(): void {
    const payload = this.buildRequest();
    if (!payload) {
      return;
    }
    this.runSearch(payload);
  }

  ask(): void {
    const payload = this.buildRequest();
    if (!payload) {
      return;
    }
    this.errorMessage = '';
    this.isLoading = true;
    this.api.ragAnswer(payload).subscribe({
      next: (response: RagAnswerResponse) => {
        this.answerText = response.answer;
        this.citations = response.citations;
        this.isLoading = false;
      },
      error: (error: unknown) => {
        this.errorMessage = `RAG answer failed: ${String(error)}`;
        this.isLoading = false;
      }
    });
  }

  private runSearch(payload: RagSearchRequest): void {
    this.errorMessage = '';
    this.isLoading = true;
    this.api.ragSearch(payload).subscribe({
      next: (response) => {
        this.answerText = '';
        this.citations = response.chunks;
        this.isLoading = false;
      },
      error: (error: unknown) => {
        this.errorMessage = `RAG search failed: ${String(error)}`;
        this.isLoading = false;
      }
    });
  }

  private buildRequest(): RagSearchRequest | null {
    if (!this.query.trim() || !this.userEmail.trim()) {
      this.errorMessage = 'Query and user email are required.';
      return null;
    }
    const userGroups = this.groupsCsv
      .split(',')
      .map((group) => group.trim())
      .filter((group) => group.length > 0);

    return {
      query: this.query.trim(),
      user_email: this.userEmail.trim(),
      user_groups: userGroups,
      limit: Math.min(50, Math.max(1, this.limit || 20))
    };
  }
}
