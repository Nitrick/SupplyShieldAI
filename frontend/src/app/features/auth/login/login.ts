import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { AuthService } from '../../../core/services/auth';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './login.html',
  styleUrl: './login.scss',
})
export class Login {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly changeDetector = inject(ChangeDetectorRef);

  email = '';
  password = '';
  passwordVisible = false;
  loading = false;
  errorMessage = '';

  constructor() {
    if (this.auth.isAuthenticated()) {
      void this.navigateAfterLogin();
    }
  }

  submit(): void {
    if (!this.email.trim() || !this.password) {
      this.errorMessage = 'Enter your email and password to continue.';
      return;
    }

    this.loading = true;
    this.errorMessage = '';

    this.auth.login(this.email, this.password).subscribe({
      next: () => void this.navigateAfterLogin(),
      error: error => {
        this.loading = false;
        this.errorMessage = error?.error?.detail ?? 'Sign-in failed. Check the account details.';
        this.changeDetector.markForCheck();
      },
    });
  }

  togglePasswordVisibility(): void {
    this.passwordVisible = !this.passwordVisible;
  }

  private async navigateAfterLogin(): Promise<void> {
    const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl') || '/dashboard';
    this.loading = false;
    await this.router.navigateByUrl(returnUrl.startsWith('/') ? returnUrl : '/dashboard');
  }
}
