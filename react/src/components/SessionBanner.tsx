import { auth } from '../auth/authClient';
import { useAuth } from '../auth/useAuth';

/** Shown when Nexid refused the refresh token: the user signs in again and comes back to the same page. */
export function SessionBanner() {
  const { status, sessionEndReason } = useAuth();
  if (status !== 'session-ended') return null;
  return (
    <div className="banner" role="alert">
      <p>
        <strong>Your sign-in session has ended.</strong> {sessionEndReason}
      </p>
      <button className="primary" type="button" onClick={() => void auth.signIn(location.pathname + location.search)}>
        Sign in again
      </button>
    </div>
  );
}
