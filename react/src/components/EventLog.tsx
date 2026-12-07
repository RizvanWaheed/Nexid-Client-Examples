import { useAuth } from '../auth/useAuth';

const time = new Intl.DateTimeFormat(undefined, { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });

/** The token log: sign-in, expiring warnings, renewals, 401 retries and the end of the session. */
export function EventLog() {
  const { events } = useAuth();
  return (
    <section>
      <h2>Token log</h2>
      {events.length === 0 ? (
        <p className="muted">Nothing yet. Sign in, then wait for the renewal or use the buttons above.</p>
      ) : (
        <ol className="log">
          {events.map((event, i) => (
            <li key={events.length - i} className={event.kind}>
              <time>{time.format(event.at)}</time>
              <span className="kind">{event.kind}</span>
              {event.text}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
