import { createContext, useContext, useMemo, type ReactNode } from 'react';
import { NexidBiometricsClient, type TokenProvider } from '@nexid/biometrics';

const NexidContext = createContext<NexidBiometricsClient | null>(null);

/**
 * Provides one client for the tree. `accessToken` returns the signed-in user's token
 * (authorization code + PKCE). Never put a client secret in a browser app.
 */
export function NexidProvider({ baseUrl, accessToken, children }: { baseUrl: string; accessToken: TokenProvider; children: ReactNode }) {
  const client = useMemo(() => new NexidBiometricsClient({ baseUrl, token: accessToken }), [baseUrl, accessToken]);
  return <NexidContext.Provider value={client}>{children}</NexidContext.Provider>;
}

export function useNexid(): NexidBiometricsClient {
  const client = useContext(NexidContext);
  if (!client) throw new Error('useNexid must be used inside <NexidProvider>.');
  return client;
}
