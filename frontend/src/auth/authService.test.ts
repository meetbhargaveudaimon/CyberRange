import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { configureApi } from '../api/client';
import { ApiError } from '../api/errors';
import { clearToken, getToken, resetSessionForTests } from '../lib/session';
import { restoreSession, signIn, signOut, signUp } from './authService';

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const USER = { id: 'u1', full_name: 'Ada Lovelace', email: 'ada@example.com', role: 'learner', is_active: true, created_at: '2026-11-28T00:00:00Z' };
const TOKEN = 'header.payload.signature';

let store: Map<string, string>;
let fetchMock: ReturnType<typeof vi.fn>;
let onUnauthorized: ReturnType<typeof vi.fn<() => void>>;

const calls = () => fetchMock.mock.calls as Array<[string, RequestInit]>;
const authHeader = (i: number) => (calls()[i][1].headers as Record<string, string>).Authorization;

beforeEach(() => {
  store = new Map();
  vi.stubGlobal('sessionStorage', {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => { store.set(k, v); },
    removeItem: (k: string) => { store.delete(k); },
  });
  fetchMock = vi.fn();
  vi.stubGlobal('fetch', fetchMock);
  onUnauthorized = vi.fn<() => void>();
  configureApi({ getToken, onUnauthorized });
  resetSessionForTests();
});
afterEach(() => vi.unstubAllGlobals());

describe('login', () => {
  it('stores the token in memory and sessionStorage and returns the user', async () => {
    fetchMock.mockResolvedValue(json(200, { access_token: TOKEN, token_type: 'bearer', user: USER }));
    const res = await signIn('  ada@example.com ', 'secret-pw');
    expect(res.user.email).toBe('ada@example.com');
    expect(getToken()).toBe(TOKEN);
    expect(store.get('cr-access-token')).toBe(TOKEN);
    expect(calls()[0][0]).toBe('/api/v1/auth/login');
    expect(JSON.parse(calls()[0][1].body as string)).toEqual({ email: 'ada@example.com', password: 'secret-pw' });
  });
  it('rejects invalid credentials without storing anything or signing out', async () => {
    fetchMock.mockResolvedValue(json(401, { detail: 'Invalid email or password' }));
    await expect(signIn('ada@example.com', 'wrong')).rejects.toMatchObject({ kind: 'unauthorized', detail: 'Invalid email or password' });
    expect(getToken()).toBeNull();
    expect(store.size).toBe(0);
    expect(onUnauthorized).not.toHaveBeenCalled();
  });
  it('reports an inactive account (403) and stores nothing', async () => {
    fetchMock.mockResolvedValue(json(403, { detail: 'Account is inactive' }));
    const err = await signIn('ada@example.com', 'pw').catch((e: unknown) => e as ApiError);
    expect(err).toMatchObject({ kind: 'forbidden', userMessage: 'Account is inactive' });
    expect(store.size).toBe(0);
  });
  it('reports a network failure', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    await expect(signIn('a@b.co', 'pw')).rejects.toMatchObject({ kind: 'network' });
  });
  it('surfaces validation errors as field errors', async () => {
    fetchMock.mockResolvedValue(json(422, { detail: [{ loc: ['body', 'email'], msg: 'not a valid email' }] }));
    await expect(signIn('bad', 'pw')).rejects.toMatchObject({ kind: 'validation', fieldErrors: { email: 'not a valid email' } });
  });
});

