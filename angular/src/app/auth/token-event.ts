/** One line of the token log shown on the page, so you can watch renewals happen. */
export interface TokenEvent {
  readonly at: Date;
  readonly kind: 'signed-in' | 'expiring' | 'renew' | 'renewed' | 'expired' | 'error' | 'ended' | 'restore' | 'api';
  readonly text: string;
}
