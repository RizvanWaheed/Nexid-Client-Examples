import { useEffect, useState } from 'react';
import { auth } from '../auth/authClient';
import { navigate } from '../navigation';

/** redirect_uri: exchanges the authorization code (with the PKCE verifier) for tokens, then returns to the app. */
export function CallbackPage() {
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    auth
      .completeSignIn()
      .then(returnUrl => navigate(returnUrl, true))
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  if (!error) return <p>Signing in…</p>;
  return (
    <>
      <h1>Sign-in failed</h1>
      <pre>{error}</pre>
      <button className="primary" type="button" onClick={() => void auth.signIn('/')}>
        Try again
      </button>
    </>
  );
}
