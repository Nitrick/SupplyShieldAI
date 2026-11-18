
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
      'recovery-planning': 'Recovery Planning'
    };

    this.pageTitle.set(titles[path] ?? 'Executive Dashboard');
  }
}
