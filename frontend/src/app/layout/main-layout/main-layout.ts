
import { Component, signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';

import { Sidebar } from '../sidebar/sidebar';
import { Header } from '../header/header';

@Component({
  selector: 'app-main-layout',
  standalone: true,
  imports: [RouterOutlet, Sidebar, Header],
  templateUrl: './main-layout.html',
  styleUrl: './main-layout.scss',
})
export class MainLayout {
  protected readonly mobileMenuOpen = signal(false);
  protected readonly sidebarCollapsed = signal(false);

  constructor() {
    if (typeof window !== 'undefined') {
      this.sidebarCollapsed.set(
        window.localStorage.getItem('supplyshield.sidebar.collapsed') === 'true'
      );
    }
  }

  protected toggleSidebar(): void {
    if (typeof window !== 'undefined' && window.innerWidth <= 768) {
      this.mobileMenuOpen.update(value => !value);
      return;
    }

    this.sidebarCollapsed.update(value => {
      const next = !value;
      if (typeof window !== 'undefined') {
        window.localStorage.setItem('supplyshield.sidebar.collapsed', String(next));
      }
      return next;
    });
  }

  protected closeMobileMenu(): void {
    this.mobileMenuOpen.set(false);
  }
}
