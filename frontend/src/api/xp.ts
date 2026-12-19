import { api } from './client';
import { ApiError } from './errors';
import type { XpHistory, XpHistoryItem, XpSourceType, XpSummary } from './types';

/**
 * Read-only XP calls. Both routes are for learners only (instructors and admins get 403), and
 * both use the signed-in user's token, so there is no user id in either URL.
 *
 * The server is the only source of XP. The parsers below check the shape of each response so
 * that a malformed body becomes an error the UI can show, instead of NaN on screen.
 */

/** The backend accepts 1 to 50 for `limit`; anything else is a 422. */
export const XP_HISTORY_MIN_LIMIT = 1;
export const XP_HISTORY_MAX_LIMIT = 50;
export const XP_HISTORY_DEFAULT_LIMIT = 10;

const SOURCE_TYPES: readonly XpSourceType[] = ['activity', 'lesson', 'assessment'];

const malformed = (what: string) => new ApiError('unknown', 200, `The server sent an unexpected ${what}.`);

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);
const isInt = (value: unknown, min: number): value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= min;

/** Checks every field of GET /progress/xp and returns it typed. Throws ApiError('unknown') when something is off. */
export function parseXpSummary(value: unknown): XpSummary {
  if (!isRecord(value)) throw malformed('XP summary');
  const v = value;
  if (
    !isInt(v.total_xp, 0) ||
    !isInt(v.level, 1) ||
    !isInt(v.level_start_xp, 0) ||
    !isInt(v.next_level_xp, 1) ||
    !isInt(v.xp_into_level, 0) ||
    !isInt(v.xp_to_next_level, 1) ||
    !isInt(v.daily_goal_xp, 1) ||
    !isInt(v.today_xp, 0) ||
    !isInt(v.streak_days, 0) ||
    typeof v.goal_met !== 'boolean' ||
    typeof v.day_timezone !== 'string' ||
    v.day_timezone === ''
  ) {
    throw malformed('XP summary');
  }
  // The level bar divides by this span, so a server that sends next <= start must not get through.
  if (v.next_level_xp <= v.level_start_xp) throw malformed('XP summary');
  return {
    total_xp: v.total_xp,
    level: v.level,
    level_start_xp: v.level_start_xp,
    next_level_xp: v.next_level_xp,
    xp_into_level: v.xp_into_level,
    xp_to_next_level: v.xp_to_next_level,
    daily_goal_xp: v.daily_goal_xp,
    today_xp: v.today_xp,
    goal_met: v.goal_met,
    streak_days: v.streak_days,
    day_timezone: v.day_timezone,
  };
}

function parseHistoryItem(value: unknown): XpHistoryItem {
  if (!isRecord(value)) throw malformed('XP history entry');
  const { source_type, amount, label, created_at } = value;
  if (
    typeof source_type !== 'string' ||
    !SOURCE_TYPES.includes(source_type as XpSourceType) ||
    !isInt(amount, 1) ||
    typeof label !== 'string' ||
    typeof created_at !== 'string' ||
    Number.isNaN(Date.parse(created_at))
  ) {
    throw malformed('XP history entry');
  }
  return { source_type: source_type as XpSourceType, amount, label, created_at };
}

/** Checks GET /progress/xp/history and returns it typed. The server's newest-first order is kept. */
export function parseXpHistory(value: unknown): XpHistory {
  if (!isRecord(value) || !Array.isArray(value.awards)) throw malformed('XP history');
  return { awards: value.awards.map(parseHistoryItem) };
}

/** Whole number in 1 to 50. A bad value is corrected here instead of being sent and rejected. */
export function clampHistoryLimit(limit: number): number {
  if (!Number.isFinite(limit)) return XP_HISTORY_DEFAULT_LIMIT;
  return Math.min(XP_HISTORY_MAX_LIMIT, Math.max(XP_HISTORY_MIN_LIMIT, Math.trunc(limit)));
}

/** GET /progress/xp: the signed-in learner's total XP, level, daily goal and streak. */
export async function fetchXpSummary(signal?: AbortSignal): Promise<XpSummary> {
  return parseXpSummary(await api.get<unknown>('/progress/xp', { signal }));
}

/** GET /progress/xp/history: the learner's most recent awards, newest first. */
export async function fetchXpHistory(limit: number = XP_HISTORY_DEFAULT_LIMIT, signal?: AbortSignal): Promise<XpHistory> {
  return parseXpHistory(await api.get<unknown>('/progress/xp/history', { query: { limit: clampHistoryLimit(limit) }, signal }));
}
