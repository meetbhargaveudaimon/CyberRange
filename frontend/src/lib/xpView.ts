import type { XpSummary } from '../api/types';
import { nextRank, rankFor, type Rank } from './game';

/**
 * Pure display helpers for the server's XP summary. Nothing here calculates XP, levels or
 * streaks: the server does that. These only turn server values into what the screen needs
 * (a bar width, a rank name, a sentence, which weekday is today), so they are easy to test.
 */

/** The server's day zone. Used when a summary has not arrived yet or names a zone this browser does not know. */
export const DEFAULT_DAY_TIMEZONE = 'Asia/Kolkata';

type Level = Pick<XpSummary, 'level' | 'level_start_xp' | 'next_level_xp' | 'xp_into_level' | 'xp_to_next_level'>;
type Goal = Pick<XpSummary, 'today_xp' | 'daily_goal_xp' | 'goal_met'>;

const clampPct = (n: number) => Math.min(100, Math.max(0, n));

/** Width of the level bar, 0 to 100. Rounded down, so the bar is never full until the level is reached. */
export function levelBarPct(s: Pick<XpSummary, 'level_start_xp' | 'next_level_xp' | 'xp_into_level'>): number {
  const span = s.next_level_xp - s.level_start_xp;
  if (!(span > 0)) return 0;
  return clampPct(Math.floor((s.xp_into_level / span) * 100));
}

/** Width of the daily-goal bar, 0 to 100. Rounded down, so it only reads 100 once the goal is met. */
export function dailyGoalPct(s: Pick<XpSummary, 'today_xp' | 'daily_goal_xp'>): number {
  if (!(s.daily_goal_xp > 0)) return 0;
  return clampPct(Math.floor((s.today_xp / s.daily_goal_xp) * 100));
}

export interface LevelView {
  level: number;
  rank: Rank;
  /** The next rank up, or undefined at the top. */
  nextRank: Rank | undefined;
  pct: number;
  xpIntoLevel: number;
  xpForLevel: number;
  xpToNext: number;
}

/** Level, rank and bar numbers, all taken from the server's fields. The rank name is presentation only. */
export function levelView(s: Level): LevelView {
  return {
    level: s.level,
    rank: rankFor(s.level),
    nextRank: nextRank(s.level),
    pct: levelBarPct(s),
    xpIntoLevel: s.xp_into_level,
    xpForLevel: s.next_level_xp - s.level_start_xp,
    xpToNext: s.xp_to_next_level,
  };
}

/** True while a streak exists but nothing has been earned yet today. The learner still has the rest of today to keep it. */
export function streakAtRisk(s: Pick<XpSummary, 'streak_days' | 'today_xp'>): boolean {
  return s.streak_days > 0 && s.today_xp === 0;
}

/**
 * One sentence for the daily-goal card. Any XP earned today keeps the streak; the daily goal is a
 * separate target, so the wording never says the goal protects the streak.
 */
export function dailyGoalMessage(s: Goal & Pick<XpSummary, 'streak_days'>): string {
  const goal = s.daily_goal_xp;
  const left = Math.max(goal - s.today_xp, 0);

  if (s.goal_met) {
    const bonus = Math.max(s.today_xp - goal, 0);
    return bonus > 0 ? `Daily goal reached. Your streak is safe, and you have ${bonus} bonus XP today.` : 'Daily goal reached. Your streak is safe.';
  }
  if (s.today_xp === 0) {
    return s.streak_days > 0
      ? `Earn any XP today to keep your ${s.streak_days}-day streak. Daily goal: ${goal} XP.`
      : `Earn any XP today to start a streak. Daily goal: ${goal} XP.`;
  }
  if (s.today_xp * 2 >= goal) return `Almost there. ${left} XP to the daily goal.`;
  return `Good start. ${left} XP to the daily goal.`;
}

// ---- The week row ---------------------------------------------------------------------------

export interface ZonedDay {
  /** "2026-12-15", the calendar date in the given zone. */
  dateKey: string;
  /** Monday = 0 … Sunday = 6. */
  weekdayIndex: number;
}

/** The calendar day it is right now in `timeZone`, independent of the browser's own zone. */
export function dayInTimezone(now: Date, timeZone: string = DEFAULT_DAY_TIMEZONE): ZonedDay {
  let parts: Intl.DateTimeFormatPart[];
  try {
    parts = new Intl.DateTimeFormat('en-US', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now);
  } catch {
    // An unknown zone name: fall back to the project zone rather than the browser's.
    parts = new Intl.DateTimeFormat('en-US', { timeZone: DEFAULT_DAY_TIMEZONE, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now);
  }
  const get = (type: string) => Number(parts.find((p) => p.type === type)?.value);
  const year = get('year');
  const month = get('month');
  const day = get('day');
  // Date.UTC with the zone's own y/m/d gives that calendar date's weekday, whatever the browser's zone is.
  const weekdayIndex = (new Date(Date.UTC(year, month - 1, day)).getUTCDay() + 6) % 7;
  const pad = (n: number, width: number) => String(n).padStart(width, '0');
  return { dateKey: `${pad(year, 4)}-${pad(month, 2)}-${pad(day, 2)}`, weekdayIndex };
}

/**
 * What the app can honestly say about each day of the week:
 *  - earned: the server's data proves XP was earned that day. Today counts only when today_xp is above 0.
 *    An earlier day counts only when it lies inside the current streak run.
 *  - today_pending: it is today and nothing has been earned yet.
 *  - unverified: an earlier day outside the streak run. The summary carries no per-day history, so this
 *    does NOT mean "missed", only "not shown as earned".
 *  - upcoming: a day that has not happened yet.
 */
export type WeekDayState = 'earned' | 'today_pending' | 'unverified' | 'upcoming';

export interface WeekDay {
  weekdayIndex: number;
  /** Single letter for the row. */
  label: string;
  /** Full name for screen readers. */
  name: string;
  isToday: boolean;
  state: WeekDayState;
}

const WEEKDAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'] as const;

/**
 * Monday-to-Sunday row for the current week in the server's zone, from only `streak_days` and `today_xp`.
 *
 * The server's streak is the run of consecutive days with XP ending today, or ending yesterday when
 * nothing has been earned today yet. So the days before today in the run are `streak_days - 1` when
 * today has XP, and `streak_days` when it does not.
 */
export function weekDays(s: Pick<XpSummary, 'streak_days' | 'today_xp' | 'day_timezone'>, now: Date): WeekDay[] {
  const today = dayInTimezone(now, s.day_timezone || DEFAULT_DAY_TIMEZONE).weekdayIndex;
  const todayEarned = s.today_xp > 0;
  const priorRun = Math.max(todayEarned ? s.streak_days - 1 : s.streak_days, 0);

  return WEEKDAY_NAMES.map((name, i): WeekDay => {
    let state: WeekDayState;
    if (i > today) state = 'upcoming';
    else if (i === today) state = todayEarned ? 'earned' : 'today_pending';
    else state = today - i <= priorRun ? 'earned' : 'unverified';
    return { weekdayIndex: i, label: name[0], name, isToday: i === today, state };
  });
}
