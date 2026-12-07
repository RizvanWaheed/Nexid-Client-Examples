import { User } from 'oidc-client-ts';
import { userManager } from './auth';

const app = document.getElementById('app')!;
const esc = (value: unknown) => String(value).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

// Pick up the user handed over by callback.html, and remove it from sessionStorage immediately.
const handoff = sessionStorage.getItem('nexid-example-handoff');
if (handoff) {
  sessionStorage.removeItem('nexid-example-handoff');
  await userManager.storeUser(User.fromStorageString(handoff));
}

async function callApi(path: string, method = 'GET'): Promise<string> {
  const user = await userManager.getUser();
  if (!user || user.expired) return 'Not signed in (or the access token expired).';
  try {
    const response = await fetch(__ORDERS_API_URL__ + path, { method, headers: { Authorization: `Bearer ${user.access_token}` } });
    return `${method} ${path} → ${response.status}\n${await response.text()}`;
  } catch (error) {
    return `${method} ${path} → API unreachable (${error instanceof Error ? error.message : error}). Is the Orders API running with CORS for ${location.origin}?`;
  }
}

async function render(): Promise<void> {
  const user = await userManager.getUser();
  if (!user) {
    app.innerHTML = `<button id="login">Sign in with Nexid</button>`;
    document.getElementById('login')!.onclick = () => userManager.signinRedirect();
    return;
  }
  app.innerHTML = `
    <p>Signed in as <strong>${esc(user.profile.name ?? user.profile.email ?? user.profile.sub)}</strong>
       · token expires in ${esc(user.expires_in)} s</p>
    <p>
      <button data-call="/me">GET /me</button>
      <button data-call="/orders">GET /orders</button>
      <button data-call="/orders/o-1001">GET /orders/o-1001</button>
      <button data-call="/orders/o-1001/approve" data-method="POST">Approve o-1001</button>
      <button data-call="/orders/o-1002/approve" data-method="POST">Approve o-1002</button>
      <button data-call="/documents/q3-forecast">GET /documents/q3-forecast</button>
    </p>
    <p><button id="logout">Sign out</button></p>
    <pre id="out">Call the API with the access token.</pre>
    <h3>ID token claims</h3><pre>${esc(JSON.stringify(user.profile, null, 2))}</pre>`;
  for (const button of app.querySelectorAll<HTMLButtonElement>('button[data-call]')) {
    button.onclick = async () => { document.getElementById('out')!.textContent = await callApi(button.dataset['call']!, button.dataset['method']); };
  }
  document.getElementById('logout')!.onclick = () => userManager.signoutRedirect({ id_token_hint: user.id_token });
}

userManager.events.addUserSignedOut(() => userManager.removeUser().then(render));
userManager.events.addSilentRenewError(() => userManager.removeUser().then(render));
await render();
