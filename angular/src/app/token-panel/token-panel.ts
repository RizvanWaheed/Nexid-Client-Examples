import { Component, computed, inject } from '@angular/core';
import { AuthService } from '../auth/auth.service';

/** The current tokens: who is signed in, the access-token countdown, and buttons to try every expiry path. */
@Component({
  selector: 'app-token-panel',
  templateUrl: './token-panel.html',
  styleUrl: './token-panel.scss',
})
export class TokenPanel {
  protected readonly auth = inject(AuthService);

  protected readonly name = computed(() => {
    const profile = this.auth.user()?.profile;
    return String(profile?.['name'] ?? profile?.['email'] ?? profile?.sub ?? '');
  });

  protected readonly countdown = computed(() => {
    const s = this.auth.secondsLeft();
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  });

  protected readonly percent = computed(() => {
    const lifetime = this.auth.tokenLifetime();
    return lifetime > 0 ? Math.min(100, Math.round((this.auth.secondsLeft() / lifetime) * 100)) : 0;
  });

  protected readonly hasRefreshToken = computed(() => !!this.auth.user()?.refresh_token);

  protected renewNow(): void {
    this.auth.renew('Renew now button').catch(() => undefined);
  }

  protected expireNow(): void {
    void this.auth.expireNow();
  }

  protected signOut(): void {
    void this.auth.signOut();
  }
}
