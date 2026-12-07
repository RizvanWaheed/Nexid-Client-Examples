import { auth } from '../auth/authClient';
import { useAuth } from '../auth/useAuth';
import { navigate } from '../navigation';

export function HomePage() {
  const { user } = useAuth();
  return (
    <>
      <h1>Token expiry in a React SPA</h1>
      <p className="muted">
        Public client: authorization code + PKCE, no secret. Access tokens last 15 minutes; this app renews them with the
        refresh token before they expire, renews before an API call if needed, retries once after a 401, and asks you to
        sign in again when Nexid ends the session.
      </p>
      {user ? (
        <p>
          <a href="/orders" onClick={e => (e.preventDefault(), navigate('/orders'))}>
            Call the Orders API →
          </a>
        </p>
      ) : (
        <button className="primary" type="button" onClick={() => void auth.signIn('/orders')}>
          Sign in with Nexid
        </button>
      )}

      <h2>Try it</h2>
      <ul className="steps">
        <li>
          <strong>Renewal ahead of expiry:</strong> wait until the countdown passes one minute; the log shows the renewal.
        </li>
        <li>
          <strong>Renewal before an API call:</strong> click <em>Expire access token now</em>, then call the API: the
          request waits for a new token.
        </li>
        <li>
          <strong>End of session:</strong> in the admin console, open Sessions and revoke your session, then
          click <em>Renew now</em>. Nexid refuses the refresh token and the banner asks you to sign in again.
        </li>
        <li>
          <strong>Reload:</strong> tokens are only in memory; a reload signs you in again without a prompt.
        </li>
      </ul>
    </>
  );
}
