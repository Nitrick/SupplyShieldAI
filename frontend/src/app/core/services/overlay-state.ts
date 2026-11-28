import { Injectable } from '@angular/core';

/**
 * Keeps the application viewport stable while a detail drawer or modal is open.
 * Owners are keyed so opening the same surface twice never leaks a body lock.
 */
@Injectable({ providedIn: 'root' })
export class OverlayStateService {
  private readonly owners = new Set<string>();

  lock(owner: string): void {
    this.owners.add(owner);
    this.syncBodyLock();
  }

  unlock(owner: string): void {
    this.owners.delete(owner);
    this.syncBodyLock();
  }

  private syncBodyLock(): void {
    if (typeof document === 'undefined') {
      return;
    }

    document.body.classList.toggle('ss-overlay-open', this.owners.size > 0);
  }
}
