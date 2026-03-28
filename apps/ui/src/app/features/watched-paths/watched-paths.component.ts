import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { WatchedPath } from '@sp/contracts';
import { ApiClientService } from '../../core/api-client.service';

@Component({
  selector: 'sp-watched-paths',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <section>
      <h2>Watched Paths</h2>
      <table *ngIf="paths.length > 0; else emptyState">
        <thead>
          <tr>
            <th>Path ID</th>
            <th>Type</th>
            <th>Site</th>
            <th>Interval</th>
            <th>Enabled</th>
          </tr>
        </thead>
        <tbody>
          <tr *ngFor="let path of paths">
            <td>{{ path.path_id }}</td>
            <td>{{ path.path_type }}</td>
            <td>{{ path.site_id }}</td>
            <td>{{ path.crawl_interval_minutes }} min</td>
            <td>{{ path.enabled ? 'Yes' : 'No' }}</td>
          </tr>
        </tbody>
      </table>
      <ng-template #emptyState>No watched paths configured yet.</ng-template>
    </section>
  `
})
export class WatchedPathsComponent implements OnInit {
  private readonly api = inject(ApiClientService);
  paths: WatchedPath[] = [];

  ngOnInit(): void {
    this.api.listWatchedPaths().subscribe((paths: WatchedPath[]) => {
      this.paths = paths;
    });
  }
}
