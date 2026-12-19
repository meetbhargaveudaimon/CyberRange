import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { configureApi } from './client';
import { ApiError } from './errors';
import { clampHistoryLimit, fetchXpHistory, fetchXpSummary, parseXpHistory, parseXpSummary } from './xp';
import { XP_ACTIVE_TODAY, XP_FRESH_LEARNER, XP_GOAL_MET, XP_HISTORY, XP_STREAK_AT_RISK } from './xp.fixtures';

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

let fetchMock: ReturnType<typeof vi.fn>;
let onUnauthorized: ReturnType<typeof vi.fn<() => void>>;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal('fetch', fetchMock);
  onUnauthorized = vi.fn<() => void>();
  configureApi({ getToken: () => 'tok123', onUnauthorized });
});
afterEach(() => vi.unstubAllGlobals());

const lastCall = () => fetchMock.mock.calls[fetchMock.mock.calls.length - 1] as [string, RequestInit];
const headersOf = (init: RequestInit) => init.headers as Record<string, string>;

describe('fetchXpSummary', () => {
  it('calls GET /progress/xp with the bearer token and returns the parsed summary', async () => {
    fetchMock.mockResolvedValue(json(200, XP_ACTIVE_TODAY));
    await expect(fetchXpSummary()).resolves.toEqual(XP_ACTIVE_TODAY);
    const [url, init] = lastCall();
    expect(url).toBe('/api/v1/progress/xp');
    expect(init.method).toBe('GET');
    expect(headersOf(init).Authorization).toBe('Bearer tok123');
  });

  it('accepts a real-shaped body for every state: new learner, streak at risk, goal met', async () => {
    for (const body of [XP_FRESH_LEARNER, XP_STREAK_AT_RISK, XP_GOAL_MET]) {
      fetchMock.mockResolvedValue(json(200, body));
      await expect(fetchXpSummary()).resolves.toEqual(body);
    }
  });

  it('puts no user id in the URL: the server reads the user from the token', async () => {
    fetchMock.mockResolvedValue(json(200, XP_FRESH_LEARNER));
    await fetchXpSummary();
    expect(lastCall()[0]).not.toMatch(/[0-9a-f]{8}-[0-9a-f]{4}/);
  });

  it('passes the abort signal through and does not report a cancel as a failure', async () => {
    const controller = new AbortController();
    fetchMock.mockImplementation((_url: string, init: RequestInit) => new Promise((_resolve, reject) => {
      init.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
    }));
    const pending = fetchXpSummary(controller.signal);
    controller.abort();
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' });
  });

  it('turns a 401 into an unauthorized error and tells the auth layer the session ended', async () => {
    fetchMock.mockResolvedValue(json(401, { detail: 'Could not validate credentials' }));
    await expect(fetchXpSummary()).rejects.toMatchObject({ kind: 'unauthorized', status: 401 });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it('turns a 403 (instructor or admin) into a forbidden error without signing out', async () => {
    fetchMock.mockResolvedValue(json(403, { detail: 'Not enough permissions' }));
    await expect(fetchXpSummary()).rejects.toMatchObject({ kind: 'forbidden', status: 403 });
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it('turns the backend 503 into a server error', async () => {
    fetchMock.mockResolvedValue(json(503, { detail: 'The service is temporarily unavailable. Please try again shortly.' }));
    await expect(fetchXpSummary()).rejects.toMatchObject({ kind: 'server', status: 503 });
  });

  it('turns an unreachable server into a network error', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    await expect(fetchXpSummary()).rejects.toMatchObject({ kind: 'network' });
  });

  it('rejects a 200 whose body is not an XP summary, so bad data never reaches the screen', async () => {
    fetchMock.mockResolvedValue(json(200, { total_xp: 'lots' }));
    await expect(fetchXpSummary()).rejects.toBeInstanceOf(ApiError);
  });
});

describe('parseXpSummary', () => {
  const valid = () => ({ ...XP_ACTIVE_TODAY }) as Record<string, unknown>;

  it('returns exactly the known fields and drops anything extra', () => {
    expect(parseXpSummary({ ...valid(), freezes: 1, secret: 'x' })).toEqual(XP_ACTIVE_TODAY);
  });

  it.each([null, undefined, 'text', 42, [], true])('rejects %j', (value) => {
    expect(() => parseXpSummary(value)).toThrow(ApiError);
  });

  it.each(['total_xp', 'level', 'level_start_xp', 'next_level_xp', 'xp_into_level', 'xp_to_next_level', 'daily_goal_xp', 'today_xp', 'goal_met', 'streak_days', 'day_timezone'])(
    'rejects a summary with %s missing',
    (field) => {
      const body = valid();
      delete body[field];
      expect(() => parseXpSummary(body)).toThrow(ApiError);
    },
  );

  it.each([
    ['total_xp', -1],
    ['total_xp', 1.5],
    ['total_xp', Number.NaN],
    ['total_xp', '130'],
    ['level', 0],
    ['next_level_xp', 0],
    ['xp_to_next_level', 0],
    ['daily_goal_xp', 0],
    ['today_xp', -5],
    ['streak_days', -1],
    ['goal_met', 'false'],
    ['day_timezone', ''],
    ['day_timezone', 5],
  ])('rejects %s = %j', (field, bad) => {
    expect(() => parseXpSummary({ ...valid(), [field]: bad })).toThrow(ApiError);
  });

  it('rejects a level whose next threshold is not above its start, which would divide by zero in the bar', () => {
    expect(() => parseXpSummary({ ...valid(), level_start_xp: 300, next_level_xp: 300 })).toThrow(ApiError);
  });

  it('reports the failure as an ApiError the UI can show, not a TypeError', () => {
    try {
      parseXpSummary({});
      throw new Error('expected a throw');
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      expect((err as ApiError).kind).toBe('unknown');
      expect((err as ApiError).userMessage).toBe('Something went wrong. Please try again.');
    }
  });
});

describe('fetchXpHistory', () => {
  it('calls GET /progress/xp/history with the limit and the bearer token', async () => {
    fetchMock.mockResolvedValue(json(200, XP_HISTORY));
    await expect(fetchXpHistory(5)).resolves.toEqual(XP_HISTORY);
    const [url, init] = lastCall();
    expect(url).toBe('/api/v1/progress/xp/history?limit=5');
    expect(headersOf(init).Authorization).toBe('Bearer tok123');
  });

  it('defaults to 10 entries', async () => {
    fetchMock.mockResolvedValue(json(200, { awards: [] }));
    await fetchXpHistory();
    expect(lastCall()[0]).toBe('/api/v1/progress/xp/history?limit=10');
  });

  it('returns an empty list for a learner with no awards', async () => {
    fetchMock.mockResolvedValue(json(200, { awards: [] }));
    await expect(fetchXpHistory()).resolves.toEqual({ awards: [] });
  });

  it('keeps the server order (newest first)', async () => {
    fetchMock.mockResolvedValue(json(200, XP_HISTORY));
    const { awards } = await fetchXpHistory();
    const times = awards.map((a) => Date.parse(a.created_at));
    expect(times).toEqual([...times].sort((a, b) => b - a));
  });

  it('maps a 403 to forbidden and a 401 to unauthorized', async () => {
    fetchMock.mockResolvedValue(json(403, { detail: 'Not enough permissions' }));
    await expect(fetchXpHistory()).rejects.toMatchObject({ kind: 'forbidden' });
    fetchMock.mockResolvedValue(json(401, { detail: 'Could not validate credentials' }));
    await expect(fetchXpHistory()).rejects.toMatchObject({ kind: 'unauthorized' });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });
});

describe('clampHistoryLimit', () => {
  it.each([
    [1, 1],
    [10, 10],
    [50, 50],
    [0, 1],
    [-3, 1],
    [51, 50],
    [1000, 50],
    [7.9, 7],
    [Number.NaN, 10],
    [Number.POSITIVE_INFINITY, 10],
  ])('%j becomes %j', (input, expected) => {
    expect(clampHistoryLimit(input)).toBe(expected);
  });

  it('sends the corrected value instead of a limit the backend would reject with 422', async () => {
    fetchMock.mockResolvedValue(json(200, { awards: [] }));
    await fetchXpHistory(500);
    expect(lastCall()[0]).toBe('/api/v1/progress/xp/history?limit=50');
  });
});

describe('parseXpHistory', () => {
  it('accepts the three source types', () => {
    expect(parseXpHistory(XP_HISTORY).awards.map((a) => a.source_type)).toEqual(['assessment', 'lesson', 'activity']);
  });

  it.each([null, {}, { awards: 'nope' }, []])('rejects %j', (value) => {
    expect(() => parseXpHistory(value)).toThrow(ApiError);
  });

  it.each([
    ['source_type', 'lab'],
    ['source_type', 7],
    ['amount', 0],
    ['amount', -10],
    ['amount', 2.5],
    ['label', null],
    ['created_at', 'not a date'],
    ['created_at', 1700000000],
  ])('rejects an entry with %s = %j', (field, bad) => {
    const entry = { ...XP_HISTORY.awards[0], [field]: bad };
    expect(() => parseXpHistory({ awards: [entry] })).toThrow(ApiError);
  });

  it('drops fields it does not know', () => {
    const parsed = parseXpHistory({ awards: [{ ...XP_HISTORY.awards[0], source_id: 'leak' }] });
    expect(Object.keys(parsed.awards[0]).sort()).toEqual(['amount', 'created_at', 'label', 'source_type']);
  });
});
