import { API_BASE_URL, REQUEST_TIMEOUT_MS } from './config';
import { ApiError, kindForStatus, parseErrorBody } from './errors';

/**
 * The only place in the app that calls fetch().
 *
 * It adds the Authorization header, sends and reads JSON, enforces a timeout and turns every
 * failure into an ApiError. Pages and services never deal with raw responses.
 *
 * Authentication stays outside this file: the auth layer (added in Phase 2) calls
 * configureApi() to say where the token lives and what to do when the server rejects it.
 */

interface ApiHooks {
  /** Returns the current access token, or null when signed out. */
  getToken: () => string | null;
  /** Called when a request that carried a token comes back 401 (the session is no longer valid). */
  onUnauthorized: () => void;
}

let hooks: ApiHooks = { getToken: () => null, onUnauthorized: () => {} };

export function configureApi(next: Partial<ApiHooks>): void {
  hooks = { ...hooks, ...next };
}

type Query = Record<string, string | number | boolean | null | undefined>;

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  /** Sent as JSON. */
  body?: unknown;
  /** Appended as ?a=1&b=2. Entries that are null or undefined are skipped. */
  query?: Query;
  /** Pass false for public endpoints (login, register) so no token is attached. */
  auth?: boolean;
  /** Lets a page cancel the request, for example when it unmounts. */
  signal?: AbortSignal;
  timeoutMs?: number;
}

function buildUrl(path: string, query?: Query): string {
  const url = `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) if (value !== null && value !== undefined) params.set(key, String(value));
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, query, auth = true, signal, timeoutMs = REQUEST_TIMEOUT_MS } = options;

  const token = auth ? hooks.getToken() : null;
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;

  // Cancel on timeout, or when the caller's signal aborts.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new DOMException('Request timed out', 'TimeoutError')), timeoutMs);
  const forwardAbort = () => controller.abort(signal?.reason);
  if (signal) {
    if (signal.aborted) forwardAbort();
    else signal.addEventListener('abort', forwardAbort, { once: true });
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (err) {
    // A deliberate cancel by the caller is not an error to show: let it pass through unchanged.
    if (signal?.aborted) throw err;
    throw new ApiError('network', 0, null);
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', forwardAbort);
  }

  if (response.status === 204) return undefined as T;

  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    // Empty or non-JSON body. Fine for errors; fatal for a success that should carry data.
    if (response.ok) throw new ApiError('network', response.status, null);
  }

  if (!response.ok) {
    const { detail, fieldErrors } = parseErrorBody(data);
    // Only a request that carried a token means "your session ended". A wrong password on the
    // login form is also a 401, but there was no token, so it must not sign anyone out.
    if (response.status === 401 && token) hooks.onUnauthorized();
    throw new ApiError(kindForStatus(response.status), response.status, detail, fieldErrors);
  }

  return data as T;
}

/** Short helpers used by the service modules. */
export const api = {
  get: <T>(path: string, options?: Omit<RequestOptions, 'method' | 'body'>) => request<T>(path, { ...options, method: 'GET' }),
  post: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) => request<T>(path, { ...options, method: 'POST', body }),
  patch: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) => request<T>(path, { ...options, method: 'PATCH', body }),
  delete: <T>(path: string, options?: Omit<RequestOptions, 'method' | 'body'>) => request<T>(path, { ...options, method: 'DELETE' }),
};
