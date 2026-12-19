/**
 * Opt-in: runs the real XP client against a real backend. Skipped unless CR_API_URL is set, for example:
 *   CR_API_URL=http://127.0.0.1:8000/api/v1 npm test
 * Use a backend that is connected to a disposable test database (cyberrange_test) only. These tests register
 * users with random e-mail addresses and, when CR_LESSON_ID is set, complete one activity.
 *
 * CR_LESSON_ID is the id of a seeded, published lesson. The learner API does not list lesson ids yet (that
 * belongs to the real lesson integration, Scope B), so the activity test takes the id from the environment
 * and is skipped when it is not given. It is never a failure to leave it out.
 */
import { beforeAll, describe, expect, it, vi } from 'vitest';

type Env = Record<string, string | undefined>;
const env = (globalThis as { process?: { env: Env } }).process?.env ?? {};
const BASE = env.CR_API_URL;
const LESSON_ID = env.CR_LESSON_ID;

interface Block { id: string; block_type: string }
interface Completion { is_completed: boolean; xp: { awarded: number; total_xp: number; awards: Array<{ amount: number }> } }

describe.skipIf(!BASE)('XP routes against a live backend', () => {
  let api: typeof import('./client').api;
  let configureApi: typeof import('./client').configureApi;
  let xp: typeof import('./xp');
  let token: string | null = null;
  const onUnauthorized = vi.fn<() => void>();
  const email = `vitest-xp-${Date.now()}@example.com`;
  const password = 'Test-only-pw-123';

  beforeAll(async () => {
    vi.stubEnv('VITE_API_BASE_URL', BASE!);
    ({ api, configureApi } = await import('./client'));
    xp = await import('./xp');
    configureApi({ getToken: () => token, onUnauthorized });
    await api.post('/auth/register', { full_name: 'Vitest XP User', email, password }, { auth: false });
    token = (await api.post<{ access_token: string }>('/auth/login', { email, password }, { auth: false })).access_token;
  });

  it('a fresh learner has zero XP, level 1, a 50 XP daily goal and the Asia/Kolkata day', async () => {
    const s = await xp.fetchXpSummary();
    expect(s).toMatchObject({ total_xp: 0, level: 1, level_start_xp: 0, xp_into_level: 0, daily_goal_xp: 50, today_xp: 0, goal_met: false, streak_days: 0, day_timezone: 'Asia/Kolkata' });
    expect(s.next_level_xp).toBeGreaterThan(0);
    expect(s.xp_to_next_level).toBe(s.next_level_xp - s.total_xp);
  });

  it('a fresh learner has an empty history', async () => {
    expect(await xp.fetchXpHistory()).toEqual({ awards: [] });
  });

  it('both routes refuse a request without a token (401) and do not sign the user out', async () => {
    const saved = token; token = null;
    await expect(xp.fetchXpSummary()).rejects.toMatchObject({ kind: 'unauthorized', status: 401 });
    await expect(xp.fetchXpHistory()).rejects.toMatchObject({ kind: 'unauthorized', status: 401 });
    expect(onUnauthorized).not.toHaveBeenCalled();
    token = saved;
  });

  it('the server rejects a history limit outside 1 to 50 (the client clamps, so this goes direct)', async () => {
    await expect(api.get('/progress/xp/history', { query: { limit: 51 } })).rejects.toMatchObject({ kind: 'validation', status: 422 });
    await expect(api.get('/progress/xp/history', { query: { limit: 0 } })).rejects.toMatchObject({ kind: 'validation', status: 422 });
  });

  it.skipIf(!LESSON_ID)('an activity completed through the API shows up in the next summary and history, and a repeat pays nothing', async () => {
    await api.post(`/progress/lessons/${LESSON_ID}/start`, { level: 'beginner' });
    const content = await api.get<{ content_blocks: Block[] }>(`/lessons/${LESSON_ID}/content`, { query: { level: 'beginner' }, auth: false });
    const text = content.content_blocks.find((b) => b.block_type === 'text');
    expect(text, 'the lesson needs a text block').toBeDefined();

    const done = await api.post<Completion>(`/progress/lessons/${LESSON_ID}/activities/${text!.id}/complete`, {});
    expect(done.is_completed).toBe(true);
    expect(done.xp.awarded).toBe(5);

    const summary = await xp.fetchXpSummary();
    expect(summary.total_xp).toBe(5);
    expect(summary.today_xp).toBe(5);
    expect(summary.streak_days).toBe(1);
    expect(summary.total_xp).toBe(done.xp.total_xp);

    const history = await xp.fetchXpHistory();
    expect(history.awards).toHaveLength(1);
    expect(history.awards[0]).toMatchObject({ source_type: 'activity', amount: 5 });
    expect(history.awards[0].label.length).toBeGreaterThan(0);

    const again = await api.post<Completion>(`/progress/lessons/${LESSON_ID}/activities/${text!.id}/complete`, {});
    expect(again.xp.awarded).toBe(0);
    expect((await xp.fetchXpSummary()).total_xp).toBe(5);
    expect((await xp.fetchXpHistory()).awards).toHaveLength(1);
  });
});
