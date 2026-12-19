import { describe, expect, it } from 'vitest';
import type { XpSummary } from '../api/types';
import { XP_ACTIVE_TODAY, XP_FRESH_LEARNER, XP_GOAL_MET, XP_STREAK_AT_RISK } from '../api/xp.fixtures';
import { dailyGoalMessage, dailyGoalPct, dayInTimezone, levelBarPct, levelView, streakAtRisk, weekDays } from './xpView';

const summary = (over: Partial<XpSummary>): XpSummary => ({ ...XP_FRESH_LEARNER, ...over });

describe('levelBarPct', () => {
  it('is 0 for a new learner and uses the server span, not a client formula', () => {
    expect(levelBarPct(XP_FRESH_LEARNER)).toBe(0);
    // level 2 spans 100 to 300 (200 XP); 30 XP into it is 15%
    expect(levelBarPct(XP_ACTIVE_TODAY)).toBe(15);
  });
  it('rounds down, so one XP short of the next level never shows a full bar', () => {
    expect(levelBarPct({ level_start_xp: 0, next_level_xp: 100, xp_into_level: 99 })).toBe(99);
    expect(levelBarPct({ level_start_xp: 1500, next_level_xp: 2100, xp_into_level: 599 })).toBe(99);
  });
  it('stays within 0 and 100 and survives a zero or negative span', () => {
    expect(levelBarPct({ level_start_xp: 0, next_level_xp: 100, xp_into_level: 250 })).toBe(100);
    expect(levelBarPct({ level_start_xp: 100, next_level_xp: 100, xp_into_level: 5 })).toBe(0);
    expect(levelBarPct({ level_start_xp: 200, next_level_xp: 100, xp_into_level: 5 })).toBe(0);
  });
});

describe('levelView', () => {
  it('takes level and bar numbers from the server and the rank name from the level', () => {
    expect(levelView(XP_ACTIVE_TODAY)).toMatchObject({ level: 2, pct: 15, xpIntoLevel: 30, xpForLevel: 200, xpToNext: 170, rank: { name: 'Rookie' }, nextRank: { name: 'Scout' } });
  });
  it('has no next rank at the top', () => {
    expect(levelView(summary({ level: 20, level_start_xp: 19000, next_level_xp: 21000, xp_into_level: 0, xp_to_next_level: 2000 })).nextRank).toBeUndefined();
  });
});

describe('dailyGoalPct', () => {
  it('is 0 with no XP today, partial in between and 100 only once the goal is met', () => {
    expect(dailyGoalPct(XP_FRESH_LEARNER)).toBe(0);
    expect(dailyGoalPct({ today_xp: 25, daily_goal_xp: 50 })).toBe(50);
    expect(dailyGoalPct({ today_xp: 49, daily_goal_xp: 50 })).toBe(98);
    expect(dailyGoalPct({ today_xp: 50, daily_goal_xp: 50 })).toBe(100);
    expect(dailyGoalPct({ today_xp: 60, daily_goal_xp: 50 })).toBe(100);
  });
  it('does not divide by zero', () => {
    expect(dailyGoalPct({ today_xp: 10, daily_goal_xp: 0 })).toBe(0);
  });
});

describe('streakAtRisk', () => {
  it('is true only with a streak and no XP yet today', () => {
    expect(streakAtRisk(XP_STREAK_AT_RISK)).toBe(true);
    expect(streakAtRisk(XP_ACTIVE_TODAY)).toBe(false);
    expect(streakAtRisk(XP_FRESH_LEARNER)).toBe(false);
  });
});

describe('dailyGoalMessage (decision D4: any XP keeps the streak; the goal is separate)', () => {
  it('asks for any XP, not the goal, to keep a streak', () => {
    expect(dailyGoalMessage(XP_STREAK_AT_RISK)).toBe('Earn any XP today to keep your 3-day streak. Daily goal: 50 XP.');
  });
  it('invites a new learner to start a streak', () => {
    expect(dailyGoalMessage(XP_FRESH_LEARNER)).toBe('Earn any XP today to start a streak. Daily goal: 50 XP.');
  });
  it('encourages partial progress without implying the streak is at stake', () => {
    expect(dailyGoalMessage(summary({ today_xp: 10, streak_days: 1 }))).toBe('Good start. 40 XP to the daily goal.');
    expect(dailyGoalMessage(XP_ACTIVE_TODAY)).toBe('Almost there. 25 XP to the daily goal.');
  });
  it('confirms the goal, with bonus XP when over', () => {
    expect(dailyGoalMessage(summary({ today_xp: 50, goal_met: true, streak_days: 2 }))).toBe('Daily goal reached. Your streak is safe.');
    expect(dailyGoalMessage(XP_GOAL_MET)).toBe('Daily goal reached. Your streak is safe, and you have 10 bonus XP today.');
  });
  it('never tells the learner they must earn the goal to keep the streak', () => {
    for (const s of [XP_FRESH_LEARNER, XP_ACTIVE_TODAY, XP_STREAK_AT_RISK, XP_GOAL_MET]) {
      expect(dailyGoalMessage(s)).not.toMatch(/Earn 50 XP/);
    }
  });
});

