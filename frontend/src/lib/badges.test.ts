import { describe, expect, it } from 'vitest';
import { XP_ACTIVE_TODAY, XP_FRESH_LEARNER } from '../api/xp.fixtures';
import type { XpSummary } from '../api/types';
import { BADGES, earnedIds, isEarned, serverBadgeInput, type BadgeState, type ServerBadgeInput } from './badges';
import type { ResourceView } from './xpState';

const get = (id: string) => BADGES.find((b) => b.id === id)!;
const ready = (streak: number, level: number): ServerBadgeInput => ({ status: 'ready', streak, level });
const state = (server: ServerBadgeInput, solved: string[] = [], done: string[] = []): BadgeState => ({ server, demo: { solved, done } });
const view = (data: XpSummary): ResourceView<XpSummary> => ({ kind: 'ready', data, fetchedAt: 1, refreshing: false, failure: null });

describe('badge sources', () => {
  it('streak and level badges read the server; the rest read the demo checklists', () => {
    expect(BADGES.filter((b) => b.source === 'server').map((b) => b.id)).toEqual(['on-fire', 'week-warrior', 'operator']);
    expect(BADGES.filter((b) => b.source === 'demo').map((b) => b.id)).toEqual(['first-steps', 'quiz-ace', 'lab-initiate', 'first-flag', 'flag-hunter']);
  });
});

describe('server badges', () => {
  it('use the server streak and the server level', () => {
    expect(get('on-fire').progress(state(ready(2, 1)))).toEqual({ kind: 'known', have: 2, need: 3 });
    expect(isEarned(get('on-fire'), state(ready(3, 1)))).toBe(true);
    expect(isEarned(get('week-warrior'), state(ready(6, 9)))).toBe(false);
    expect(isEarned(get('week-warrior'), state(ready(7, 1)))).toBe(true);
    expect(get('operator').progress(state(ready(0, 4)))).toEqual({ kind: 'known', have: 4, need: 5 });
    expect(isEarned(get('operator'), state(ready(0, 5)))).toBe(true);
  });

  it.each(['loading', 'unavailable', 'not_applicable'] as const)('while the server data is %s they are unknown: never earned, never 0 of N', (status) => {
    for (const id of ['on-fire', 'week-warrior', 'operator']) {
      const p = get(id).progress(state({ status }));
      expect(p).toEqual({ kind: status });
      expect(isEarned(get(id), state({ status }))).toBe(false);
    }
  });

  it('demo data cannot earn a server badge', () => {
    // Many flags and lessons locally, but no server data: still no streak or level badge.
    const s = state({ status: 'unavailable' }, ['c1', 'c2', 'c3'], ['lesson:a', 'lab:b', 'quiz-perfect:q']);
    expect(earnedIds(s)).toEqual(['first-steps', 'quiz-ace', 'lab-initiate', 'first-flag', 'flag-hunter']);
  });
});

describe('demo badges', () => {
  it('count checklist keys and solved flags, whatever the server says', () => {
    for (const server of [ready(0, 1), { status: 'loading' } as const, { status: 'not_applicable' } as const]) {
      expect(get('first-steps').progress(state(server, [], ['lesson:m1']))).toEqual({ kind: 'known', have: 1, need: 1 });
      expect(get('quiz-ace').progress(state(server, [], ['quiz-perfect:q1']))).toEqual({ kind: 'known', have: 1, need: 1 });
      expect(get('lab-initiate').progress(state(server, [], []))).toEqual({ kind: 'known', have: 0, need: 1 });
      expect(get('flag-hunter').progress(state(server, ['a', 'b'], []))).toEqual({ kind: 'known', have: 2, need: 3 });
    }
  });

  it('an empty demo store earns nothing (there are no seeded achievements)', () => {
    expect(earnedIds(state(ready(0, 1)))).toEqual([]);
  });
});

describe('serverBadgeInput', () => {
  it('ready carries the server streak and level, not anything computed from XP', () => {
    expect(serverBadgeInput(view(XP_ACTIVE_TODAY))).toEqual({ status: 'ready', streak: 3, level: 2 });
    expect(serverBadgeInput(view(XP_FRESH_LEARNER))).toEqual({ status: 'ready', streak: 0, level: 1 });
    // A level that disagrees with total_xp is still reported as the server said.
    expect(serverBadgeInput(view({ ...XP_ACTIVE_TODAY, total_xp: 99999, level: 2 }))).toMatchObject({ level: 2 });
  });

  it('keeps the last good data when a later refresh failed', () => {
    const v: ResourceView<XpSummary> = { kind: 'ready', data: XP_ACTIVE_TODAY, fetchedAt: 1, refreshing: false, failure: { kind: 'server', message: 'x' } };
    expect(serverBadgeInput(v)).toEqual({ status: 'ready', streak: 3, level: 2 });
  });

  it('maps every other state to a status, never to ready', () => {
    expect(serverBadgeInput({ kind: 'loading' })).toEqual({ status: 'loading' });
    expect(serverBadgeInput({ kind: 'error', failure: { kind: 'network', message: 'x' } })).toEqual({ status: 'unavailable' });
    expect(serverBadgeInput({ kind: 'not_applicable' })).toEqual({ status: 'not_applicable' });
    expect(serverBadgeInput({ kind: 'signed_out' })).toEqual({ status: 'not_applicable' });
  });
});
