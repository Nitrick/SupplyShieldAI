
import { Component, EventEmitter, Output, signal } from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { filter } from 'rxjs/operators';

@Component({
  selector: 'app-header',
  standalone: true,
  imports: [],
  templateUrl: './header.html',
  styleUrl: './header.scss',
})
export class Header {
  @Output() menuToggle = new EventEmitter<void>();

  protected readonly pageTitle = signal('Executive Dashboard');
  protected readonly pageSection = signal('OVERVIEW');

  constructor(private readonly router: Router) {
    this.updatePageTitle(this.router.url);

    this.router.events
      .pipe(filter(event => event instanceof NavigationEnd))
      .subscribe(event => {
        this.updatePageTitle((event as NavigationEnd).urlAfterRedirects);
      });
  }

  private updatePageTitle(url: string): void {
    const path = url.split('?')[0].split('/')[1];

    const titles: Record<string, string> = {
      dashboard: 'Executive Dashboard',
      intelligence: 'Global Intelligence',
      'risk-management': 'Risk Management',
      documents: 'Knowledge & Documents',
      'supplier-intelligence': 'Supplier Intelligence',
      'recovery-planning': 'Recovery Planning',
      'agentic-control-centre': 'Agentic AI Control Centre'
    };

    this.pageTitle.set(titles[path] ?? 'Executive Dashboard');

    const sections: Record<string, string> = {
      dashboard: 'OVERVIEW',
      intelligence: 'INTELLIGENCE',
      'content-quality': 'INTELLIGENCE',
      'risk-management': 'INTELLIGENCE',
      documents: 'RECOVERY & EVIDENCE',
      'supplier-intelligence': 'RECOVERY & EVIDENCE',
      'recovery-planning': 'RECOVERY & EVIDENCE',
      'agentic-control-centre': 'GOVERNANCE'
    };
    this.pageSection.set(sections[path] ?? 'WORKSPACE');
  }
}