describe('dayInTimezone (the server day, not the browser day)', () => {
  it('reads the Asia/Kolkata calendar date and weekday', () => {
    // Tuesday 15 Dec 2026, 12:00 IST
    expect(dayInTimezone(new Date('2026-12-15T06:30:00Z'))).toEqual({ dateKey: '2026-12-15', weekdayIndex: 1 });
  });
  it('rolls over at 00:00 IST, which is 18:30 UTC the evening before', () => {
    expect(dayInTimezone(new Date('2026-12-15T18:29:59Z'), 'Asia/Kolkata')).toEqual({ dateKey: '2026-12-15', weekdayIndex: 1 });
    expect(dayInTimezone(new Date('2026-12-15T18:30:00Z'), 'Asia/Kolkata')).toEqual({ dateKey: '2026-12-16', weekdayIndex: 2 });
  });
  it('differs from UTC and from other zones at the same instant', () => {
    const instant = new Date('2026-12-15T20:00:00Z');
    expect(dayInTimezone(instant, 'Asia/Kolkata').dateKey).toBe('2026-12-16');
    expect(dayInTimezone(instant, 'UTC').dateKey).toBe('2026-12-15');
    expect(dayInTimezone(instant, 'America/Los_Angeles').dateKey).toBe('2026-12-15');
  });
  it('numbers Monday as 0 and Sunday as 6', () => {
    expect(dayInTimezone(new Date('2026-12-14T06:30:00Z')).weekdayIndex).toBe(0); // Monday
    expect(dayInTimezone(new Date('2026-12-20T06:30:00Z')).weekdayIndex).toBe(6); // Sunday
  });
  it('falls back to the project zone for a zone name this browser does not know', () => {
    expect(dayInTimezone(new Date('2026-12-15T18:30:00Z'), 'Not/AZone').dateKey).toBe('2026-12-16');
  });
});

describe('weekDays (only what streak_days and today_xp can prove)', () => {
  // Wednesday 16 Dec 2026, 12:00 IST: index 2
  const WED = new Date('2026-12-16T06:30:00Z');
  const states = (s: Partial<XpSummary>, now = WED) => weekDays(summary(s), now).map((d) => d.state);

  it('always returns Monday to Sunday with one letter and one full name each', () => {
    const days = weekDays(XP_FRESH_LEARNER, WED);
    expect(days.map((d) => d.label).join('')).toBe('MTWTFSS');
    expect(days.map((d) => d.name)).toEqual(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']);
    expect(days.filter((d) => d.isToday).map((d) => d.name)).toEqual(['Wednesday']);
  });

  it('does not show today as earned when today_xp is zero, even with a streak', () => {
    const days = weekDays(XP_STREAK_AT_RISK, WED); // streak 3, nothing today
    expect(days[2]).toMatchObject({ isToday: true, state: 'today_pending' });
  });

  it('shows today as earned only when today_xp is above zero', () => {
    expect(states({ today_xp: 5, streak_days: 1 })[2]).toBe('earned');
    expect(states({ today_xp: 0, streak_days: 0 })[2]).toBe('today_pending');
  });

  it('a new learner has nothing earned: no past day is claimed, future days are upcoming', () => {
    expect(states({})).toEqual(['unverified', 'unverified', 'today_pending', 'upcoming', 'upcoming', 'upcoming', 'upcoming']);
  });

  it('with XP today, the streak run ends today', () => {
    // streak 2 and XP today: Tue and Wed
    expect(states({ today_xp: 5, streak_days: 2 })).toEqual(['unverified', 'earned', 'earned', 'upcoming', 'upcoming', 'upcoming', 'upcoming']);
  });

  it('with no XP yet today, the streak run ends yesterday and today stays pending', () => {
    // streak 2 and nothing today: Mon and Tue
    expect(states({ today_xp: 0, streak_days: 2 })).toEqual(['earned', 'earned', 'today_pending', 'upcoming', 'upcoming', 'upcoming', 'upcoming']);
  });

  it('marks earlier days outside the streak as unverified, never as missed', () => {
    const states_ = states({ today_xp: 5, streak_days: 1 });
    expect(states_.slice(0, 2)).toEqual(['unverified', 'unverified']);
    expect(states_).not.toContain('missed');
  });

  it('a streak longer than the week fills every earlier day of this week', () => {
    expect(states({ today_xp: 5, streak_days: 30 }).slice(0, 3)).toEqual(['earned', 'earned', 'earned']);
  });

  it('on Monday there are no earlier days to claim', () => {
    const mon = new Date('2026-12-14T06:30:00Z');
    expect(states({ today_xp: 0, streak_days: 5 }, mon)).toEqual(['today_pending', 'upcoming', 'upcoming', 'upcoming', 'upcoming', 'upcoming', 'upcoming']);
  });

  it('on Sunday the whole week can be earned', () => {
    const sun = new Date('2026-12-20T06:30:00Z');
    expect(states({ today_xp: 5, streak_days: 7 }, sun).every((s) => s === 'earned')).toBe(true);
  });

  it('survives an inconsistent summary: XP today but streak 0 still shows today, nothing else', () => {
    expect(states({ today_xp: 5, streak_days: 0 })).toEqual(['unverified', 'unverified', 'earned', 'upcoming', 'upcoming', 'upcoming', 'upcoming']);
  });

  it('uses the server day: just after 00:00 IST the row has moved to the new weekday', () => {
    const justBeforeMidnight = new Date('2026-12-15T18:29:00Z'); // Tue 23:59 IST
    const justAfterMidnight = new Date('2026-12-15T18:31:00Z'); // Wed 00:01 IST
    expect(weekDays(XP_FRESH_LEARNER, justBeforeMidnight).find((d) => d.isToday)?.name).toBe('Tuesday');
    expect(weekDays(XP_FRESH_LEARNER, justAfterMidnight).find((d) => d.isToday)?.name).toBe('Wednesday');
  });
});
