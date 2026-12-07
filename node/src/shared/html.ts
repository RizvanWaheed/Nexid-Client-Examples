/** Minimal HTML helpers for the server-rendered examples. Every value is escaped with e(). */
export function e(value: unknown): string {
  return String(value ?? '')
    .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
}

export function page(title: string, body: string): string {
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${e(title)}</title>
<style>
  body { font: 15px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 980px; padding: 0 1rem; color: #151515; }
  pre { background: #f4f4f4; padding: .8rem; overflow: auto; border-radius: 6px; font-size: 13px; }
  table { border-collapse: collapse; width: 100%; } td { border-bottom: 1px solid #ddd; padding: .3rem .5rem; vertical-align: top; }
  form { display: inline-block; margin: .2rem .4rem .2rem 0; } button { padding: .35rem .8rem; cursor: pointer; }
  .ok { color: #2e7d32; } .err { color: #c62828; } .muted { color: #6a6e73; }
</style></head><body>${body}</body></html>`;
}

export function claimsTable(claims: Record<string, unknown>): string {
  const rows = Object.entries(claims)
    .map(([k, v]) => `<tr><td>${e(k)}</td><td>${e(Array.isArray(v) ? v.join(', ') : typeof v === 'object' ? JSON.stringify(v) : v)}</td></tr>`)
    .join('');
  return `<table>${rows}</table>`;
}
