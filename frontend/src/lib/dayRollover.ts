import type { XpSummary } from '../api/types';
import type { ResourceView } from './xpState';
import { DEFAULT_DAY_TIMEZONE, dayInTimezone } from './xpView';

/**
 * One-shot timers for "the server's day has changed".
 *
 * The XP day is a calendar day in the server's zone (Asia/Kolkata), not the browser's. A learner who leaves the
 * Dashboard open across midnight there should see the new day without pressing anything, so the XP provider asks the
 * server again once, just after each midnight. This is not polling: at any moment exactly one timer is pending, and
 * it is armed for the next midnight, not for a fixed interval.
 *
 * Nothing here knows about React or XP. The clock is injected so the rules can be tested without waiting.
 */

export interface RolloverClock {
  now(): number;
  setTimer(fn: () => void, ms: number): unknown;
  clearTimer(handle: unknown): void;
}

export const realClock: RolloverClock = {
  now: () => Date.now(),
  setTimer: (fn, ms) => setTimeout(fn, ms),
  clearTimer: (handle) => clearTimeout(handle as ReturnType<typeof setTimeout>),
};

const DAY_MS = 86_400_000;

/**
 * Wait this long after midnight before asking. The browser's clock and the server's can differ by a moment, and a
 * request that lands just before the server's midnight would be answered with yesterday's numbers.
 */
export const ROLLOVER_MARGIN_MS = 1_000;

/** The zone to use: the server's, or the project zone when the name is not one this browser knows (as the week row does). */
function usableZone(timeZone: string): string {
  try {
    new Intl.DateTimeFormat('en-US', { timeZone });
    return timeZone;
  } catch {
    return DEFAULT_DAY_TIMEZONE;
  }
}

/** Milliseconds from `nowMs` until the next 00:00:00.000 in `timeZone`. At exactly midnight that is a whole day. */
export function msUntilNextDay(nowMs: number, timeZone: string): number {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: usableZone(timeZone), hourCycle: 'h23', hour: '2-digit', minute: '2-digit', second: '2-digit',
  }).formatToParts(new Date(nowMs));
  const get = (type: string) => Number(parts.find((p) => p.type === type)?.value);
  const sinceMidnight = ((get('hour') * 60 + get('minute')) * 60 + get('second')) * 1000 + (((nowMs % 1000) + 1000) % 1000);
  return DAY_MS - sinceMidnight;
}

/**
 * Calls `onRollover` once after each midnight in `timeZone` until the returned function is called.
 *
 *  - The next timer is armed before the callback runs, so a callback that throws cannot end the chain.
 *  - When the timer fires, the calendar day is checked. If the browser fired it early (or the zone has a 25-hour day),
 *    nothing is called and the timer is armed again.
 *  - After a long sleep the timer fires late: that is one call, then the next midnight is armed from the current time.
 */
export function startDayRollover(timeZone: string, onRollover: () => void, clock: RolloverClock = realClock): () => void {
  let stopped = false;
  let handle: unknown = null;
  let armedOnDay = '';

  const arm = () => {
    const t = clock.now();
    armedOnDay = dayInTimezone(new Date(t), timeZone).dateKey;
    handle = clock.setTimer(fire, msUntilNextDay(t, timeZone) + ROLLOVER_MARGIN_MS);
  };

  const fire = () => {
    if (stopped) return;
    const sameDay = dayInTimezone(new Date(clock.now()), timeZone).dateKey === armedOnDay;
    arm();
    if (!sameDay) onRollover();
  };

  arm();
  return () => {
    if (stopped) return;
    stopped = true;
    if (handle !== null) clock.clearTimer(handle);
    handle = null;
  };
}

/**
 * The zone whose midnight to wait for, or null when there is nothing to refresh. Only a learner whose summary has
 * arrived has a zone (it comes from the server's answer), so signed-out users, instructors and admins never get a
 * timer, and neither does a learner whose first load has not finished or has failed.
 */
export function rolloverTimeZone(view: ResourceView<XpSummary>): string | null {
  return view.kind === 'ready' ? view.data.day_timezone || DEFAULT_DAY_TIMEZONE : null;
}

/** What the XP provider's effect calls. Returns the cleanup. */
export function startRolloverRefresh(timeZone: string | null, refresh: () => void, clock: RolloverClock = realClock): () => void {
  return timeZone === null ? () => {} : startDayRollover(timeZone, refresh, clock);
}
