import { describe, expect, it } from 'vitest';
import type { XpSummary } from '../api/types';
import { XP_ACTIVE_TODAY, XP_FRESH_LEARNER, XP_GOAL_MET, XP_STREAK_AT_RISK } from '../api/xp.fixtures';
import { dashboardSubtitle, formatAwardTime } from './xpPageText';
import type { ResourceView } from './xpState';

const ready = (data: XpSummary): ResourceView<XpSummary> => ({ kind: 'ready', data, fetchedAt: 1, refreshing: false, failure: null });

describe('dashboardSubtitle', () => {
  it('says nothing about the streak until the server has answered', () => {
    for (const v of [{ kind: 'loading' }, { kind: 'error', failure: { kind: 'server', message: 'x' } }, { kind: 'not_applicable' }, { kind: 'signed_out' }] as ResourceView<XpSummary>[]) {
      expect(dashboardSubtitle(v)).toBe('Pick up where you left off.');
    }
  });

  it('a waiting streak: any XP keeps it', () => {
    expect(dashboardSubtitle(ready(XP_STREAK_AT_RISK))).toBe('Your 3-day streak is waiting. Earn any XP today to keep it.');
  });

  it('any XP today keeps the streak, below or above the goal', () => {
    expect(dashboardSubtitle(ready(XP_ACTIVE_TODAY))).toBe('Streak kept for today. Anything more is a bonus.');
    expect(dashboardSubtitle(ready(XP_GOAL_MET))).toBe('Streak kept for today. Anything more is a bonus.');
  });

  it('no streak and nothing earned: starting one takes any XP, and it is not called "safe"', () => {
    const t = dashboardSubtitle(ready(XP_FRESH_LEARNER));
    expect(t).toBe('Earn any XP today to start a streak.');
    expect(t).not.toMatch(/safe/i);
  });
});

describe('formatAwardTime', () => {
  it('shows the time in Asia/Kolkata, whatever the browser zone is', () => {
    expect(formatAwardTime('2026-12-15T11:02:00Z')).toMatch(/^15 Dec,? 4:32 pm$/i);
  });

  it('an award just after UTC evening is on the next calendar day in IST', () => {
    // 20:00 UTC on 15 Dec is 01:30 IST on 16 Dec.
    expect(formatAwardTime('2026-12-15T20:00:00Z')).toMatch(/^16 Dec,? 1:30 am$/i);
  });

  it('accepts the backend\'s microsecond timestamps', () => {
    expect(formatAwardTime('2026-12-15T09:30:05.123456Z')).toMatch(/^15 Dec,? 3:00 pm$/i);
  });

  it('an unparseable timestamp gives an empty string, not "Invalid Date"', () => {
    expect(formatAwardTime('not a date')).toBe('');
  });
});
