import { Component } from '@angular/core';
import { RouterLink, RouterOutlet } from '@angular/router';

@Component({
  selector: 'sp-root',
  standalone: true,
  imports: [RouterOutlet, RouterLink],
  template: `
    <div class="shell">
      <header class="topbar">
        <h1>SharePoint Crawler Control Plane</h1>
        <nav>
          <a routerLink="/paths">Watched Paths</a>
          <a routerLink="/status">Status</a>
          <a routerLink="/upload">Upload</a>
          <a routerLink="/rag">RAG Search</a>
        </nav>
      </header>
      <main>
        <router-outlet></router-outlet>
      </main>
    </div>
  `
})
export class AppComponent {}
