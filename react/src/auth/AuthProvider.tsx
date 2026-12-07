import { useEffect, useState, type ReactNode } from 'react';
import { auth } from './authClient';
import { useAuth } from './useAuth';

/** Starts the OIDC client before the app renders (and, after a reload, signs in again through the Nexid session). */
export function AuthProvider({ children }: { readonly children: ReactNode }) {
  const { ready } = useAuth();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    auth.init().catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  if (error) return <pre role="alert">{error}</pre>;
  if (!ready && location.pathname !== '/callback') return <p className="muted">Loading…</p>;
  return <>{children}</>;
}
