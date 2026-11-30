
import { CommonModule } from '@angular/common';
import { Component, EventEmitter, HostListener, Output, inject, signal } from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { filter } from 'rxjs/operators';

import { AuthService } from '../../core/services/auth';

@Component({
  selector: 'app-header',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './header.html',
  styleUrl: './header.scss',
})
export class Header {
  @Output() menuToggle = new EventEmitter<void>();

  protected readonly pageTitle = signal('Executive Dashboard');
  protected readonly pageSection = signal('OVERVIEW');
  protected readonly auth = inject(AuthService);

  protected readonly userMenuOpen = signal(false);

  constructor(private readonly router: Router) {
    this.updatePageTitle(this.router.url);

    this.router.events
      .pipe(filter(event => event instanceof NavigationEnd))
      .subscribe(event => {
        this.updatePageTitle((event as NavigationEnd).urlAfterRedirects);
        this.userMenuOpen.set(false);
      });
  }

  protected toggleUserMenu(): void {
    this.userMenuOpen.update(open => !open);
  }

  @HostListener('document:click')
  protected closeUserMenuOnDocumentClick(): void {
    this.userMenuOpen.set(false);
  }

  protected openApiConfiguration(): void {
    this.userMenuOpen.set(false);
    void this.router.navigate(['/settings/api-configuration']);
  }

  private updatePageTitle(url: string): void {
    const path = url.split('?')[0].split('/')[1];

    const titles: Record<string, string> = {
      dashboard: 'Executive Dashboard',
      intelligence: 'Global Intelligence',
      'risk-management': 'Risk Management',
      operations: 'Operational Supply Chain',
      documents: 'Knowledge & Documents',
      'supplier-intelligence': 'Supplier Intelligence',
      'recovery-planning': 'Recovery Planning',
      'agentic-control-centre': 'Agentic AI Control Centre',
      settings: 'API Configuration'
    };

    this.pageTitle.set(titles[path] ?? 'Executive Dashboard');

    const sections: Record<string, string> = {
      dashboard: 'OVERVIEW',
      intelligence: 'INTELLIGENCE',
      'content-quality': 'INTELLIGENCE',
      'risk-management': 'INTELLIGENCE',
      operations: 'OPERATIONS',
      documents: 'RECOVERY & EVIDENCE',
      'supplier-intelligence': 'RECOVERY & EVIDENCE',
      'recovery-planning': 'RECOVERY & EVIDENCE',
      'agentic-control-centre': 'GOVERNANCE',
      settings: 'PLATFORM SETTINGS'
    };

    this.pageSection.set(sections[path] ?? 'WORKSPACE');
  }

  protected logout(): void {
    this.userMenuOpen.set(false);
    this.auth.logout();
    void this.router.navigate(['/login']);
  }
}
