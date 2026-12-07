/** Thrown when no valid token can be had any more: the user must sign in again. */
export class SessionEndedError extends Error {
  constructor(reason: string) {
    super(reason);
    this.name = 'SessionEndedError';
  }
}
