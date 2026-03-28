import { ApplicationConfig, provideZoneChangeDetection } from '@angular/core';
import { provideRouter, Routes } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { WatchedPathsComponent } from './features/watched-paths/watched-paths.component';
import { StatusDashboardComponent } from './features/status/status-dashboard.component';
import { UploadComponent } from './features/upload/upload.component';
import { RagSearchComponent } from './features/rag/rag-search.component';

const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'paths' },
  { path: 'paths', component: WatchedPathsComponent },
  { path: 'status', component: StatusDashboardComponent },
  { path: 'upload', component: UploadComponent },
  { path: 'rag', component: RagSearchComponent }
];

export const appConfig: ApplicationConfig = {
  providers: [
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideHttpClient(),
    provideRouter(routes)
  ]
};
