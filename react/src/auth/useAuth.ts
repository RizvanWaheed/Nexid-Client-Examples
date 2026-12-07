import { useSyncExternalStore } from 'react';
import { auth } from './authClient';
import type { AuthSnapshot } from './types';

/** Current sign-in state; the component re-renders when it changes (every second while signed in, for the countdown). */
export function useAuth(): AuthSnapshot {
  return useSyncExternalStore(auth.subscribe, auth.getSnapshot);
}
