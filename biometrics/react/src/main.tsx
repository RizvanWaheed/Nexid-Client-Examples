import { StrictMode, useCallback } from 'react';
import { createRoot } from 'react-dom/client';
import { AuthProvider, useAuth } from 'react-oidc-context';
import { NexidProvider } from './NexidProvider';
import { FaceVerify } from './FaceVerify';

// Sign-in with the Nexid authorization server: authorization code + PKCE, public client.
const oidc = {
  authority: 'https://auth.nexid.local',
  client_id: 'nexid-biometrics-web',
  redirect_uri: window.location.origin,
  scope: 'openid profile biometrics.read biometrics.enroll biometrics.verify biometrics.identify',
  onSigninCallback: () => window.history.replaceState({}, document.title, window.location.pathname),
};

function App() {
  const auth = useAuth();
  const accessToken = useCallback(() => auth.user?.access_token ?? '', [auth.user]);
  if (auth.isLoading) return <p>Signing in…</p>;
  if (!auth.isAuthenticated) return <button type="button" onClick={() => auth.signinRedirect()}>Sign in</button>;
  const subjectId = new URLSearchParams(window.location.search).get('subject') ?? '';
  return (
    <NexidProvider baseUrl={import.meta.env.VITE_NEXID_URL ?? 'http://localhost:8080'} accessToken={accessToken}>
      {subjectId ? <FaceVerify subjectId={subjectId} /> : <p>Add ?subject=&lt;subject id&gt; to the URL.</p>}
    </NexidProvider>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AuthProvider {...oidc}><App /></AuthProvider>
  </StrictMode>,
);