describe('registration', () => {
  it('registers, then logs in automatically', async () => {
    fetchMock
      .mockResolvedValueOnce(json(201, USER))
      .mockResolvedValueOnce(json(200, { access_token: TOKEN, token_type: 'bearer', user: USER }));
    const res = await signUp({ full_name: ' Ada Lovelace ', email: 'ada@example.com', password: 'secret-pw' });
    expect(res.status).toBe('signed_in');
    expect(calls().map((c) => c[0])).toEqual(['/api/v1/auth/register', '/api/v1/auth/login']);
    expect(JSON.parse(calls()[0][1].body as string).full_name).toBe('Ada Lovelace');
    expect(getToken()).toBe(TOKEN);
  });
  it('reports "created_only" when the account is created but automatic login fails', async () => {
    fetchMock.mockResolvedValueOnce(json(201, USER)).mockRejectedValueOnce(new TypeError('offline'));
    const res = await signUp({ full_name: 'Ada', email: 'ada@example.com', password: 'secret-pw' });
    expect(res.status).toBe('created_only');
    expect(getToken()).toBeNull();
  });
  it('does not try to log in when registration fails (duplicate email)', async () => {
    fetchMock.mockResolvedValue(json(409, { detail: 'An account with this email already exists' }));
    await expect(signUp({ full_name: 'Ada', email: 'ada@example.com', password: 'secret-pw' })).rejects.toMatchObject({ kind: 'conflict' });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe('session restoration', () => {
  it('with no stored token returns null and makes no request', async () => {
    expect(await restoreSession()).toBeNull();
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it('after a "reload", reads the token from sessionStorage and validates it with /users/me', async () => {
    fetchMock.mockResolvedValueOnce(json(200, { access_token: TOKEN, token_type: 'bearer', user: USER }));
    await signIn('ada@example.com', 'pw');
    resetSessionForTests(); // the memory copy is gone, as after a page reload
    fetchMock.mockResolvedValueOnce(json(200, USER));
    const restored = await restoreSession();
    expect(restored?.user.full_name).toBe('Ada Lovelace');
    expect(restored?.token).toBe(TOKEN);
    expect(calls()[1][0]).toBe('/api/v1/users/me');
    expect(authHeader(1)).toBe(`Bearer ${TOKEN}`);
  });
  it('clears an expired or invalid token', async () => {
    store.set('cr-access-token', 'expired.token.value');
    fetchMock.mockResolvedValue(json(401, { detail: 'Invalid or expired authentication credentials' }));
    expect(await restoreSession()).toBeNull();
    expect(store.size).toBe(0);
    expect(getToken()).toBeNull();
    expect(onUnauthorized).toHaveBeenCalledTimes(1); // the client also reported it
  });
  it('clears the token when the account has become inactive (403)', async () => {
    store.set('cr-access-token', TOKEN);
    fetchMock.mockResolvedValue(json(403, { detail: 'Account is inactive' }));
    expect(await restoreSession()).toBeNull();
    expect(store.size).toBe(0);
  });
  it('keeps the token when the server is unreachable, so a later reload can restore it', async () => {
    store.set('cr-access-token', TOKEN);
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    expect(await restoreSession()).toBeNull();
    expect(store.get('cr-access-token')).toBe(TOKEN);
  });
});

describe('logout', () => {
  it('clears memory and sessionStorage', async () => {
    fetchMock.mockResolvedValue(json(200, { access_token: TOKEN, token_type: 'bearer', user: USER }));
    await signIn('ada@example.com', 'pw');
    signOut();
    expect(getToken()).toBeNull();
    expect(store.size).toBe(0);
    resetSessionForTests();
    expect(getToken()).toBeNull(); // still gone after a "reload"
  });
});

describe('bearer token on API requests', () => {
  it('is attached to authenticated requests after login and absent after logout', async () => {
    const { api } = await import('../api/client');
    fetchMock.mockResolvedValueOnce(json(200, { access_token: TOKEN, token_type: 'bearer', user: USER }));
    await signIn('ada@example.com', 'pw');
    fetchMock.mockResolvedValueOnce(json(200, {}));
    await api.get('/progress/summary');
    expect(authHeader(1)).toBe(`Bearer ${TOKEN}`);
    expect(authHeader(0)).toBeUndefined(); // the login request itself carried no token
    clearToken();
    fetchMock.mockResolvedValueOnce(json(200, {}));
    await api.get('/progress/summary');
    expect(authHeader(2)).toBeUndefined();
  });
});

describe('storage unavailable', () => {
  it('still works from memory when sessionStorage throws', async () => {
    vi.stubGlobal('sessionStorage', { getItem: () => { throw new Error('blocked'); }, setItem: () => { throw new Error('blocked'); }, removeItem: () => { throw new Error('blocked'); } });
    resetSessionForTests();
    fetchMock.mockResolvedValue(json(200, { access_token: TOKEN, token_type: 'bearer', user: USER }));
    await signIn('ada@example.com', 'pw');
    expect(getToken()).toBe(TOKEN);
  });
});
