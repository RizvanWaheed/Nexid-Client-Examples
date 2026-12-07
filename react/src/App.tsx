import { useEffect, type ReactNode } from 'react';
import { auth } from './auth/authClient';
import { useAuth } from './auth/useAuth';
import { EventLog } from './components/EventLog';
import { SessionBanner } from './components/SessionBanner';
import { TokenPanel } from './components/TokenPanel';
import { navigate, usePath } from './navigation';
import { CallbackPage } from './pages/CallbackPage';
import { HomePage } from './pages/HomePage';
import { OrdersPage } from './pages/OrdersPage';

/** Pages that need a signed-in user: sign in first, then come back to the requested URL. */
function RequireUser({ children }: { readonly children: ReactNode }) {
  const { user, status } = useAuth();
  const mustSignIn = !user && status !== 'session-ended';
  useEffect(() => {
    if (mustSignIn) void auth.signIn(location.pathname + location.search);
  }, [mustSignIn]);
  return user ? <>{children}</> : null;
}

export function App() {
  const path = usePath();
  const { user } = useAuth();
  const link = (to: string, label: string) => (
    <a
      href={to}
      className={path === to ? 'active' : undefined}
      onClick={e => {
        e.preventDefault();
        navigate(to);
      }}
    >
      {label}
    </a>
  );

  let page: ReactNode;
  if (path.startsWith('/callback')) page = <CallbackPage />;
  else if (path.startsWith('/orders'))
    page = (
      <RequireUser>
        <OrdersPage />
      </RequireUser>
    );
  else page = <HomePage />;

  return (
    <>
      <header className="top">
        <strong>Nexid · React SPA</strong>
        <nav>
          {link('/', 'Home')}
          {link('/orders', 'Orders')}
        </nav>
      </header>
      <main>
        <SessionBanner />
        {user && !path.startsWith('/callback') && <TokenPanel />}
        {page}
        <EventLog />
      </main>
    </>
  );
}
