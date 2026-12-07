import { useState } from 'react';
import { apiFetch } from '../api/apiFetch';
import { SessionEndedError } from '../auth/types';

interface ApiResult {
  readonly id: number;
  readonly label: string;
  readonly status: number;
  readonly body: string;
}

const CALLS = [
  { path: '/me', method: 'GET' },
  { path: '/orders', method: 'GET' },
  { path: '/orders/o-1001', method: 'GET' },
  { path: '/orders/o-1001/approve', method: 'POST' },
  { path: '/orders/o-1002/approve', method: 'POST' },
  { path: '/documents/q3-forecast', method: 'GET' },
] as const;

let nextId = 1;

/** Calls the Orders API through apiFetch, which takes care of the token. */
export function OrdersPage() {
  const [results, setResults] = useState<readonly ApiResult[]>([]);

  async function call(path: string, method: string) {
    const label = `${method} ${path}`;
    let result: ApiResult;
    try {
      const response = await apiFetch(path, { method });
      result = { id: nextId++, label, status: response.status, body: await response.text() };
    } catch (error) {
      const body =
        error instanceof SessionEndedError
          ? `Session ended: ${error.message}`
          : `API unreachable (${error instanceof Error ? error.message : String(error)}). Is it running, and does it allow CORS from ${location.origin}?`;
      result = { id: nextId++, label, status: 0, body };
    }
    setResults(list => [result, ...list].slice(0, 10));
  }

  return (
    <>
      <h1>Orders API</h1>
      <p>
        {CALLS.map(c => (
          <button key={c.method + c.path} type="button" onClick={() => void call(c.path, c.method)}>
            {c.method} {c.path}
          </button>
        ))}
      </p>
      {results.length === 0 && <p className="muted">Call the API with the access token.</p>}
      {results.map(r => (
        <div key={r.id}>
          <h3 className={r.status >= 200 && r.status < 300 ? 'ok' : 'failed'}>
            {r.label} → {r.status || 'no response'}
          </h3>
          <pre>{r.body}</pre>
        </div>
      ))}
    </>
  );
}
