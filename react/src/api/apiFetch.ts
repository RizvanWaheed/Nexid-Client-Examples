import { auth } from '../auth/authClient';
import { settings } from '../config/settings';

/**
 * fetch() for the API: adds the access token (only to the API: never send it to another host), renews it first if it
 * is about to expire, and after a 401 (the token expired in flight, or the clocks disagree) renews once and repeats
 * the request. A second 401 is returned to the caller. Throws SessionEndedError when the user must sign in again.
 */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const send = (token: string) => {
    const headers = new Headers(init.headers);
    headers.set('Authorization', `Bearer ${token}`);
    return fetch(settings.apiUrl + path, { ...init, headers });
  };

  const response = await send(await auth.accessToken());
  if (response.status !== 401) return response;
  auth.log('api', `${init.method ?? 'GET'} ${path} → 401. Renewing once and repeating the request.`);
  const renewed = await auth.renew('the API answered 401');
  return send(renewed.access_token);
}
