import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, configureApi } from './client';
import { ApiError } from './errors';

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

let fetchMock: ReturnType<typeof vi.fn>;
let onUnauthorized: ReturnType<typeof vi.fn<() => void>>;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal('fetch', fetchMock);
  onUnauthorized = vi.fn<() => void>();
  configureApi({ getToken: () => null, onUnauthorized });
});
afterEach(() => vi.unstubAllGlobals());

const lastCall = () => fetchMock.mock.calls[fetchMock.mock.calls.length - 1] as [string, RequestInit];

describe('request building', () => {
  it('prefixes the base URL and builds the query string, skipping null and undefined', async () => {
    fetchMock.mockResolvedValue(json(200, []));
    await api.get('/lessons/x/content', { query: { level: 'beginner', skip: undefined, none: null, n: 2 } });
    expect(lastCall()[0]).toBe('/api/v1/lessons/x/content?level=beginner&n=2');
  });
  it('sends JSON bodies with a content type', async () => {
    fetchMock.mockResolvedValue(json(200, {}));
    await api.post('/auth/login', { email: 'a@b.co', password: 'pw' }, { auth: false });
    const [, init] = lastCall();
    expect(init.method).toBe('POST');
    expect(init.body).toBe('{"email":"a@b.co","password":"pw"}');
    expect((init.headers as Record<string, string>)['Content-Type']).toBe('application/json');
  });
});

describe('authorization header', () => {
  it('attaches the bearer token when signed in', async () => {
    configureApi({ getToken: () => 'tok123' });
    fetchMock.mockResolvedValue(json(200, {}));
    await api.get('/users/me');
    expect((lastCall()[1].headers as Record<string, string>).Authorization).toBe('Bearer tok123');
  });
  it('omits it for public calls even when a token exists', async () => {
    configureApi({ getToken: () => 'tok123' });
    fetchMock.mockResolvedValue(json(200, {}));
    await api.post('/auth/login', {}, { auth: false });
    expect((lastCall()[1].headers as Record<string, string>).Authorization).toBeUndefined();
  });
});

describe('error handling', () => {
  it('maps a failed fetch to a network error', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    await expect(api.get('/health')).rejects.toMatchObject({ kind: 'network', status: 0 });
  });
  it('maps 422 to validation with field errors', async () => {
    fetchMock.mockResolvedValue(json(422, { detail: [{ loc: ['body', 'password'], msg: 'too short' }] }));
    const err = await api.post('/auth/register', {}, { auth: false }).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ kind: 'validation', status: 422, fieldErrors: { password: 'too short' } });
  });
  it('treats a non-JSON success body as an error', async () => {
    fetchMock.mockResolvedValue(new Response('<html>', { status: 200 }));
    await expect(api.get('/health')).rejects.toMatchObject({ kind: 'network' });
  });
  it('handles 204 with no body', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await expect(api.delete('/x')).resolves.toBeUndefined();
  });
  it('rethrows a caller abort unchanged', async () => {
    const ctl = new AbortController();
    fetchMock.mockImplementation((_u: string, init: RequestInit) => new Promise((_res, rej) => init.signal!.addEventListener('abort', () => rej(init.signal!.reason))));
    const p = api.get('/slow', { signal: ctl.signal });
    ctl.abort(new DOMException('cancelled', 'AbortError'));
    await expect(p).rejects.toMatchObject({ name: 'AbortError' });
  });
  it('times out as a network error', async () => {
    fetchMock.mockImplementation((_u: string, init: RequestInit) => new Promise((_res, rej) => init.signal!.addEventListener('abort', () => rej(init.signal!.reason))));
    await expect(api.get('/slow', { timeoutMs: 20 })).rejects.toMatchObject({ kind: 'network' });
  });
});

describe('401 handling', () => {
  it('signs out when a request that carried a token is rejected', async () => {
    configureApi({ getToken: () => 'expired' });
    fetchMock.mockResolvedValue(json(401, { detail: 'Invalid token' }));
    await expect(api.get('/users/me')).rejects.toMatchObject({ kind: 'unauthorized' });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });
  it('does not sign out on a wrong password (no token was sent)', async () => {
    fetchMock.mockResolvedValue(json(401, { detail: 'Invalid email or password' }));
    await expect(api.post('/auth/login', {}, { auth: false })).rejects.toMatchObject({ kind: 'unauthorized', detail: 'Invalid email or password' });
    expect(onUnauthorized).not.toHaveBeenCalled();
  });
  it('does not sign out on 403', async () => {
    configureApi({ getToken: () => 'tok' });
    fetchMock.mockResolvedValue(json(403, { detail: 'Forbidden' }));
    await expect(api.get('/admin/users')).rejects.toMatchObject({ kind: 'forbidden' });
    expect(onUnauthorized).not.toHaveBeenCalled();
  });
});
