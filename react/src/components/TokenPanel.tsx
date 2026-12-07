import { auth } from '../auth/authClient';
import { useAuth } from '../auth/useAuth';

/** The current tokens: who is signed in, the access-token countdown, and buttons to try every expiry path. */
export function TokenPanel() {
  const { user, status, secondsLeft, tokenLifetime } = useAuth();
  if (!user) return null;

  const name = String(user.profile['name'] ?? user.profile['email'] ?? user.profile.sub);
  const countdown = `${Math.floor(secondsLeft / 60)}:${String(secondsLeft % 60).padStart(2, '0')}`;
  const percent = tokenLifetime > 0 ? Math.min(100, Math.round((secondsLeft / tokenLifetime) * 100)) : 0;

  return (
    <section className="panel">
      <p>
        Signed in as <strong>{name}</strong>
        <span className={`status ${status}`}>{status}</span>
      </p>
      <div className={`meter${secondsLeft <= 60 ? ' low' : ''}`} aria-label={`Access token expires in ${countdown}`}>
        <div className="fill" style={{ width: `${percent}%` }} />
      </div>
      <p className="muted">
        Access token expires in <strong>{countdown}</strong> · refresh token:{' '}
        {user.refresh_token ? 'yes (rotated at each renewal)' : 'none'}
      </p>
      <button type="button" disabled={status === 'renewing'} onClick={() => auth.renew('Renew now button').catch(() => undefined)}>
        Renew now
      </button>
      <button type="button" onClick={() => void auth.expireNow()}>
        Expire access token now
      </button>
      <button type="button" onClick={() => void auth.signOut()}>
        Sign out
      </button>
    </section>
  );
}
