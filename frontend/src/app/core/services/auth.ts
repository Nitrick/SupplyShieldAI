import { Injectable, inject, signal } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, tap } from 'rxjs';

import { PublicUser, TokenResponse, UserRole } from '../models/auth.models';
import { API_BASE_URL } from '../config/api-config';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${API_BASE_URL}/auth`;
  private readonly tokenKey = 'supplyshield.auth.token';
  private readonly userKey = 'supplyshield.auth.user';

  readonly currentUser = signal<PublicUser | null>(this.readUser());

  login(email: string, password: string): Observable<TokenResponse> {
    const body = new HttpParams()
      .set('username', email.trim())
      .set('password', password);

    return this.http.post<TokenResponse>(`${this.baseUrl}/login`, body).pipe(
      tap(response => this.storeSession(response))
    );
  }

  me(): Observable<PublicUser> {
    return this.http.get<PublicUser>(`${this.baseUrl}/me`).pipe(
      tap(user => this.storeUser(user))
    );
  }

  logout(): void {
    if (typeof window !== 'undefined') {
      window.sessionStorage.removeItem(this.tokenKey);
      window.sessionStorage.removeItem(this.userKey);
    }
    this.currentUser.set(null);
  }

  token(): string | null {
    if (typeof window === 'undefined') {
      return null;
    }
    return window.sessionStorage.getItem(this.tokenKey);
  }

  isAuthenticated(): boolean {
    return Boolean(this.token() && this.currentUser());
  }

  hasRole(...roles: UserRole[]): boolean {
    const user = this.currentUser();
    return Boolean(user && roles.includes(user.role));
  }

  displayInitials(): string {
    const email = this.currentUser()?.email ?? 'SS';
    const name = email.split('@')[0].replace(/[^a-zA-Z0-9]/g, '');
    return name.slice(0, 2).toUpperCase() || 'SS';
  }

  private storeSession(response: TokenResponse): void {
    if (typeof window !== 'undefined') {
      window.sessionStorage.setItem(this.tokenKey, response.access_token);
      window.sessionStorage.setItem(this.userKey, JSON.stringify(response.user));
    }
    this.currentUser.set(response.user);
  }

  private storeUser(user: PublicUser): void {
    if (typeof window !== 'undefined') {
      window.sessionStorage.setItem(this.userKey, JSON.stringify(user));
    }
    this.currentUser.set(user);
  }

  private readUser(): PublicUser | null {
    if (typeof window === 'undefined') {
      return null;
    }

    const rawUser = window.sessionStorage.getItem(this.userKey);
    if (!rawUser) {
      return null;
    }

    try {
      return JSON.parse(rawUser) as PublicUser;
    } catch {
      window.sessionStorage.removeItem(this.userKey);
      return null;
    }
  }
}
