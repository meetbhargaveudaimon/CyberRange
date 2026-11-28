/**
 * Runs the real client against a real backend. Skipped unless CR_API_URL is set, for example:
 *   CR_API_URL=http://localhost:8000/api/v1 npm test
 * Use a disposable test database only. These tests create users with random e-mail addresses.
 */
import { beforeAll, describe, expect, it, vi } from 'vitest';
import type { ApiError } from './errors';

// Read from the environment without needing Node's type definitions in the browser tsconfig.
const BASE = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env.CR_API_URL;

describe.skipIf(!BASE)('API client against a live backend', () => {
  let api: typeof import('./client').api;
  let configureApi: typeof import('./client').configureApi;
  let checkApi: typeof import('./health').checkApi;
  let checkDatabase: typeof import('./health').checkDatabase;
  let token: string | null = null;
  const onUnauthorized = vi.fn<() => void>();
  const email = `vitest-${Date.now()}@example.com`;
  const password = 'Test-only-pw-123';

  beforeAll(async () => {
    // Node's fetch needs an absolute URL, so point the client straight at the backend.
    vi.stubEnv('VITE_API_BASE_URL', BASE!);
    ({ api, configureApi } = await import('./client'));
    ({ checkApi, checkDatabase } = await import('./health'));
    configureApi({ getToken: () => token, onUnauthorized });
  });

  it('health endpoints', async () => {
    expect(await checkApi()).toEqual({ status: 'healthy', service: 'CyberRange API' });
    expect(await checkDatabase()).toEqual({ status: 'healthy', database: 'connected' });
  });

  it('register returns 201 data and never a password', async () => {
    const user = await api.post<Record<string, unknown>>('/auth/register', { full_name: 'Vitest User', email, password }, { auth: false });
    expect(user).toMatchObject({ email, role: 'learner', is_active: true });
    expect(JSON.stringify(user)).not.toMatch(/password|hash/i);
  });

  it('duplicate register is a conflict', async () => {
    await expect(api.post('/auth/register', { full_name: 'Vitest User', email, password }, { auth: false }))
      .rejects.toMatchObject({ kind: 'conflict', status: 409 });
  });
  it('invalid register data gives field errors', async () => {
    const err = (await api.post<unknown>('/auth/register', { full_name: 'V', email: 'not-an-email', password: 'short' }, { auth: false }).catch((e: unknown) => e)) as ApiError;
    expect(err).toMatchObject({ kind: 'validation', status: 422 });
    expect(Object.keys(err.fieldErrors).sort()).toEqual(['email', 'full_name', 'password']);
  });

  it('wrong password is 401 and does not trigger sign-out', async () => {
    await expect(api.post('/auth/login', { email, password: 'wrong-password' }, { auth: false })).rejects.toMatchObject({ kind: 'unauthorized' });
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it('login returns a token and the user', async () => {
    const res = await api.post<{ access_token: string; token_type: string; user: { email: string } }>('/auth/login', { email, password }, { auth: false });
    expect(res.token_type).toBe('bearer');
    expect(res.user.email).toBe(email);
    token = res.access_token;
  });

  it('/users/me works with the token', async () => {
    expect(await api.get('/users/me')).toMatchObject({ email, role: 'learner' });
  });

  it('/users/me without a token is 401 and does not trigger sign-out', async () => {
    const saved = token; token = null;
    await expect(api.get('/users/me')).rejects.toMatchObject({ kind: 'unauthorized' });
    expect(onUnauthorized).not.toHaveBeenCalled();
    token = saved;
  });

  it('a bad token is 401 and triggers sign-out', async () => {
    const saved = token; token = 'not.a.real.token';
    await expect(api.get('/users/me')).rejects.toMatchObject({ kind: 'unauthorized' });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
    token = saved;
  });

  it('lists published learning paths (public)', async () => {
    const paths = await api.get<Array<{ id: string; title: string }>>('/learning-paths/', { auth: false });
    expect(paths.length).toBeGreaterThan(0);
    const detail = await api.get<{ courses: unknown[] }>(`/learning-paths/${paths[0].id}`, { auth: false });
    expect(Array.isArray(detail.courses)).toBe(true);
  });

  it('unknown learning path is 404', async () => {
    await expect(api.get('/learning-paths/00000000-0000-0000-0000-000000000000', { auth: false })).rejects.toMatchObject({ kind: 'not_found' });
  });

  it('a learner cannot use admin endpoints (403, no sign-out)', async () => {
    const before = onUnauthorized.mock.calls.length;
    await expect(api.get('/admin/users')).rejects.toMatchObject({ kind: 'forbidden', status: 403 });
    expect(onUnauthorized.mock.calls.length).toBe(before);
  });

  it('progress summary works for a new learner', async () => {
    expect(await api.get('/progress/summary')).toMatchObject({ completed: 0 });
  });
});

describe.skipIf(!BASE)('unreachable backend', () => {
  it('reports a network error', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://127.0.0.1:9/api/v1');
    vi.resetModules();
    const { api } = await import('./client');
    await expect(api.get('/health', { auth: false, timeoutMs: 3000 })).rejects.toMatchObject({ kind: 'network' });
  });
});
