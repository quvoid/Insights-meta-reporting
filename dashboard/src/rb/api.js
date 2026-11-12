// Thin fetch wrapper. Errors carry the server's own message, or a specific one for each failure kind.
export class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

const FALLBACK = {
  401: 'Your session has ended. Sign in again',
  403: 'You don’t have access to this',
  404: 'Not found',
  429: 'Too many attempts. Wait a minute and try again',
  500: 'The server hit an error. Try again; if it repeats, check the API log',
  502: 'The API isn’t running. Start it and try again',
  503: 'The API isn’t running. Start it and try again',
};

export async function api(path, { method = 'GET', body } = {}) {
  let res;
  try {
    res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, 'Can’t reach the server. Check your connection');
  }
  const text = await res.text();
  const data = text ? safeJson(text) : null;
  if (!res.ok) {
    const d = data?.detail;
    const msg = typeof d === 'string' ? d : FALLBACK[res.status] || `Request failed (HTTP ${res.status})`;
    throw new ApiError(res.status, msg);
  }
  return data;
}

function safeJson(text) {
  try { return JSON.parse(text); } catch { return null; } // a proxy error page is HTML, not JSON
}
