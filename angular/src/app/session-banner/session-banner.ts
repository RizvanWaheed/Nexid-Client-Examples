import { Component, inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '../auth/auth.service';

/** Shown when Nexid refused the refresh token: the user signs in again and comes back to the same page. */
@Component({
  selector: 'app-session-banner',
  templateUrl: './session-banner.html',
  styleUrl: './session-banner.scss',
})
export class SessionBanner {
  protected readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  protected signInAgain(): void {
    void this.auth.signIn(this.router.url);
  }
}
